# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""While the view moves on a dense mesh in Sculpt Mode, the coarser levels of detail start at edges
under 1.8 pixels (plan decision 39, the user, 12-06: "for this lets always go with faster!"; the
iPad's orbit 1.80 ms a frame against 2.64 at the old 0.6). The frame after the view stops is full
detail, as before. `dense_lod_narrow_` "on" is the control: the old 0.6.

Judged by the app's own picture of its window, cells of 3 x 3 pixels as `test_sculpt_wires.py`
does, on the dense ball (1,572,864 faces) seen from 7 units (edges about a pixel): the settled picture at 1.8 is the
settled picture at 0.6 and Blender's own (`sharit_sculpt_engine_off_` "on": Workbench); a moving
picture (the view turned a hundredth of a degree every frame by a timer, so every frame is a moved
one) is measured against Blender's settled picture at 1.8 and at 0.6. The numbers go to
`notes/sculpt-coarse-while-moving-1212.txt`."""

import os
import time

import sculpt_steps as s
import test_sculpt as ts
import test_sculpt_wires as w

NOTE = os.path.expanduser("~/Developer/sharit_parallel/notes/sculpt-coarse-while-moving-1212.txt")

# A timer that turns the view a hundredth of a degree every 16 ms for `seconds` (persistent, so
# it outlives the script's own call).
SPIN = w.AREA + r'''
import math
from mathutils import Quaternion
_rv = [r for r in _a.regions if r.type == 'WINDOW'][0].data
_end = __import__('time').time() + %f
def _sharit_spin():
    import time as _t
    _rv.view_rotation = Quaternion((0, 0, 1), math.radians(0.01)) @ _rv.view_rotation
    return 0.016 if _t.time() < _end else None
bpy.app.timers.register(_sharit_spin, first_interval=0.0, persistent=True)
result = 1
'''


def _switch(b, name, on):
    path = os.path.join(b.docs, "%s%d" % (name, int(time.time() * 1000)))
    b._write(path, "on" if on else "off")
    time.sleep(2.6)  # The switches are read again within about 2.5 s.


def _settled(b, tag):
    w._frame(b)
    time.sleep(0.5)
    w._frame(b)
    return b.picture("coarse_%s_settled" % tag)


def _moving(b, tag):
    b.py(SPIN % 3.0)
    time.sleep(1.2)
    pic = b.picture("coarse_%s_moving" % tag)
    time.sleep(2.2)  # (The timer ends; the view settles.)
    return pic


def _share(p, q, box):
    x0, y0, x1, y1 = box
    cells = {c for c in w._cells(p, q) if x0 <= c[0] <= x1 and y0 <= c[1] <= y1}
    area = (x1 - x0 + 1) * (y1 - y0 + 1)
    return len(cells), len(cells) / float(area)


def _ball(b):
    # From 7 units its edges are about a pixel, where 0.6 and 1.8 pick different levels (from 40,
    # as `test_sculpt.py`'s moved-view test, every node is at the coarsest level under either).
    s.run(b, ts.DENSE + s.FRONT_VIEW % 7.0 + s.UNDO_STEP % "the dense ball", timeout=180.0)
    s.sculpt_mode(b)
    b.py("bpy.context.tool_settings.sculpt.show_brush = False\n")
    assert s.sculpted_faces(b) == 6 * 4 ** 9


def _moved_triangles(b, narrow):
    """Triangles of the first moved frame drawn with levels of detail, in a freshly launched app
    (the level of detail's log writes one call in 120, counted for the app's whole life: only an
    app's first count is sure to be written)."""
    b.reset()
    b.quit()
    b.launch()
    b.reset()
    _ball(b)
    _switch(b, "dense_lod_narrow_", narrow)
    d = s.moved_view(b, turns=6)["drawn"]
    assert d is not None, "no frame drawn with levels of detail (narrow=%r)" % narrow
    return d["full"][1] + d["L1"][1] + d["L2"][1] + d["L3"][1]


def _coarse_while_moving_settled_as_blenders(b, style):
    """The dense ball: a moved frame at 1.8 draws fewer triangles than at 0.6 (the control, each
    counted in a freshly launched app); the settled picture at 1.8 is the one at 0.6 (at most 0.5% of the mesh's cells differ) and Blender's
    (at most 2%); moving pictures measured against Blender's settled one."""
    tris = {}
    try:
        for narrow in (False, True):
            tris[narrow] = _moved_triangles(b, narrow)
    finally:
        _switch(b, "dense_lod_narrow_", False)
    b.reset()
    _ball(b)
    try:
        default_settled = _settled(b, style + "_1_8")
        default_moving = _moving(b, style + "_1_8")
        _switch(b, "dense_lod_narrow_", True)
        narrow_settled = _settled(b, style + "_0_6")
        narrow_moving = _moving(b, style + "_0_6")
        _switch(b, "dense_lod_narrow_", False)
        _switch(b, "sharit_sculpt_engine_off_", True)
        blender_settled = _settled(b, style + "_blender")
        blender_moving = _moving(b, style + "_blender")
    finally:
        _switch(b, "dense_lod_narrow_", False)
        _switch(b, "sharit_sculpt_engine_off_", False)
        b.py("bpy.context.tool_settings.sculpt.show_brush = True\n")
    # The middle half of the window each way, where the ball is (cells).
    wd, ht = blender_settled[0], blender_settled[1]
    box = (wd // 3 // 4, ht // 3 // 4, wd // 3 * 3 // 4, ht // 3 * 3 // 4)
    rows = {
        "settled 1.8 vs 0.6": _share(default_settled, narrow_settled, box),
        "settled 1.8 vs Blender": _share(default_settled, blender_settled, box),
        "moving 1.8 vs Blender settled": _share(default_moving, blender_settled, box),
        "moving 0.6 vs Blender settled": _share(narrow_moving, blender_settled, box),
        "Blender moving vs Blender settled": _share(blender_moving, blender_settled, box),
    }
    line = "%s %s: moved-frame triangles 1.8 %d, 0.6 %d; %s" % (
        time.strftime("%m-%d %H:%M"), style, tris[False], tris[True],
        "; ".join("%s %d cells %.2f%%" % (k, v[0], v[1] * 100.0) for k, v in rows.items()))
    with open(NOTE, "a") as f:
        f.write(line + "\n")
    print(line)
    assert tris[False] < tris[True], "1.8 drew no fewer triangles than 0.6: " + line
    assert rows["settled 1.8 vs 0.6"][1] <= 0.005, line
    assert rows["settled 1.8 vs Blender"][1] <= 0.02, line


def test_coarse_while_moving_orbit_times(b):
    """The numbers: still and orbit on the dense ball at 1.8 and at 0.6 (the control). (Timing: run
    it under `quiet.sh`.)"""
    _ball(b)
    out = {}
    try:
        for narrow in (False, True):
            _switch(b, "dense_lod_narrow_", narrow)
            out["0.6" if narrow else "1.8"] = s.frame_times(b)
    finally:
        _switch(b, "dense_lod_narrow_", False)
        b.py("bpy.context.tool_settings.sculpt.show_brush = True\n")
    line = "%s orbit, dense ball: %r" % (time.strftime("%m-%d %H:%M"), out)
    with open(NOTE, "a") as f:
        f.write(line + "\n")
    print(line)
    assert out["1.8"]["orbit"]["paths"].get("sharit") == out["1.8"]["orbit"]["frames"], out


def _register():
    for style, tag in s.STYLES:
        def test(b, _tag=tag):
            _coarse_while_moving_settled_as_blenders(b, _tag)
        test.style = style
        test.__doc__ = _coarse_while_moving_settled_as_blenders.__doc__
        test.__name__ = "test_coarse_while_moving_settled_as_blenders_%s" % tag
        globals()[test.__name__] = test


_register()
test_coarse_while_moving_orbit_times.style = s.SHARIT
