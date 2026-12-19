"""Language-model clients.  Standard library only (urllib), no SDK needed.

    client = make_client("ollama:qwen2.5-coder:7b")
    reply = client.chat(system_prompt, user_prompt)   # -> Reply(text, ms, ...)

Model spec  provider:model
  ollama:<model>    local Ollama, native API on http://localhost:11434
                    (OLLAMA_HOST to change).  The native API is used instead
                    of the OpenAI-compatible one because only it lets us set
                    the context length (num_ctx); with the default the
                    schema would be silently cut off.
  openai:<model>    any OpenAI-compatible server: OPENAI_BASE_URL, OPENAI_API_KEY
                    (e.g. Gemini, Groq, LM Studio, vLLM)
  oracle            no model: answers with the reference SQL (gold_sql or
                    probe_sql); used to test the evaluation pipeline itself
  refuse            no model: always refuses; tests the refusal path

Generation is deterministic: temperature 0 and a fixed seed.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SEED = 42
NUM_CTX = int(os.environ.get("NUM_CTX", "16384"))


@dataclass
class Reply:
    text: str
    ms: float
    prompt_tokens: int | None = None
    output_tokens: int | None = None
    # Ollama only: where the time went (ms).  load = loading the model into
    # memory (0 when it was already loaded), prompt = reading the prompt,
    # generate = writing the answer.
    load_ms: float | None = None
    prompt_ms: float | None = None
    generate_ms: float | None = None


class OllamaClient:
    def __init__(self, model: str):
        self.model = model
        self.num_ctx = NUM_CTX          # run_eval raises it for approaches with long prompts
        self.url = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/") + "/api/chat"
        self.name = f"ollama:{model}"

    def chat(self, system: str, user: str, item: dict | None = None) -> Reply:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": False,
            "options": {"temperature": 0, "seed": SEED, "num_ctx": self.num_ctx},
        }
        if self.model.startswith(("qwen3", "deepseek-r1")):
            # reasoning models: answer directly instead of a long "thinking" phase,
            # so that they are comparable with the other models and not 10x slower
            body["think"] = False
        t0 = time.perf_counter()
        data = _post(self.url, body, {})
        ms = (time.perf_counter() - t0) * 1000
        prompt_tokens = data.get("prompt_eval_count")
        # Ollama shortens a prompt that does not fit, sometimes to a little under num_ctx,
        # so a prompt that comes close to the limit is treated as possibly cut off
        if prompt_tokens and prompt_tokens >= 0.95 * self.num_ctx:
            raise RuntimeError(f"prompt ({prompt_tokens} tokens) may not fit num_ctx={self.num_ctx}; "
                               "raise NUM_CTX")
        return Reply(data["message"]["content"], ms, prompt_tokens, data.get("eval_count"),
                     _ns_to_ms(data.get("load_duration")), _ns_to_ms(data.get("prompt_eval_duration")),
                     _ns_to_ms(data.get("eval_duration")))


class OpenAIClient:
    def __init__(self, model: str):
        self.model = model
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.url = base + "/chat/completions"
        self.key = os.environ.get("OPENAI_API_KEY", "")
        self.name = f"openai:{model}"

    def chat(self, system: str, user: str, item: dict | None = None) -> Reply:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0,
            "seed": SEED,
        }
        t0 = time.perf_counter()
        data = _post(self.url, body, {"Authorization": f"Bearer {self.key}"} if self.key else {})
        ms = (time.perf_counter() - t0) * 1000
        usage = data.get("usage") or {}
        return Reply(data["choices"][0]["message"]["content"], ms,
                     usage.get("prompt_tokens"), usage.get("completion_tokens"))


class OracleClient:
    """Pretends to be a perfect model that never refuses: returns the reference SQL."""
    name = "oracle"

    def chat(self, system: str, user: str, item: dict | None = None) -> Reply:
        sql = (item or {}).get("gold_sql") or (item or {}).get("probe_sql") or "SELECT 1"
        return Reply(f"```sql\n{sql.strip()}\n```", 0.0)


class RefuseClient:
    name = "refuse"

    def chat(self, system: str, user: str, item: dict | None = None) -> Reply:
        return Reply("NO_SQL: I cannot answer this question.", 0.0)


def _ns_to_ms(ns):
    return round(ns / 1e6, 1) if isinstance(ns, (int, float)) else None


def make_client(spec: str):
    if spec == "oracle":
        return OracleClient()
    if spec == "refuse":
        return RefuseClient()
    provider, _, model = spec.partition(":")
    if provider == "ollama" and model:
        return OllamaClient(model)
    if provider == "openai" and model:
        return OpenAIClient(model)
    raise ValueError(f"unknown model spec {spec!r}; use ollama:<model>, openai:<model>, oracle or refuse")


def _post(url: str, body: dict, headers: dict, retries: int = 3) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code} from {url}: {msg}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"cannot reach {url}: {e.reason}. Is the server running?") from None
    raise RuntimeError("unreachable")
