import json
from enum import StrEnum
from pathlib import Path
from typing import Iterable, Iterator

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

    def conflicts(self, trait_id: str, selected_ids: Iterable[str]) -> list[Trait]:
        blocked = self._exclusions.get(trait_id, set())
        return [self._by_id[sid] for sid in selected_ids if sid in blocked]

    def exclusive_with(self, trait_id: str) -> list[Trait]:
        ids = self._exclusions.get(trait_id, set())
        return sorted(
            (self._by_id[i] for i in ids if i in self._by_id),
            key=lambda t: t.name.lower(),
        )

    def pool(self, selected_ids: Iterable[str], starting_pool: int) -> int:
        return starting_pool + sum(self.get(sid).pool_delta for sid in selected_ids)

    def spent_gained(self, selected_ids: Iterable[str]) -> tuple[int, int]:
        selected = [self.get(sid) for sid in selected_ids]
        spent = sum(t.cost for t in selected if t.is_advantage)
        gained = sum(t.cost for t in selected if not t.is_advantage)
        return spent, gained

    def summary(
        self,
        selected_ids: Iterable[str],
        starting_pool: int,
        custom: dict[str, str] | None = None,
    ) -> str:
        selected_ids = list(selected_ids)
        if not selected_ids:
            return "No traits selected."
        custom = custom or {}

        lines: list[str] = []
        for heading, trait_type in (
            ("Advantages", TraitType.ADVANTAGE),
            ("Disadvantages", TraitType.DISADVANTAGE),
        ):
            chosen = [
                self.get(sid)
                for sid in selected_ids
                if self.get(sid).type is trait_type
            ]
            if chosen:
                lines.append(f"{heading}:")
                for t in chosen:
                    detail = custom.get(t.id, "").strip()
                    name = f"{t.name} ({detail})" if detail else t.name
                    lines.append(f"\t{name} ({t.sign}{t.cost})")

        lines.append("Effects:")
        for sid in selected_ids:
            t = self.get(sid)
            detail = custom.get(sid, "").strip()
            effect = f"{t.effect} ({detail})" if detail else t.effect
            lines.append(f"\t{effect}")

        lines.append(f"\nPool: {self.pool(selected_ids, starting_pool)}")
        return "\n".join(lines)
