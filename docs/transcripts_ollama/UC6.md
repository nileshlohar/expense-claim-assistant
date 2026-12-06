# UC6 - Multi-item claim with foreign currency

*Demonstrates:* Second expense in USD converted with the dated sample rate; summary; totals.

*Employee:* E1001 (synthetic) | *Pinned date:* 2026-12-05 | *LLM backend:* ollama

**Turn 1**

> **User:** taxi 450 yesterday

> **ClaimBot:** A receipt is optional for your local transport expense at this amount (§2.1). Share a receipt number if you have one, or say 'no receipt'.

`intent=provide_info (0.85, rules) | stage=COLLECTING | awaiting=receipt_ref | slots={"category": "taxi", "amount": 450.0, "date": "2026-12-04"} | tools=[lookup_employee(0.0ms)] | 0.26 ms`

**Turn 2**

> **User:** R-70

> **ClaimBot:** What is the business purpose of this claim? (for example 'client visit to Pune') (§1.5)

`intent=provide_info (0.95, rules) | stage=COLLECTING | awaiting=purpose | slots={"receipt_ref": "R-70"} | tools=[-] | 0.09 ms`

**Turn 3**

> **User:** also a meal of 45 USD on 1 Dec

> **ClaimBot:** Added item 2 (meals) to your claim.
> Do you have the meal receipt for item 2 (meals)? Share the receipt number or file name (for example R-1042 or taxi.pdf), or say 'no receipt'.

`intent=provide_info (0.85, rules) | stage=COLLECTING | awaiting=receipt_ref | slots={"category": "meals", "new_item": true, "amount": 45.0, "currency": "USD", "date": "2026-12-01"} | tools=[-] | 0.21 ms`

**Turn 4**

> **User:** R-71

> **ClaimBot:** What is the business purpose of this claim? (for example 'client visit to Pune') (§1.5)

`intent=provide_info (0.95, rules) | stage=COLLECTING | awaiting=purpose | slots={"receipt_ref": "R-71"} | tools=[-] | 0.22 ms`

**Turn 5**

> **User:** project travel

> **ClaimBot:** Here is your claim for Asha Verma:
>   1. Local transport: ₹450 | 04 Dec 2026 | receipt R-70  -> [OK] reimbursable ₹450
>   2. Meals: 45.00 USD = ₹3,771.90 @ 83.82 (2026-11-30) | 01 Dec 2026 | receipt R-71  -> [CAPPED] reimbursable ₹1,500
> Purpose: project travel
> Total claimed ₹4,221.90 | reimbursable ₹1,950 | approval: Line manager (auto-approve) [Policy §10.1]
> Policy findings:
> - Item 2: Meals (while travelling) limit is INR 1,500; the excess INR 2,272 is not reimbursable. [Policy §3.2]
> Everything is in order. Shall I submit this claim? (yes / change something / add another expense)

`intent=provide_info (0.80, rules) | stage=CONFIRMING | awaiting=None | slots={"category_hint": "travel", "purpose": "project travel"} | tools=[check_policy(0.08ms), lookup_employee(0.0ms)] | 0.41 ms`

**Turn 6**

> **User:** show me my claim so far

> **ClaimBot:** Your claim so far (purpose: project travel):
>   1. Local transport: ₹450 | 04 Dec 2026 | receipt R-70  -> [OK] reimbursable ₹450
>   2. Meals: 45.00 USD = ₹3,771.90 @ 83.82 (2026-11-30) | 01 Dec 2026 | receipt R-71  -> [CAPPED] reimbursable ₹1,500
> Total claimed ₹4,221.90 | reimbursable ₹1,950
> 
> Back to your claim - Everything is in order. Shall I submit this claim? (yes / change something / add another expense)

`intent=show_summary (0.85, rules) | stage=CONFIRMING | awaiting=None | slots={} | tools=[check_policy(0.03ms)] | 0.22 ms`

**Turn 7**

> **User:** yes

> **ClaimBot:** Done - claim C-000001 is submitted for approval (Line manager (auto-approve)). Reimbursable amount: ₹1,950. You can ask me for its status any time.

`intent=confirm_yes (0.95, rules) | stage=SUBMITTED | awaiting=None | slots={} | tools=[check_policy(0.03ms), submit_claim(0.09ms)] | 0.54 ms`
