# UC1 - Simple compliant claim

*Demonstrates:* All details in one message; policy passes; submit.

*Employee:* E1001 (synthetic) | *Pinned date:* 2026-12-05 | *LLM backend:* ollama

**Turn 1**

> **User:** I took a taxi yesterday for Rs 2000, receipt R-1001, for a client visit

> **ClaimBot:** Here is your claim for Asha Verma:
>   1. Local transport: ₹2,000 | 04 Dec 2026 | receipt R-1001  -> [OK] reimbursable ₹2,000
> Purpose: client visit
> Total claimed ₹2,000 | reimbursable ₹2,000 | approval: Line manager (auto-approve) [Policy §10.1]
> Everything is in order. Shall I submit this claim? (yes / change something / add another expense)

`intent=start_claim (0.85, rules) | stage=CONFIRMING | awaiting=None | slots={"receipt_ref": "R-1001", "category": "taxi", "amount": 2000.0, "currency": "INR", "date": "2026-12-04", "purpose": "client visit"} | tools=[lookup_employee(0.0ms), check_policy(0.07ms), lookup_employee(0.0ms)] | 2.65 ms`

**Turn 2**

> **User:** yes

> **ClaimBot:** Done - claim C-000001 is submitted for approval (Line manager (auto-approve)). Reimbursable amount: ₹2,000. You can ask me for its status any time.

`intent=confirm_yes (0.95, rules) | stage=SUBMITTED | awaiting=None | slots={} | tools=[check_policy(0.04ms), submit_claim(0.11ms)] | 0.55 ms`
