"""Shapes shared by every endpoint: input models reject unknown fields; lists come as {data, pagination}."""
import datetime as dt
from decimal import Decimal
from typing import Annotated, ClassVar, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, PlainSerializer, model_validator

T = TypeVar("T")
Lang = Literal["ar", "en"]


def _places(n: int) -> AfterValidator:
    step = Decimal(1).scaleb(-n)
    return AfterValidator(lambda v: v.quantize(step))


# Measured values travel as JSON numbers (not strings); angles keep 1 decimal, scores 2.
Num = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
Angle = Annotated[Num, _places(1)]
Score = Annotated[Num, _places(2)]
Ratio = Annotated[Num, _places(3)]


def _birth_date(v: dt.date | None) -> dt.date | None:
    if v is not None and not dt.date(1900, 1, 2) <= v <= dt.date.today():
        raise ValueError("must be between 1900 and today")
    return v


def _plan_start(v: dt.date) -> dt.date:
    if not dt.date(2020, 1, 1) <= v <= dt.date.today() + dt.timedelta(days=366):
        raise ValueError("must be after 2020 and at most a year from now")
    return v


BirthDate = Annotated[dt.date, AfterValidator(_birth_date)]
PlanStart = Annotated[dt.date, AfterValidator(_plan_start)]


class In(BaseModel):
    """Base for request bodies: unknown fields are an error, so a client cannot set fields it should not."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PatchIn(In):
    """Base for PATCH bodies: only the fields sent change. Fields listed in `required` may be left out but not
    sent as null (the database needs a value); the others can be cleared with null."""
    required: ClassVar[tuple[str, ...]] = ()

    @model_validator(mode="after")
    def no_null_for_required(self):
        empty = [f for f in self.required if f in self.model_fields_set and getattr(self, f) is None]
        if empty:
            raise ValueError(f"cannot be null: {', '.join(empty)}")
        return self


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Pagination(BaseModel):
    limit: int
    offset: int
    total: int


class Page(BaseModel, Generic[T]):
    data: list[T]
    pagination: Pagination


class Message(BaseModel):
    message: str
