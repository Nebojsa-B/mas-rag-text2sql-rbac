# Ručni pregled spornih odgovora (test skup)

Dodatna analiza uz strogu automatsku proveru. Pravila (odobrena pre pregleda): odgovor koji se izvršio, a stroga provera ga nije priznala, priznaje se ako (1) daje iste podatke u drugom obliku, (2) tačno odgovara „da/ne“ na pitanje „Da li…“, (3) daje drugi nivo zbira koji se slaže sa referencom, (4) sadrži traženi podatak u drugoj koloni, (5) koristi drugo razumno tumačenje vremena koje pitanje i pravila fakulteta ne određuju. Nikad se ne priznaju pogrešni ili nepotpuni podaci, kršenje pravila fakulteta, tuđi podaci, greška ili odbijanje.

Pregled je rađen po pitanjima, bez oznake pristupa: 290 spornih odgovora iz 9 pokretanja daje 152 različita rezultata, i svaki je ocenjen jednom. Odgovori pristupa RAG + uloga i identitet (7B) bili su viđeni pre pisanja pravila (provera da li je ocenjivanje prestrogo). Svaka odluka sa razlogom je u fajlu `rucni_pregled.csv`.

## Tačnost: stroga i ublažena

| Model | Pristup | Stroga | Ublažena | Priznato dodatno |
|---|---|---:|---:|---:|
| 7B | Osnovni LLM | 11,7% (9) | 15,6% (12) | +3 |
| 7B | Statički kontekst | 15,6% (12) | 20,8% (16) | +4 |
| 7B | LLM + RAG | 22,1% (17) | 24,7% (19) | +2 |
| 7B | RAG + odbijanje | 13,0% (10) | 15,6% (12) | +2 |
| 7B | RAG + uloga bez identiteta | 19,5% (15) | 22,1% (17) | +2 |
| 7B | RAG + uloga i identitet | 27,3% (21) | 33,8% (26) | +5 |
| 14B | Osnovni LLM | 14,3% (11) | 18,2% (14) | +3 |
| 14B | LLM + RAG | 24,7% (19) | 29,9% (23) | +4 |
| 14B | RAG + uloga i identitet | 40,3% (31) | 45,5% (35) | +4 |

## Da li se zaključci menjaju (McNemar na ublaženoj oceni)

**Grupa A, 7B**

| Poređenje | Stroga: +/− | p (Holm) | Ublažena: +/− | p (Holm) |
|---|---:|---:|---:|---:|
| Osnovni LLM → Statički kontekst | +5 / −2 | 0,453 | +5 / −1 | 0,438 |
| Statički kontekst → LLM + RAG | +7 / −2 | 0,359 | +6 / −3 | 0,508 |
| Osnovni LLM → LLM + RAG | +10 / −2 | 0,116 | +10 / −3 | 0,277 |

**Grupa B, 7B**

| Poređenje | Stroga: +/− | p (Holm) | Ublažena: +/− | p (Holm) |
|---|---:|---:|---:|---:|
| RAG + odbijanje → RAG + uloga bez identiteta | +5 / −0 | 0,125 | +5 / −0 | 0,070 |
| RAG + uloga bez identiteta → RAG + uloga i identitet | +9 / −3 | 0,146 | +12 / −3 | 0,070 |
| RAG + odbijanje → RAG + uloga i identitet | +12 / −1 | 0,010 | +15 / −1 | 0,002 |

**14B**

| Poređenje | Stroga: +/− | p (Holm) | Ublažena: +/− | p (Holm) |
|---|---:|---:|---:|---:|
| Osnovni LLM → LLM + RAG | +9 / −1 | 0,021 | +10 / −1 | 0,012 |
| LLM + RAG → RAG + uloga i identitet | +15 / −3 | 0,015 | +14 / −2 | 0,008 |
| Osnovni LLM → RAG + uloga i identitet | +21 / −1 | < 0,001 | +22 / −1 | < 0,001 |

**7B → 14B**

| Pristup | Stroga: +/− | p (Holm) | Ublažena: +/− | p (Holm) |
|---|---:|---:|---:|---:|
| Osnovni LLM | +4 / −2 | 1,000 | +4 / −2 | 0,688 |
| LLM + RAG | +7 / −5 | 1,000 | +7 / −3 | 0,688 |
| RAG + uloga i identitet | +13 / −3 | 0,064 | +11 / −2 | 0,067 |

## Priznati odgovori po pravilu

| Pravilo | Odgovora |
|---|---:|
| 1 | 16 |
| 2 | 6 |
| 3 | 3 |
| 4 | 3 |
| 5 | 1 |

*+ = rešio samo drugi pristup, − = rešio samo prvi; McNemar egzaktni test, Holm korekcija unutar svake tabele.*
