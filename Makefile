.PHONY: install test api dashboard eval

install:
	pip install -r requirements.txt

test:
	pytest

api:
	uvicorn engine.api:app --reload --port 8000

dashboard:
	streamlit run dashboard/app.py

eval:
	python evaluation/run_all.py
