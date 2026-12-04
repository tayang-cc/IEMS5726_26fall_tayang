"""Offline exhaustive expert over a declared small candidate set, never a runtime tool.

No scheduler/validator imports: feasibility and ranking are independently computed.
Exhausting this restricted set does NOT prove global infeasibility.
"""
from itertools import permutations

from source_code.environment.schema import minutes


def solve_candidates(store, task, candidate_ids):
    candidates = sorted(set(candidate_ids))
    if len(candidates) > 8:
        raise ValueError("Expert candidate cap is eight; do not enumerate a whole city")
    best = None
    enumerated = feasible = 0
    for size in range(task.min_stops, task.max_stops + 1):
        for route in permutations(candidates, size):
            enumerated += 1
            if not set(task.required_ids).issubset(route) or set(task.excluded_ids).intersection(route):
                continue
            clock = minutes(task.start_time)
            expense = 0
            categories = set()
            valid = True
            for index, identifier in enumerate(route):
                poi = store.poi(identifier)
                if poi is None or poi["city"] != task.city or any(poi.get(k) is None for k in ("price_cents", "open_minute", "close_minute", "stay_minutes")):
                    valid = False
                    break
                if index:
                    leg = store.leg(route[index - 1], identifier)
                    if leg is None:
                        valid = False
                        break
                    expense += leg["cost_cents"]
                    clock += leg["duration_minutes"]
                clock = max(clock, poi["open_minute"]) + poi["stay_minutes"]
                expense += poi["price_cents"]
                if expense > task.budget_cents or clock > min(poi["close_minute"], minutes(task.end_time)):
                    valid = False
                    break
                categories.add(poi["category"])
            if not valid:
                continue
            feasible += 1
            rank = (-len(categories.intersection(task.preferences)), expense, clock, route)
            if best is None or rank < best[0]:
                best = (rank, route)
    return {"ids": list(best[1]) if best else None, "enumerated": enumerated, "feasible_sequences": feasible,
            "scope": "declared_candidates_only", "globally_infeasible": False}
