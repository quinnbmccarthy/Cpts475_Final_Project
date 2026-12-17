"""Detached notebook launcher with status file and heartbeat (spec §0.5).

Usage (always started detached by the agent):
  .venv\\Scripts\\python.exe -m src.run_nb notebooks/04_regression_models.ipynb --lane A --cores 12 [--rerun] [--task T12-T14]

PowerShell detach:
  Start-Process -WindowStyle Hidden -FilePath .venv\\Scripts\\python.exe `
      -ArgumentList '-m','src.run_nb','notebooks/04_regression_models.ipynb','--lane','A','--cores','12' `
      -WorkingDirectory <ROOT>

What it does:
 1. builds an explicit environment (AA_CORES, thread variables, absolute AA_OUTPUT_DIR,
    AA_RUN_MODE, AA_LANE, IPYTHONDIR) and passes it with subprocess.run(env=...), no shell;
 2. runs nbconvert --execute with kernel aa475 (inplace in normal mode,
    --output-dir <OUT>/notebooks in rerun mode);
 3. keeps <OUT>/logs/lane_X.status.json up to date, heartbeat every 60 s;
 4. appends stdout/stderr to <OUT>/logs/lane_X.<nb>.out;
 5. waits 5 s before launching a kernel; retries once if the kernel fails to start.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.io import write_json  # noqa: E402

THREAD_VARS = ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"]
KERNEL_START_ERRORS = ("Kernel didn't respond", "Kernel died before replying",
                       "DeadKernelError", "failed to start", "TimeoutError: Kernel")


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("notebook")
    ap.add_argument("--lane", required=True)
    ap.add_argument("--cores", type=int, required=True)
    ap.add_argument("--rerun", action="store_true")
    ap.add_argument("--task", default="")
    ap.add_argument("--timeout", type=int, default=7200)
    a = ap.parse_args(argv)

    nb = (ROOT / a.notebook).resolve() if not Path(a.notebook).is_absolute() else Path(a.notebook)
    out = (ROOT / ("outputs_rerun" if a.rerun else "outputs")).resolve()
    logs = out / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    status_path = logs / f"lane_{a.lane}.status.json"
    out_log = logs / f"lane_{a.lane}.{nb.stem}.out"

    env = dict(os.environ)
    env.update({
        "AA_CORES": str(a.cores),
        "AA_OUTPUT_DIR": str(out),
        "AA_RUN_MODE": "rerun" if a.rerun else "normal",
        "AA_LANE": a.lane,
        "IPYTHONDIR": str(out / f".ipython_{a.lane}"),
        "PYTHONPATH": str(ROOT),
        "PYDEVD_DISABLE_FILE_VALIDATION": "1",
        "PYTHONIOENCODING": "utf-8",
        "MPLBACKEND": "Agg",
    })
    for v in THREAD_VARS:
        env[v] = str(a.cores)

    try:
        nb_label = str(nb.relative_to(ROOT))
    except ValueError:  # notebook outside the project (smoke tests)
        nb_label = str(nb)
    status = {"state": "running", "task": a.task, "notebook": nb_label,
              "pid": os.getpid(), "started": now(), "heartbeat": now(), "exit_code": None,
              "cores": a.cores, "mode": env["AA_RUN_MODE"], "out": str(out)}
    lock = threading.Lock()

    def put(**kw):
        with lock:
            status.update(kw)
            write_json(status_path, status)

    put()
    stop = threading.Event()

    def beat():
        while not stop.wait(60):
            put(heartbeat=now())

    threading.Thread(target=beat, daemon=True).start()

    cmd = [sys.executable, "-m", "nbconvert", "--to", "notebook", "--execute",
           "--ExecutePreprocessor.kernel_name=aa475",
           f"--ExecutePreprocessor.timeout={a.timeout}"]
    if a.rerun:
        (out / "notebooks").mkdir(parents=True, exist_ok=True)
        cmd += ["--output-dir", str(out / "notebooks")]
    else:
        cmd += ["--inplace"]
    cmd.append(str(nb))

    t0 = time.time()
    rc = None
    for attempt in (1, 2):
        time.sleep(5)  # spacing between kernel launches [C12]
        with open(out_log, "a", encoding="utf-8") as f:
            f.write(f"\n===== {now()} attempt {attempt}: {' '.join(cmd)}\n")
            f.flush()
            p = subprocess.run(cmd, env=env, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT)
        rc = p.returncode
        if rc == 0:
            break
        tail = out_log.read_text(encoding="utf-8", errors="replace")[-4000:]
        if attempt == 1 and any(s in tail for s in KERNEL_START_ERRORS):
            continue  # kernel failed to start: retry once
        break

    stop.set()
    put(state="pass" if rc == 0 else "fail", exit_code=rc, heartbeat=now(),
        finished=now(), duration_s=round(time.time() - t0, 1))
    return rc


if __name__ == "__main__":
    sys.exit(main())
