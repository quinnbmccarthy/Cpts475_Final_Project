"""Atomic writers and safe readers (spec §0.2 [C8]).

Every output file is written to a temporary sibling, then moved into place with
os.replace. On Windows a file held open by another program raises PermissionError,
so the replace is retried 5 times at 1 s intervals [C14].
"""
from __future__ import annotations

import json
import os
import time
import uuid
from contextlib import contextmanager
from pathlib import Path


def _replace_with_retry(src: Path, dst: Path, tries: int = 5):
    for i in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(1)


@contextmanager
def atomic_write(path):
    """Yield a temporary path; on success move it to `path` atomically.

    with atomic_write(p) as tmp:
        df.to_parquet(tmp)
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.stem}.tmp-{uuid.uuid4().hex[:8]}{path.suffix}")
    try:
        yield tmp
        _replace_with_retry(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def write_text(path, text: str):
    with atomic_write(path) as tmp:
        Path(tmp).write_text(text, encoding="utf-8", newline="\n")


def write_json(path, obj):
    write_text(path, json.dumps(obj, indent=2, default=_json_default, allow_nan=False))


def _json_default(o):
    import numpy as np
    import pandas as pd
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"not JSON serialisable: {type(o)}")


def write_csv(path, df, index=False):
    with atomic_write(path) as tmp:
        df.to_csv(tmp, index=index)


def write_parquet(path, df):
    with atomic_write(path) as tmp:
        df.to_parquet(tmp, index=False)


def save_fig(fig, path, dpi: int = 150):
    """Save a matplotlib figure atomically at >= 150 dpi and close it."""
    import matplotlib.pyplot as plt
    with atomic_write(path) as tmp:
        fig.savefig(tmp, dpi=max(dpi, 150), bbox_inches="tight", format=Path(path).suffix.lstrip("."))
    plt.close(fig)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def opens(path) -> bool:
    """True if the file exists and can actually be opened/parsed ("skip if exists" rule)."""
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        return False
    try:
        suf = path.suffix.lower()
        if suf == ".parquet":
            import pyarrow.parquet as pq
            pq.read_metadata(path)
        elif suf == ".json":
            read_json(path)
        elif suf == ".csv":
            import pandas as pd
            pd.read_csv(path, nrows=1)
        elif suf == ".zip":
            import zipfile
            with zipfile.ZipFile(path) as z:
                return z.testzip() is None
        elif suf == ".png":
            with open(path, "rb") as f:
                return f.read(8) == b"\x89PNG\r\n\x1a\n"
        else:
            with open(path, "rb") as f:
                f.read(1)
        return True
    except Exception:
        return False


def write_hashes(out_dir=None):
    """SHA-256 of every parquet under outputs/ -> outputs/logs/hashes.json (resume checkpoint)."""
    import hashlib
    from src import config as C
    out_dir = Path(out_dir or C.ROOT / "outputs")
    rec = {}
    for p in sorted(out_dir.rglob("*.parquet")):
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        rec[p.relative_to(out_dir).as_posix()] = {"sha256": h, "bytes": p.stat().st_size}
    write_json(out_dir / "logs" / "hashes.json", rec)
    return rec


if __name__ == "__main__" and __import__("sys").argv[1:] == ["hashes"]:
    print(json.dumps(write_hashes(), indent=1))


def append_line(path, line: str):
    """Append one line (used for per-lane logs only; each lane owns its own file)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(line.rstrip("\n") + "\n")
