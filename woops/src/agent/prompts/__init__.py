"""Jinja prompt templates for the WoOps LangGraph nodes."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

_DIR = Path(__file__).parent
_env = Environment(
    loader=FileSystemLoader(str(_DIR)),
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
)


def render(name: str, **ctx) -> str:
    return _env.get_template(name).render(**ctx)


__all__ = ["render"]
