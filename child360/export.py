"""Bake the scenario into one self-contained HTML file that opens without a server."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from .scenario import run_scenario
from .server import WEB

PLACEHOLDER = '<script id="snapshot" type="application/json">null</script>'


def _inline_assets(html: str) -> str:
    def data_uri(match: re.Match) -> str:
        raw = (WEB / match.group(1)).read_bytes()
        return "data:image/png;base64," + base64.b64encode(raw).decode()

    return re.sub(r"(assets/[\w.-]+\.png)", data_uri, html)


def export(out: str = "docs/demo.html", summarizer=None) -> Path:
    html = (WEB / "index.html").read_text(encoding="utf-8")
    if PLACEHOLDER not in html:
        raise RuntimeError("web/index.html has no snapshot placeholder")
    snapshot = json.dumps(run_scenario(summarizer), ensure_ascii=False).replace("<", "\\u003c")
    html = html.replace(PLACEHOLDER, f'<script id="snapshot" type="application/json">{snapshot}</script>')
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_inline_assets(html), encoding="utf-8")
    return path
