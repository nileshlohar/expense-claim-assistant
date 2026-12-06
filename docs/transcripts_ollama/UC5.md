# UC5 - Policy question with citation, then resume the claim

*Demonstrates:* Mid-claim question is answered from the policy with [Policy §3.2]; the claim flow resumes.

*Employee:* E1001 (synthetic) | *Pinned date:* 2026-12-05 | *LLM backend:* ollama

**Turn 1**

> **User:** I had lunch yesterday

> **ClaimBot:** What was the amount for your meals expense? (for example ₹2,400 or 45 USD)

`intent=start_claim (0.85, rules) | stage=COLLECTING | awaiting=amount | slots={"category": "meals", "date": "2026-12-04"} | tools=[lookup_employee(0.0ms)] | 0.25 ms`

**Turn 2**

> **User:** what is the meal limit when travelling?

> **ClaimBot:** Meals while travelling are reimbursable up to INR 1,500 per day. Amounts above the limit are not reimbursable. [Policy §3.2]
> 
> Back to your claim - What was the amount for your meals expense? (for example ₹2,400 or 45 USD)

`intent=ask_policy (0.85, rules) | stage=COLLECTING | awaiting=amount | slots={"category": "meals"} | tools=[search_policy(0.27ms)] | 456.83 ms`

**Turn 3**

> **User:** 600

> **ClaimBot:** Do you have the meal receipt for your meals expense? Share the receipt number or file name (for example R-1042 or taxi.pdf), or say 'no receipt'.

`intent=provide_info (0.85, rules) | stage=COLLECTING | awaiting=receipt_ref | slots={"amount": 600.0} | tools=[-] | 0.3 ms`

**Turn 4**

> **User:** R-55

> **ClaimBot:** What is the business purpose of this claim? (for example 'client visit to Pune') (§1.5)

`intent=provide_info (0.95, rules) | stage=COLLECTING | awaiting=purpose | slots={"receipt_ref": "R-55"} | tools=[-] | 0.18 ms`

**Turn 5**

> **User:** team offsite

> **ClaimBot:** Here is your claim for Asha Verma:
>   1. Meals: ₹600 | 04 Dec 2026 | receipt R-55  -> [OK] reimbursable ₹600
> Purpose: team offsite
> Total claimed ₹600 | reimbursable ₹600 | approval: Line manager (auto-approve) [Policy §10.1]
> Everything is in order. Shall I submit this claim? (yes / change something / add another expense)

`intent=provide_info (0.80, rules) | stage=CONFIRMING | awaiting=None | slots={"purpose": "team offsite"} | tools=[check_policy(0.13ms), lookup_employee(0.0ms)] | 0.56 ms`

**Turn 6**

> **User:** yes

> **ClaimBot:** Done - claim C-000001 is submitted for approval (Line manager (auto-approve)). Reimbursable amount: ₹600. You can ask me for its status any time.

`intent=confirm_yes (0.95, rules) | stage=SUBMITTED | awaiting=None | slots={} | tools=[check_policy(0.04ms), submit_claim(0.17ms)] | 0.43 ms`
