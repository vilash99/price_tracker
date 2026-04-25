from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class ScrapeResult:
    title: str
    price: Decimal | None
    currency: str
    availability: str
    raw: dict[str, Any] = field(default_factory=dict)
