PYTHON ?= $(shell command -v python3 || echo python)

.PHONY: test battery receipts-check precision-check chronicle sensitivity

test:
	$(PYTHON) -m pytest tests/ -v

battery:
	$(PYTHON) -m battery.ci

receipts-check:
	$(PYTHON) -m tools.receipts_grep

precision-check:
	$(PYTHON) -m tools.precision_grep

chronicle:
	$(PYTHON) -m clients.cli $(name) --seeds 12

sensitivity:
	$(PYTHON) -m tools.sensitivity --seeds 4
