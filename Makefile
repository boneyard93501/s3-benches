# ────────────────────────────────────────────────────────────────
# Makefile — elbencho multi-provider S3 benchmark
# Absolute paths, uv-managed Python, unified result_<tag> directories
# ────────────────────────────────────────────────────────────────

SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c
.ONESHELL:
.DEFAULT_GOAL := help

# ────────────────────────────────────────────────────────────────
# Absolute paths
# ────────────────────────────────────────────────────────────────
PROJECT_ROOT := $(shell pwd)
ANSIBLE_DIR  := $(PROJECT_ROOT)/ansible
PLAYBOOKS    := $(ANSIBLE_DIR)/playbooks
INVENTORY    := $(ANSIBLE_DIR)/inventory.yml
ENV_FILE     := $(PROJECT_ROOT)/.env
GROUP_VARS   := $(ANSIBLE_DIR)/group_vars/all.yml
SCRIPTS_DIR  := $(PROJECT_ROOT)/scripts
RESULTS_BASE := $(PROJECT_ROOT)/results
LATEST_TAG_FILE := $(RESULTS_BASE)/.latest_run

# ────────────────────────────────────────────────────────────────
# Versioned result directories (result_<timestamp>)
# ────────────────────────────────────────────────────────────────
DATE_TAG ?= $(shell [ -f $(LATEST_TAG_FILE) ] && cat $(LATEST_TAG_FILE) || date +"%Y%m%dT%H%M%S")
RESULT_DIR := $(RESULTS_BASE)/result_$(DATE_TAG)
RESULTS_RAW := $(RESULT_DIR)/raw
RESULTS_AGG := $(RESULT_DIR)/aggregated
RESULTS_VIS := $(RESULT_DIR)/visualization

# ────────────────────────────────────────────────────────────────
# Helper macros
# ────────────────────────────────────────────────────────────────
define load_env
	@set -a; \
	if [ -f $(ENV_FILE) ]; then \
	  echo ">>> Loading $(ENV_FILE)"; \
	  . $(ENV_FILE); \
	else \
	  echo "⚠️  $(ENV_FILE) not found — credentials must be set manually."; \
	fi; \
	set +a;
endef

# ────────────────────────────────────────────────────────────────
# Environment management
# ────────────────────────────────────────────────────────────────
UV := uv run
PY := $(UV) python

.PHONY: venv
venv:
	@echo ">>> Creating / syncing uv environment..."
	uv venv
	uv sync
	@$(PY) -c "import pandas,matplotlib,seaborn,ansible; print('✅ uv environment ready')"

# ────────────────────────────────────────────────────────────────
# Help
# ────────────────────────────────────────────────────────────────
.PHONY: help
help:
	@echo ""
	@echo "elbencho multi-provider S3 benchmark"
	@echo ""
	@echo "Targets:"
	@echo "  env          - Create or sync uv environment"
	@echo "  bootstrap    - Install elbencho on remote VM(s)"
	@echo "  run          - Run benchmark (default workload: quick)"
	@echo "  run-quick    - Shortcut for quick workload"
	@echo "  run-full     - Shortcut for full workload"
	@echo "  collect      - Fetch CSVs (creates result_<tag>/{raw,aggregated,visualization})"
	@echo "  aggregate    - Merge CSVs in latest result directory"
	@echo "  visualize    - Generate plots + summary in latest result directory"
	@echo "  verify       - Ping and check elbencho version"
	@echo "  teardown     - Remove elbencho from remote"
	@echo "  ssh          - SSH helper for remote VM"
	@echo "  clean        - Remove all results and marker"
	@echo ""
	@echo "Current tag: $(DATE_TAG)"
	@echo ""

# ────────────────────────────────────────────────────────────────
# Setup controller
# ────────────────────────────────────────────────────────────────
.PHONY: setup
setup:
	@echo ">>> Installing dependencies..."
	@command -v ansible-playbook >/dev/null 2>&1 || pip3 install ansible
	@pip3 install -q pandas matplotlib seaborn
	@echo "✅ Setup complete"

# ────────────────────────────────────────────────────────────────
# Bootstrap (remote)
# ────────────────────────────────────────────────────────────────
.PHONY: bootstrap
bootstrap:
	@echo ">>> Bootstrapping remote elbencho..."
	$(call load_env)
	ansible-playbook -i $(INVENTORY) $(PLAYBOOKS)/bootstrap.yml

# ────────────────────────────────────────────────────────────────
# Run benchmarks
# ────────────────────────────────────────────────────────────────
WORKLOAD ?= quick

.PHONY: run run-quick run-full
run:
	@echo ">>> Running benchmark with workload: $(WORKLOAD)"
	$(call load_env)
	ansible-playbook -i $(INVENTORY) $(PLAYBOOKS)/run_bench.yml -e "workload=$(WORKLOAD)"

run-quick:
	$(MAKE) run WORKLOAD=quick

run-full:
	$(MAKE) run WORKLOAD=full

# ────────────────────────────────────────────────────────────────
# Collect results (creates result_<timestamp> and updates .latest_run)
# ────────────────────────────────────────────────────────────────
.PHONY: collect
collect:
	@echo ">>> Collecting benchmark results..."
	TAG=$$(date +"%Y%m%dT%H%M%S"); \
	BASE="$(RESULTS_BASE)/result_$${TAG}"; \
	mkdir -p "$${BASE}/raw" "$${BASE}/aggregated" "$${BASE}/visualization"; \
	ansible-playbook -i $(INVENTORY) \
	  $(PLAYBOOKS)/collect_results.yml \
	  -e "local_results_dir=$${BASE}/raw" \
	  -e "results_path=/tmp/elbencho-results"; \
	echo "$${TAG}" > $(LATEST_TAG_FILE); \
	echo "✅ Collected results stored in result_$${TAG}"

# ────────────────────────────────────────────────────────────────
# Aggregate (uses .latest_run marker)
# ────────────────────────────────────────────────────────────────
.PHONY: aggregate
aggregate:
	@if [ ! -f $(LATEST_TAG_FILE) ]; then \
	  echo "❌ No .latest_run marker found. Run 'make collect' first."; exit 1; fi
	TAG=$$(cat $(LATEST_TAG_FILE)); \
	BASE="$(RESULTS_BASE)/result_$${TAG}"; \
	echo ">>> Aggregating result_$${TAG}"; \
	$(PY) $(SCRIPTS_DIR)/merge_csv.py "$${BASE}/raw" "$${BASE}/aggregated"; \
	echo "✅ Aggregated data in $${BASE}/aggregated/merged.csv"

# ────────────────────────────────────────────────────────────────
# Visualization (uses .latest_run marker)
# ────────────────────────────────────────────────────────────────
.PHONY: visualize
visualize:
	@if [ ! -f $(LATEST_TAG_FILE) ]; then \
	  echo "❌ No .latest_run marker found. Run 'make collect' first."; exit 1; fi
	TAG=$$(cat $(LATEST_TAG_FILE)); \
	BASE="$(RESULTS_BASE)/result_$${TAG}"; \
	LOGFILE="$${BASE}/aggregated/visualize.log"; \
	echo ">>> Visualizing result_$${TAG}"; \
	$(PY) $(SCRIPTS_DIR)/plot_metrics.py "$${BASE}/aggregated" >"$${LOGFILE}" 2>&1; \
	mv "$${BASE}/aggregated"/*.png "$${BASE}/visualization/" 2>/dev/null || true; \
	mv "$${BASE}/aggregated"/summary.txt "$${BASE}/visualization/" 2>/dev/null || true; \
	echo "✅ Visualization complete — see $${BASE}/visualization"

# ────────────────────────────────────────────────────────────────
# Verification
# ────────────────────────────────────────────────────────────────
.PHONY: verify
verify:
	@echo ">>> Checking connectivity and elbencho version..."
	ansible all -i $(INVENTORY) -m ping
	ansible all -i $(INVENTORY) -m shell -a "elbencho --version"

# ────────────────────────────────────────────────────────────────
# Teardown (remote)
# ────────────────────────────────────────────────────────────────
.PHONY: teardown
teardown:
	@echo ">>> Removing elbencho from remote hosts..."
	ansible-playbook -i $(INVENTORY) $(PLAYBOOKS)/teardown.yml

# ────────────────────────────────────────────────────────────────
# SSH Helper
# ────────────────────────────────────────────────────────────────
.PHONY: ssh
ssh:
	@ssh -i $$(awk '/ansible_ssh_private_key_file:/ {print $$2; exit}' $(INVENTORY)) \
	     $$(awk '/ansible_user:/ {print $$2; exit}' $(INVENTORY))@\
	     $$(awk '/ansible_host:/ {print $$2; exit}' $(INVENTORY))

# ────────────────────────────────────────────────────────────────
# Diagnostics
# ────────────────────────────────────────────────────────────────
.PHONY: paths
paths:
	@echo ">>> Effective configuration paths:"
	@echo "Project root:       $(PROJECT_ROOT)"
	@echo "Inventory file:     $(INVENTORY)"
	@echo "Playbooks dir:      $(PLAYBOOKS)"
	@echo "Results base dir:   $(RESULTS_BASE)"
	@echo "Result dir:         $(RESULT_DIR)"
	@echo "Raw dir:            $(RESULTS_RAW)"
	@echo "Aggregated dir:     $(RESULTS_AGG)"
	@echo "Visualization dir:  $(RESULTS_VIS)"
	@echo "Latest run marker:  $(LATEST_TAG_FILE)"
	@echo "Current tag:        $(DATE_TAG)"
	@echo ""

# ────────────────────────────────────────────────────────────────
# Clean local results
# ────────────────────────────────────────────────────────────────
.PHONY: clean
clean:
	rm -rf "$(RESULTS_BASE)"/result_* "$(LATEST_TAG_FILE)"
	mkdir -p "$(RESULTS_BASE)"
	@echo "🧹 All results and marker removed; state reset."

.PHONY: visualize viz-basic viz-advanced viz-compare viz-all
visualize: viz-advanced

viz-advanced:
	@if [ ! -f $(LATEST_TAG_FILE) ]; then \
	  echo "❌ No .latest_run marker found. Run 'make collect' first."; exit 1; fi
	TAG=$$(cat $(LATEST_TAG_FILE)); \
	BASE="$(RESULTS_BASE)/result_$${TAG}"; \
	echo ">>> Advanced visualization for result_$${TAG}"; \
	$(PY) $(SCRIPTS_DIR)/advanced_viz.py "$${BASE}/aggregated"; \
	echo "✅ Advanced visualization complete"