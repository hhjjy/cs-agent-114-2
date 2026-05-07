"""Generate docs/architecture.png from the compiled LangGraph.

Falls back to docs/architecture.txt (mermaid source) if the remote
mermaid.ink renderer is unreachable (e.g. behind a firewall).
"""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from src.agent.graph import build_graph


def main() -> None:
    graph = build_graph()
    g = graph.get_graph()

    out_dir = Path("docs")
    out_dir.mkdir(exist_ok=True)

    mermaid_path = out_dir / "architecture.mmd"
    mermaid_path.write_text(g.draw_mermaid())
    print(f"Wrote {mermaid_path}")

    png_path = out_dir / "architecture.png"
    try:
        png_bytes = g.draw_mermaid_png()
        png_path.write_bytes(png_bytes)
        print(f"Wrote {png_path} ({len(png_bytes)} bytes)")
    except Exception as exc:
        print(f"PNG render failed ({exc}). Use the .mmd source at https://mermaid.live")


if __name__ == "__main__":
    main()
