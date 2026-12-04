"""Transparent request drafting/parsing; never selects routes or invokes a solver."""
import re

from source_code.environment.schema import TaskSpec

CATEGORY_NAMES = {"culture": "历史文化", "nature": "自然公园", "art": "艺术展馆"}


def request_from_task(store, task):
    text = (f"请规划北京单人一日游，时间{task.start_time}到{task.end_time}，"
            f"门票及景点间交通预算{task.budget_cents / 100:.2f}元，"
            f"安排{task.min_stops}" + (f"到{task.max_stops}" if task.max_stops != task.min_stops else "") + "个景点。")
    if task.preferences:
        text += "偏好" + "、".join(CATEGORY_NAMES[k] for k in task.preferences) + "。"
    if task.required_ids:
        text += "必须去" + "、".join(store.poi(i)["name"] for i in task.required_ids) + "。"
    if task.excluded_ids:
        text += "不要安排" + "、".join(store.poi(i)["name"] for i in task.excluded_ids) + "。"
    return text


def parse_request(store, text):
    """Recognize common explicit fields for the user to review before inference.

    This is intentionally limited; never guess missing money/times/visit count.
    It does not generate a plan, IDs to visit, feasibility or a model answer.
    """
    issues, values = [], {"city": "北京", "preferences": [], "required_ids": [], "excluded_ids": []}
    if "北京" not in text:
        issues.append("Please explicitly name Beijing (北京); this demo supports one city.")
    times = re.findall(r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)", text)
    if len(times) == 2:
        values.update(start_time=times[0].zfill(5), end_time=times[1].zfill(5))
    else:
        issues.append("Use exactly two HH:MM times, e.g. 09:00 to 18:00.")
    money = re.findall(r"(?<![\d.,+\-])(\d+(?:\.\d{1,2})?)\s*元", text)
    if re.search(r"[-−负]\s*\d+(?:\.\d+)?\s*元", text):
        money = []
    if len(money) == 1:
        from decimal import Decimal
        values["budget_cents"] = int(Decimal(money[0]) * 100)
    else:
        issues.append("Use one explicit total budget in 元, e.g. 预算300元.")
    count = re.search(r"(?<!\d)([2-4])\s*(?:个|处)\s*(?:景点|游览地点|地点)", text)
    if re.search(r"[2-4]\s*(?:到|至|[-–])\s*[2-4]\s*(?:个|处)", text):
        count = None
    if count:
        values.update(min_stops=int(count[1]), max_stops=int(count[1]))
    else:
        issues.append("Specify 2, 3 or 4 attractions, e.g. 3个景点.")
    for key, words in {"culture": ["历史", "文化", "博物馆"], "nature": ["自然", "公园"], "art": ["艺术", "展馆"]}.items():
        if any(word in text for word in words):
            values["preferences"].append(key)
    # Only names immediately linked to an explicit inclusion/exclusion phrase.
    # Ambiguous or unsupported phrasing stays visible for manual review.
    for poi in sorted(store.all(), key=lambda p: -len(p["name"])):
        name = re.escape(poi["name"])
        if re.search(r"(?:不要安排|不去|排除|避开)\s*" + name, text):
            values["excluded_ids"].append(poi["id"])
        elif re.search(r"(?:必须去|必访|必须包含|一定要去|包含)\s*" + name + r"|" + name + r"\s*必到", text):
            values["required_ids"].append(poi["id"])
    if not issues:
        try:
            task = TaskSpec.model_validate(values)
            return {"constraints": task.model_dump(mode="json"), "issues": [], "normalized_request": request_from_task(store, task),
                    "requires_review": True, "parser": "explicit-field rules; not an LLM plan"}
        except ValueError as exc:
            issues.append(str(exc).splitlines()[0])
    return {"constraints": values, "issues": issues, "requires_review": True, "parser": "explicit-field rules; not an LLM plan"}
