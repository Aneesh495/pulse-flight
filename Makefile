CC ?= cc
CFLAGS ?= -O3
CFLAGS += -std=c17 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Wpedantic -Werror
PYTHON ?= python3
BIN = build/pulse-flight
NATIVE = native/flight.c native/flight.h

.PHONY: browser-campaign browser-test bootstrap doctor build test check-dynamics demo bench arena soak timing-pilot acceptance verify viable docs release clean
bootstrap: doctor build

doctor:
	@command -v "$(CC)" "$(PYTHON)" git node
	@df -k .

build: $(BIN)

$(BIN): $(NATIVE) native/main.c native/soak.c native/soak.h
	mkdir -p build
	$(CC) $(CFLAGS) native/main.c native/flight.c native/soak.c -o $@

build/test-flight: $(NATIVE) tests/flight.c
	mkdir -p build
	$(CC) $(CFLAGS) -Inative tests/flight.c native/flight.c -o $@

check-dynamics: build/test-flight $(BIN)
	build/test-flight
	node --test tests/browser-model.test.cjs tests/browser-import.test.cjs
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py'

test: check-dynamics viable
	@stage=$$(mktemp -d build/test.XXXXXX) && \
	$(PYTHON) tools/evidence.py pilot $(BIN) "$$stage/pilot" && \
	$(PYTHON) tools/evidence.py verify "$$stage/pilot" && \
	$(PYTHON) tools/negative.py "$$stage/pilot" && rm -r "$$stage"

browser-test: demo
	node tests/browser-flow.mjs "$(or $(BROWSER_OUTPUT),build/browser)" "$(or $(DEMO_OUTPUT),build/demo)/demo.json"

browser-campaign: demo
	node tests/browser-flow.mjs "$(or $(BROWSER_OUTPUT),build/browser)" "$(or $(DEMO_OUTPUT),build/demo)/demo.json" --campaign
	$(PYTHON) tools/browser_evidence.py "$(or $(BROWSER_OUTPUT),build/browser)/campaign"

viable:
	mkdir -p build
	$(PYTHON) tools/viable.py build/viability.json
	$(PYTHON) tools/check_viable.py build/viability.json

demo: build
	@if test -d "$(or $(DEMO_OUTPUT),build/demo)"; then \
	  $(PYTHON) tools/evidence.py verify "$(or $(DEMO_OUTPUT),build/demo)"; \
	else \
	  $(PYTHON) tools/evidence.py demo $(BIN) "$(or $(DEMO_OUTPUT),build/demo)"; \
	fi
	@echo "Open web/index.html and import $(or $(DEMO_OUTPUT),build/demo)/demo.json to reproduce the run."

arena bench: build
	$(PYTHON) tools/evidence.py arena $(BIN) evidence/arena

soak: build
	$(PYTHON) tools/soaks.py run $(BIN) evidence/soaks

timing-pilot: build
	$(PYTHON) tools/soaks.py run $(BIN) "$(or $(TIMING_OUTPUT),build/soak-pilot)" --profile pilot
	$(PYTHON) tools/soaks.py verify "$(or $(TIMING_OUTPUT),build/soak-pilot)"
	$(PYTHON) tools/negative_timing.py "$(or $(TIMING_OUTPUT),build/soak-pilot)"

acceptance: test docs browser-campaign arena
	$(PYTHON) tools/evidence.py verify evidence/arena
	$(MAKE) soak
	$(PYTHON) tools/soaks.py verify evidence/soaks

verify:
	$(PYTHON) tools/evidence.py verify "$(or $(BUNDLE),evidence/arena)"

docs:
	$(PYTHON) tools/render_docs.py

release: test docs demo
	$(PYTHON) tools/package.py

clean:
	rm -rf build
