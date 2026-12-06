.PHONY: install test api ui cli transcripts eval
install:
	python -m pip install -r requirements.txt
test:
	pytest
api:
	python -m uvicorn app.api.main:app --reload --port 8000
ui:
	python -m streamlit run app/ui/streamlit_app.py
cli:
	python -m app.cli
transcripts:
	python scripts/run_transcripts.py
eval:
	python scripts/eval.py
