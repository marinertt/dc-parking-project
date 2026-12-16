PYTHON ?= python3
NODE ?= node

.PHONY: check check-python check-js check-data notebooks format format-check
check: check-python check-js

check-python:
	$(PYTHON) -m unittest discover -s transit/transit_connectivity -p 'test_*.py'
	$(PYTHON) -m unittest discover -s parking/tests -p 'test_*.py'

check-js:
	$(NODE) parking/tests/scenario.test.cjs
	$(NODE) parking/tests/rule-explorer-math.test.cjs
	$(NODE) parking/tests/rule-explorer-model.test.cjs

check-data:
	$(PYTHON) parking/src/verify_prepared_api.py .

notebooks:
	$(PYTHON) -m jupyter lab

format:
	$(PYTHON) -m black parking/src parking/tests transit/transit_connectivity transit/dc_parking_transit.py

format-check:
	$(PYTHON) -m black --check parking/src parking/tests transit/transit_connectivity transit/dc_parking_transit.py
