"""Build a .ipynb from a percent-format script (cells start with '# %%' or '# %% [markdown]').

Notebook sources are written as plain scripts so they diff cleanly, then turned into
notebooks with: python -m src.nbbuild <script.py> <notebook.ipynb>
The executed notebook (with outputs) is the deliverable; the builder only lays out cells.
"""
from __future__ import annotations

import sys
from pathlib import Path

import nbformat


def build(src: Path, dst: Path):
    text = Path(src).read_text(encoding="utf-8")
    cells, kind, buf = [], None, []

    def flush():
        if kind is None:
            return
        body = "\n".join(buf).strip("\n")
        if kind == "md":
            body = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in body.splitlines())
            cells.append(nbformat.v4.new_markdown_cell(body))
        elif body:
            cells.append(nbformat.v4.new_code_cell(body))

    for line in text.splitlines():
        if line.startswith("# %%"):
            flush()
            kind, buf = ("md" if "[markdown]" in line else "code"), []
        else:
            buf.append(line)
    flush()
    nb = nbformat.v4.new_notebook(cells=cells)
    nb.metadata["kernelspec"] = {"name": "aa475", "display_name": "aa475 (Aggregation Air)", "language": "python"}
    nb.metadata["language_info"] = {"name": "python"}
    nbformat.write(nb, str(dst))
    print(f"{dst}: {len(cells)} cells")


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
