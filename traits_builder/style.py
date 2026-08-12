from collections.abc import Sequence

import gradio as gr

from traits_builder.model import Trait

THEME = gr.themes.Ocean()

CSS = """
.trait-row { align-items: center; border: 1px solid var(--border-color-primary);
             border-radius: 8px; padding: 6px 10px; margin-bottom: 6px; }
.selected-card { border: 1px solid var(--border-color-primary);
                 border-radius: 8px; padding: 6px 10px; margin-bottom: 6px; }
footer { visibility: hidden; }
.custom-input { margin-top: 4px; }
.copied { background: #16a34a !important; border-color: #16a34a !important;
          color: #fff !important; }
"""

POOL_POSITIVE = "#16a34a"
POOL_NEGATIVE = "#dc2626"


def _available_card(trait: Trait, exclusive_names: Sequence[str] = ()) -> str:
    card = (
        f"**{trait.name}** ({trait.sign}{trait.cost})  \n"
        f"<span style='opacity:.75'>{trait.description}</span>  \n"
        f"<span style='opacity:.6'><em>{trait.effect}</em></span>"
    )
    if exclusive_names:
        joined = ", ".join(exclusive_names)
        card += (
            "  \n"
            f"<span style='opacity:.55;font-size:.85em'>"
            f"⚠️ Mutually exclusive with: {joined}</span>"
        )
    return card


def _selected_card(trait: Trait) -> str:
    return (
        f"**{trait.name}** ({trait.sign}{trait.cost})  \n"
        f"<span style='opacity:.6'><em>{trait.effect}</em></span>"
    )


def _pool_html(pool: int, starting_pool: int, spent: int, gained: int) -> str:
    color = POOL_POSITIVE if pool >= 0 else POOL_NEGATIVE
    return (
        f"<div style='padding:12px 16px;border:2px solid {color};border-radius:12px'>"
        f"<div style='font-size:.85em;opacity:.7'>CURRENT POOL</div>"
        f"<div style='font-size:2em;font-weight:800;color:{color}'>{pool}</div>"
        f"<div style='font-size:.85em;opacity:.7'>"
        f"start {starting_pool} · spent {spent} · gained {gained}</div>"
        f"</div>"
    )
