# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""OpenSubdiv's Metal evaluator is compiled ahead, so the first subdivide after an install keeps
nobody waiting (`intern/opensubdiv/internal/evaluator/eval_output_metal.mm`, #CompileAhead).

Measured 12-12 (`notes/sculpt-1212-subdiv-metal-cold.md`): with Metal's cache empty, as after an
install, the first evaluation that takes the Metal path (Multires at level 6 of the cube in
Sculpt Mode, about 101,000 points) took 761-785 ms on the main thread, OpenSubdiv's kernel being
compiled there; with the cache warm 21-30 ms. Now the evaluator is created on a utility thread a
moment after the app's first frame.

The test empties this bench copy's Metal cache for one launch (moved aside and put back after),
waits for the app's word that the evaluator is ready, and times the subdivide steps to level 6
with the depsgraph's evaluation (Multires is evaluated into the sculpt grids there)."""

import os
import re
import shutil
import subprocess
import time

import bench

STDERR = os.path.join(bench.APP_OUTPUT, "stderr.log")
READY = re.compile(r"SHARiT subdiv Metal: evaluator compiled ahead in (\d+) ms \((.*)\)")
# Level 6's step, subdivide and evaluation: warm 21-30 ms on a quiet Mac, cold 761-785 ms. A
# busy Mac may take several times the warm figure; the cold compile is far above this.
LEVEL6_WITHIN = 0.3

STEP = ("import time\n"
        "_w = bpy.context.window\n"
        "_a = max((a for a in _w.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)\n"
        "_r = [r for r in _a.regions if r.type == 'WINDOW'][0]\n"
        "_o = bpy.context.object\n"
        "with bpy.context.temp_override(window=_w, area=_a, region=_r, object=_o, active_object=_o):\n"
        "    _t = time.perf_counter()\n"
        "    bpy.ops.object.multires_subdivide(modifier='Multires', mode='CATMULL_CLARK')\n"
        "    bpy.context.evaluated_depsgraph_get().update()\n"
        "    _dt = time.perf_counter() - _t\n"
        "result = [_o.modifiers['Multires'].total_levels, _dt]\n")


def _cache():
    """This bench copy's Metal cache folder (the app's caches, by its bundle id)."""
    root = subprocess.run(["getconf", "DARWIN_USER_CACHE_DIR"], capture_output=True,
                          text=True).stdout.strip()
    suffix = "" if bench._N == "1" else ".bench" + bench._N
    return os.path.join(root, "com.y5n465vuqg.blender" + suffix)


def _ready():
    try:
        with open(STDERR, errors="replace") as f:
            m = READY.search(f.read())
    except OSError:
        return None
    return (int(m.group(1)), m.group(2)) if m else None


def test_the_first_subdivide_to_level_6_after_an_install_does_not_wait_for_a_compile(b):
    """A launch with Metal's cache empty: the app says the evaluator is ready within a minute,
    nobody having subdivided anything; then the cube's Multires subdivided step by step to level
    6 in Sculpt Mode, and level 6's step (the first to take the Metal path) is as quick as with a
    warm cache."""
    cache = _cache()
    kept = cache + ".kept"
    assert os.path.isdir(cache) and not os.path.exists(kept), (cache, os.path.exists(kept))
    b.reset()
    b.quit()
    os.rename(cache, kept)
    try:
        b.launch()
        b.reset()
        b.wait_until(lambda: _ready() is not None, timeout=60.0,
                     what="the app's word that OpenSubdiv's Metal evaluator is compiled ahead")
        print("compiled ahead:", _ready())
        assert _ready()[1] == "ready", _ready()
        b.py("_o = bpy.data.objects['Cube']\n"
             "bpy.context.view_layer.objects.active = _o\n"
             "_o.modifiers.new('Multires', 'MULTIRES')\n"
             "_w = bpy.context.window\n"
             "_a = max((a for a in _w.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)\n"
             "with bpy.context.temp_override(window=_w, area=_a, object=_o, active_object=_o):\n"
             "    bpy.ops.object.mode_set(mode='SCULPT')\n"
             "result = bpy.context.object.mode\n")
        steps = [b.py(STEP, timeout=120.0) for _ in range(6)]
        print("steps [level, s]:", [[lv, round(dt, 4)] for lv, dt in steps])
        assert steps[-1][0] == 6, steps
        assert steps[-1][1] < LEVEL6_WITHIN, "level 6 took %.3f s after a cold start" % steps[-1][1]
    finally:
        b.quit()
        shutil.rmtree(cache, ignore_errors=True)
        os.rename(kept, cache)
        b.launch()


test_the_first_subdivide_to_level_6_after_an_install_does_not_wait_for_a_compile.style = "CLASSIC"
