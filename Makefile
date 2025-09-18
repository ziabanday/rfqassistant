setup:
	pip install -r requirements.txt

run:
	python web/cli.py

test:
	pytest

index:
	python ingest/index.py