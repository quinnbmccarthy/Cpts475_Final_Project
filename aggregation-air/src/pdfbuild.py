"""Markdown -> PDF, route 2 (default): pandoc (pypandoc_binary) -> standalone HTML -> headless Chrome/Edge.

Chrome runs with an isolated profile and the output's mtime is checked against the
command start, because headless Chrome can hand the job to a running copy and exit
without writing anything [C10][E7]. The PDF is printed to a temporary name and moved
into place atomically.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from src import config
from src.io import _replace_with_retry


def pandoc_path() -> str:
    import pypandoc
    return pypandoc.get_pandoc_path()


def md_to_html(md, html, css=None, resource_dirs=()):
    md, html = Path(md), Path(html)
    res = os.pathsep.join(str(Path(d)) for d in [md.parent, *resource_dirs])
    cmd = [pandoc_path(), str(md), "-s", "--embed-resources", f"--resource-path={res}",
           "--metadata", f"pagetitle={md.stem}", "-o", str(html)]
    if css:
        cmd += ["--css", str(css)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"pandoc failed: {r.stderr[-2000:]}")
    return html


def html_to_pdf(html, pdf, browser, lane="M", timeout=180):
    """Print one HTML file with one browser. Raises if no fresh, non-empty PDF appears."""
    html, pdf = Path(html).resolve(), Path(pdf).resolve()
    tmp = pdf.with_name(f"{pdf.stem}.tmp-{uuid.uuid4().hex[:8]}.pdf")
    profile = Path(tempfile.gettempdir()) / f"aa_chrome_{lane}_{Path(browser).stem}"
    start = time.time()
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
           f"--user-data-dir={profile}", f"--print-to-pdf={tmp}", html.as_uri()]  # as_uri -> %20
    try:
        subprocess.run(cmd, capture_output=True, timeout=timeout)
        if not (tmp.exists() and tmp.stat().st_size > 0 and tmp.stat().st_mtime >= start - 1):
            raise RuntimeError(f"{Path(browser).name} produced no fresh PDF")
        _replace_with_retry(tmp, pdf)
    finally:
        if tmp.exists():
            tmp.unlink()
    return pdf


def build_pdf(md, pdf, css=None, resource_dirs=(), lane="M"):
    """Full route 2: Chrome first, Edge as the second browser. Returns (pdf_path, browser_name)."""
    html = md_to_html(md, Path(md).with_suffix(".html"), css, resource_dirs)
    errors = []
    for b in (config.CHROME, config.EDGE):
        if not Path(b).exists():
            continue
        try:
            return html_to_pdf(html, pdf, b, lane=lane), Path(b).stem
        except Exception as e:  # try the next browser
            errors.append(f"{Path(b).name}: {e}")
    raise RuntimeError("route 2 failed: " + "; ".join(errors))
