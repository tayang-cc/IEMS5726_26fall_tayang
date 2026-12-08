PYTHON ?= .venv/bin/python
RUN_ID ?= manual
KIND ?= regular
LOCAL_RESULTS = results/local/$(RUN_ID)
P2_BUNDLE ?= output/autodl/minimind-travel-p2-smoke.tar.gz
P2_RECEIPT ?= results/p2_preparation/transfer_receipt.json
SFT_RUN ?= models/travel/formal-001
P3_RESULTS ?= results/p3_formal
P3_VAL_OUTPUT ?= $(LOCAL_RESULTS)/returned_model_validation.json
P3_ACCEPTANCE_OUTPUT ?= $(LOCAL_RESULTS)/formal_run_acceptance.json
EVAL_RUN ?= results/p4_test/test-001
ANALYSIS_PYTHON ?= .venv-analysis/bin/python
APP_PYTHON ?= .venv-app/bin/python
EDA_RUN ?= results/data_eda/eda-001

.PHONY: download p0-verify protocol-check smoke-cpu smoke-mps-fp32 smoke-mps-fp16 environment compile
.PHONY: p1-snapshot p1-data p1-verify test demo-tools
.PHONY: p2-preflight p2-tests p2-bundle p2-verify
.PHONY: p3-summary p3-checkpoints p3-val p3-verify
.PHONY: p4-freeze p4-run p4-summary p4-plots
.PHONY: app-build app
.PHONY: data-eda data-eda-plots data-eda-verify
.PHONY: recording-check

download:
	$(PYTHON) source_code/scripts/download_p0_assets.py

p0-verify:
	$(PYTHON) source_code/scripts/verify_p0.py

protocol-check:
	$(PYTHON) source_code/scripts/check_native_protocol.py --output-dir $(LOCAL_RESULTS)/protocol

smoke-cpu:
	$(PYTHON) source_code/scripts/smoke_inference.py --device cpu --dtype float32 --output $(LOCAL_RESULTS)/inference_cpu_fp32.json

smoke-mps-fp32:
	$(PYTHON) source_code/scripts/smoke_inference.py --device mps --dtype float32 --output $(LOCAL_RESULTS)/inference_mps_fp32.json

smoke-mps-fp16:
	$(PYTHON) source_code/scripts/smoke_inference.py --device mps --dtype float16 --output $(LOCAL_RESULTS)/inference_mps_fp16.json

environment:
	$(PYTHON) source_code/scripts/check_environment.py --output $(LOCAL_RESULTS)/environment.json

compile:
	$(PYTHON) -m compileall -q source_code

p1-snapshot:
	$(PYTHON) -m source_code.data_pipeline.build_snapshot

p1-data: p1-snapshot
	$(PYTHON) -m source_code.data_pipeline.generate_smoke --output data/splits/smoke-v1

p1-verify: p1-data
	$(PYTHON) -m source_code.scripts.verify_p1

test: p1-snapshot
	$(PYTHON) -m unittest discover -s source_code/tests -v

demo-tools:
	$(PYTHON) -m source_code.scripts.demo_tools --kind $(KIND) --output $(LOCAL_RESULTS)/tool_demo_$(KIND).json

# These targets perform local checks/packaging only. None starts training.
p2-preflight:
	$(PYTHON) -m source_code.training.train_sft --output results/p2_preparation/preflight.json

p2-tests:
	$(PYTHON) -m unittest source_code.tests.test_training -v

p2-bundle:
	$(PYTHON) -m source_code.training.bundle build --output $(P2_BUNDLE) --evidence $(P2_RECEIPT)

p2-verify:
	$(PYTHON) -m source_code.scripts.verify_p2_preparation --archive $(P2_BUNDLE) --receipt $(P2_RECEIPT)

# Local, read-only analysis/inference of already returned weights. No training.
p3-summary:
	$(PYTHON) -m source_code.scripts.summarize_sft --cloud-summary $(P3_RESULTS)/cloud_summary.json --events $(P3_RESULTS)/events.jsonl --output $(P3_RESULTS)

p3-checkpoints:
	$(PYTHON) -m source_code.training.backup verify --directory $(SFT_RUN)

p3-val:
	$(PYTHON) -m source_code.training.evaluate_returned --directory $(SFT_RUN) --output $(P3_VAL_OUTPUT) --probes 3

p3-verify:
	$(PYTHON) -m source_code.scripts.verify_formal_run --directory $(SFT_RUN) --validation $(P3_VAL_OUTPUT) --metrics $(P3_RESULTS)/training_metrics.json --output $(P3_ACCEPTANCE_OUTPUT)

# Freeze before test; subsequent runs check exact source/config/data identities.
p4-freeze:
	$(PYTHON) -m source_code.evaluation.runner freeze --split test --output $(EVAL_RUN)

p4-run:
	$(PYTHON) -u -m source_code.evaluation.runner run --output $(EVAL_RUN)

p4-summary:
	$(PYTHON) -m source_code.evaluation.runner summarize --output $(EVAL_RUN)

p4-plots:
	MPLCONFIGDIR=$(CURDIR)/.cache/matplotlib $(ANALYSIS_PYTHON) -m source_code.visualization.plot_results --training $(P3_RESULTS) --evaluation $(EVAL_RUN) --output $(EVAL_RUN)/figures

app-build:
	npm --prefix application/frontend run build

app:
	$(APP_PYTHON) -m uvicorn application.backend.app:app --host 127.0.0.1 --port 8000

# Post-hoc data evidence only: no model weights, inference or training.
data-eda:
	$(PYTHON) -m source_code.data_pipeline.audit_data --output $(EDA_RUN)

data-eda-plots:
	MPLCONFIGDIR=$(CURDIR)/.cache/matplotlib $(ANALYSIS_PYTHON) -m source_code.visualization.plot_data_eda --directory $(EDA_RUN)

data-eda-verify:
	$(PYTHON) -m source_code.data_pipeline.verify_eda --directory $(EDA_RUN)

# GET-only recording preflight; the Demo server must already be running.
recording-check:
	$(APP_PYTHON) -m application.backend.recording_check --output $(LOCAL_RESULTS)/recording_preflight.json
