#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The Grease Pencil scoreboard's runner (the gp rebuild, 12-10).

  gp_scoreboard.py run <who> <label> [--switches gp_a=1,gp_b=0] [--repeats 3] [-k <substring>]
                     [--max-load 20]
      Runs `tests/test_gpencil_speed.py` on bench copy $SHARIT_BENCH_COPY (3 when unset) through
      `bench_test.sh <who>`; the numbers go to `notes/gp-scoreboard/<label>.json`. The run waits
      in the copy's bench queue (FIFO) holding nothing; at the bench each case takes a quiet ticket
      itself (`gp_steps.quiet_hold`: `sharit_bench/quiet.sh -t 10`, no new builds, no xcodebuild,
      1-min load <= 20) and gives it back on every way out. No quiet turn within 10 min, or a
      load above --max-load (default 20, the 12-11 load rule; 0 turns both off) while measuring:
      the case fails as "load_high" and this exits 3 (queue again). The load is written beside
      the numbers.
  gp_scoreboard.py show <label>
      One line a case (medians of its strokes).
  gp_scoreboard.py compare <before> <after>
      Each case's headline numbers before -> after.
"""

import json
import os
import subprocess
import sys
import time

BOARD = os.path.expanduser("~/Developer/sharit_parallel/notes/gp-scoreboard")
BENCH = os.path.expanduser("~/Developer/sharit_bench/bench_test.sh")
QUIET = os.path.expanduser("~/Developer/sharit_bench/quiet.sh")

# (key, short name, unit)
COLUMNS = (("pencil_newest_ms.p50", "M1 p50", "ms"), ("pencil_newest_ms.p95", "M1 p95", "ms"),
           ("first_ink_ms.p50", "M2 ink", "ms"), ("tip_lag_pt.p50", "M3 lag p50", "pt"),
           ("tip_lag_pt.p95", "M3 lag p95", "pt"), ("fps", "M4 fps", ""),
           ("frame_gap_ms.p95", "M4 gap p95", "ms"), ("us.stroke.extended.p50", "M5 step", "us"),
           ("us.depsgraph.object_eval_grease_pencil.p50", "eval", "us"),
           ("us.region.VIEW_3D.WINDOW.p50", "3D draw", "us"), ("gpu_ms_per_frame", "GPU/frame", "ms"),
           ("lift_ms.p50", "M7 lift", "ms"), ("touch_refreshes", "refreshes", ""),
           ("touch_refresh_ms", "refresh", "ms"))


def load(label):
    with open(os.path.join(BOARD, label + ".json")) as f:
        return json.load(f)


def fmt(v):
    if v is None:
        return "-"
    return ("%.0f" % v) if abs(v) >= 100 else ("%.1f" % v)


def show(label):
    data = load(label)
    for case in sorted(data.get("cases", {})):
        m = data["cases"][case]["medians"]
        sw = data["cases"][case].get("switches") or {}
        ld = data["cases"][case].get("load") or {}
        print("%s %-12s %s  load %s%s" % (label, case, " ".join(
            "%s %s%s" % (short, fmt(m.get(key)), unit) for key, short, unit in COLUMNS),
            "%s->%s" % (ld["before"][0], ld["after"][0]) if ld else "-",
            ("  switches " + ",".join("%s=%d" % (k, v) for k, v in sorted(sw.items()))) if sw else ""))


def compare(before, after):
    a, c = load(before), load(after)
    for case in sorted(set(a.get("cases", {})) & set(c.get("cases", {}))):
        ma, mc = a["cases"][case]["medians"], c["cases"][case]["medians"]
        print("%s -> %s %-12s %s" % (before, after, case, " ".join(
            "%s %s->%s%s" % (short, fmt(ma.get(key)), fmt(mc.get(key)), unit)
            for key, short, unit in COLUMNS)))


def run(who, label, args):
    env = dict(os.environ, SHARIT_GP_LABEL=label,
               SHARIT_BENCH_COPY=os.environ.get("SHARIT_BENCH_COPY") or "3", SHARIT_GP_MAX_LOAD="20")
    k = "test_gpencil_speed"
    rest = []
    i = 0
    while i < len(args):
        if args[i] == "--switches":
            env["SHARIT_GP_SWITCHES"] = args[i + 1]
            i += 2
        elif args[i] == "--repeats":
            env["SHARIT_GP_REPEATS"] = args[i + 1]
            i += 2
        elif args[i] == "--max-load":
            env["SHARIT_GP_MAX_LOAD"] = "" if float(args[i + 1]) <= 0 else args[i + 1]
            i += 2
        elif args[i] == "-k":
            k = args[i + 1]
            i += 2
        else:
            rest.append(args[i])
            i += 1
    clone = os.path.expanduser("~/Developer/sharit_parallel/clones/" + who)
    bench = ["zsh", BENCH, who, "-k", k] + rest
    if env.get("SHARIT_GP_MAX_LOAD"):
        # The run waits in the copy's bench queue holding nothing; at the bench, each case takes a
        # quiet ticket itself (`gp_steps.quiet_hold`, 10 min at most) and gives it back when done.
        env["SHARIT_GP_QUIET"] = "1"
    proc = subprocess.Popen(bench, cwd=clone, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    load_high = False
    for line in proc.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        load_high = load_high or "load_high" in line
    code = proc.wait()
    if load_high:
        print("gp_scoreboard: load_high (no quiet turn within 10 min, or the load rose); "
              "these numbers don't count, queue again")
        code = 3
    elif code == 3:
        print("gp_scoreboard: the bench gave no turn (exit 3); queue again")
    if os.path.exists(os.path.join(BOARD, label + ".json")):
        show(label)
    return code


def main(argv):
    if len(argv) >= 3 and argv[0] == "run":
        return run(argv[1], argv[2], argv[3:])
    if len(argv) == 2 and argv[0] == "show":
        show(argv[1])
        return 0
    if len(argv) == 3 and argv[0] == "compare":
        compare(argv[1], argv[2])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
