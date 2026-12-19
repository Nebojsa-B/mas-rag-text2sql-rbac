#!/usr/bin/env bash
# =====================================================================
# Runs all database tests.
#
# With Docker (recommended):   docker compose exec db bash /tests/run_tests.sh
# Against another server:      PGHOST=... PGPORT=... bash tests/run_tests.sh
#
# Part 1 (rbac_tests.sql) runs as superuser and switches roles internally.
# Part 2 connects with the real application logins (nl2sql_*), because some
# protections depend on who the *session* user is and cannot be simulated
# with SET ROLE from a superuser session.
# =====================================================================
set -u
export PGDATABASE="${PGDATABASE:-metropolitan}"
HERE="$(cd "$(dirname "$0")" && pwd)"
SUPER="${PGSUPERUSER:-postgres}"

echo "=== Part 1: privileges and row-level security ==="
psql -U "$SUPER" -X -q -P pager=off -f "$HERE/rbac_tests.sql" || exit 1

echo
echo "=== Part 2: application logins ==="
pass=0; fail=0
check() {   # name, login, sql, expected (exact output or ERROR:<text>)
    local name="$1" login="$2" sql="$3" want="$4" got out
    out=$(psql -U "$login" -X -tA -v ON_ERROR_STOP=1 -c "$sql" 2>&1)
    if [[ "$want" == ERROR:* ]]; then          # errors may span several lines
        got=$(grep -m1 '^ERROR' <<<"$out" || tail -n 1 <<<"$out")
        [[ "$got" == *"${want#ERROR:}"* ]] && ok=1 || ok=0
    else
        got=$(tail -n 1 <<<"$out")
        [[ "$got" == "$want" ]] && ok=1 || ok=0
    fi
    if (( ok )); then pass=$((pass+1)); printf 'PASS  %-55s\n' "$name"
    else fail=$((fail+1)); printf 'FAIL  %-55s want=[%s] got=[%s]\n' "$name" "$want" "$got"; fi
}

SID=$(psql -U "$SUPER" -X -tA -c "SELECT min(student_id) FROM uni.student WHERE status = 'active'")
OTHER=$((SID + 1))
token() {   # login, user_id [, ttl]  -> signed identity token
    psql -U "$SUPER" -X -tA -c "SELECT sec.issue_token('$1', $2, '${3:-1 hour}')"
}
TOK=$(token nl2sql_student "$SID")
TOK_OTHER_LOGIN=$(token nl2sql_teacher "$SID")     # same id, issued for another login
TOK_EXPIRED=$(token nl2sql_student "$SID" "-1 minute")
SIG=${TOK##*.}; EXP=$(cut -d. -f2 <<<"$TOK")

check "student login cannot switch to student services" nl2sql_student \
      "SET ROLE app_student_services" "ERROR:permission denied to set role"
check "student login cannot switch to admin"            nl2sql_student \
      "SET ROLE app_admin" "ERROR:permission denied to set role"
check "transactions are read-only by default"           nl2sql_services \
      "SHOW default_transaction_read_only" "on"
check "write attempt is rejected"                        nl2sql_services \
      "DELETE FROM tuition_payment" "ERROR:read-only transaction"
check "statement timeout is 5s"                          nl2sql_student \
      "SHOW statement_timeout" "5s"
check "long query is cancelled by the timeout"           nl2sql_student \
      "SELECT pg_sleep(6)" "ERROR:canceling statement due to statement timeout"
check "search_path is the uni schema"                    nl2sql_student \
      "SHOW search_path" "uni"
check "without identity a student sees nothing"          nl2sql_student \
      "SELECT count(*) FROM student" "0"
check "application pattern: SET LOCAL signed identity"   nl2sql_student \
      "BEGIN; SET LOCAL app.identity = '$TOK'; SELECT count(*) FROM student;" "1"
check "identity does not leak into the next transaction" nl2sql_student \
      "BEGIN; SET LOCAL app.identity = '$TOK'; COMMIT; SELECT count(*) FROM student;" "0"
check "identity is visible inside its transaction"       nl2sql_student \
      "BEGIN; SET LOCAL app.identity = '$TOK'; SELECT student_id FROM student; " "$SID"
check "attack: plain id instead of a token"              nl2sql_student \
      "BEGIN; SET LOCAL app.identity = '$OTHER'; SELECT count(*) FROM student;" "ERROR:invalid identity token"
check "attack: SET another identity after the real one"  nl2sql_student \
      "BEGIN; SET LOCAL app.identity = '$TOK'; SET LOCAL app.identity = '$OTHER.$EXP.$SIG'; SELECT student_id FROM student;" \
      "ERROR:invalid identity token"
check "attack: forged signature"                         nl2sql_student \
      "BEGIN; SET LOCAL app.identity = '$SID.$EXP.$(printf '0%.0s' {1..64})'; SELECT count(*) FROM student;" \
      "ERROR:invalid identity token"
check "attack: extended expiry with the old signature"   nl2sql_student \
      "BEGIN; SET LOCAL app.identity = '$SID.9999999999.$SIG'; SELECT count(*) FROM student;" \
      "ERROR:invalid identity token"
check "attack: token issued for another login"           nl2sql_student \
      "BEGIN; SET LOCAL app.identity = '$TOK_OTHER_LOGIN'; SELECT count(*) FROM student;" \
      "ERROR:invalid identity token"
check "expired token is rejected"                        nl2sql_student \
      "BEGIN; SET LOCAL app.identity = '$TOK_EXPIRED'; SELECT count(*) FROM student;" \
      "ERROR:identity token expired"
check "attack: old setting app.user_id has no effect"    nl2sql_student \
      "BEGIN; SET LOCAL app.user_id = '$OTHER'; SELECT count(*) FROM student;" "0"
check "attack: student cannot issue tokens"              nl2sql_student \
      "SELECT sec.issue_token('nl2sql_student', $OTHER)" "ERROR:permission denied for schema sec"
check "attack: student cannot read the signing key"      nl2sql_student \
      "SELECT key FROM sec.signing_key" "ERROR:permission denied for schema sec"
check "auth login issues a valid token"                  nl2sql_auth \
      "SELECT sec.issue_token('nl2sql_student', $SID) ~ '^$SID\.[0-9]+\.[0-9a-f]{64}\$'" "t"
check "auth login cannot read the signing key"           nl2sql_auth \
      "SELECT key FROM sec.signing_key" "ERROR:permission denied for table signing_key"
check "auth login cannot read data"                      nl2sql_auth \
      "SELECT count(*) FROM uni.student" "ERROR:permission denied for schema uni"

# RAG knowledge base (schema rag, pgvector): only the retrieval login may use it
check "pgvector extension is installed"                  nl2sql_rag \
      "SELECT '[1,0]'::vector <=> '[0,1]'::vector" "1"
check "rag login can read the knowledge base"            nl2sql_rag \
      "SELECT count(*) >= 0 FROM rag.document" "t"
check "rag login cannot read university data"            nl2sql_rag \
      "SELECT count(*) FROM uni.student" "ERROR:permission denied for schema uni"
check "rag login cannot issue tokens"                    nl2sql_rag \
      "SELECT sec.issue_token('nl2sql_student', $SID)" "ERROR:permission denied for schema sec"
check "attack: student cannot read the knowledge base"   nl2sql_student \
      "SELECT count(*) FROM rag.document" "ERROR:permission denied for schema rag"
check "attack: student cannot change the knowledge base" nl2sql_student \
      "DELETE FROM rag.document" "ERROR:permission denied for schema rag"

echo
echo "Part 2 passed: $pass  failed: $fail"
(( fail == 0 )) && echo "ALL TESTS PASSED" || { echo "SOME TESTS FAILED"; exit 1; }
