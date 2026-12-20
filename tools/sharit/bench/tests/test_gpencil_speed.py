# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The Grease Pencil scoreboard (the gp rebuild, 12-10, `notes/gp-rebuild-plan-1210.md` M1-M7):
the same Pencil stroke, a zigzag of about 1,200 points, drawn fast (1 s) and slow (4 s), three
times each, in the 2D Animation template's Draw Mode with its Pencil brush, on an empty canvas
and over 500 and 3,000 strokes (50,000 and 300,000 points). Measure only: nothing is decided
here; every speed path's patch shows these numbers before and after.

Each stroke is measured by `_sharit_frame.gp_measure`: the Pencil's sample to the screen (M1),
touch-down to first ink (M2), the tip's lag behind the Pencil (M3), frames per second while
drawing (M4), the paint step per sample (M5), every stage's time per update (M6: the depsgraph,
the draw-cache builds, each draw engine's sync and draw, each region's draw, the swap; GPU time
per frame), and the lift (M7).

The results go to `notes/gp-scoreboard/<label>.json` (label: `SHARIT_GP_LABEL`, default `last`),
every stroke and the medians of each case; `SHARIT_GP_SWITCHES` ("gp_a=1,gp_b=0") sets switches
for the run, written beside the numbers. `tools/sharit/bench/gp_scoreboard.py` runs it, prints
one line a case and compares two labels. The bench's touches are made up (60 Hz display, the
touch script's own timing): the iPad's numbers come from the iPad method."""

import os
import statistics
import time

import gp_steps as gp
import test_gpencil_draw_cost as cost
import test_gpencil_strokes as g

SPEEDS = (("fast", 1000), ("slow", 4000))
REPEATS = int(os.environ.get("SHARIT_GP_REPEATS", "3"))
LABEL = os.environ.get("SHARIT_GP_LABEL", "last")

# The numbers a case's line shows, medians over its strokes: (key in the record, its stat).
HEADLINE = (("pencil_newest_ms", "p50"), ("pencil_newest_ms", "p95"), ("first_ink_ms", "p50"),
            ("tip_lag_pt", "p50"), ("tip_lag_pt", "p95"), ("fps", None),
            ("frame_gap_ms", "p95"), ("lift_ms", "p50"), ("gpu_ms_per_frame", None),
            ("touch_refreshes", None), ("touch_refresh_ms", None))
STAGES = ("stroke.extended", "depsgraph.object_eval_grease_pencil", "drawcache.stroke",
          "drawcache.kept", "drawcache.whole", "wm.draw_update", "region.VIEW_3D.WINDOW",
          "ghost.swap")


def _switches(b):
    text = os.environ.get("SHARIT_GP_SWITCHES", "").strip()
    out = {}
    for item in filter(None, (s.strip() for s in text.split(","))):
        name, _, value = item.partition("=")
        out[name] = value.strip() not in ("0", "off", "false", "False")
    for name, on in out.items():
        b.py("import _sharit_frame\n_sharit_frame.gp_switch(%r, %r)\nresult = None\n" % (name, on))
    return out


def _known_switches():
    """Every `gp_` switch the source asks (`sharit::switch_on("gp_...")`), with its default."""
    import re
    import subprocess
    root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
    try:
        text = subprocess.run(["git", "grep", "--untracked", "-h", "-E", r'switch_on\("gp_[a-z0-9_]+"[^)]*\)', "--",
                               "source", "intern"], cwd=root, capture_output=True, text=True).stdout
    except OSError:
        return {}
    out = {}
    for m in re.finditer(r'switch_on\("(gp_[a-z0-9_]+)"\s*(?:,\s*(true|false))?\)', text):
        out[m.group(1)] = m.group(2) != "false"
    return out


def _reset(b, switches):
    for name in switches:
        b.py("import _sharit_frame\n_sharit_frame.gp_switch(%r, None)\nresult = None\n" % name)


def _value(record, key, stat):
    v = record.get(key)
    if stat is None:
        return v if isinstance(v, (int, float)) else None
    if isinstance(v, dict) and v.get("n"):
        return v.get(stat)
    return None


def _medians(strokes):
    out = {}
    for key, stat in HEADLINE:
        values = [v for v in (_value(r, key, stat) for r in strokes) if v is not None]
        out[key + ("." + stat if stat else "")] = round(statistics.median(values), 2) if values else None
    for name in STAGES:
        for stat in ("p50", "p95"):
            values = [r["stages"][name][stat] for r in strokes
                      if name in r.get("stages", {}) and r["stages"][name]["n"]]
            out["us." + name + "." + stat] = round(statistics.median(values), 1) if values else None
        per_stroke = [r["stages"][name]["n"] for r in strokes if name in r.get("stages", {})]
        out["n." + name] = statistics.median(per_stroke) if per_stroke else 0
    return out


def _canvas(b, strokes):
    g._open(b)
    if strokes:
        have = [0, 0]
        for count in ((500,) if strokes == 500 else (500, 2500)):
            have = b.py(cost.FILL % (count, 100), timeout=120.0)
        time.sleep(2.0)
        return have
    return [0, 0]


def _load():
    """The Mac's load averages (1, 5, 15 min), written beside every number (12-11 load rule)."""
    return [round(v, 1) for v in os.getloadavg()]


def _check_load():
    """With `SHARIT_GP_MAX_LOAD` set (gp_scoreboard.py sets 20), a case measured while the Mac's
    1-min load is above it fails as "load_high" (gp_scoreboard.py queues it again)."""
    limit = os.environ.get("SHARIT_GP_MAX_LOAD")
    if limit and os.getloadavg()[0] > float(limit):
        raise AssertionError("load_high: the Mac's 1-min load is above %s: %r" % (limit, _load()))


def _run_case(b, name, strokes):
    """With `SHARIT_GP_QUIET` set (gp_scoreboard.py), the case runs inside a quiet ticket taken at
    the bench (`gp_steps.quiet_hold`: no new builds, no xcodebuild, load <= 20; at most 10 min of
    waiting, else "load_high")."""
    if os.environ.get("SHARIT_GP_QUIET"):
        with gp.quiet_hold(int(os.environ.get("SHARIT_GP_QUIET_MINUTES") or 10)) as q:
            _measure_case(b, name, strokes, q.waited)
    else:
        _measure_case(b, name, strokes, 0.0)


def _measure_case(b, name, strokes, waited):
    switches = _switches(b)
    try:
        have = _canvas(b, strokes)
        brush = b.py(cost.BRUSH)
        path = gp.fixed_path(b)
        for speed, ms in SPEEDS:
            _check_load()
            load_before = _load()
            records = []
            for k in range(REPEATS):
                records.append(gp.measured_stroke(b, path, ms))
            load_after = _load()
            medians = _medians(records)
            gp.write_scoreboard(LABEL, "%s.%s" % (name, speed), {
                "canvas": {"strokes": have[0], "points": have[1]}, "speed": speed, "ms": ms,
                "brush": brush, "switches": switches,
                "switches_at_default": {k: v for k, v in _known_switches().items() if k not in switches},
                "medians": medians, "strokes": records,
                "load": {"before": load_before, "after": load_after, "waited_s": waited,
                         "max": os.environ.get("SHARIT_GP_MAX_LOAD")},
                "when": time.strftime("%Y-%m-%d %H:%M:%S")})
            print("gp-scoreboard %s %s.%s (load %s -> %s): %s" % (LABEL, name, speed, load_before[0],
                load_after[0], " ".join(
                "%s=%s" % (k, v) for k, v in medians.items() if not k.startswith(("us.", "n.")))))
            for r in records:
                assert r["strokes"] == 1, "the stroke was not seen as one Pencil stroke: %r" % (
                    {k: r[k] for k in ("strokes", "samples", "frames")},)
                assert r["stages"].get("stroke.extended", {}).get("n"), (
                    "no paint step was timed: %r" % (sorted(r["stages"]),))
                assert r["pencil_newest_ms"]["n"], "no frame showed a Pencil sample: %r" % (r,)
    finally:
        _reset(b, switches)
        g._close(b)


def test_gpencil_speed_empty_canvas(b):
    _run_case(b, "empty", 0)


def test_gpencil_speed_500_strokes(b):
    _run_case(b, "s500", 500)


def test_gpencil_speed_3000_strokes(b):
    _run_case(b, "s3000", 3000)
