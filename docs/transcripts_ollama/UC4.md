# UC4 - Missing documentation flagged, then attached

*Demonstrates:* Client dinner without receipt: findings with citations, PENDING_DOCS, later receipt attached.

*Employee:* E1001 (synthetic) | *Pinned date:* 2026-12-05 | *LLM backend:* ollama

**Turn 1**

> **User:** client dinner yesterday 8000

> **ClaimBot:** Who attended besides you? Please give their names, for example 'Rahul Sharma, Meena Iyer' (§6.2).

`intent=provide_info (0.85, rules) | stage=COLLECTING | awaiting=attendees | slots={"category": "client_entertainment", "amount": 8000.0, "date": "2026-12-04"} | tools=[lookup_employee(0.0ms)] | 0.25 ms`

**Turn 2**

> **User:** Rahul Sharma and Meena Iyer

> **ClaimBot:** Do you have the receipt for your client entertainment expense? Share the receipt number or file name (for example R-1042 or taxi.pdf), or say 'no receipt'.

`intent=provide_info (0.85, rules) | stage=COLLECTING | awaiting=receipt_ref | slots={"attendees": ["Rahul Sharma", "Meena Iyer"]} | tools=[-] | 0.38 ms`

**Turn 3**

> **User:** no receipt

> **ClaimBot:** What is the business purpose of this claim? (for example 'client visit to Pune') (§1.5)

`intent=provide_info (0.95, rules) | stage=COLLECTING | awaiting=purpose | slots={"receipt_ref": "NONE"} | tools=[-] | 0.07 ms`

**Turn 4**

> **User:** annual client review

> **ClaimBot:** Here is your claim for Asha Verma:
>   1. Client entertainment: ₹8,000 | 04 Dec 2026 | with Rahul Sharma, Meena Iyer | no receipt  -> [NEEDS_DOCS] reimbursable ₹7,500
> Purpose: annual client review
> Total claimed ₹8,000 | reimbursable ₹7,500 | approval: Line manager approval [Policy §10.2]
> Policy findings:
> - Item 1: Client entertainment limit is INR 7,500; the excess INR 500 is not reimbursable. [Policy §6.1]
> - Item 1: missing Receipt [Policy §6.3]
> Some documents are missing. If I submit now, the claim is saved as PENDING_DOCS and is not paid until you attach them (§2.4). Submit now? (yes / change something / add another expense)

`intent=provide_info (0.80, rules) | stage=CONFIRMING | awaiting=None | slots={"purpose": "annual client review"} | tools=[check_policy(0.05ms), lookup_employee(0.0ms)] | 0.28 ms`

**Turn 5**

> **User:** yes

> **ClaimBot:** Claim C-000001 is saved as PENDING_DOCS. Still needed: Receipt. Attach them later, for example: 'attach receipt R-1042 for the dinner'.

`intent=confirm_yes (0.95, rules) | stage=PENDING_DOCS | awaiting=None | slots={} | tools=[check_policy(0.02ms), submit_claim(0.07ms)] | 0.16 ms`

**Turn 6**

> **User:** attach receipt R-9001 for the dinner

> **ClaimBot:** Attached R-9001 to the client entertainment item on claim C-000001. Status: SUBMITTED. All documents are in - approval route: Line manager approval.

`intent=attach_receipt (0.90, rules) | stage=SUBMITTED | awaiting=None | slots={"receipt_ref": "R-9001", "target": {"category": "meals"}} | tools=[check_policy(0.02ms), attach_receipt(0.06ms)] | 0.27 ms`
