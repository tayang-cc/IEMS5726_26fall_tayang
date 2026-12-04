"""Validate pinned smoke inputs and strict official-model loading, without training."""
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess

import torch
from transformers import AutoTokenizer

from source_code.common import ROOT, digest, file_sha, read_jsonl
from source_code.data_pipeline.check_sft import independent_mask_check
from source_code.training.config import BASE_SHA256, resolve
from source_code.training.dataset import FixedSFTDataset
from source_code.training.provenance import project_git
from source_code.vendor.minimind.model.model_minimind import MiniMindConfig, MiniMindForCausalLM

PINNED_MODEL_KEYS = ["hidden_size", "num_hidden_layers", "use_moe", "vocab_size", "num_attention_heads",
                     "num_key_value_heads", "head_dim", "intermediate_size", "max_position_embeddings", "rope_theta",
                     "rms_norm_eps", "tie_word_embeddings", "bos_token_id", "eos_token_id", "dropout", "flash_attn", "inference_rope_scaling"]


def source_identity():
    directories = [ROOT / "source_code/training", ROOT / "source_code/environment", ROOT / "source_code/inference", ROOT / "source_code/data_pipeline"]
    files = [ROOT / "source_code/common.py", ROOT / "source_code/data_pipeline/check_sft.py"]
    for directory in directories:
        files.extend(sorted(directory.glob("*.py")))
    for relative in ["source_code/vendor/minimind/model/model_minimind.py", "source_code/vendor/minimind/dataset/lm_dataset.py",
                     "source_code/vendor/minimind/model/tokenizer.json", "source_code/vendor/minimind/model/tokenizer_config.json",
                     "source_code/vendor/minimind/LICENSE", "source_code/configs/sources.lock.json", "source_code/configs/minimind3.json",
                     "results/p0/github_metadata/minimind_selected_files.json",
                     "requirements-linux.lock"]:
        files.append(ROOT / relative)
    return {str(p.relative_to(ROOT)): file_sha(p) for p in sorted(set(files))}


def runtime_identity():
    result = {"python": platform.python_version(), "system": platform.system(), "machine": platform.machine(),
              "packages": {p: importlib.metadata.version(p) for p in ["torch", "transformers", "datasets", "numpy", "pyarrow", "pydantic"]},
              "torch_cuda": torch.version.cuda, "cuda_available": torch.cuda.is_available()}
    result["all_installed_packages"] = dict(sorted((d.metadata["Name"].lower(), d.version) for d in importlib.metadata.distributions() if d.metadata["Name"]))
    if torch.cuda.is_available():
        device = torch.cuda.get_device_properties(0)
        result.update(gpu_name=device.name, gpu_memory_bytes=device.total_memory, capability=list(torch.cuda.get_device_capability(0)),
                      visible_cuda_devices=torch.cuda.device_count(), cudnn_version=torch.backends.cudnn.version())
        try:
            result["driver_version"] = subprocess.check_output(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True, timeout=10).splitlines()[0]
        except (OSError, subprocess.SubprocessError):
            result["driver_version"] = "query_unavailable"
    return result


def precision_for(config):
    supported = torch.cuda.is_bf16_supported(including_emulation=False)
    if config.precision == "bfloat16" and not supported:
        raise RuntimeError("Requested BF16 is not natively supported; use explicit FP16 or auto in a new configuration")
    return "bfloat16" if config.precision == "bfloat16" or config.precision == "auto" and supported else "float16"


def load_model(config):
    base = resolve(config.base_checkpoint)
    if file_sha(base) != BASE_SHA256:
        raise ValueError("Only the pinned official full_sft_768.pth is a permitted starting point")
    values = json.loads(resolve(config.model_config_path).read_text())
    defaults = MiniMindConfig()
    if values != {key: getattr(defaults, key) for key in PINNED_MODEL_KEYS}:
        raise ValueError("Architecture/tokenizer configuration must remain identical to the pinned MiniMind-3 Dense")
    model = MiniMindForCausalLM(MiniMindConfig(**values))
    weights = torch.load(base, map_location="cpu", weights_only=True)
    model.load_state_dict(weights, strict=True)
    del weights
    if sum(p.numel() for p in model.parameters()) != 63_912_192 or not all(p.requires_grad for p in model.parameters()):
        raise ValueError("Full-parameter 63,912,192-parameter SFT required")
    return model, values


def prepare(config, require_cuda=False):
    expected_versions = {"torch": "2.6.0", "transformers": "4.57.6", "datasets": "3.6.0", "numpy": "1.26.4", "pyarrow": "19.0.1", "pydantic": "2.11.5"}
    for package, expected in expected_versions.items():
        actual = importlib.metadata.version(package).split("+")[0]
        if actual != expected:
            raise RuntimeError(f"Pinned dependency mismatch: {package} {actual} != {expected}")
    if platform.python_version_tuple()[:2] != ("3", "12"):
        raise RuntimeError("Use CPython 3.12 and the platform-specific lock file")
    if require_cuda:
        from source_code.training.control import require_training_device
        require_training_device()
        if torch.cuda.device_count() != 1 or torch.version.cuda != "12.4":
            raise RuntimeError("Use one visible GPU and the locked CUDA 12.4 PyTorch build")
        if (ROOT / "transfer_manifest.json").exists():
            from source_code.training.bundle import verify_transfer
            verify_transfer(ROOT)
    data = resolve(config.dataset_directory)
    if file_sha(data / "manifest.json") != config.dataset_manifest_sha256:
        raise ValueError("Frozen stage dataset manifest changed")
    manifest = json.loads((data / "manifest.json").read_text())
    inputs = {}
    for split in ["train", "val"]:
        for folder in ["native_sft", "metadata", "tasks"]:
            name = f"{folder}/{split}.jsonl"
            if file_sha(data / name) != manifest["files"][name]:
                raise ValueError(f"Frozen data changed: {name}")
            inputs[name] = manifest["files"][name]
    groups = [{r["group_id"] for r in read_jsonl(data / f"metadata/{s}.jsonl")} for s in ["train", "val"]]
    if groups[0] & groups[1]:
        raise ValueError("Training/validation group leakage")
    tokenizer = AutoTokenizer.from_pretrained(ROOT / "source_code/vendor/minimind/model", local_files_only=True)
    selected_files = json.loads((ROOT / "results/p0/github_metadata/minimind_selected_files.json").read_text())
    for relative in ["model/model_minimind.py", "model/tokenizer.json", "model/tokenizer_config.json", "dataset/lm_dataset.py"]:
        expected = next(r["sha256"] for r in selected_files if r["path"] == relative)
        if file_sha(ROOT / "source_code/vendor/minimind" / relative) != expected:
            raise ValueError(f"Upstream code/template changed: {relative}")
    prepared, stats = {}, {}
    for split, expected_rows in [("train", config.train_rows), ("val", config.validation_rows)]:
        dataset = FixedSFTDataset(data / f"native_sft/{split}.jsonl", tokenizer, max_length=config.max_seq_len)
        if len(dataset) != expected_rows:
            raise ValueError("Row counts differ from the authorized frozen stage")
        tensors, text_tokens, supervised = [], 0, 0
        for index in range(len(dataset)):
            ids, labels = dataset[index]
            length, targets, _ = independent_mask_check(tokenizer, dataset.render(index), ids, labels)
            tensors.append((ids, labels))
            text_tokens += length
            supervised += targets
        prepared[split] = tensors
        stats[split] = {"rows": len(tensors), "text_tokens": text_tokens, "supervised_tokens": supervised,
                        "padded_compute_tokens_per_epoch": len(tensors) * config.max_seq_len}
    model, model_values = load_model(config)
    runtime = runtime_identity()
    precision = precision_for(config) if require_cuda else "not_selected_without_cuda"
    cuda_forward_peak = None
    if require_cuda:
        model.to("cuda").eval()
        torch.cuda.reset_peak_memory_stats()
        probe_ids = torch.stack([row[0] for row in prepared["train"][:config.batch_size]]).to("cuda")
        probe_labels = torch.stack([row[1] for row in prepared["train"][:config.batch_size]]).to("cuda")
        with torch.inference_mode(), torch.autocast("cuda", dtype=getattr(torch, precision)):
            result = model(probe_ids, labels=probe_labels)
        torch.cuda.synchronize()
        if not torch.isfinite(result.loss):
            raise RuntimeError("CUDA forward loss is non-finite")
        cuda_forward_peak = torch.cuda.max_memory_allocated()
        del result, probe_ids, probe_labels
    identity = {"config": config.serialized(), "config_sha256": config.fingerprint, "base_sha256": BASE_SHA256, "project_git": project_git(),
                "upstream_commit": "96de8920ad12d888fb5c1c8ab4a42065f4c2ed98",
                "model_config_sha256": digest(model_values), "data_manifest_sha256": config.dataset_manifest_sha256,
                "input_hashes": inputs, "code_hashes": source_identity(), "runtime": runtime, "precision": precision}
    report = {"status": "PASS", "purpose": "CUDA preflight" if require_cuda else "local preflight; CUDA execution untested",
              "data": stats, "unique_parameters": 63_912_192, "all_parameters_trainable": True,
              "strict_official_load": True, "training_started": False, "cuda_path_checked": require_cuda, "identity": identity}
    report["cuda_forward_peak_allocated_bytes"] = cuda_forward_peak
    report["cuda_forward_batch_size"] = config.batch_size if require_cuda else None
    return report, model, tokenizer, prepared
