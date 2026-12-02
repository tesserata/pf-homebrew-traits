import os

import gradio as gr
from fastapi import FastAPI

from traits_builder.app import build_demo
from traits_builder.config import get_config
from traits_builder.model import TraitLibrary
from traits_builder.style import CSS, THEME

app = FastAPI(title="DraftStat")


@app.get("/health")
def health():
    return {"status": "ok"}


def attach(app: FastAPI, path: str = "/") -> FastAPI:
    config = get_config()
    library = TraitLibrary.from_yaml(config.TRAITS_FILE)
    demo = build_demo(config, library)
    demo.queue()
    return gr.mount_gradio_app(app, demo, path=path, theme=THEME, css=CSS)


app = attach(app)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 7860)),
    )
