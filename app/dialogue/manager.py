"""Dialogue manager (module M2; course L1/L3/L5): frame-based slot filling over a persisted conversation state.

Per turn:  load state -> NLU (with pending-slot context) -> intent handler -> state update (+ tools) ->
           reply -> persist.  The manager is deterministic; the LLM (if any) only helps NLU and phrasing.

Key behaviours demanded by the assignment rubric:
  * context carry-over   - ``active_item_idx`` (what "it" means) and ``pending_slot`` (what the bot just asked)
  * missing information  - ``_advance`` asks for the next missing slot, one question at a time
  * user corrections     - ``_on_correct`` overwrites a field on the targeted item, then re-runs the policy
  * error handling       - invalid values are explained and re-asked; after 3 failed tries the user is handed off
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from app import config
from app.backend.tools import ToolRegistry
from app.dialogue.memory import LongTermMemory, ShortTermMemory
from app.dialogue.nlg import FINANCE_DESK, NLG, inr
from app.dialogue.state import SessionStore
from app.nlu.context import NLUContext
from app.nlu.pipeline import NLU
from app.schemas import ClaimDraft, DialogueState, LineItem, NLUResult, Stage

ITEM_FIELDS = ("category", "amount", "currency", "date", "nights", "attendees", "receipt_ref", "pre_approval_id", "merchant")


def _fmt(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:,.0f}" if v == int(v) else f"{v:,.2f}"
    if isinstance(v, date):
        return v.strftime("%d %b %Y")
    if isinstance(v, list):
        return ", ".join(map(str, v))
    return str(v).replace("_", " ")


@dataclass
class TurnResult:
    session_id: str
    reply: str
    state: DialogueState
    nlu: NLUResult
    citations: list[str] = field(default_factory=list)
    tool_trace: list[dict[str, Any]] = field(default_factory=list)
    latency_ms: float = 0.0


class DialogueManager:
    def __init__(self, tools: ToolRegistry, nlu: NLU, store: SessionStore, ltm: LongTermMemory, nlg: NLG,
                 stm: Optional[ShortTermMemory] = None):
        self.tools, self.nlu, self.store, self.ltm, self.nlg = tools, nlu, store, ltm, nlg
        self.stm = stm or ShortTermMemory()
        self.engine = tools.engine

    # ================================================================== public entry point
    def handle(self, session_id: Optional[str], text: str, employee_id: Optional[str] = None) -> TurnResult:
        t0 = time.perf_counter()
        state = self.store.load(session_id) or self.store.new(session_id)
        text = text or ""
        self.tools.drain_trace()
        cites: list[str] = []

        if len(text) > config.MAX_INPUT_CHARS:
            reply = NLG.TOO_LONG
            nlu = NLUResult(intent="invalid_input", confidence=1.0)
        else:
            self.stm.add(state, "user", text)
            emp_note = self._set_employee(state, employee_id) if employee_id and not state.employee_id else None
            ctx = NLUContext(pending_slot=state.pending_slot, stage=state.stage.value,
                             has_items=bool(state.claim.items), today=config.today(), last_receipt_ref=state.last_receipt_ref)
            nlu = self.nlu.parse(text, ctx)
            reply, cites = self._dispatch(state, nlu)
            if emp_note:
                reply = emp_note + "\n" + reply

        if len(text) <= config.MAX_INPUT_CHARS:
            self.stm.add(state, "bot", reply)
        self.store.save(state)
        return TurnResult(state.session_id, reply, state, nlu, cites, self.tools.drain_trace(),
                          round((time.perf_counter() - t0) * 1000, 2))

    # ================================================================== routing
    def _dispatch(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        slots = nlu.slots
        # an employee ID can arrive in any message
        note = None
        if "employee_id" in slots and slots["employee_id"] != st.employee_id:
            note = self._set_employee(st, slots["employee_id"])

        handlers = {
            "greet": self._on_greet, "help": lambda s, n: (NLG.HELP, []), "thanks": lambda s, n: (NLG.THANKS, []),
            "goodbye": lambda s, n: (NLG.GOODBYE, []), "empty": lambda s, n: (NLG.EMPTY + self._resume(s), []),
            "cancel": self._on_cancel, "confirm_yes": self._on_yes, "submit": self._on_submit,
            "confirm_no": self._on_no, "check_status": self._on_status, "attach_receipt": self._on_attach,
            "remove_item": self._on_remove, "correct": self._on_correct, "ask_policy": self._on_policy,
            "show_summary": self._on_summary, "start_claim": self._collect, "provide_info": self._collect,
        }
        handler = handlers.get(nlu.intent)
        if handler is None:                                  # out_of_scope / unknown
            return NLG.OUT_OF_SCOPE + self._resume(st), []
        reply, cites = handler(st, nlu)
        return ((note + "\n" + reply) if note else reply), cites

    # ================================================================== employee / greeting
    def _set_employee(self, st: DialogueState, employee_id: str) -> Optional[str]:
        res = self.tools.lookup_employee(employee_id)
        if not res["found"]:
            st.pending_slot = "employee_id"
            return f"I couldn't find employee ID {employee_id.upper()}. Please check it (for example E1001)."
        st.employee_id = res["employee"]["employee_id"]
        st.claim.employee_id = st.employee_id
        if st.pending_slot == "employee_id":
            st.pending_slot = None
        return None

    def _employee(self, st: DialogueState) -> dict:
        return (self.tools.lookup_employee(st.employee_id)["employee"] or {}) if st.employee_id else {}

    def _on_greet(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        if not st.employee_id:
            st.pending_slot = "employee_id"
            return NLG.GREETING + "\n" + self.nlg.ask("employee_id", None, 0, 0), []
        emp = self._employee(st)
        prof = self.ltm.profile(st.employee_id)
        msg = f"Welcome back, {emp.get('name', st.employee_id).split()[0]}."
        if prof.get("last_claim_id"):
            msg += f" Your last claim {prof['last_claim_id']} is {prof.get('last_claim_status', 'on file')}."
        return msg + " What would you like to claim today?", []

    # ================================================================== collecting (start_claim / provide_info)
    def _collect(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        slots = nlu.slots
        msgs: list[str] = [self.nlg.error_text(e) for e in nlu.errors]

        if st.stage in (Stage.SUBMITTED, Stage.PENDING_DOCS) and any(k in slots for k in ITEM_FIELDS):
            self._new_claim(st)                               # previous claim is closed; start a fresh draft

        # a bare amount/date while reviewing, with no question pending, means "change the active item"
        active = self._active(st)
        if (st.stage == Stage.CONFIRMING and not st.pending_slot and active is not None and "category" not in slots
                and any(k in slots for k in ("amount", "date", "nights"))):
            return self._on_correct(st, nlu)

        if slots.get("receipt_ref") not in (None, "NONE"):
            st.last_receipt_ref = slots["receipt_ref"]
        pending_before = st.pending_slot
        slot_before = self._slot_value(st, pending_before)
        n_before = len(st.claim.items)
        self._apply_add(st, slots)
        if n_before and len(st.claim.items) > n_before:
            msgs.append(f"Added item {len(st.claim.items)} ({self.nlg.label(st.claim.items[-1])}) to your claim.")

        active_now = self._active(st)
        if slots.get("category_hint") and "category" not in slots and (active_now is None or active_now.category is None):
            st.pending_slot = "category"          # keep asking for the category, but with a narrower question; no retry penalty
            if st.active_item_idx is None and st.claim.items:
                st.active_item_idx = len(st.claim.items) - 1
            return "\n".join(msgs + [self.nlg.clarify_travel("")]), []

        if slots.get("said_yes_without_id"):
            msgs.append("Great - please share the receipt number or file name (for example R-1042 or taxi.pdf)."
                        if pending_before == "receipt_ref" else "Please share the pre-approval ID (for example PA-1234).")
            return "\n".join(msgs), []

        # retry accounting: did the user's reply actually answer the question we asked?
        if pending_before and self._slot_value(st, pending_before) == slot_before and not self._answered_other(slots):
            n = st.retry_counts.get(pending_before, 0) + 1
            st.retry_counts[pending_before] = n
            if n >= config.MAX_RETRIES_PER_SLOT:
                st.retry_counts[pending_before] = 0
                st.pending_slot = None
                return "\n".join(msgs + [NLG.GIVE_UP.format(desk=FINANCE_DESK)]), []
        elif pending_before:
            st.retry_counts[pending_before] = 0

        msgs.append(self._advance(st))
        return "\n".join(m for m in msgs if m), []

    @staticmethod
    def _answered_other(slots: dict) -> bool:
        return any(k in slots for k in ITEM_FIELDS + ("purpose",))

    def _slot_value(self, st: DialogueState, slot: Optional[str]) -> Any:
        if slot is None:
            return None
        if slot == "employee_id":
            return st.employee_id
        if slot == "purpose":
            return st.claim.purpose
        item = self._active(st)
        return getattr(item, slot, None) if item is not None else None

    def _apply_add(self, st: DialogueState, slots: dict) -> None:
        """Merge slots into the claim: fill the active item, or open a new item when the user starts another expense."""
        if "purpose" in slots:
            st.claim.purpose = slots["purpose"]
        fields = {k: slots[k] for k in ITEM_FIELDS if k in slots}
        if not fields and "alcohol" not in slots:
            return
        item = self._active(st)
        cat = fields.get("category")
        if item is None:
            item = self._open_item(st)
        elif cat and item.category and (cat != item.category or slots.get("new_item")):
            item = self._open_item(st)
        elif cat and item.category == cat and "amount" in fields and not self.engine.missing_slots_for_assessment(item):
            item = self._open_item(st)                        # same category again with a fresh amount -> another expense
        elif slots.get("new_item") and "amount" in fields and not self.engine.missing_slots_for_assessment(item):
            item = self._open_item(st)
        self._set_fields(item, slots)

    def _open_item(self, st: DialogueState) -> LineItem:
        item = LineItem()
        st.claim.items.append(item)
        st.active_item_idx = len(st.claim.items) - 1
        st.last_assessment = None
        if st.stage in (Stage.GREETING, Stage.CONFIRMING):
            st.stage = Stage.COLLECTING
        return item

    @staticmethod
    def _set_fields(item: LineItem, slots: dict) -> list[str]:
        """Write slot values into an item; return human-readable diffs for changed (previously set) fields."""
        diffs: list[str] = []
        for k in ITEM_FIELDS:
            if k not in slots:
                continue
            new = slots[k]
            if k == "date":
                new = date.fromisoformat(new)
            old = getattr(item, k)
            if old not in (None, [], "") and old != new and old != "NONE":
                diffs.append(f"{k.replace('_', ' ')}: {_fmt(old)} -> {_fmt(new)}")
            setattr(item, k, new)
        if "alcohol" in slots:
            if slots["alcohol"] and "alcohol" not in item.flags:
                item.flags.append("alcohol")
            elif not slots["alcohol"] and "alcohol" in item.flags:
                item.flags.remove("alcohol")
                diffs.append("alcohol: removed (food-only amount)")
        return diffs

    def _active(self, st: DialogueState) -> Optional[LineItem]:
        i = st.active_item_idx
        return st.claim.items[i] if i is not None and 0 <= i < len(st.claim.items) else None

    def _new_claim(self, st: DialogueState) -> None:
        st.claim = ClaimDraft(employee_id=st.employee_id)
        st.active_item_idx, st.pending_slot, st.last_assessment = None, None, None
        st.retry_counts.clear()
        st.stage = Stage.GREETING

    # ================================================================== next-step selection
    def _advance(self, st: DialogueState) -> str:
        """Ask for the next missing slot, or - when the claim is complete - run the policy and ask to confirm."""
        if not st.employee_id:
            st.pending_slot = "employee_id"
            return self.nlg.ask("employee_id", None, 0, 0, st.retry_counts.get("employee_id", 0))
        items = st.claim.items
        if not items:
            st.pending_slot = None
            st.stage = Stage.COLLECTING
            return ("What would you like to claim? Tell me the expense type, amount and date, "
                    "for example 'taxi ₹450 yesterday'.")
        for i, item in enumerate(items):
            missing = self.engine.missing_slots(item)
            if missing:
                slot = missing[0]
                st.active_item_idx, st.pending_slot, st.stage = i, slot, Stage.COLLECTING
                return self.nlg.ask(slot, item, i, len(items), st.retry_counts.get(slot, 0))
        if not st.claim.purpose:
            st.pending_slot, st.stage = "purpose", Stage.COLLECTING
            return self.nlg.ask("purpose", None, 0, 0, st.retry_counts.get("purpose", 0))
        return self._review(st)

    def _review(self, st: DialogueState) -> str:
        a = self.tools.check_policy(st.claim, st.employee_id or "")
        st.last_assessment, st.pending_slot, st.stage = a, None, Stage.CONFIRMING
        return self.nlg.review(st.claim, a, self._employee(st).get("name"))

    def _resume(self, st: DialogueState) -> str:
        """After an interruption (policy question, off-topic) remind the user where we were."""
        if st.stage == Stage.CONFIRMING and st.last_assessment:
            return "\n\nBack to your claim - " + self.nlg.confirm_question(st.last_assessment)
        if st.pending_slot:
            item = self._active(st)
            return "\n\nBack to your claim - " + self.nlg.ask(st.pending_slot, item, st.active_item_idx or 0, len(st.claim.items))
        return ""

    # ================================================================== corrections / removal
    def _resolve_target(self, st: DialogueState, target: Optional[dict]) -> tuple[Optional[int], Optional[str]]:
        items = st.claim.items
        if not items:
            return None, "There is nothing in your claim yet."
        t = target or {}
        if "index" in t:
            i = t["index"]
            i = len(items) - 1 if i == -1 else i
            return (i, None) if 0 <= i < len(items) else (None, f"There is no item {t['index'] + 1}; your claim has {len(items)} item(s).")
        if "old_amount" in t:
            hits = [i for i, it in enumerate(items) if it.amount is not None and abs(it.amount - t["old_amount"]) < 0.01]
            if hits:
                return (st.active_item_idx if st.active_item_idx in hits else hits[0]), None
        if "category" in t:
            hits = [i for i, it in enumerate(items) if it.category == t["category"]]
            if not hits:
                return None, f"I don't see a {self.engine.category_label(t['category']).split(' (')[0].lower()} item in your claim."
            return (st.active_item_idx if st.active_item_idx in hits else hits[-1]), None
        if st.active_item_idx is not None and 0 <= st.active_item_idx < len(items):
            return st.active_item_idx, None
        if len(items) == 1:
            return 0, None
        return None, "Which item do you mean? Say for example 'the taxi' or 'item 2'."

    def _resolve_attach_target(self, st: DialogueState, target: Optional[dict], category: Optional[str]) -> tuple[Optional[int], Optional[str]]:
        """Which draft item gets the document? An explicit index/category wins; otherwise the earliest *complete* item that
        still lacks a receipt (not the half-filled item the bot happens to be asking about), then the active item."""
        t = target or {}
        if "index" in t:
            return self._resolve_target(st, {"index": t["index"]})
        items = st.claim.items
        pool = [i for i, it in enumerate(items) if not category or it.category == category]
        if category and not pool:
            return self._resolve_target(st, {"category": category})
        lacking = [i for i in pool if items[i].receipt_ref in (None, "NONE")]
        complete = [i for i in lacking if not self.engine.missing_slots(items[i])]
        if complete:
            return complete[0], None
        if lacking:
            return lacking[0], None
        return self._resolve_target(st, {"category": category} if category else None)

    def _on_correct(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        slots = nlu.slots
        if nlu.errors:
            return " ".join(self.nlg.error_text(e) for e in nlu.errors) + self._resume(st), []
        idx, err = self._resolve_target(st, slots.get("target"))
        if idx is None:
            return (err or "I'm not sure what to change.") + self._resume(st), []
        item = st.claim.items[idx]
        has_change = any(k in slots for k in ITEM_FIELDS + ("alcohol", "purpose"))
        if not has_change:
            return ("I couldn't tell what to change. Try 'change the amount to 2400', 'the date was 3 Dec' or 'it was lodging, not meals'."
                    + self._resume(st)), []
        diffs = self._set_fields(item, slots)
        if "purpose" in slots:
            old = st.claim.purpose
            st.claim.purpose = slots["purpose"]
            if old and old != slots["purpose"]:
                diffs.append(f"purpose: {old} -> {slots['purpose']}")
        st.active_item_idx = idx
        st.last_assessment = None
        st.retry_counts.clear()
        head = (f"Updated item {idx + 1}: " + "; ".join(diffs) + ".") if diffs else f"Noted for item {idx + 1}."
        return head + "\n" + self._advance(st), []

    def _on_remove(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        idx, err = self._resolve_target(st, nlu.slots.get("target"))
        if idx is None:
            return (err or "Nothing to remove.") + self._resume(st), []
        removed = st.claim.items.pop(idx)
        st.last_assessment = None
        st.retry_counts.clear()
        st.active_item_idx = len(st.claim.items) - 1 if st.claim.items else None
        head = f"Removed item {idx + 1} ({self.engine.category_label(removed.category).split(' (')[0].lower() if removed.category else 'expense'})."
        if not st.claim.items:
            st.stage, st.pending_slot = Stage.COLLECTING, None
            return head + " Your claim is now empty - tell me what you'd like to claim.", []
        return head + "\n" + self._advance(st), []

    # ================================================================== confirm / submit
    def _on_yes(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        if st.stage == Stage.CONFIRMING:
            return self._submit(st)
        if st.pending_slot:
            return self._collect(st, nlu)
        return "Okay. What would you like to do next - add an expense, check a claim, or ask about the policy?", []

    def _on_submit(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        if st.stage == Stage.CONFIRMING:
            return self._submit(st)
        if not st.claim.items:
            return "There is nothing to submit yet - tell me what you'd like to claim.", []
        return "Before I can submit, I need a few more details.\n" + self._advance(st), []

    def _on_no(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        if st.stage == Stage.CONFIRMING:
            st.stage = Stage.COLLECTING
            return ("No problem. Tell me what to change, for example 'change the amount to 2400', 'remove the taxi', "
                    "or add another expense."), []
        if st.pending_slot:
            return self._collect(st, nlu)
        return "Okay. Let me know what you'd like to do.", []

    def _submit(self, st: DialogueState) -> tuple[str, list[str]]:
        a = st.last_assessment or self.tools.check_policy(st.claim, st.employee_id or "")
        if a.status in ("NOT_REIMBURSABLE", "EMPTY"):
            return self.nlg.confirm_question(a), []
        res = self.tools.submit_claim(st.claim, st.employee_id or "")
        st.claim.claim_id, st.claim.status = res["claim_id"], res["status"]
        st.last_claim_id = res["claim_id"]
        st.stage = Stage.SUBMITTED if res["status"] == "SUBMITTED" else Stage.PENDING_DOCS
        st.pending_slot, st.last_assessment = None, res["assessment"]
        if st.employee_id:
            self.ltm.record_submission(st.employee_id, res["claim_id"], res["status"],
                                       [i.category for i in st.claim.items if i.category])
        return self.nlg.submitted(res["claim_id"], res["status"], res["assessment"]), []

    # ================================================================== receipts / status / summary / policy
    def _on_attach(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        slots = nlu.slots
        ref = slots.get("receipt_ref")
        if not ref or ref == "NONE":
            return "Please give the receipt number or file name, for example 'attach receipt R-1042' or 'taxi.pdf'.", []
        target_cat = (slots.get("target") or {}).get("category")
        claim_id = slots.get("claim_id") or (st.last_claim_id if st.stage in (Stage.SUBMITTED, Stage.PENDING_DOCS) else None)

        if claim_id:                                          # attach to a stored claim and re-evaluate it
            owner = self.tools.store.get_claim(claim_id)
            if owner and st.employee_id and owner["employee_id"] != st.employee_id:
                return "I can only update your own claims.", []
            res = self.tools.attach_receipt(claim_id, ref, target_cat)
            if not res["ok"]:
                return {"claim_not_found": f"I couldn't find claim {claim_id}.",
                        "invalid_receipt_ref": "That doesn't look like a receipt reference. Use a number like R-1042 or a file like taxi.pdf.",
                        "no_item_needs_receipt": f"No item on claim {claim_id} is waiting for a receipt."}[res["error"]], []
            st.last_claim_id = claim_id
            st.stage = Stage.SUBMITTED if res["status"] == "SUBMITTED" else Stage.PENDING_DOCS
            a = res["assessment"]
            remaining = self.nlg.outstanding(a)
            msg = f"Attached {ref} to the {res['category'].replace('_', ' ')} item on claim {claim_id}. Status: {res['status']}."
            if remaining:
                msg += " Still outstanding:\n" + "\n".join(remaining)
            else:
                msg += f" All documents are in - approval route: {a.approval_tier}."
            return msg, []

        if st.claim.items:                                    # attach to the draft
            if not self.tools.valid_receipt_ref(ref):
                return "That doesn't look like a receipt reference. Use a number like R-1042 or a file like taxi.pdf.", []
            already = [j for j, it in enumerate(st.claim.items) if it.receipt_ref == ref]
            if already and "index" not in (slots.get("target") or {}):      # same file again, no new instruction: nothing to change
                st.last_receipt_ref = ref
                return f"{ref} is already attached to item {already[0] + 1}.\n" + self._advance(st), []
            idx, err = self._resolve_attach_target(st, slots.get("target"), target_cat)
            if idx is None:
                return (err or "Which item is this receipt for?"), []
            moved = [j for j, it in enumerate(st.claim.items) if j != idx and it.receipt_ref == ref]
            for j in moved:                                   # one file proves one item: move it rather than duplicate it
                st.claim.items[j].receipt_ref = None
            st.claim.items[idx].receipt_ref = ref
            st.last_receipt_ref = ref
            st.active_item_idx, st.last_assessment = idx, None
            head = f"Attached {ref} to item {idx + 1}" + (f" (moved from item {moved[0] + 1})" if moved else "") + ".\n"
            body = self._advance(st)
            if slots.get("then_submit"):
                if st.stage == Stage.CONFIRMING:
                    return head + self._submit(st)[0], []
                return head + "I can't submit yet - " + body[0].lower() + body[1:], []
            return head + body, []
        return "I don't have a claim to attach that to yet. Tell me the expense first, or give me a claim ID.", []

    def _on_status(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        claim_id = nlu.slots.get("claim_id") or st.last_claim_id
        if not claim_id:
            mine = self.tools.store.list_claims(st.employee_id) if st.employee_id else []
            if not mine:
                return "I don't see any submitted claims for you yet.", []
            return "Your claims: " + ", ".join(f"{c['claim_id']} ({c['status']})" for c in mine) + ". Ask for one by ID.", []
        res = self.tools.get_claim_status(claim_id)
        if not res["found"]:
            return f"I couldn't find claim {claim_id}.", []
        if st.employee_id and res["employee_id"] != st.employee_id:
            return "I can only show your own claims.", []
        a = res["assessment"]
        msg = (f"Claim {claim_id} is {res['status']}. Total claimed {inr(a.total_claimed_inr)}, reimbursable "
               f"{inr(a.total_reimbursable_inr)}; approval route: {a.approval_tier}.")
        f = self.nlg.outstanding(a)
        if f:
            msg += " Still outstanding:\n" + "\n".join(f)
        return msg, []

    def _on_summary(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        if not st.claim.items:
            return "You haven't added any expenses yet. Tell me what you'd like to claim.", []
        incomplete = any(self.engine.missing_slots_for_assessment(i) for i in st.claim.items)
        if incomplete:
            lines = ["Your claim so far:"] + ["  " + self.nlg.item_line(it, i, None) for i, it in enumerate(st.claim.items)]
            return "\n".join(lines) + self._resume(st), []
        a = self.tools.check_policy(st.claim, st.employee_id or "")
        lines = [f"Your claim so far (purpose: {st.claim.purpose or 'not given yet'}):"]
        by_idx = {ia.index: ia for ia in a.items}
        lines += ["  " + self.nlg.item_line(it, i, by_idx.get(i)) for i, it in enumerate(st.claim.items)]
        lines.append(f"Total claimed {inr(a.total_claimed_inr)} | reimbursable {inr(a.total_reimbursable_inr)}")
        return "\n".join(lines) + self._resume(st), []

    def _on_policy(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        question = st.turns[-1].text if st.turns and st.turns[-1].role == "user" else ""
        hits = self.tools.search_policy(question, k=3)
        answer, cites = self.nlg.policy_answer(question, hits)
        return answer + self._resume(st), cites

    def _on_cancel(self, st: DialogueState, nlu: NLUResult) -> tuple[str, list[str]]:
        self._new_claim(st)
        return "Okay, I've cleared your draft claim. Tell me what you'd like to claim whenever you're ready.", []
