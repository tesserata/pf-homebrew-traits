import json
from enum import StrEnum
from pathlib import Path
from typing import Iterable, Iterator

import yaml
from pydantic import BaseModel, Field


class TraitType(StrEnum):
    ADVANTAGE = "advantage"
    DISADVANTAGE = "disadvantage"


class Trait(BaseModel):
    id: str
    name: str
    type: TraitType
    cost: int = Field(ge=0)
    description: str = ""
    effect: str = ""
    exclusive: list[str] = Field(default_factory=list)
    custom_selection: bool = False

    @property
    def is_advantage(self) -> bool:
        return self.type is TraitType.ADVANTAGE

    @property
    def sign(self) -> str:
        return "−" if self.is_advantage else "+"

    @property
    def pool_delta(self) -> int:
        return -self.cost if self.is_advantage else self.cost


def base_id(key: str) -> str:
    return key.split("#", 1)[0]


class TraitLibrary:

    def __init__(self, traits: Iterable[Trait]) -> None:
        self._traits: list[Trait] = sorted(traits, key=lambda t: t.name.lower())
        self._by_id: dict[str, Trait] = {t.id: t for t in self._traits}
        self._exclusions: dict[str, set[str]] = self._build_exclusions(self._traits)

    @staticmethod
    def _build_exclusions(traits: list[Trait]) -> dict[str, set[str]]:
        exclusions: dict[str, set[str]] = {t.id: set() for t in traits}
        for trait in traits:
            for other in trait.exclusive:
                exclusions[trait.id].add(other)
                exclusions.setdefault(other, set()).add(trait.id)
        return exclusions

    @classmethod
    def from_json(cls, path: str | Path) -> "TraitLibrary":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(Trait.model_validate(item) for item in raw)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "TraitLibrary":
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []
        return cls(Trait.model_validate(item) for item in raw)

    def __iter__(self) -> Iterator[Trait]:
        return iter(self._traits)

    def __len__(self) -> int:
        return len(self._traits)

    def __contains__(self, trait_id: object) -> bool:
        return trait_id in self._by_id

    def get(self, trait_id: str) -> Trait:
        return self._by_id[trait_id]

    def of_type(self, trait_type: TraitType) -> list[Trait]:
        return [t for t in self._traits if t.type is trait_type]

    def conflicts(self, trait_id: str, selected_keys: Iterable[str]) -> list[Trait]:
        blocked = self._exclusions.get(trait_id, set())
        return [
            self._by_id[base_id(k)] for k in selected_keys if base_id(k) in blocked
        ]

    def exclusive_with(self, trait_id: str) -> list[Trait]:
        ids = self._exclusions.get(trait_id, set())
        return sorted(
            (self._by_id[i] for i in ids if i in self._by_id),
            key=lambda t: t.name.lower(),
        )

    def pool(self, selected_keys: Iterable[str], starting_pool: int) -> int:
        return starting_pool + sum(
            self.get(base_id(k)).pool_delta for k in selected_keys
        )

    def spent_gained(self, selected_keys: Iterable[str]) -> tuple[int, int]:
        selected = [self.get(base_id(k)) for k in selected_keys]
        spent = sum(t.cost for t in selected if t.is_advantage)
        gained = sum(t.cost for t in selected if not t.is_advantage)
        return spent, gained

    def summary(
            self,
            selected_keys: Iterable[str],
            starting_pool: int,
            custom: dict[str, str] | None = None,
    ) -> str:
        selected_keys = list(selected_keys)
        if not selected_keys:
            return "No traits selected."
        custom = custom or {}

        lines: list[str] = []
        for heading, trait_type in (
                ("Advantages", TraitType.ADVANTAGE),
                ("Disadvantages", TraitType.DISADVANTAGE),
        ):
            chosen = [
                (k, self.get(base_id(k)))
                for k in selected_keys
                if self.get(base_id(k)).type is trait_type
            ]
            if chosen:
                lines.append(f"{heading}:")
                for k, t in chosen:
                    detail = custom.get(k, "").strip()
                    name = f"{t.name} ({detail})" if detail else t.name
                    lines.append(f"\t{name} ({t.sign}{t.cost})")

        lines.append("Effects:")
        for k in selected_keys:
            t = self.get(base_id(k))
            detail = custom.get(k, "").strip()
            effect = f"{t.effect} ({detail})" if detail else t.effect
            lines.append(f"\t{effect}")

        lines.append(f"\nPool: {self.pool(selected_keys, starting_pool)}")
        return "\n".join(lines)
