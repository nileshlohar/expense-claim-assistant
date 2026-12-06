# UC2 - Missing information collected over several turns

*Demonstrates:* Bot asks for each missing slot; short replies fill the pending slot; date range gives nights.

*Employee:* E1001 (synthetic) | *Pinned date:* 2026-12-05 | *LLM backend:* ollama

**Turn 1**

> **User:** I want to claim a hotel stay

> **ClaimBot:** What was the amount for your lodging expense? (for example ₹2,400 or 45 USD)

`intent=start_claim (0.85, rules) | stage=COLLECTING | awaiting=amount | slots={"category": "lodging"} | tools=[lookup_employee(0.0ms)] | 0.23 ms`

**Turn 2**

> **User:** 12000

> **ClaimBot:** On what date did your lodging expense happen? (for example yesterday, 3 Dec, or 2026-12-03)

`intent=provide_info (0.85, rules) | stage=COLLECTING | awaiting=date | slots={"amount": 12000.0} | tools=[-] | 0.19 ms`

**Turn 3**

> **User:** 3-5 Dec

> **ClaimBot:** Do you have the itemised hotel invoice (with GST) for your lodging expense? Share the receipt number or file name (for example R-1042 or taxi.pdf), or say 'no receipt'.

`intent=provide_info (0.85, rules) | stage=COLLECTING | awaiting=receipt_ref | slots={"nights": 2, "date": "2026-12-03"} | tools=[-] | 0.13 ms`

**Turn 4**

> **User:** R-2002

> **ClaimBot:** What is the business purpose of this claim? (for example 'client visit to Pune') (§1.5)

`intent=provide_info (0.95, rules) | stage=COLLECTING | awaiting=purpose | slots={"receipt_ref": "R-2002"} | tools=[-] | 0.08 ms`

**Turn 5**

> **User:** client workshop in Pune

> **ClaimBot:** Here is your claim for Asha Verma:
>   1. Lodging: ₹12,000 | 03 Dec 2026 | 2 nights | receipt R-2002  -> [OK] reimbursable ₹12,000
> Purpose: client workshop in Pune
> Total claimed ₹12,000 | reimbursable ₹12,000 | approval: Line manager approval [Policy §10.2]
> Everything is in order. Shall I submit this claim? (yes / change something / add another expense)

`intent=provide_info (0.80, rules) | stage=CONFIRMING | awaiting=None | slots={"purpose": "client workshop in Pune"} | tools=[check_policy(0.04ms), lookup_employee(0.0ms)] | 0.44 ms`

**Turn 6**

> **User:** yes

> **ClaimBot:** Done - claim C-000001 is submitted for approval (Line manager approval). Reimbursable amount: ₹12,000. You can ask me for its status any time.

`intent=confirm_yes (0.95, rules) | stage=SUBMITTED | awaiting=None | slots={} | tools=[check_policy(0.02ms), submit_claim(0.08ms)] | 0.21 ms`
