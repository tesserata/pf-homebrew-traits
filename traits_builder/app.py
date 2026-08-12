from typing import Callable

import gradio as gr

from traits_builder.config import Config
from traits_builder.model import TraitLibrary, TraitType
from traits_builder.style import _available_card, _pool_html, _selected_card

SECTIONS: tuple[tuple[TraitType, str], ...] = (
    (TraitType.ADVANTAGE, "Advantages"),
    (TraitType.DISADVANTAGE, "Disadvantages"),
)

SelectedIds = list[str]

COPY_JS = """
async (text) => {
  try {
    await navigator.clipboard.writeText(text);
  } catch (e) {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
  }
  const btn = document.getElementById("copy-export-btn");
  if (btn) {
    if (!btn.dataset.orig) btn.dataset.orig = btn.innerHTML;
    btn.textContent = "Copied ✓";
    btn.classList.add("copied");
    clearTimeout(window.__copyResetTimer);
    window.__copyResetTimer = setTimeout(() => {
      if (btn.dataset.orig) btn.innerHTML = btn.dataset.orig;
      btn.classList.remove("copied");
    }, 1500);
  }
}
"""


def build_demo(config: Config, library: TraitLibrary) -> gr.Blocks:
    def make_select(trait_id: str) -> Callable[[SelectedIds], SelectedIds]:

        def select(selected_ids: SelectedIds) -> SelectedIds:
            if trait_id in selected_ids:
                return selected_ids
            trait = library.get(trait_id)

            conflicts = library.conflicts(trait_id, selected_ids)
            if conflicts:
                names = ", ".join(c.name for c in conflicts)
                gr.Warning(f"{trait.name} can't be combined with {names}.")
                return selected_ids

            if (
                config.ENFORCE_BUDGET
                and trait.is_advantage
                and library.pool(selected_ids, config.STARTING_POOL) < trait.cost
            ):
                gr.Warning(f"Not enough points for {trait.name}.")
                return selected_ids

            if config.MAX_DISADVANTAGE_GAIN is not None and not trait.is_advantage:
                _, gained = library.spent_gained(selected_ids)
                if gained + trait.cost > config.MAX_DISADVANTAGE_GAIN:
                    gr.Warning(
                        f"Disadvantage cap ({config.MAX_DISADVANTAGE_GAIN}) reached."
                    )
                    return selected_ids

            return selected_ids + [trait_id]

        return select

    def make_remove(trait_id: str) -> Callable[[SelectedIds], SelectedIds]:
        return lambda selected_ids: [sid for sid in selected_ids if sid != trait_id]

    def make_custom_update(trait_id: str):
        def update(selected_ids: SelectedIds, custom: dict, text: str | None):
            if text is None:
                return gr.skip(), gr.skip()
            custom = {**custom, trait_id: text}
            export = library.summary(selected_ids, config.STARTING_POOL, custom)
            return custom, export

        return update

    def make_debounce_js(trait_id: str) -> str:
        key = f"__cust_seq_{trait_id}"
        return (
            "async (sel, custom, text) => {"
            f"  const k = {key!r};"
            "  const id = (window[k] = (window[k] || 0) + 1);"
            "  await new Promise((r) => setTimeout(r, 1000));"
            "  return window[k] === id ? [sel, custom, text] : [sel, custom, null];"
            "}"
        )

    with gr.Blocks(title="Trait Builder") as demo:
        selected_state = gr.State([])
        custom_state = gr.State({})

        gr.Markdown("# PF2 homebrewed traits builder")

        with gr.Row():
            with gr.Column(scale=1):
                with gr.Row():
                    gr.Markdown("## Available")
                with gr.Tabs():
                    for trait_type, heading in SECTIONS:
                        with gr.TabItem(heading):

                            @gr.render(inputs=selected_state)
                            def render_tab(
                                selected_ids: SelectedIds, trait_type=trait_type
                            ):
                                remaining = [
                                    t
                                    for t in library.of_type(trait_type)
                                    if t.id not in selected_ids
                                ]
                                if not remaining:
                                    gr.Markdown("_Nothing left in this category._")
                                    return
                                for trait in remaining:
                                    exclusive_names = [
                                        t.name for t in library.exclusive_with(trait.id)
                                    ]
                                    with gr.Row(elem_classes="trait-row"):
                                        gr.Markdown(
                                            _available_card(trait, exclusive_names)
                                        )
                                        btn = gr.Button("Select", scale=0, min_width=90)
                                        btn.click(
                                            make_select(trait.id),
                                            inputs=selected_state,
                                            outputs=selected_state,
                                        )

            with gr.Column(scale=1):

                @gr.render(
                    inputs=[selected_state, custom_state],
                    triggers=[demo.load, selected_state.change],
                )
                def render_selected(selected_ids: SelectedIds, custom: dict):
                    with gr.Row():
                        gr.Markdown("## Selected")
                        if selected_ids:
                            clear = gr.Button(
                                "Clear all", scale=0, min_width=90, variant="stop"
                            )
                            clear.click(
                                lambda: ([], {}),
                                outputs=[selected_state, custom_state],
                            )

                    pool = library.pool(selected_ids, config.STARTING_POOL)
                    spent, gained = library.spent_gained(selected_ids)
                    gr.HTML(_pool_html(pool, config.STARTING_POOL, spent, gained))

                    if not selected_ids:
                        gr.Markdown("_Nothing selected yet — pick traits on the left._")

                    custom_boxes: list[tuple[str, gr.Textbox]] = []

                    for trait_id in selected_ids:
                        trait = library.get(trait_id)
                        with gr.Column(elem_classes="selected-card"):
                            with gr.Row():
                                gr.Markdown(_selected_card(trait))
                                rm = gr.Button(
                                    "Remove", scale=0, min_width=90, variant="secondary"
                                )
                                rm.click(
                                    make_remove(trait_id),
                                    inputs=selected_state,
                                    outputs=selected_state,
                                )
                            if trait.custom_selection:
                                box = gr.Textbox(
                                    value=custom.get(trait_id, ""),
                                    placeholder=f"Specify your {trait.name}…",
                                    show_label=False,
                                    lines=1,
                                    max_lines=1,
                                    elem_classes="custom-input",
                                )
                                custom_boxes.append((trait_id, box))

                    if selected_ids:
                        export_box = gr.Textbox(
                            library.summary(selected_ids, config.STARTING_POOL, custom),
                            label="Export",
                            lines=6,
                            interactive=False,
                        )
                        copy_btn = gr.Button(
                            "Copy", scale=0, min_width=90, elem_id="copy-export-btn"
                        )
                        copy_btn.click(fn=None, inputs=export_box, js=COPY_JS)

                        for trait_id, box in custom_boxes:
                            box.change(
                                make_custom_update(trait_id),
                                inputs=[selected_state, custom_state, box],
                                outputs=[custom_state, export_box],
                                js=make_debounce_js(trait_id),
                            )

    return demo
