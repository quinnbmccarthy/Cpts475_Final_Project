"""Fill the Lane R result into report §15 (spec Step 8.2, task T27b).

    .venv\\Scripts\\python.exe report/fill_rerun.py          # replace the token in final_report.md
    .venv\\Scripts\\python.exe report/fill_rerun.py --print  # only print the sentence
    .venv\\Scripts\\python.exe report/fill_rerun.py --pdf    # replace, then rebuild the PDF

rerun_sentence() reads outputs/logs/lane_R.status.json and outputs_rerun/metrics/gate11.json
and returns one paragraph. It covers PASS, PASS-with-notes (names every key), FAIL (lists
every key with both values) and a re-run that is missing or unfinished. It never includes the
current time, so Gate 9 (final) can call it again and find the same text in §15.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT_MD = ROOT / "report" / "final_report.md"
STATUS = ROOT / "outputs" / "logs" / "lane_R.status.json"
STATUS_ALT = ROOT / "outputs_rerun" / "logs" / "lane_R.status.json"
GATE11 = ROOT / "outputs_rerun" / "metrics" / "gate11.json"
TOKEN = "<<LANE_R_RESULT>>"
MAX_LISTED = 25  # longer lists are cut, with a pointer to gate11.json for the rest


def _read(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def _num(x) -> str:
    return "NaN" if x != x else f"{x:.10g}"


def _n(k: int, noun: str) -> str:
    return f"{k} {noun}" + ("" if k == 1 else "s")


def _cap(items: list[str]) -> str:
    shown = items[:MAX_LISTED]
    s = "; ".join(shown)
    if len(items) > len(shown):
        s += f"; and {len(items) - len(shown)} more, listed in outputs_rerun/metrics/gate11.json"
    return s


def _is_timing(key: str) -> bool:
    """A wall-clock timing key (e.g. lanes.clf.runtime_seconds, lanes.ts.fit_wall_seconds)."""
    leaf = key.rsplit(".", 1)[-1].lower()
    return leaf.endswith("_seconds") or "runtime" in leaf or "wall" in leaf


def _rest(g: dict, timing: list) -> str:
    """How closely every non-timing value matched, from gate11.json's diffs."""
    tkeys = {d["key"] for d in timing}
    full = g.get("diffs") or g.get("all_diffs")           # full diff list, if Gate 11 wrote one
    if isinstance(full, list):
        rels = [d.get("rel", 0) for d in full if d.get("key") not in tkeys]
        return (f"the largest relative difference among the other values was {max(rels):.1e}." if rels
                else "every other value matched exactly.")
    over6 = [d for d in g.get("over_1e-6", []) if d.get("key") not in tkeys]
    if not over6 and "over_1e-6" in g:                    # over_1e-6 lists every difference above 1e-6
        return "every other value matched within a relative 1e-6."
    return "every other value matched within 1e-3."


def _side_checks(g: dict) -> str:
    """Gate 11's other checks: cores, frozen files unchanged, one test-once flag per model."""
    problems = []
    if g.get("cores_match") is False:
        problems.append("the per-notebook core counts differed between the two runs")
    if g.get("git_diff_clean") is False:
        problems.append("git showed changes under outputs/metrics, outputs/figures, notebooks or src since the metrics-frozen commit")
    flags = g.get("rerun_flags")
    if isinstance(flags, list) and len(flags) != 10:
        problems.append(f"the re-run wrote {len(flags)} test-once flags instead of 10")
    if not problems:
        return ("The core counts matched, the frozen files were unchanged since the metrics-frozen commit, "
                "and the re-run wrote one test-once flag per model.")
    return "Gate 11 also reported that " + ", and ".join(problems) + "."


def rerun_sentence() -> str:
    status = _read(STATUS) or _read(STATUS_ALT)
    g = _read(GATE11)
    state = (status or {}).get("state")

    if g is None:
        if status is None:
            return ("Reproducibility re-run: Lane R did not report a result before this report was finalized "
                    "(no status file and no Gate 11 output), so the re-run comparison is not reported here.")
        if state == "fail":
            nb = status.get("notebook")
            where = f" at notebook {nb}" if nb else ""
            return (f"Reproducibility re-run: the re-run stopped with an error{where} before Gate 11 could compare "
                    "the two metrics files, so reproducibility was not confirmed.")
        return (f"Reproducibility re-run: Lane R had not finished when this report was finalized (status "
                f"'{state}'), so the re-run comparison is not reported here.")

    verdict = g.get("verdict")
    n = g.get("compared_leaves")
    lead = (f"Reproducibility re-run: all seven notebooks were run again from the raw zips into a separate "
            f"folder (outputs_rerun/), and Gate 11 compared the {n} numeric values that the two metrics.json "
            f"files share, leaving out the wall-clock timings on its exclusion list.")
    side = _side_checks(g)

    if verdict == "PASS":
        return f"{lead} Every value matched within a relative tolerance of 1e-6 (verdict PASS). {side}"

    if verdict == "PASS-with-notes":
        keys = [d["key"] for d in g.get("over_1e-6", [])]
        return (f"{lead} The verdict was PASS-with-notes: every value agreed within a relative tolerance of 1e-3, "
                f"but {_n(len(keys), 'value')} differed by more than 1e-6: {_cap(keys)}. {side}")

    if verdict == "FAIL":
        diffs = [d for d in g.get("over_1e-6", []) if d.get("rel", 0) > 1e-3]
        items = [f"{d['key']} (original {_num(d['normal'])}, re-run {_num(d['rerun'])})" for d in diffs]
        parts = []
        if items:
            parts.append(f"{_n(len(items), 'value')} differed by more than a relative 1e-3: {_cap(items)}")
        only_a, only_b = g.get("only_in_normal", []), g.get("only_in_rerun", [])
        if only_a:
            parts.append(f"{_n(len(only_a), 'key')} present only in the original run: {_cap(only_a)}")
        if only_b:
            parts.append(f"{_n(len(only_b), 'key')} present only in the re-run: {_cap(only_b)}")
        detail = "; ".join(parts) if parts else "no individual keys were listed"
        timing = [d for d in diffs if _is_timing(d["key"])]
        if diffs and len(timing) == len(diffs) and not only_a and not only_b:
            named = "; ".join(f"{d['key']} (original {_num(d['normal'])}, re-run {_num(d['rerun'])})" for d in timing)
            return (f"{lead} Gate 11 FAILED, but only on {_n(len(timing), 'wall-clock timing key')} that its exclusion "
                    f"list did not cover: {named}. All model metrics reproduced: {_rest(g, timing)} {side}")
        return (f"{lead} The verdict was FAIL: {detail}. The reported results come from the original run, and "
                f"these differences mean they were not fully reproduced. {side}")

    return (f"Reproducibility re-run: Gate 11 wrote an unrecognized verdict ('{verdict}'), so the re-run comparison "
            "is not reported here.")


def fill(md_path: Path = REPORT_MD) -> str:
    sys.path.insert(0, str(ROOT))
    from src.io import write_text

    text = md_path.read_text(encoding="utf-8")
    sent = rerun_sentence()
    if TOKEN in text:
        text = text.replace(TOKEN, sent)
        write_text(md_path, text)
        print(f"replaced {TOKEN} in {md_path.name}")
    elif sent in text:
        print("sentence already present; nothing to do")
    else:
        raise SystemExit(f"{TOKEN} not found in {md_path}, and the current sentence is not there either")
    return sent


if __name__ == "__main__":
    if "--print" in sys.argv:
        print(rerun_sentence())
    else:
        print(fill())
        if "--pdf" in sys.argv:
            sys.path.insert(0, str(ROOT))
            from src.pdfbuild import build_pdf
            r = ROOT / "report"
            print(build_pdf(r / "final_report.md", r / "Final_Report_Aggregation_Air.pdf", css=r / "style.css",
                            resource_dirs=[ROOT / "outputs" / "figures"], lane="D"))
