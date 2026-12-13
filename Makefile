PYTHON ?= python3
INPUT ?= examples/server.conf
export PYTHONPATH := src

.PHONY: install run test examples

install:
	$(PYTHON) -m pip install -r requirements.txt

run:
	$(PYTHON) -m confconv --input $(INPUT)

test:
	$(PYTHON) -m unittest discover -s tests -v

examples:
	@for file in examples/*.conf; do \
		echo "=== $$file"; \
		$(PYTHON) -m confconv --input $$file || exit 1; \
	done
