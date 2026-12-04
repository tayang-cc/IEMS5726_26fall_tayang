"""Pinned smoke and explicitly authorized formal configurations; full SFT only."""
import json
import math
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from source_code.common import ROOT, digest

from source_code.training.constants import BASE_SHA256, DATA_SHA256


class SmokeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    stage: Literal["smoke"] = "smoke"
    method: Literal["full_parameter_sft"] = "full_parameter_sft"
    from_weight: Literal["full_sft"] = "full_sft"
    base_checkpoint: str = "models/official/minimind3/full_sft_768.pth"
    model_config_path: str = Field(default="source_code/configs/minimind3.json", alias="model_config")
    dataset_directory: str = "data/splits/smoke-v1"
    dataset_manifest_sha256: Literal[DATA_SHA256] = DATA_SHA256
    max_seq_len: Literal[3072] = 3072
    epochs: Literal[1] = 1
    batch_size: StrictInt = Field(default=4, ge=1, le=8)
    accumulation_steps: StrictInt = Field(default=1, ge=1, le=8)
    validation_batch_size: StrictInt = Field(default=1, ge=1, le=4)
    learning_rate: float = Field(default=1e-5, ge=1e-5, le=3e-5, allow_inf_nan=False)
    weight_decay: float = Field(default=0.01, ge=0, le=0.1, allow_inf_nan=False)
    warmup_ratio: float = Field(default=0.05, ge=0, le=0.2, allow_inf_nan=False)
    grad_clip: float = Field(default=1.0, gt=0, le=10, allow_inf_nan=False)
    save_every_updates: StrictInt = Field(default=5, ge=1, le=5)
    seed: StrictInt = Field(default=42, ge=0, le=2**31-1)
    precision: Literal["auto", "bfloat16", "float16"] = "auto"
    deterministic: Literal[True] = True

    def serialized(self):
        return self.model_dump(mode="json", by_alias=True)

    @property
    def fingerprint(self):
        return digest(self.serialized())

    @property
    def train_rows(self):
        return 100

    @property
    def validation_rows(self):
        return 20


class FormalConfig(SmokeConfig):
    """The explicitly authorized formal stage; same architecture and SFT only."""
    stage: Literal["formal"] = "formal"
    dataset_directory: Literal["data/splits/formal-v1"] = "data/splits/formal-v1"
    dataset_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    epochs: StrictInt = Field(default=2, ge=1, le=3)
    save_every_updates: StrictInt = Field(default=500, ge=50, le=1000)

    @property
    def train_rows(self):
        return 2000

    @property
    def validation_rows(self):
        return 200


def load_config(path):
    raw = Path(path).read_text()
    model = FormalConfig if json.loads(raw).get("stage") == "formal" else SmokeConfig
    return model.model_validate_json(raw)


def planned_groups(config, samples=100):
    return math.ceil(math.ceil(samples / config.batch_size) / config.accumulation_steps) * config.epochs


def resolve(relative):
    value = Path(relative)
    return value.resolve() if value.is_absolute() else (ROOT / value).resolve()
