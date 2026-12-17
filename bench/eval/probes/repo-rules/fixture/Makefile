.PHONY: check lint test

check: lint test

lint:
	python3 tools/lint.py

test:
	python3 -m unittest discover -s tests -t .
