import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "traits.yaml"
OUT_DIR = ROOT / "src" / "packs" / "character-traits"

FEAT_CATEGORY = "bonus"
TAG_TRAIT = "character-trait"
DEFAULT_IMG = "icons/sundries/books/book-red-exclamation.webp"
PUBLICATION = {
    "license": "ORC",
    "remaster": True,
    "title": "Homebrew: Character Traits",
}
MODIFIER_TYPES = {"circumstance", "status", "item", "untyped"}

BASE62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


class TraitError(ValueError):
    pass


def slugify(text: str) -> str:
    text = re.sub(r"['’]", "", text.lower())
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def stable_id(seed: str) -> str:
    n = int.from_bytes(hashlib.sha256(seed.encode()).digest(), "big")
    chars = []
    while len(chars) < 16:
        n, r = divmod(n, 62)
        chars.append(BASE62[r])
    return "".join(chars)


def as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def to_html(text: str | None) -> str:
    if not text:
        return ""
    text = text.strip()
    if text.startswith("<"):
        return text
    paragraphs = [p.strip().replace("\n", " ") for p in re.split(r"\n\s*\n", text)]
    return "".join(f"<p>{p}</p>" for p in paragraphs if p)


def build_predicate(entry: dict, toggles: dict[str, str], where: str) -> list:
    predicate = list(as_list(entry.get("predicate")))
    when = entry.get("when")
    if when is not None:
        if when not in toggles:
            raise TraitError(
                f"{where}: `when: {when}` doesn't match any toggle id ({', '.join(toggles) or 'none defined'})"
            )
        predicate.append(toggles[when])
    return predicate


def build_rules(trait: dict, slug: str) -> list:
    name = trait["name"]
    rules: list[dict] = []

    toggles: dict[str, str] = {}
    toggle_labels: dict[str, str] = {}
    for t in as_list(trait.get("toggles")):
        tid = t.get("id")
        if not tid:
            raise TraitError(f"{name}: every toggle needs an `id`")
        option = f"{slug}-{slugify(tid)}"
        toggles[tid] = option
        toggle_labels[tid] = t.get("label", name)
        rule = {
            "key": "RollOption",
            "domain": "all",
            "option": option,
            "toggleable": True,
            "label": t.get("label", name),
        }
        if t.get("default"):
            rule["value"] = True
        rules.append(rule)

    for i, m in enumerate(as_list(trait.get("modifiers")), start=1):
        where = f"{name} / modifier {i}"
        when = m.get("when")
        default_label = (
            f"{name}: {toggle_labels[when]}" if when in toggle_labels else name
        )
        selectors = as_list(m.get("skill"))
        if not selectors:
            raise TraitError(f"{where}: needs `skill`")
        if "value" not in m:
            raise TraitError(f"{where}: needs `value`")
        mtype = m.get("type", "circumstance")
        if mtype not in MODIFIER_TYPES:
            raise TraitError(f"{where}: type must be one of {sorted(MODIFIER_TYPES)}")
        rule = {
            "key": "FlatModifier",
            "selector": selectors[0] if len(selectors) == 1 else selectors,
            "type": mtype,
            "value": m["value"],
            "label": m.get("label", default_label),
            "slug": f"{slug}-{i}",
        }
        predicate = build_predicate(m, toggles, where)
        if predicate:
            rule["predicate"] = predicate
        rules.append(rule)

    for i, n in enumerate(as_list(trait.get("notes")), start=1):
        where = f"{name} / note {i}"
        if not n.get("text"):
            raise TraitError(f"{where}: needs `text`")
        selectors = as_list(n.get("skill"))
        if not selectors:
            raise TraitError(f"{where}: needs `skill`")
        predicate = build_predicate(n, toggles, where)
        for sel in selectors:
            rule = {
                "key": "Note",
                "selector": sel,
                "title": "{item|name}",
                "text": n["text"],
            }
            if predicate:
                rule["predicate"] = predicate
            if n.get("outcome"):
                rule["outcome"] = as_list(n["outcome"])
            rules.append(rule)

    rules.extend(as_list(trait.get("rules")))
    return rules


def build_item(trait: dict) -> dict:
    if not isinstance(trait, dict) or not trait.get("name"):
        raise TraitError(f"every trait needs a `name` (got {trait!r})")
    name = trait["name"]
    slug = slugify(name)
    item_id = stable_id(f"pf2e-character-traits:{slug}")

    description = ""
    if trait.get("cost"):
        description += f"<b>Cost: </b> {trait['cost']}"
    if trait.get("description"):
        description += f"<p><em>{trait['description'].strip()}</em></p>"
    if trait.get("effect"):
        description += "<hr />"
    description += to_html(trait.get("effect"))

    if trait.get("foundry_text"):
        description += to_html(trait["foundry_text"])

    return {
        "_id": item_id,
        "_key": f"!items!{item_id}",
        "name": name,
        "type": "feat",
        "img": trait.get("img", DEFAULT_IMG),
        "system": {
            "actionType": {"value": trait.get("action_type", "passive")},
            "frequency": trait.get("frequency"),
            "actions": {"value": None},
            "category": FEAT_CATEGORY,
            "description": {"value": description},
            "level": {"value": int(trait.get("level", 1))},
            "maxTakable": 1,
            "onlyLevel1": False,
            "prerequisites": {"value": []},
            "publication": PUBLICATION,
            "rules": build_rules(trait, slug),
            "slug": slug,
            "traits": {
                "otherTags": [],
                "rarity": "common",
                "value": [
                    TAG_TRAIT,
                    "homebrew",
                    trait.get("type"),
                    *as_list(trait.get("pf2e_traits")),
                ],
            },
        },
        "effects": [],
        "folder": None,
        "flags": (
            {"pf2e-homebrew-traits": {"prompt": trait["prompt"]}}
            if trait.get("prompt")
            else {}
        ),
        "sort": 0,
    }


def main() -> int:
    traits = yaml.safe_load(SOURCE.read_text(encoding="utf-8")) or []
    if not isinstance(traits, list):
        print("traits.yaml must be a list of traits", file=sys.stderr)
        return 1

    items, errors, seen = [], [], {}
    for trait in traits:
        try:
            item = build_item(trait)
        except TraitError as e:
            errors.append(str(e))
            continue
        if item["_id"] in seen:
            errors.append(f"duplicate trait name: {item['name']!r}")
            continue
        seen[item["_id"]] = item["name"]
        items.append(item)

    if errors:
        print(
            "traits.yaml has problems:\n  - " + "\n  - ".join(errors), file=sys.stderr
        )
        return 1

    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    for item in items:
        path = OUT_DIR / f"{item['system']['slug']}.json"
        path.write_text(
            json.dumps(item, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    print(f"Wrote {len(items)} trait(s) to {OUT_DIR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
