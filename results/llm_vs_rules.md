# Rules-only vs rules + LLM on hard paraphrases

LLM: `ollama:qwen2.5:1.5b-instruct` | pinned date 2026-12-05 | 12 utterances in `tests/data/nlu_hard.jsonl`.

> Honest reading: these paraphrases were written to be hard for the rules. The first run exposed generic bugs (LLM intent overrides, a copied prompt example, two intent rules) which were then fixed, so this is now a *development* set: the gap between the two rows is the meaningful number, not the absolute score. Small (12) and team-authored.

| Config | Intent correct | Slots correct | Fully correct | Avg latency (ms) |
|---|---|---|---|---|
| rules only | 11/12 | 8/12 | 8/12 | 0 |
| rules + ollama:qwen2.5:1.5b-instruct | 12/12 | 12/12 | 12/12 | 287 |

| Utterance | Rules only | Rules + LLM | LLM used | LLM ms | Gold slots | Pred slots (LLM) |
|---|---|---|---|---|---|---|
| I coughed up two thousand rupees for a cab last friday | MISS | ok | True | 638 | {'category': 'taxi', 'amount': 2000.0, 'date': '2026-12-04'} | {'category': 'taxi', 'date': '2026-12-04', 'amount': 2000.0} |
| spent twelve hundred on an ola ride yesterday | MISS | ok | True | 689 | {'category': 'taxi', 'amount': 1200.0, 'date': '2026-12-04'} | {'category': 'taxi', 'date': '2026-12-04', 'amount': 1200.0} |
| paid five thousand for the hotel for 2 nights from 3-5 Dec | MISS | ok | True | 668 | {'category': 'lodging', 'amount': 5000.0, 'date': '2026-12-03', 'nights': 2.0} | {'category': 'lodging', 'nights': 2.0, 'date': '2026-12-03', 'amount': 5000.0} |
| my lunch with the vendor cost 750 yesterday | ok | ok | False | 0 | {'category': 'meals', 'amount': 750.0, 'date': '2026-12-04'} | {'category': 'meals', 'amount': 750.0, 'date': '2026-12-04'} |
| forked out 3200 for a flight to Pune on 2 Dec | ok | ok | False | 0 | {'category': 'air_travel', 'amount': 3200.0, 'date': '2026-12-02'} | {'category': 'air_travel', 'amount': 3200.0, 'date': '2026-12-02'} |
| had to buy a new mouse for 899 today | ok | ok | False | 0 | {'category': 'office_supplies', 'amount': 899.0, 'date': '2026-12-05'} | {'category': 'office_supplies', 'amount': 899.0, 'date': '2026-12-05'} |
| scratch that, make the amount fifteen hundred | MISS | ok | True | 443 | {'amount': 1500.0} | {'amount': 1500.0} |
| oops I gave you the wrong date, it was last wednesday | ok | ok | False | 1 | {'date': '2026-12-02'} | {'date': '2026-12-02'} |
| is there a ceiling on what I can put down for a hotel room | ok | ok | True | 832 | {} | {'category': 'lodging', 'date': '2026-12-05'} |
| what's the deadline for sending in my bills | ok | ok | False | 0 | {} | {} |
| do the finance folks need to sign off on big claims | ok | ok | False | 0 | {} | {} |
| whats the capital of france | ok | ok | True | 170 | {} | {} |
