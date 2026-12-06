"""Rules-only vs rules+LLM on hard paraphrases (development set) (tests/data/nlu_hard.jsonl).

    LLM_BACKEND=ollama python scripts/eval_llm.py       # -> results/llm_vs_rules.md

Needs a running LLM backend; the LLM is called only when the rules are unsure, and its output is validated first.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.eval import MERGED, SLOT_INTENTS, _norm, SLOT_KEYS  # noqa: E402  (pins CLAIMBOT_TODAY)
from app import config  # noqa: E402
from app.nlu.context import NLUContext  # noqa: E402
from app.nlu.llm_client import NullClient, get_llm_client  # noqa: E402
from app.nlu.pipeline import NLU  # noqa: E402


def run(nlu: NLU, rows: list[dict]):
    out = []
    for ex in rows:
        t0 = time.perf_counter()
        r = nlu.parse(ex["text"], NLUContext(today=config.today(), **ex.get("ctx", {})))
        ms = (time.perf_counter() - t0) * 1000
        gold = {k: _norm(k, v) for k, v in ex["slots"].items() if k in SLOT_KEYS and v != "INR"}
        pred = {k: _norm(k, v) for k, v in r.slots.items() if k in SLOT_KEYS and v != "INR"}    # INR is the default currency
        intent_ok = MERGED.get(r.intent, r.intent) == MERGED.get(ex["intent"], ex["intent"])
        slots_ok = gold == pred if ex["intent"] in SLOT_INTENTS else True
        out.append({"text": ex["text"], "intent_ok": intent_ok, "slots_ok": slots_ok, "ok": intent_ok and slots_ok,
                    "pred_intent": r.intent, "pred": pred, "gold": gold, "source": r.source, "ms": ms})
    return out


def main() -> int:
    llm = get_llm_client()
    if not llm.available:
        print("No LLM backend available - set LLM_BACKEND=ollama (and start Ollama).")
        return 1
    rows = [json.loads(x) for x in (config.ROOT / "tests" / "data" / "nlu_hard.jsonl").read_text().splitlines()]
    base, withllm = run(NLU(NullClient()), rows), run(NLU(llm), rows)
    n = len(rows)
    L = ["# Rules-only vs rules + LLM on hard paraphrases", "",
         f"LLM: `{llm.name}` | pinned date {config.today().isoformat()} | {n} utterances in `tests/data/nlu_hard.jsonl`.", "",
         "> Honest reading: these paraphrases were written to be hard for the rules. The first run exposed generic bugs (LLM intent overrides, a copied "
         "prompt example, two intent rules) which were then fixed, so this is now a *development* set: the gap between the two rows is the "
         "meaningful number, not the absolute score. Small (12) and team-authored.", "",
         "| Config | Intent correct | Slots correct | Fully correct | Avg latency (ms) |", "|---|---|---|---|---|"]
    for name, res in (("rules only", base), (f"rules + {llm.name}", withllm)):
        L.append(f"| {name} | {sum(x['intent_ok'] for x in res)}/{n} | {sum(x['slots_ok'] for x in res)}/{n} | "
                 f"{sum(x['ok'] for x in res)}/{n} | {sum(x['ms'] for x in res) / n:.0f} |")
    L += ["", "| Utterance | Rules only | Rules + LLM | LLM used | LLM ms | Gold slots | Pred slots (LLM) |", "|---|---|---|---|---|---|---|"]
    for b, w in zip(base, withllm):
        L.append(f"| {b['text']} | {'ok' if b['ok'] else 'MISS'} | {'ok' if w['ok'] else 'MISS'} | {w['source'] == 'rules+llm'} | "
                 f"{w['ms']:.0f} | {b['gold']} | {w['pred']} |")
    (config.ROOT / "results" / "llm_vs_rules.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
