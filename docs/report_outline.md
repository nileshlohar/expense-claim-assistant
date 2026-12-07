# PDF report outline (to be written by the team; names and registration numbers go on the cover page)

1. **Cover page**: project title (ClaimBot, Appendix A #21), team members with reg. numbers, repo URL, live demo URL (https://expense-claim-assistant.streamlit.app/), tag `assignment-1`, video link.
2. **Problem and use cases** (1 mark): `docs/use_cases.md`; users, boundary, measurable objectives.
3. **Architecture** (2 marks): the four diagrams from `docs/architecture.md` exported as images, with a paragraph per component; state contract; course-module mapping (L1-L8).
4. **Implementation** (4 marks): per-layer description (NLU, dialogue, backend, interface); how context carry-over, missing-info prompts and corrections work; error handling and retry limit; tool schemas; RAG with citations. Include transcript excerpts from `docs/transcripts/` (UC1-UC5 at minimum).
5. **Technology choices**: `docs/tech_decisions.md` table; model ID, versions, settings.
6. **Testing and evaluation** (1 mark): `docs/test_report.md` (>= 7 tests, >= 2 negative, expected vs actual) and `results/metrics.md` with the optimism caveat.
7. **Individual contributions** (2 marks): `docs/contribution_matrix.md` filled in, commit evidence, video timestamps.
8. **Prayogshala evidence**: `docs/prayogshala_screenshot.png` - lab terminal showing `pytest` (156 passed) and the CLI chat (`python -m app.cli --employee E1001`): duplicate flag, date correction, submit, then a second multi-turn claim with missing-info prompts. Add further screenshots here if the team captures more.
9. **Limitations and Phase II plan**: `docs/phase2_proposal.md`.
