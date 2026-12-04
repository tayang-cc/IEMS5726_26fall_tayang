"""Mac-only offline Planner, Arena and actual-record Analytics API."""
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from pathlib import Path
import threading
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from typing import Literal

from application.backend.requests import parse_request, request_from_task
from source_code.common import ROOT, file_sha, read_jsonl, write_json
from source_code.environment.schema import FrozenModel, TaskSpec
from source_code.environment.store import SnapshotStore
from source_code.evaluation.controller import repair_final, run_model
from source_code.inference.adapter import MiniMindAdapter

CONFIG = json.loads((ROOT / "source_code/configs/eval_v1.json").read_text())
EVALUATION = ROOT / "results/p4_test/test-001"
EDA = ROOT / "results/data_eda/eda-001"
EDA_FIGURES = {"01_data_lineage", "02_cleaning_decisions", "03_poi_profile", "04_task_distributions",
               "05_token_supervision", "06_tool_trajectories", "07_native_representation"}
STORE = SnapshotStore.from_sqlite(ROOT / CONFIG["database"])
DATA_MANIFEST_FILE = ROOT / CONFIG["dataset_directory"] / "manifest.json"
if file_sha(DATA_MANIFEST_FILE) != CONFIG["dataset_manifest_sha256"]:
    raise RuntimeError("Application dataset manifest differs from the frozen run")
DATA_MANIFEST = json.loads(DATA_MANIFEST_FILE.read_text())
if STORE.metadata["content_sha256"] != DATA_MANIFEST["database_content_sha256"]:
    raise RuntimeError("Application snapshot identity differs from the frozen dataset")
MODELS, LOCK = {}, threading.Lock()

app = FastAPI(title="MiniMind Travel", version="0.1.0",
              telemetry={"tracing": False, "metrics": False, "logs": False,
                         "operation_spans": False, "auto_configure": False})


class PlanRequest(FrozenModel):
    constraints: TaskSpec
    model: Literal["official", "sft", "sft_repaired"] = "sft"


class TextRequest(FrozenModel):
    text: str = Field(min_length=1, max_length=2000)


def load_json(path):
    path = Path(path)
    if not path.exists():
        raise HTTPException(404, "This experiment artifact is not available yet")
    return json.loads(path.read_text())


def validate_scope(task):
    if task.city != "北京":
        raise HTTPException(422, "Only Beijing is supported")
    for identifier in [*task.required_ids, *task.excluded_ids]:
        if STORE.poi(identifier) is None:
            raise HTTPException(422, f"Unknown attraction: {identifier}")


def model_adapter(role):
    if role not in MODELS:
        MODELS[role] = MiniMindAdapter(ROOT / CONFIG[f"{role}_weight"], CONFIG[f"{role}_weight_sha256"], threads=4, seed=42)
        MODELS[role].warmup()
    return MODELS[role]


def execute_plan(request):
    validate_scope(request.constraints)
    # Serial execution avoids cache races and Mac CPU oversubscription.
    if not LOCK.acquire(blocking=False):
        raise HTTPException(409, "A local inference is already running; wait for it to finish")
    try:
        role = "official" if request.model == "official" else "sft"
        text = request_from_task(STORE, request.constraints)
        original = run_model(model_adapter(role), STORE, request.constraints, text, CONFIG)
        result = repair_final(STORE, request.constraints, original) if request.model == "sft_repaired" else original
        result.update(run_id="live-" + uuid.uuid4().hex, source="live", model=request.model,
                      weight_sha256=CONFIG[f"{role}_weight_sha256"], request=text,
                      constraints=request.constraints.model_dump(mode="json"),
                      created_at_utc=datetime.now(timezone.utc).isoformat(), local_only=True)
        write_json(ROOT / "results/local/app" / f"{result['run_id']}.json", result)
        return result
    finally:
        LOCK.release()


@app.get("/api/health")
def health():
    return {"status": "ok", "offline": True, "city": "Beijing", "device": "cpu", "dtype": "float32",
            "inference_busy": LOCK.locked(), "loaded_models": list(MODELS), "training_started": False}


@app.get("/api/models")
def models():
    return [{"id": key, "name": name, "available": (ROOT / CONFIG[f"{role}_weight"]).is_file(),
             "weight_sha256": CONFIG[f"{role}_weight_sha256"], "bytes": (ROOT / CONFIG[f"{role}_weight"]).stat().st_size if (ROOT / CONFIG[f"{role}_weight"]).exists() else 0}
            for key, name, role in [("official", "Official MiniMind-3", "official"),
                                   ("sft", "Travel-SFT · formal-001", "sft"),
                                   ("sft_repaired", "Travel-SFT + system finalization", "sft")]]


@app.get("/api/attractions")
def attractions():
    return [{k: row[k] for k in ["id", "name", "category", "lat", "lon", "price_cents", "stay_minutes"]} for row in STORE.all()]


@app.post("/api/parse")
def parse(request: TextRequest):
    return parse_request(STORE, request.text)


@app.post("/api/plan")
def plan(request: PlanRequest):
    return execute_plan(request)


@app.post("/api/compare")
def compare(request: PlanRequest):
    # Same public constraints and canonical request; real sequential inference.
    return {role: execute_plan(request.model_copy(update={"model": role})) for role in ["official", "sft"]}


@app.get("/api/dataset/stats")
def dataset_stats():
    report = load_json(ROOT / "results/p3_formal/token_mask_report.json")
    uri = (ROOT / CONFIG["database"]).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        leg_count = connection.execute("SELECT COUNT(*) FROM travel_times").fetchone()[0]
    return {"city": "Beijing", "pois": len(STORE.all()), "categories": dict(Counter(p["category"] for p in STORE.all())),
            "zero_price_unverified": sum(p["price_cents"] == 0 for p in STORE.all()), "estimated_transport_legs": leg_count,
            "splits": {s: values["tasks"] for s, values in DATA_MANIFEST["splits"].items()},
            "split_details": {s: {k: v for k, v in values.items() if k in {"kind_counts", "ordinary_requests", "with_exclusions"}}
                              for s, values in DATA_MANIFEST["splits"].items()}, "token_report": report,
            "snapshot": "ChinaTravel-Sandbox 2026.08.2", "source": "CC BY 4.0 · ChinaTravel contributors",
            "limits": "Static ticket/opening snapshot; zero prices unverified; inter-POI transport is estimated. No meals, hotels or first/last-mile transport."}


@app.get("/api/metrics")
def metrics():
    return {"training": load_json(ROOT / "results/p3_formal/training_metrics.json"),
            "evaluation": load_json(EVALUATION / "metrics.json"), "evaluation_id": "test-001"}


@app.get("/api/dataset/eda")
def dataset_eda():
    return {"run_id": "eda-001", "summary": load_json(EDA / "summary.json"),
            "representation": load_json(EDA / "representation.json")}


@app.get("/api/dataset/figures/{name}")
def data_figure(name: str):
    if name not in EDA_FIGURES:
        raise HTTPException(404, "Unknown data figure")
    path = EDA / "figures" / f"{name}.svg"
    if not path.is_file():
        raise HTTPException(404, "Generate the versioned EDA figures first")
    return FileResponse(path, media_type="image/svg+xml")


@app.get("/api/replays")
def replay_index():
    data = ROOT / CONFIG["dataset_directory"] / "tasks/test.jsonl"
    if not (EVALUATION / "metrics.json").exists():
        return []
    return [{"task_id": r["task_id"], "utterance": r["utterance"], "constraints": r["spec"]} for r in read_jsonl(data)]


@app.get("/api/replays/{task_id}")
def replay(task_id: str):
    allowed = {r["task_id"]: r for r in replay_index()}
    if task_id not in allowed:
        raise HTTPException(404, "Unknown frozen replay task")
    return {"source": "replay", "evaluation_id": "test-001", "task": allowed[task_id],
            "models": {mode: load_json(EVALUATION / "tasks" / mode / f"{task_id}.json") for mode in ["E1", "E2", "E3"]}}


@app.get("/api/figures/{name}")
def figure(name: str):
    if name not in {"training_loss", "task_success", "task_latency"}:
        raise HTTPException(404, "Unknown figure")
    path = EVALUATION / "figures" / f"{name}.svg"
    if not path.exists():
        raise HTTPException(404, "Figure not generated yet")
    return FileResponse(path, media_type="image/svg+xml")


dist = ROOT / "application/frontend/dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
