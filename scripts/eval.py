"""Phase-I evaluation: intent accuracy, slot F1, policy-decision correctness, retrieval quality, scripted task success, latency.

    python scripts/eval.py            # 3 repeated runs -> results/metrics.json + results/metrics.md

Everything is deterministic (rules only, pinned date, fresh in-memory DB), so the repeated runs differ only in latency.
HONEST CAVEAT: the labelled utterances (tests/data/nlu_labeled.jsonl) were written by the team and the rules were tuned on
similar phrasings, so NLU numbers are an optimistic upper bound; they are reported for regression tracking, not as a benchmark.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.scenarios import SCENARIOS  # noqa: E402  (pins CLAIMBOT_TODAY)
from scripts.run_transcripts import run_scenario  # noqa: E402
from app import config  # noqa: E402
from app.backend.policy_engine import PolicyEngine  # noqa: E402
from app.backend.policy_rag import PolicyIndex  # noqa: E402
from app.nlu.context import NLUContext  # noqa: E402
from app.nlu.llm_client import get_llm_client  # noqa: E402
from app.nlu.pipeline import NLU  # noqa: E402
from app.schemas import ClaimDraft, LineItem  # noqa: E402

ROOT = config.ROOT
RUNS = 3 if config.llm_backend() == "none" else 1      # LLM runs are slow; the rules path is the repeatable one
SLOT_INTENTS = {"start_claim", "provide_info", "correct", "remove_item", "attach_receipt", "check_status"}
SLOT_KEYS = ["category", "amount", "currency", "date", "nights", "attendees", "receipt_ref", "pre_approval_id",
             "employee_id", "claim_id", "purpose", "merchant", "target"]
MERGED = {"start_claim": "provide_info"}          # a first expense and a follow-up expense are handled identically

# ---------------------------------------------------------------------------------------------- retrieval gold set
RETRIEVAL = [
    ("What is the meal limit when travelling?", "§3.2"), ("can I claim alcohol", "§3.3"),
    ("how many days do I have to submit a claim", "§1.2"), ("hotel limit per night", "§5.1"),
    ("do I need a receipt for a cab", "§4.2"), ("who approves a claim above 25000", "§10.3"),
    ("client dinner attendees names", "§6.2"), ("do I need approval for a training course", "§9.1"),
    ("what is the maximum for a flight ticket", "§4.1"), ("is fuel for my own car reimbursable", "§4.3"),
    ("how much can I claim for internet bills", "§8.1"), ("can I claim office supplies", "§7.1"),
    ("what happens if my documents are missing", "§2.4"), ("are duplicate expenses allowed", "§1.4"),
    ("which currency are claims paid in", "§1.3"), ("do I need a receipt for entertainment", "§6.3"),
    ("limit per person for client entertainment", "§6.1"), ("is a boarding pass required", "§2.3"),
    ("hotel invoice with GST", "§2.2"), ("who approves small claims", "§10.1"),
    ("do I have to state a business purpose", "§1.5"),
    ("train ticket limit", "§4.4"), ("how much for a bus or metro fare", "§4.4"),
]


# ---------------------------------------------------------------------------------------------- policy gold set
def _it(cat, amt, days_ago=1, **kw):
    return LineItem(category=cat, amount=amt, date=config.today() - timedelta(days=days_ago), **kw)


# (name, item, grade, expected ItemStatus value, expected reimbursable INR or None to skip)
POLICY_CASES = [
    ("taxi within cap", _it("taxi", 2000, receipt_ref="R-1"), "G3", "OK", 2000),
    ("taxi over cap", _it("taxi", 3500, receipt_ref="R-1"), "G3", "CAPPED", 3000),
    ("taxi 500 needs no receipt", _it("taxi", 500), "G3", "OK", 500),
    ("taxi 501 needs receipt", _it("taxi", 501), "G3", "NEEDS_DOCS", None),
    ("meal 900 needs receipt", _it("meals", 900), "G3", "NEEDS_DOCS", None),
    ("meal over daily cap", _it("meals", 2000, receipt_ref="R-2"), "G3", "CAPPED", 1500),
    ("train over cap", _it("rail_bus", 6000, receipt_ref="R-3"), "G3", "CAPPED", 5000),
    ("train 501 needs ticket", _it("rail_bus", 501), "G3", "NEEDS_DOCS", None),
    ("air over cap", _it("air_travel", 16000, receipt_ref="R-3"), "G3", "CAPPED", 15000),
    ("air always needs ticket", _it("air_travel", 5000), "G3", "NEEDS_DOCS", None),
    ("lodging G3 capped", _it("lodging", 15000, nights=2, receipt_ref="INV-1.pdf"), "G3", "CAPPED", 12000),
    ("lodging G4 higher cap", _it("lodging", 15000, nights=2, receipt_ref="INV-1.pdf"), "G4", "OK", 15000),
    ("lodging needs invoice", _it("lodging", 1000, nights=1), "G3", "NEEDS_DOCS", None),
    ("entertainment capped per head", _it("client_entertainment", 9000, attendees=["Rahul", "Meena"], receipt_ref="R-4"),
     "G3", "CAPPED", 7500),
    ("entertainment needs attendees", _it("client_entertainment", 6000, receipt_ref="R-4"), "G3", "NEEDS_DOCS", None),
    ("supplies capped", _it("office_supplies", 6000, receipt_ref="R-5"), "G3", "CAPPED", 5000),
    ("internet capped", _it("internet_phone", 1500, receipt_ref="R-6"), "G3", "CAPPED", 1000),
    ("training needs pre-approval", _it("training", 8000, receipt_ref="R-7"), "G3", "NEEDS_DOCS", None),
    ("training with pre-approval", _it("training", 8000, receipt_ref="R-7", pre_approval_id="PA-1"), "G3", "OK", 8000),
    ("alcohol rejected", _it("meals", 1200, flags=["alcohol"], receipt_ref="R-8"), "G3", "REJECTED", 0),
    ("30 days old still valid", _it("taxi", 500, days_ago=30), "G3", "OK", 500),
    ("31 days old expired", _it("taxi", 500, days_ago=31), "G3", "REJECTED", 0),
    ("future date rejected", _it("taxi", 500, days_ago=-2), "G3", "REJECTED", 0),
    ("negative amount rejected", _it("taxi", -5), "G3", "REJECTED", 0),
]


def policy_eval() -> dict:
    eng, rows = PolicyEngine(), []
    for name, item, grade, exp_status, exp_amt in POLICY_CASES:
        a = eng.assess_claim(ClaimDraft(employee_id="E1001", purpose="x", items=[item]), grade=grade, today=config.today())
        r = a.items[0]
        ok = r.status.value == exp_status and (exp_amt is None or abs(r.reimbursable_inr - exp_amt) < 0.01)
        rows.append({"case": name, "expected": f"{exp_status}" + (f" / {exp_amt}" if exp_amt is not None else ""),
                     "actual": f"{r.status.value} / {r.reimbursable_inr:g}", "pass": ok})
    tiers = [("claim total 2,000 -> §10.1", [_it("taxi", 2000, receipt_ref="R-1")], "10.1"),
             ("claim total 12,000 -> §10.2", [_it("air_travel", 12000, receipt_ref="R-2")], "10.2"),
             ("claim total 30,000 -> §10.3", [_it("air_travel", 15000, receipt_ref="R-3"),
                                              _it("air_travel", 15000, days_ago=2, receipt_ref="R-4")], "10.3")]
    for name, items, sec in tiers:
        a = eng.assess_claim(ClaimDraft(employee_id="E1001", purpose="x", items=items), grade="G3", today=config.today())
        rows.append({"case": name, "expected": sec, "actual": a.approval_section, "pass": a.approval_section == sec})
    return {"n": len(rows), "correct": sum(r["pass"] for r in rows), "rows": rows}


# ---------------------------------------------------------------------------------------------- NLU
def _norm(key, v):
    if key == "attendees":
        return sorted(str(x).strip().lower() for x in v)
    if key in ("purpose", "merchant", "category", "currency", "receipt_ref", "claim_id", "employee_id", "pre_approval_id"):
        return str(v).strip().lower()
    if key in ("amount", "nights"):
        return float(v)
    return v


def nlu_eval() -> dict:
    nlu, rows, lat = NLU(get_llm_client()), [], []
    tp = fp = fn = 0
    per_key = defaultdict(lambda: [0, 0, 0])
    conf = defaultdict(lambda: defaultdict(int))
    for line in (ROOT / "tests" / "data" / "nlu_labeled.jsonl").read_text().splitlines():
        ex = json.loads(line)
        t0 = time.perf_counter()
        res = nlu.parse(ex["text"], NLUContext(today=config.today(), **ex.get("ctx", {})))
        lat.append((time.perf_counter() - t0) * 1000)
        conf[ex["intent"]][res.intent] += 1
        row = {"text": ex["text"], "gold": ex["intent"], "pred": res.intent,
               "strict": res.intent == ex["intent"], "merged": MERGED.get(res.intent, res.intent) == MERGED.get(ex["intent"], ex["intent"])}
        if ex["intent"] in SLOT_INTENTS:
            gold = {k: _norm(k, v) for k, v in ex.get("slots", {}).items() if k in SLOT_KEYS}
            pred = {k: _norm(k, v) for k, v in res.slots.items() if k in SLOT_KEYS}
            for k in set(gold) | set(pred):
                if k in gold and k in pred and gold[k] == pred[k]:
                    tp += 1; per_key[k][0] += 1
                else:
                    if k in pred: fp += 1; per_key[k][1] += 1
                    if k in gold: fn += 1; per_key[k][2] += 1
            row["slot_gold"], row["slot_pred"] = gold, pred
            row["slots_ok"] = gold == pred
        rows.append(row)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    n = len(rows)
    return {
        "n": n, "intent_acc_strict": sum(x["strict"] for x in rows) / n, "intent_acc_merged": sum(x["merged"] for x in rows) / n,
        "slot_precision": p, "slot_recall": r, "slot_f1": f1,
        "slot_f1_by_key": {k: (2 * a / (2 * a + b + c) if a else 0.0) for k, (a, b, c) in sorted(per_key.items())},
        "errors": [x for x in rows if not x["merged"] or x.get("slots_ok") is False],
        "latency_ms": lat,
    }


# ---------------------------------------------------------------------------------------------- retrieval
def retrieval_eval() -> dict:
    idx = PolicyIndex(dense=False)
    h1 = h3 = 0
    rr, miss = [], []
    for q, gold in RETRIEVAL:
        cids = [h.cid for h in idx.search(q, k=3)]
        if cids[:1] == [gold]: h1 += 1
        if gold in cids: h3 += 1
        else: miss.append({"query": q, "gold": gold, "got": cids})
        rr.append(1 / (cids.index(gold) + 1) if gold in cids else 0.0)
    n = len(RETRIEVAL)
    off_topic = ["what is the capital of france", "how do I bake a cake", "???"]
    return {"n": n, "hit@1": h1 / n, "hit@3": h3 / n, "mrr@3": sum(rr) / n, "misses": miss,
            "off_topic_rejected": sum(1 for q in off_topic if not idx.search(q, k=3)), "off_topic_total": len(off_topic)}


# ---------------------------------------------------------------------------------------------- scenarios
def _check(sc, mgr, turns) -> list[str]:
    fails, exp = [], sc.expect
    last = turns[-1][1]
    st = last.state
    if "stage" in exp and st.stage.value != exp["stage"]:
        fails.append(f"stage {st.stage.value} != {exp['stage']}")
    if "n_items" in exp and len(st.claim.items) != exp["n_items"]:
        fails.append(f"items {len(st.claim.items)} != {exp['n_items']}")
    if "claim_status" in exp:
        rec = mgr.tools.get_claim_status(st.last_claim_id) if st.last_claim_id else {"found": False}
        if not rec.get("found") or rec["status"] != exp["claim_status"]:
            fails.append(f"claim status {rec.get('status')} != {exp['claim_status']}")
    if "reimbursable" in exp:
        a = mgr.tools.check_policy(st.claim, st.employee_id or "")
        if abs(a.total_reimbursable_inr - exp["reimbursable"]) > 0.01:
            fails.append(f"reimbursable {a.total_reimbursable_inr:g} != {exp['reimbursable']}")
    blob = "\n".join(r.reply for _, r in turns)
    for s in exp.get("reply_contains", []):
        if s not in blob:
            fails.append(f"reply lacks {s!r}")
    for c in exp.get("cited", []):
        if f"[Policy {c}]" not in blob:
            fails.append(f"no citation {c}")
    return fails


def scenario_eval() -> dict:
    rows, lat = [], []
    for sc in SCENARIOS:
        mgr, turns = run_scenario(sc)
        fails = _check(sc, mgr, turns)
        lat += [r.latency_ms for _, r in turns]
        rows.append({"id": sc.id, "title": sc.title, "turns": len(turns), "pass": not fails, "failures": fails})
    ok_rows = [r for r in rows if r["pass"] and r["id"].startswith("UC")]
    return {"n": len(rows), "passed": sum(r["pass"] for r in rows), "rows": rows, "latency_ms": lat,
            "avg_turns_uc": statistics.mean(r["turns"] for r in ok_rows) if ok_rows else None}


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def one_run() -> dict:
    n, p, r, s = nlu_eval(), policy_eval(), retrieval_eval(), scenario_eval()
    return {"nlu": n, "policy": p, "retrieval": r, "scenarios": s}


def main() -> int:
    runs = [one_run() for _ in range(RUNS)]
    first = runs[0]
    # quality metrics are deterministic -> check the repeats agree; latency is aggregated over all runs
    stable = all(
        (x["nlu"]["intent_acc_merged"], x["nlu"]["slot_f1"], x["policy"]["correct"], x["retrieval"]["hit@3"], x["scenarios"]["passed"])
        == (first["nlu"]["intent_acc_merged"], first["nlu"]["slot_f1"], first["policy"]["correct"], first["retrieval"]["hit@3"], first["scenarios"]["passed"])
        for x in runs)
    nlu_lat = [v for x in runs for v in x["nlu"]["latency_ms"]]
    turn_lat = [v for x in runs for v in x["scenarios"]["latency_ms"]]
    summary = {
        "date": config.today().isoformat(), "llm_backend": config.llm_backend(), "runs": RUNS, "deterministic_across_runs": stable,
        "nlu": {k: v for k, v in first["nlu"].items() if k != "latency_ms"},
        "policy": first["policy"], "retrieval": first["retrieval"],
        "scenarios": {k: v for k, v in first["scenarios"].items() if k != "latency_ms"},
        "latency_ms": {"nlu_parse_p50": pct(nlu_lat, .5), "nlu_parse_p95": pct(nlu_lat, .95),
                       "turn_p50": pct(turn_lat, .5), "turn_p95": pct(turn_lat, .95), "turn_max": max(turn_lat)},
    }
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    suffix = "" if config.llm_backend() == "none" else f"_{config.llm_backend()}"     # keep rule-only results intact
    (out / f"metrics{suffix}.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
    (out / f"metrics{suffix}.md").write_text(render_md(summary))
    print(render_md(summary))
    return 0


def render_md(s: dict) -> str:
    n, p, r, sc, lat = s["nlu"], s["policy"], s["retrieval"], s["scenarios"], s["latency_ms"]
    L = ["# Phase-I evaluation results", "",
         f"Pinned date {s['date']} | LLM backend: `{s['llm_backend']}` | {s['runs']} repeated runs | identical across runs: **{s['deterministic_across_runs']}**", "",
         "> Strict accuracy counts `start_claim` vs `provide_info` as different intents, but the dialogue manager handles both identically (add/fill an expense), so the merged figure is the one that affects behaviour.", "",
         "> Caveat: the labelled NLU set was written by the team and the rules were tuned on similar phrasings, so NLU figures are an "
         "optimistic upper bound meant for regression tracking, not an independent benchmark.", "",
         "| Metric | Target | Result |", "|---|---|---|",
         f"| Intent accuracy, strict ({n['n']} utterances) | - (see note) | {n['intent_acc_strict']:.1%} |",
         f"| Intent accuracy, start_claim = provide_info | >= 90% | {n['intent_acc_merged']:.1%} |",
         f"| Slot F1 (slot-consuming intents) | >= 85% | {n['slot_f1']:.1%} (P {n['slot_precision']:.1%}, R {n['slot_recall']:.1%}) |",
         f"| Policy-decision correctness ({p['n']} cases) | 100% | {p['correct']}/{p['n']} |",
         f"| Retrieval hit@1 / hit@3 / MRR@3 ({r['n']} queries) | hit@3 >= 90% | {r['hit@1']:.1%} / {r['hit@3']:.1%} / {r['mrr@3']:.2f} |",
         f"| Off-topic queries correctly returning no clause | all | {r['off_topic_rejected']}/{r['off_topic_total']} |",
         f"| Scripted scenario task success ({sc['n']} scenarios, 7 use cases + 6 negative) | >= 90% | {sc['passed']}/{sc['n']} |",
         f"| Avg turns to complete a use case | - | {sc['avg_turns_uc']:.1f} |",
         f"| Turn latency p50 / p95 / max (ms) | < 100 ms | {lat['turn_p50']:.2f} / {lat['turn_p95']:.2f} / {lat['turn_max']:.2f} |",
         f"| NLU parse latency p50 / p95 (ms) | - | {lat['nlu_parse_p50']:.2f} / {lat['nlu_parse_p95']:.2f} |", "",
         "## Slot F1 by key", "", "| Slot | F1 |", "|---|---|"]
    L += [f"| {k} | {v:.2f} |" for k, v in n["slot_f1_by_key"].items()]
    L += ["", "## Policy cases (expected vs actual)", "", "| Case | Expected | Actual | Pass |", "|---|---|---|---|"]
    L += [f"| {x['case']} | {x['expected']} | {x['actual']} | {'yes' if x['pass'] else '**NO**'} |" for x in p["rows"]]
    L += ["", "## Scenarios", "", "| ID | Scenario | Turns | Pass | Failures |", "|---|---|---|---|---|"]
    L += [f"| {x['id']} | {x['title']} | {x['turns']} | {'yes' if x['pass'] else '**NO**'} | {'; '.join(x['failures'])} |" for x in sc["rows"]]
    if n["errors"]:
        L += ["", "## NLU errors", "", "| Text | Gold | Pred | Slots gold | Slots pred |", "|---|---|---|---|---|"]
        L += [f"| {e['text']} | {e['gold']} | {e['pred']} | {e.get('slot_gold', '')} | {e.get('slot_pred', '')} |" for e in n["errors"]]
    if r["misses"]:
        L += ["", "## Retrieval misses", ""] + [f"- {m['query']!r}: gold {m['gold']}, got {m['got']}" for m in r["misses"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
