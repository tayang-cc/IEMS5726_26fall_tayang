"""Profile downloaded public data without importing or executing upstream agents."""
import ast
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def rows_from_bytes(content):
    return list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))


def valid_time(value):
    if not re.fullmatch(r"\d{2}:\d{2}", value or ""):
        return False
    h, m = map(int, value.split(":"))
    return 0 <= h < 24 and 0 <= m < 60 or value == "24:00"


def numeric(value, minimum=None, maximum=None):
    try:
        value = float(value)
        return math.isfinite(value) and (minimum is None or value >= minimum) and (maximum is None or value <= maximum)
    except (TypeError, ValueError):
        return False


def quality(rows):
    return {
        "rows": len(rows), "columns": list(rows[0]) if rows else [],
        "missing_by_field": {k: sum(r[k].strip().lower() in ("", "nan", "none", "null") for r in rows) for k in rows[0]},
        "duplicate_ids": len(rows) - len({r["id"] for r in rows}),
        "duplicate_names": len(rows) - len({r["name"] for r in rows}),
        "invalid_coordinates": sum(not (numeric(r["lat"], -90, 90) and numeric(r["lon"], -180, 180)) for r in rows),
        "zero_coordinates": sum(float(r["lat"] or 0) == 0 or float(r["lon"] or 0) == 0 for r in rows),
        "invalid_prices": sum(not numeric(r["price"], 0) for r in rows),
        "zero_prices": sum(r["price"].strip() != "" and float(r["price"]) == 0 for r in rows),
        "invalid_open_hours": sum(not (valid_time(r["opentime"]) and valid_time(r["endtime"])) for r in rows),
        "overnight_or_equal_hours": sum(r["endtime"] <= r["opentime"] for r in rows),
        "invalid_stay_ranges": sum(not (numeric(r["recommendmintime"], 0) and numeric(r["recommendmaxtime"], 0) and float(r["recommendmintime"]) <= float(r["recommendmaxtime"])) for r in rows),
        "category_counts": dict(sorted(Counter(r["type"] for r in rows).items())),
    }


def main():
    raw = ROOT / "data/raw"
    with ZipFile(raw / "chinatravel/ChinaTravel_sandbox_zh.zip") as z:
        members = [{"path": i.filename, "bytes": i.file_size, "sha256": hashlib.sha256(z.read(i)).hexdigest()} for i in z.infolist() if not i.is_dir()]
        expected = {}
        for line in (raw / "chinatravel/SHA256SUMS.zh").read_text().splitlines():
            sha, path = line.split(maxsplit=1)
            expected[path.lstrip("*").removeprefix("./")] = sha
        checked = []
        for m in members:
            key = m["path"].removeprefix("database/")
            sha = expected.get(m["path"], expected.get(key))
            if sha is None:
                raise ValueError(f"Missing upstream member checksum: {m['path']}")
            if sha != m["sha256"]:
                raise ValueError(f"Member checksum mismatch: {m['path']}")
            checked.append(m["path"])
        cities = {}
        table_counts = Counter()
        table_columns = {}
        beijing_rows = []
        for name in z.namelist():
            if name.endswith(".csv"):
                rows = rows_from_bytes(z.read(name))
                table = Path(name).stem
                table_counts[table] += len(rows)
                table_columns[table] = list(rows[0]) if rows else []
                if name.endswith("/attractions.csv"):
                    city = name.split("/")[-2]
                    cities[city] = quality(rows)
                    if city == "beijing":
                        beijing_rows = rows
        central = [r for r in beijing_rows if numeric(r["lat"], 39.75, 40.1) and numeric(r["lon"], 116.1, 116.65)]
        subway = json.loads(z.read("database/transportation/subways.json"))
    queries = {}
    for p in sorted((raw / "chinatravel/queries").rglob("*.csv")):
        rows = rows_from_bytes(p.read_bytes())
        formats = Counter()
        for r in rows:
            if "hard_logic_py" in r:
                try:
                    value = json.loads(r["hard_logic_py"])
                    formats["json_list" if isinstance(value, list) else "json_other"] += 1
                except json.JSONDecodeError:
                    try:
                        value = ast.literal_eval(r["hard_logic_py"])
                        formats["python_literal_list" if isinstance(value, list) else "literal_other"] += 1
                    except (ValueError, SyntaxError):
                        formats["unparsed"] += 1
        queries[str(p.relative_to(raw))] = {"rows": len(rows), "columns": list(rows[0]), "hard_logic_serialization": dict(formats)}
    agent_queries = {}
    for p in sorted((raw / "agentstar/queries").glob("*.jsonl")):
        rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
        agent_queries[p.name] = {"rows": len(rows), "columns": sorted({k for r in rows for k in r}),
                                 "days": sorted({r["days"] for r in rows}),
                                 "has_conversations": any("conversations" in r for r in rows),
                                 "level_counts": dict(Counter(r.get("level") for r in rows))}
    agent_db = {}
    for p in sorted((raw / "agentstar/database").glob("*.csv")):
        rows = rows_from_bytes(p.read_bytes())
        agent_db[p.name] = {"rows": len(rows), "columns": list(rows[0]),
                             "missing_by_field": {k: sum(not r[k].strip() for r in rows) for k in rows[0]}}
    report = {
        "sandbox_revision": "885c7dad143bf040238ddca263f4788d582ee0f4",
        "archive_members": members, "member_checksums_verified": len(checked),
        "cities": cities, "table_rows_from_raw_csv": dict(table_counts), "table_columns": table_columns,
        "subway_json_city_keys": list(subway),
        "beijing_central_bbox": {"south": 39.75, "north": 40.1, "west": 116.1, "east": 116.65},
        "beijing_central_profile": quality(central),
        "beijing_example_raw_records": beijing_rows[:2],
        "china_queries": queries, "agentstar_queries": agent_queries, "agentstar_database": agent_db,
        "not_downloaded": ["Agent-STAR 304807007-byte clean_Flights_2022.csv", "Agent-STAR model weights", "MiniMind general training datasets"],
        "limitations": ["Data quality checks establish static field consistency, not real-world accuracy or current prices.", "Coordinate CRS and source field update dates are not declared per POI; do not claim exact navigation.", "Agent-STAR public query files are not SFT trajectories. Do not combine overlapping subsets as disjoint splits."],
    }
    dest = ROOT / "results/p0/data_profile.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"cities": cities, "member_checksums_verified": len(checked),
                      "beijing_central": quality(central), "output": str(dest.relative_to(ROOT))}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
