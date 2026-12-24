"""The numbers of the law: one file a year, each with the texts it comes from."""

from __future__ import annotations

import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

_HERE = Path(__file__).parent


class RulesError(ValueError):
    pass


@dataclass(frozen=True)
class Source:
    key: str
    cite: str
    url: str


class Rules:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.year: int = data["year"]
        self.as_of = date.fromisoformat(data["as_of"])
        for path, section in self.sections():
            if missing := set(section.get("sources", ())) - set(data["sources"]):
                raise RulesError(f"{path}: unknown sources {sorted(missing)}")

    @classmethod
    @cache
    def load(cls, year: int) -> Rules:
        """The newest rules that are not from after the year; the first ones for all years before."""
        files = sorted(_HERE.glob("rules_*.toml"))
        data: dict[str, Any] = {}
        for file in files:
            read = tomllib.loads(file.read_text(encoding="utf-8"))
            if data and read["year"] > year:
                break
            data = _over(data, read)
        return cls(data)

    def sections(self) -> Iterator[tuple[str, dict[str, Any]]]:
        def walk(path: str, section: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
            yield path, section
            for name, value in section.items():
                if isinstance(value, dict):
                    yield from walk(f"{path}.{name}", value)

        for name, value in self.data.items():
            if isinstance(value, dict) and name != "sources":
                yield from walk(name, value)

    def sources(self) -> list[Source]:
        """Every text a number comes from, in the order of the file."""
        used = {key for _, section in self.sections() for key in section.get("sources", ())}
        return [Source(key, **entry) for key, entry in self.data["sources"].items() if key in used]

    # ---- ages, in months ----

    def regular_age(self, birth_year: int) -> int:
        return self._age("regular", birth_year)

    def very_long_insured_age(self, birth_year: int) -> int:
        return self._age("very_long_insured", birth_year)

    def _age(self, name: str, birth_year: int) -> int:
        ages = self.data["ages"]
        by_year = ages[f"{name}_by_birth_year"]
        first = min(map(int, by_year))
        years, months = by_year.get(str(max(birth_year, first)), ages[name])
        return years * 12 + months

    # ---- parts that are taxed ----

    def pension_share(self, start_year: int) -> float:
        rule = self.data["tax"]["pension_share"]
        return min(1.0, rule["share"] + rule["step"] * max(0, start_year - rule["year"]))

    def annuity_share(self, age: int) -> float:
        ages = {int(key): value for key, value in self.data["tax"]["annuity_share"].items() if key != "sources"}
        return ages[min(max(age, min(ages)), max(ages))]


def _over(below: dict[str, Any], above: dict[str, Any]) -> dict[str, Any]:
    """A later year on top of the earlier ones: tables are merged, everything else is replaced."""
    merged = dict(below)
    for key, value in above.items():
        merged[key] = _over(below[key], value) if isinstance(value, dict) and key in below else value
    return merged
