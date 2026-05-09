"""Generate both architecture diagrams.

1) docs/design/architecture.png + .mmd from the compiled LangGraph (auto, simple)
2) docs/design/architecture_detailed.png from the hand-written .mmd (system-level)

Both render via mermaid.ink. Falls back gracefully if the network is unreachable.
"""
from __future__ import annotations

import base64
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from src.agent.graph import build_graph


def _render_via_mermaid_ink(mermaid_source: str, out_path: Path) -> bool:
    """POST the mermaid source to mermaid.ink and write the PNG. Returns True on success."""
    try:
        encoded = base64.urlsafe_b64encode(mermaid_source.encode("utf-8")).decode("ascii")
        url = f"https://mermaid.ink/img/{encoded}?type=png"
        with urllib.request.urlopen(url, timeout=30) as resp:
            data = resp.read()
        out_path.write_bytes(data)
        return True
    except Exception as exc:
        print(f"  ! render failed for {out_path.name}: {exc}")
        return False


def main() -> None:
    out_dir = Path("docs/design")
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) Auto-generated graph diagram
    print("Rendering docs/design/architecture.png (auto-generated from graph)...")
    graph = build_graph()
    g = graph.get_graph()

    mmd_path = out_dir / "architecture.mmd"
    mmd_path.write_text(g.draw_mermaid())
    print(f"  Wrote {mmd_path}")

    png_path = out_dir / "architecture.png"
    try:
        png_bytes = g.draw_mermaid_png()
        png_path.write_bytes(png_bytes)
        print(f"  Wrote {png_path} ({len(png_bytes)} bytes)")
    except Exception as exc:
        print(f"  ! PNG render failed: {exc}")

    # 2) Hand-written detailed system diagram
    print("\nRendering docs/design/architecture_detailed.png (hand-written system diagram)...")
    detailed_mmd = out_dir / "architecture_detailed.mmd"
    if not detailed_mmd.exists():
        print(f"  ! Source file missing: {detailed_mmd}")
        return

    detailed_png = out_dir / "architecture_detailed.png"
    if _render_via_mermaid_ink(detailed_mmd.read_text(), detailed_png):
        print(f"  Wrote {detailed_png} ({detailed_png.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
