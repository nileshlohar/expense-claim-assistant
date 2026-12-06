# UC7 - Claim status and late receipt

*Demonstrates:* Status lists outstanding documents; attaching an invoice completes the claim.

*Employee:* E1001 (synthetic) | *Pinned date:* 2026-12-05 | *LLM backend:* ollama

**Turn 1**

> **User:** lodging 6000 for 1 night yesterday

> **ClaimBot:** Do you have the itemised hotel invoice (with GST) for your lodging expense? Share the receipt number or file name (for example R-1042 or taxi.pdf), or say 'no receipt'.

`intent=provide_info (0.85, rules) | stage=COLLECTING | awaiting=receipt_ref | slots={"category": "lodging", "amount": 6000.0, "nights": 1, "date": "2026-12-04"} | tools=[lookup_employee(0.0ms)] | 0.38 ms`

**Turn 2**

> **User:** no receipt

> **ClaimBot:** What is the business purpose of this claim? (for example 'client visit to Pune') (§1.5)

`intent=provide_info (0.95, rules) | stage=COLLECTING | awaiting=purpose | slots={"receipt_ref": "NONE"} | tools=[-] | 0.1 ms`

**Turn 3**

> **User:** client visit

> **ClaimBot:** Here is your claim for Asha Verma:
>   1. Lodging: ₹6,000 | 04 Dec 2026 | 1 night | no receipt  -> [NEEDS_DOCS] reimbursable ₹6,000
> Purpose: client visit
> Total claimed ₹6,000 | reimbursable ₹6,000 | approval: Line manager approval [Policy §10.2]
> Policy findings:
> - Item 1: missing Itemised hotel invoice (with GST) [Policy §2.2]
> Some documents are missing. If I submit now, the claim is saved as PENDING_DOCS and is not paid until you attach them (§2.4). Submit now? (yes / change something / add another expense)

`intent=provide_info (0.80, rules) | stage=CONFIRMING | awaiting=None | slots={"purpose": "client visit"} | tools=[check_policy(0.06ms), lookup_employee(0.0ms)] | 0.28 ms`

**Turn 4**

> **User:** yes

> **ClaimBot:** Claim C-000001 is saved as PENDING_DOCS. Still needed: Itemised hotel invoice (with GST). Attach them later, for example: 'attach receipt R-1042 for the dinner'.

`intent=confirm_yes (0.95, rules) | stage=PENDING_DOCS | awaiting=None | slots={} | tools=[check_policy(0.02ms), submit_claim(0.08ms)] | 0.21 ms`

**Turn 5**

> **User:** what's the status of my claim?

> **ClaimBot:** Claim C-000001 is PENDING_DOCS. Total claimed ₹6,000, reimbursable ₹6,000; approval route: Line manager approval. Still outstanding:
> - Item 1: Itemised hotel invoice (with GST) [Policy §2.2]

`intent=check_status (0.85, rules) | stage=PENDING_DOCS | awaiting=None | slots={} | tools=[get_claim_status(0.05ms)] | 0.21 ms`

**Turn 6**

> **User:** attach receipt INV-77.pdf

> **ClaimBot:** Attached INV-77.pdf to the lodging item on claim C-000001. Status: SUBMITTED. All documents are in - approval route: Line manager approval.

`intent=attach_receipt (0.90, rules) | stage=SUBMITTED | awaiting=None | slots={"receipt_ref": "INV-77.pdf"} | tools=[check_policy(0.02ms), attach_receipt(0.07ms)] | 0.23 ms`
