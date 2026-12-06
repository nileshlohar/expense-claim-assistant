# UC3 - User correction re-applies the policy

*Demonstrates:* 'actually it was 3,500 not 2,000' updates the right item; the cap in §4.2 is applied.

*Employee:* E1001 (synthetic) | *Pinned date:* 2026-12-05 | *LLM backend:* ollama

**Turn 1**

> **User:** taxi yesterday Rs 2000 receipt R-11 for client visit

> **ClaimBot:** Here is your claim for Asha Verma:
>   1. Local transport: ₹2,000 | 04 Dec 2026 | receipt R-11  -> [OK] reimbursable ₹2,000
> Purpose: client visit
> Total claimed ₹2,000 | reimbursable ₹2,000 | approval: Line manager (auto-approve) [Policy §10.1]
> Everything is in order. Shall I submit this claim? (yes / change something / add another expense)

`intent=provide_info (0.85, rules) | stage=CONFIRMING | awaiting=None | slots={"receipt_ref": "R-11", "category": "taxi", "amount": 2000.0, "currency": "INR", "date": "2026-12-04", "purpose": "client visit"} | tools=[lookup_employee(0.0ms), check_policy(0.04ms), lookup_employee(0.0ms)] | 0.52 ms`

**Turn 2**

> **User:** actually it was 3,500 not 2,000

> **ClaimBot:** Updated item 1: amount: 2,000 -> 3,500.
> Here is your claim for Asha Verma:
>   1. Local transport: ₹3,500 | 04 Dec 2026 | receipt R-11  -> [CAPPED] reimbursable ₹3,000
> Purpose: client visit
> Total claimed ₹3,500 | reimbursable ₹3,000 | approval: Line manager (auto-approve) [Policy §10.1]
> Policy findings:
> - Item 1: Local transport (taxi/cab/auto) limit is INR 3,000; the excess INR 500 is not reimbursable. [Policy §4.2]
> Everything is in order. Shall I submit this claim? (yes / change something / add another expense)

`intent=correct (0.85, rules) | stage=CONFIRMING | awaiting=None | slots={"amount": 3500.0, "target": {"old_amount": 2000.0}} | tools=[check_policy(0.04ms), lookup_employee(0.0ms)] | 0.55 ms`

**Turn 3**

> **User:** yes

> **ClaimBot:** Done - claim C-000001 is submitted for approval (Line manager (auto-approve)). Reimbursable amount: ₹3,000. You can ask me for its status any time.

`intent=confirm_yes (0.95, rules) | stage=SUBMITTED | awaiting=None | slots={} | tools=[check_policy(0.07ms), submit_claim(0.24ms)] | 0.38 ms`
