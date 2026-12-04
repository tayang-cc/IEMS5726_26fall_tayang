"""Build the fixed Beijing subset without modifying or executing upstream data."""
import argparse
from collections import Counter, defaultdict, deque
from contextlib import closing
import csv
from decimal import Decimal, ROUND_CEILING
import io
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import tempfile
from zipfile import ZipFile

from source_code.common import ROOT, canonical, compact, digest, file_sha
from source_code.environment.schema import minutes


def yuan_to_cents(text):
    if text is None or not str(text).strip():
        return None
    amount = Decimal(str(text))
    scaled = amount * 100
    if not amount.is_finite() or amount < 0 or scaled != scaled.to_integral_value():
        raise ValueError("Price must be finite, nonnegative, and exact to cents")
    return int(scaled)


def hours_to_minutes(text):
    if text is None or not str(text).strip():
        return None
    value = Decimal(str(text)) * 60
    if not value.is_finite() or value <= 0:
        raise ValueError("Recommended stay must be positive")
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def select_balanced(rows, quota):
    buckets = defaultdict(list)
    for row in rows:
        buckets[("paid" if row["price_cents"] else "zero", row["source_type"])].append(row)
    queues = [deque(sorted(buckets[key], key=lambda p: p["source_id"])) for key in sorted(buckets)]
    selected = []
    while len(selected) < quota and any(queues):
        for queue in queues:
            if queue and len(selected) < quota:
                selected.append(queue.popleft())
    if len(selected) != quota:
        raise ValueError(f"Category quota {quota} exceeds eligible rows ({len(selected)})")
    return selected


def estimate_leg(a, b, policy):
    lat1, lat2 = math.radians(a["lat"]), math.radians(b["lat"])
    dlat = lat2 - lat1
    dlon = math.radians(b["lon"] - a["lon"])
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    metres = math.ceil(2 * policy["earth_radius_m"] * math.asin(math.sqrt(min(1.0, max(0.0, h)))))
    return {"origin_id": a["id"], "destination_id": b["id"], "distance_m": metres,
            "duration_minutes": (metres + policy["metres_per_minute"] - 1) // policy["metres_per_minute"] + policy["buffer_minutes"],
            "cost_cents": policy["base_fare_cents"] + (metres * policy["cents_per_km"] + 999) // 1000,
            "is_estimated": 1, "policy_version": policy["version"]}


DDL = """
PRAGMA foreign_keys=ON;
PRAGMA page_size=4096;
PRAGMA user_version=1;
CREATE TABLE cities (id TEXT PRIMARY KEY, name TEXT NOT NULL, source_release TEXT NOT NULL);
CREATE TABLE attractions (
 id TEXT PRIMARY KEY, source_id INTEGER NOT NULL, city TEXT NOT NULL REFERENCES cities(id),
 name TEXT NOT NULL, category TEXT NOT NULL, source_type TEXT NOT NULL,
 lat REAL, lon REAL, coordinate_crs TEXT NOT NULL,
 price_cents INTEGER CHECK(price_cents IS NULL OR price_cents>=0), price_status TEXT NOT NULL,
 open_minute INTEGER, close_minute INTEGER, stay_minutes INTEGER,
 source_revision TEXT NOT NULL, source_release TEXT NOT NULL, source_member TEXT NOT NULL,
 source_row INTEGER NOT NULL, source_updated_at TEXT, source_url TEXT NOT NULL, source_record TEXT NOT NULL
);
CREATE TABLE travel_times (
 origin_id TEXT NOT NULL REFERENCES attractions(id), destination_id TEXT NOT NULL REFERENCES attractions(id),
 distance_m INTEGER NOT NULL CHECK(distance_m>=0), duration_minutes INTEGER NOT NULL CHECK(duration_minutes>=0),
 cost_cents INTEGER NOT NULL CHECK(cost_cents>=0), is_estimated INTEGER NOT NULL,
 policy_version TEXT NOT NULL, PRIMARY KEY(origin_id,destination_id)
);
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def preserve_write(path, content):
    path = Path(path)
    if path.exists() and path.read_bytes() != content:
        raise FileExistsError(f"Snapshot is immutable; select a new version/output directory: {path}")
    path.write_bytes(content)


def build_snapshot(output, config_path=ROOT / "source_code/configs/data_v1.json"):
    config = json.loads(Path(config_path).read_text())
    archive = ROOT / config["raw_zip"]
    if file_sha(archive) != config["raw_sha256"]:
        raise ValueError("Raw archive SHA256 does not match the fixed source")
    with ZipFile(archive) as zipped:
        raw = zipped.read(config["member"])
    raw_rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    eligible, decisions = [], []
    box = config["bbox"]
    for row_number, row in enumerate(raw_rows, start=2):
        identifier = f"BJ{int(row['id']):04d}"
        decision = {"source_row": row_number, "source_id": row["id"], "id": identifier, "name": row["name"]}
        try:
            lat, lon = float(row["lat"]), float(row["lon"])
            price = yuan_to_cents(row["price"])
            stay = hours_to_minutes(row["recommendmintime"])
            opened, closed = minutes(row["opentime"]), minutes(row["endtime"])
            if not all(math.isfinite(v) for v in [lat, lon]) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("Invalid coordinates")
            if price is None or stay is None:
                raise ValueError("Missing price or stay; never fill with zero")
            if not opened < closed:
                raise ValueError("Overnight/equal opening intervals are outside the day MVP")
            if not (box["south"] <= lat <= box["north"] and box["west"] <= lon <= box["east"]):
                decision["status"] = "outside_bbox"
            elif row["type"] not in config["category_mapping"]:
                decision["status"] = "category_outside_mvp"
            else:
                decision["status"] = "eligible_not_selected"
                eligible.append({"id": identifier, "source_id": int(row["id"]), "city": config["city"], "name": row["name"],
                    "category": config["category_mapping"][row["type"]], "source_type": row["type"], "lat": lat, "lon": lon,
                    "coordinate_crs": config["coordinate_crs"], "price_cents": price,
                    "price_status": "snapshot_zero_unverified" if price == 0 else "snapshot_value_unverified",
                    "open_minute": opened, "close_minute": closed, "stay_minutes": stay,
                    "source_revision": config["source_revision"], "source_release": config["source_release"],
                    "source_member": config["member"], "source_row": row_number, "source_updated_at": None,
                    "source_url": f"https://huggingface.co/datasets/{config['source_repo']}/blob/{config['source_revision']}/raw/ChinaTravel_sandbox_zh.zip",
                    "source_record": compact(row)})
        except (ValueError, ArithmeticError) as exc:
            decision.update(status="invalid", reason=str(exc))
        decisions.append(decision)
    selected = []
    for category, quota in config["category_quotas"].items():
        selected.extend(select_balanced([r for r in eligible if r["category"] == category], quota))
    selected.sort(key=lambda r: r["id"])
    selected_ids = {r["id"] for r in selected}
    for d in decisions:
        if d["id"] in selected_ids:
            d["status"] = "selected"
    legs = [estimate_leg(a, b, config["transport"]) for a in selected for b in selected if a["id"] != b["id"]]
    metadata = {"version": config["version"], "config": config, "raw_member_sha256": hashlib.sha256(raw).hexdigest(),
                "source_license": "CC-BY-4.0", "scope": "one person, one day; tickets and inter-attraction estimated transport only",
                "selection_count": len(selected), "transport_is_estimated": True}
    content_hash = digest({"attractions": selected, "legs": legs, "metadata": metadata})
    metadata["content_sha256"] = content_hash
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        db = Path(temp) / "travel.sqlite"
        with closing(sqlite3.connect(db)) as connection:
            connection.executescript(DDL)
            connection.execute("INSERT INTO cities VALUES (?,?,?)", (config["city"], config["city"], config["source_release"]))
            keys = list(selected[0])
            connection.executemany(f"INSERT INTO attractions ({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})", [[r[k] for k in keys] for r in selected])
            leg_keys = list(legs[0])
            connection.executemany(f"INSERT INTO travel_times ({','.join(leg_keys)}) VALUES ({','.join('?' for _ in leg_keys)})", [[r[k] for k in leg_keys] for r in legs])
            connection.executemany("INSERT INTO metadata VALUES (?,?)", [(k, canonical(v)) for k, v in sorted(metadata.items())])
            connection.commit()
            assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        preserve_write(output / "travel.sqlite", db.read_bytes())
    preserve_write(output / "attractions.jsonl", "".join(compact(r) + "\n" for r in selected).encode())
    manifest = {"version": config["version"], "raw_sha256": file_sha(archive), "member": config["member"],
                "member_sha256": hashlib.sha256(raw).hexdigest(), "config_sha256": file_sha(config_path),
                "logical_content_sha256": content_hash, "sqlite_sha256": file_sha(output / "travel.sqlite"),
                "sqlite_version": sqlite3.sqlite_version, "source_rows": len(raw_rows), "eligible_rows": len(eligible),
                "selected_rows": len(selected), "legs": len(legs), "category_counts": dict(Counter(r["category"] for r in selected)),
                "price_status_counts": dict(Counter(r["price_status"] for r in selected)), "decisions": decisions,
                "transformations": ["Stable city-prefixed source ID", "Source yuan to exact integer cents", "Minimum recommended hours to ceiling integer minutes", "Day-only opening intervals", "Fixed category mapping/quota", "Estimated spherical-distance transport; no road navigation", "Source zeros and missing update dates preserved, not verified as current"]}
    preserve_write(output / "manifest.json", (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode())
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/processed/beijing-100-v1")
    args = parser.parse_args()
    report = build_snapshot(args.output)
    print(compact({k: report[k] for k in ["version", "selected_rows", "legs", "category_counts", "price_status_counts", "logical_content_sha256"]}))


if __name__ == "__main__":
    main()
