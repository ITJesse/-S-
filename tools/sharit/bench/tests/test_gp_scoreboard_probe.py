# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The iPad's scoreboard script (`notes/gp-scoreboard-probe-1210.py`, the gp rebuild's iPad
method, 12-10) runs as the iPad runs it: copied into `Documents/run/`, it opens the 2D Animation
template, makes its three canvases and measures each while someone draws (here the bench's Pencil
draws the whole time), and writes `<name>.result.txt` and `<name>.scoreboard.json` beside itself:
six phases, each with strokes seen and frames shown. Its phases are shortened for the bench."""

import json
import os
import time

import test_gpencil_strokes as g

PROBE = os.path.expanduser("~/Developer/sharit_parallel/notes/gp-scoreboard-probe-1210.py")


def test_the_ipad_scoreboard_script_measures_six_phases(b):
    # A saved (clean) file: the script refuses unsaved changes.
    b.py(g.FACTORY, window=False, timeout=60.0)
    time.sleep(1.0)
    with open(PROBE) as f:
        text = f.read()
    text = text.replace("PHASE_SECONDS = 10.0", "PHASE_SECONDS = 4.0").replace("PAUSE = 3.0", "PAUSE = 1.0")
    name = "gpprobe%d" % int(time.time())
    for suffix in (".result.txt", ".scoreboard.json"):
        b._remove(os.path.join(b.run, name + suffix))
    out = os.path.join(b.run, name + ".scoreboard.json")
    try:
        b._write(os.path.join(b.run, name + ".py"), text)
        end = time.time() + 150.0
        k = 0
        while not os.path.exists(out) and time.time() < end:
            # Draw the whole time, as the person would (the template opens a moment after).
            try:
                y = 0.3 + 0.05 * (k % 8)
                b.pencil_path([b.view3d_point(0.3, y), b.view3d_point(0.55, y + 0.08),
                               b.view3d_point(0.7, y)], ms=500, pressure=0.7, settle=0.05)
            except Exception:
                time.sleep(0.5)
            k += 1
        assert os.path.exists(out), "the script wrote no scoreboard: %r" % (
            open(os.path.join(b.run, name + ".result.txt")).read()
            if os.path.exists(os.path.join(b.run, name + ".result.txt")) else "no result.txt")
        time.sleep(0.3)
        with open(out) as f:
            data = json.load(f)
        results = data["results"]
        assert [(r["canvas"], r["phase"]) for r in results] == [
            (c, p) for c in ("empty", "500 strokes", "3000 strokes") for p in ("FAST", "SLOW")], results
        for r in results:
            m = r["measure"]
            assert m["strokes"] >= 1 and m["samples"] > 10 and m["frames"] > 10, (r["canvas"], r["phase"], {
                k: m[k] for k in ("strokes", "samples", "frames")})
            assert m["stages"].get("stroke.extended", {}).get("n"), (r["canvas"], r["phase"])
        assert int(results[-1]["before"].split()[0]) >= 3000, results[-1]["before"]
        with open(os.path.join(b.run, name + ".result.txt")) as f:
            lines = f.read().splitlines()
        assert len(lines) == 2 + 6, lines
    finally:
        g._close(b)
