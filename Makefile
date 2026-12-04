PYTHON ?= .venv/bin/python
RUN_ID ?= manual
KIND ?= regular
LOCAL_RESULTS = results/local/$(RUN_ID)
P2_BUNDLE ?= output/autodl/minimind-travel-p2-smoke.tar.gz
P2_RECEIPT ?= results/p2_preparation/transfer_receipt.json

.PHONY: download p0-verify protocol-check smoke-cpu smoke-mps-fp32 smoke-mps-fp16 environment compile
.PHONY: p1-snapshot p1-data p1-verify test demo-tools
.PHONY: p2-preflight p2-tests p2-bundle p2-verify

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
