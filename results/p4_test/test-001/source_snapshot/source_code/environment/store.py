"""Immutable in-memory view of a read-only SQLite snapshot, shared across sessions."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from types import MappingProxyType


class SnapshotStore:
    def __init__(self, attractions, legs, metadata):
        self._pois = MappingProxyType({p["id"]: MappingProxyType(dict(p)) for p in attractions})
        self._legs = MappingProxyType({(p["origin_id"], p["destination_id"]): MappingProxyType(dict(p)) for p in legs})
        self._metadata = MappingProxyType(dict(metadata))

    @classmethod
    def from_sqlite(cls, path):
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            connection.row_factory = sqlite3.Row
            attractions = [dict(r) for r in connection.execute("SELECT * FROM attractions ORDER BY id")]
            legs = [dict(r) for r in connection.execute("SELECT * FROM travel_times ORDER BY origin_id,destination_id")]
            metadata = {r["key"]: json.loads(r["value"]) for r in connection.execute("SELECT * FROM metadata ORDER BY key")}
        return cls(attractions, legs, metadata)

    def poi(self, identifier):
        value = self._pois.get(identifier)
        return dict(value) if value is not None else None

    def all(self, city=None):
        return [dict(value) for key, value in sorted(self._pois.items()) if city is None or value["city"] == city]

    def leg(self, origin, destination):
        value = self._legs.get((origin, destination))
        return dict(value) if value is not None else None

    @property
    def metadata(self):
        # Round-trip prevents a caller mutating nested policy data used by other sessions.
        return json.loads(json.dumps(dict(self._metadata)))
