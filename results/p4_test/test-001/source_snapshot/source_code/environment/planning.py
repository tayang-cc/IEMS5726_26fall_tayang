"""Schedule exactly the caller-selected IDs; never search for replacement POIs."""
from source_code.environment.schema import hhmm, minutes


class PlanDataError(ValueError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code


def schedule_selected(store, task, ids):
    visits, legs = [], []
    cursor = minutes(task.start_time)
    tickets = transport = 0
    for index, identifier in enumerate(ids):
        poi = store.poi(identifier)
        if poi is None:
            raise PlanDataError("UNKNOWN_ID", identifier)
        if poi["city"] != task.city:
            raise PlanDataError("CITY_MISMATCH", identifier)
        if any(poi.get(k) is None for k in ("price_cents", "open_minute", "close_minute", "stay_minutes")):
            raise PlanDataError("INCOMPLETE_DATA", identifier)
        if index:
            leg = store.leg(ids[index - 1], identifier)
            if leg is None:
                raise PlanDataError("MISSING_TRANSPORT", identifier)
            cursor += leg["duration_minutes"]
            transport += leg["cost_cents"]
            legs.append({"from": ids[index - 1], "to": identifier, "minutes": leg["duration_minutes"], "cost": leg["cost_cents"]})
        arrived = max(cursor, poi["open_minute"])
        cursor = arrived + poi["stay_minutes"]
        if cursor > 1440:
            raise PlanDataError("TIME_EXCEEDED", "Selected sequence extends beyond the MVP day")
        tickets += poi["price_cents"]
        visits.append({"id": identifier, "start": hhmm(arrived), "end": hhmm(cursor), "ticket": poi["price_cents"]})
    return {"city": task.city, "ids": list(ids), "visits": visits, "legs": legs,
            "cost": {"tickets": tickets, "transport": transport, "total": tickets + transport},
            "finish": hhmm(cursor), "transport_estimated": True, "snapshot": store.metadata.get("config", {}).get("source_release", "test_fixture")}
