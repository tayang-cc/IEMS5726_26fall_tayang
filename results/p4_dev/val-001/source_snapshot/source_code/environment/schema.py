"""Fixed MVP request and tool schemas. Currency is always integer RMB cents."""
from typing import Annotated, Literal
import re

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, field_validator, model_validator

Category = Literal["culture", "nature", "art"]
Cents = Annotated[StrictInt, Field(ge=0, le=1_000_000)]
Identifier = Annotated[StrictStr, Field(pattern=r"^BJ\d{4}$")]
TimeText = Annotated[StrictStr, Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$|^24:00$")]


def minutes(value):
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d|24:00", value):
        raise ValueError("Time must be HH:MM within one day")
    h, m = map(int, value.split(":"))
    return h * 60 + m


def hhmm(value):
    if not 0 <= value <= 1440:
        raise ValueError("Time outside the MVP day")
    return f"{value // 60:02d}:{value % 60:02d}"


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TaskSpec(FrozenModel):
    city: StrictStr = Field(min_length=1, max_length=20)
    budget_cents: Cents
    start_time: TimeText
    end_time: TimeText
    min_stops: StrictInt = Field(default=2, ge=2, le=4)
    max_stops: StrictInt = Field(default=4, ge=2, le=4)
    preferences: tuple[Category, ...] = ()
    required_ids: tuple[Identifier, ...] = Field(default=(), max_length=4)
    excluded_ids: tuple[Identifier, ...] = Field(default=(), max_length=8)

    @model_validator(mode="after")
    def consistent(self):
        if minutes(self.start_time) >= minutes(self.end_time):
            raise ValueError("start_time must precede end_time")
        if self.min_stops > self.max_stops or len(self.required_ids) > self.max_stops:
            raise ValueError("Inconsistent stop counts")
        for values in [self.required_ids, self.excluded_ids, self.preferences]:
            if len(values) != len(set(values)):
                raise ValueError("Duplicate constraints")
        if set(self.required_ids) & set(self.excluded_ids):
            raise ValueError("A required attraction is also excluded")
        return self


class SearchArgs(FrozenModel):
    city: StrictStr = Field(min_length=1, max_length=20)
    query: StrictStr = Field(default="", max_length=80)
    categories: list[Category] = Field(default_factory=list, max_length=3)
    max_price: Cents | None = None
    limit: StrictInt = Field(default=5, ge=1, le=5)


class GetArgs(FrozenModel):
    ids: list[Identifier] = Field(min_length=1, max_length=5)

    @field_validator("ids")
    @classmethod
    def unique(cls, values):
        if len(values) != len(set(values)):
            raise ValueError("Duplicate attraction IDs")
        return values


class CreateArgs(FrozenModel):
    attraction_ids: list[Identifier] = Field(min_length=2, max_length=4)
    start_time: TimeText
    end_time: TimeText
    budget: Cents

    @field_validator("attraction_ids")
    @classmethod
    def unique(cls, values):
        if len(values) != len(set(values)):
            raise ValueError("Duplicate attraction IDs")
        return values


ARGUMENT_MODELS = {"search_attractions": SearchArgs, "get_attraction": GetArgs, "create_itinerary": CreateArgs}


def tool_schemas():
    def compact_schema(value):
        if isinstance(value, dict):
            return {k: compact_schema(v) for k, v in value.items() if k != "title"}
        if isinstance(value, list):
            return [compact_schema(v) for v in value]
        return value
    descriptions = {
        "search_attractions": "按城市/名称query检索；max_price为分，最多5条。",
        "get_attraction": "按ID获取费用、时段、停留和坐标。",
        "create_itinerary": "校验所选ID及顺序；budget为分；不替换路线。",
    }
    return [{"type": "function", "function": {"name": name, "description": descriptions[name],
            "parameters": compact_schema(model.model_json_schema())}} for name, model in ARGUMENT_MODELS.items()]
