"""Shapes shared by every endpoint: input models reject unknown fields; lists come as {data, pagination}."""
from decimal import Decimal
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, PlainSerializer

T = TypeVar("T")
Lang = Literal["ar", "en"]


def _places(n: int) -> AfterValidator:
    step = Decimal(1).scaleb(-n)
    return AfterValidator(lambda v: v.quantize(step))


# Measured values travel as JSON numbers (not strings); angles keep 1 decimal, scores 2.
Num = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
Angle = Annotated[Num, _places(1)]
Score = Annotated[Num, _places(2)]


class In(BaseModel):
    """Base for request bodies: unknown fields are an error, so a client cannot set fields it should not."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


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
