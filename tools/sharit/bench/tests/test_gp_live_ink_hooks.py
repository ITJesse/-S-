# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- live ink, the hooks (gp-1210-live-ink-hooks: H1 the Pencil's samples in
`GHOST_WindowIOS.mm`, H2/H3 Blender's frame handed over and done in `GHOST_ContextIOS.mm` and
`mtl_context.mm`, H4 the arm after each window's redraw in `wm_draw.cc`).

With `gp_live_ink` on, a real Pencil stroke on the bench drives the ink: the Pencil's deliveries
reach it, it is armed on the 2D Animation template, Blender's frames hand its pieces back, and the
layer is empty once the stroke is over. Its sample -> glass is measured against Blender's own
Pencil -> screen on the same stroke.

With it off (the default), nothing changes: the ink sees no delivery, and the same stroke drawn
with the ink off and on gives the same points (positions, radii, opacities) and the same settled
picture, row by row."""

import math
import os
import re
import time

import test_gpencil_strokes as g

NOTE = os.path.expanduser("~/Developer/sharit_parallel/notes/gp-wetink-hooks-1210.txt")

POINTS = g.AREA + r'''
_o = bpy.context.object
result = []
for _layer in _o.data.layers:
    _frame = _layer.current_frame()
    if _frame is None:
        continue
    for _st in _frame.drawing.strokes:
        result.append([[tuple(round(c, 6) for c in _p.position), round(_p.radius, 6),
                        round(_p.opacity, 6)] for _p in _st.points])
'''


def _ink(b, cmd, arg=""):
    return b.py("import _sharit_frame\nresult = _sharit_frame.gp_live_ink(%r, %r)\n" % (cmd, arg))


def _num(text, name):
    m = re.search(re.escape(name) + r" p50 ([0-9.]+)", text or "")
    return float(m.group(1)) if m else None


def _count(text, name):
    m = re.search(r"\b" + re.escape(name) + r" (-?\d+)", text or "")
    return int(m.group(1)) if m else None


def _note(what, text):
    with open(NOTE, "a") as f:
        f.write("%s %s:\n%s\n\n" % (time.strftime("%m-%d %H:%M"), what, text))


def _path(b):
    return [b.view3d_point(0.3, 0.4), b.view3d_point(0.65, 0.45),
            b.view3d_point(0.35, 0.6), b.view3d_point(0.65, 0.65)]


def _stroke(b, ms=1500):
    """The same stroke, with Blender's own probe around it; the probe's text."""
    b.py("import _sharit_frame\n_sharit_frame.latency(True)\n")
    try:
        b.pencil_path(_path(b), ms=ms, pressure=0.7)
        time.sleep(0.8)
    finally:
        text = b.py("import _sharit_frame\nresult = _sharit_frame.latency(False)\n")
    return text


def _settled(b, name):
    time.sleep(1.5)
    w, h, rows, bpp, bpc = b.picture(name)
    return w, h, [bytes(r) for r in rows]


def _counters(b, reset=True):
    return b.py("import _sharit_frame\nresult = _sharit_frame.gp_counters(%r, reset=%r)\n"
                % ("gp_live_ink.", reset))


def test_live_ink_follows_a_real_pencil_stroke(b):
    g._open(b)
    try:
        assert _ink(b, "switch", "1") == "gp_live_ink on"
        _ink(b, "stats_reset")
        _counters(b)
        blender = _stroke(b)
        arm = _counters(b)
        stats = _ink(b, "stats")
        after = _ink(b, "snapshot", "")
        points = b.py(POINTS)
        _note("a real Pencil stroke, ink on: Blender's probe", blender)
        _note("a real Pencil stroke, ink on: the ink", stats)
        # What the arm costs the main thread per redraw, mid-stroke included (gp-present's review).
        arms = int(arm.get("gp_live_ink.arms", 0))
        _note("a real Pencil stroke: arm (find_place + compute_style) main thread",
              "%d arms, %.1f us each" % (arms, int(arm.get("gp_live_ink.arm_us", 0)) / max(1, arms)))
        assert arms > 0, arm
        assert _count(stats, "deliveries") > 10, "the Pencil's samples did not reach the ink: %r" % stats
        assert _count(stats, "armed") == 1, "not armed on the template: %r" % stats
        assert _count(stats, "presented") > 0, stats
        assert _count(stats, "withdrawn") == 0, "the ink withdrew (no hand-back?): %r" % stats
        assert _count(after, "covered") == 0, "ink left on the layer after the stroke: %r" % after
        assert len(points) == 1, "one stroke drawn, %d in the drawing" % len(points)
        ink = _num(stats, "sample_to_ink_glass")
        own = _num(blender, "pencil->screen")
        _note("a real Pencil stroke: sample -> glass p50, ink against Blender", "%s %s" % (ink, own))
        # The layer's 2 drawables: every nextDrawable wait over 1 ms is reported (the gp master,
        # 12-10); the milestone test holds the limit.
        waits = re.search(r"next_drawable_wait .*", stats)
        _note("a real Pencil stroke: nextDrawable waits (over 1 ms: %s)" % _count(stats, "over_1ms"),
              waits.group(0) if waits else stats)
        assert ink is not None and own is not None and ink < own, (ink, own)
    finally:
        _ink(b, "clear")
        _ink(b, "switch", "-1")
        g._close(b)


def _spread(a, b_):
    """How far two drawings of one stroke are apart: point count difference, and the largest
    position difference of the points they share."""
    pa, pb = a[0], b_[0]
    worst = max((max(abs(x - y) for x, y in zip(p[0], q[0])) for p, q in zip(pa, pb)), default=0.0)
    return abs(len(pa) - len(pb)), worst


def test_live_ink_off_changes_nothing(b):
    """The same stroke with the ink off, off again and on. The bench's Pencil is a timer, so two
    drawings of one path can differ a little by themselves: the ink on must stay within what two
    drawings with it off differ by (identical, when those two are)."""
    runs = []
    try:
        for name, on in (("off", False), ("off again", False), ("on", True)):
            g._open(b)
            _ink(b, "switch", "1" if on else "0")
            _ink(b, "stats_reset")
            b.pencil_path(_path(b), ms=1500, pressure=0.7)
            time.sleep(0.8)
            runs.append((name, b.py(POINTS), _ink(b, "stats"),
                         _settled(b, "gp_live_ink_" + name.replace(" ", "_"))))
            _ink(b, "clear")
            _ink(b, "switch", "-1")
            g._close(b)
    finally:
        _ink(b, "switch", "-1")
    (_, off, off_stats, off_pic), (_, off2, _, off2_pic), (_, on, on_stats, on_pic) = runs
    assert _count(off_stats, "deliveries") == 0, "the ink saw the Pencil while off: %r" % off_stats
    assert _count(off_stats, "renders") == 0, off_stats
    assert _count(on_stats, "deliveries") > 0, on_stats
    assert len(off) == len(off2) == len(on) == 1, (len(off), len(off2), len(on))
    base = _spread(off, off2)
    with_ink = _spread(off, on)
    _note("off against off again, off against on (point count, largest position difference)",
          "%r %r" % (base, with_ink))
    if base == (0, 0.0):
        assert off == on, "the stroke differs with the ink on: %r" % (with_ink,)
        # The settled picture: the same, except where two pictures with the ink off differ by
        # themselves too (12-10: the top bar's live parts, rows 5-185, x 1216-2711), and by more
        # than the bar's own +-1 shimmer beside them (12-10 19:2x: 26 bytes, all +-1, rows 6-187).
        # Ink left on the screen would be dark on the canvas, far over 2.
        assert off_pic[:2] == on_pic[:2] == off2_pic[:2], (off_pic[:2], on_pic[:2], off2_pic[:2])
        extra = 0
        for r0, r1, r2 in zip(off_pic[2], on_pic[2], off2_pic[2]):
            if r0 != r1:
                extra += sum(1 for i in range(len(r0))
                             if abs(r0[i] - r1[i]) > 2 and r0[i] == r2[i])
        assert extra == 0, "%d bytes of the settled picture differ (by more than 2) only with the ink on" % extra
    else:
        assert with_ink[0] <= base[0] + 1 and with_ink[1] <= base[1] * 1.5 + 1e-4, (base, with_ink)


# The 3D view split in two side by side, the right half another editor (a second 3D view would be
# refused: the ink takes one 3D view only).
# (-=S=- editors, 12-15: Blender's split is left out of Touch; the bench's own door lets this
# set-up through, `sharit_dev_bench.mm`.)
SPLIT = g.AREA + r'''
import ctypes
ctypes.CDLL(None).SHARIT_benchTouchLeftOut(1)
try:
    with bpy.context.temp_override(window=_w, area=_a, region=_r):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=%f)
finally:
    ctypes.CDLL(None).SHARIT_benchTouchLeftOut(0)
_new = [a for a in _w.screen.areas if a.type == 'VIEW_3D' and a != _a]
for _n in _new:
    _n.ui_type = 'PROPERTIES'
result = len(_new)
'''

# Every point of the drawn strokes in the window's px, y up (Blender's region px plus the region's
# place), as Blender projects them for its own drawing.
POINTS_PX = g.AREA + r'''
from bpy_extras.view3d_utils import location_3d_to_region_2d as _to2d
_o = bpy.context.object
result = []
for _layer in _o.data.layers:
    _frame = _layer.current_frame()
    if _frame is None:
        continue
    for _st in _frame.drawing.strokes:
        for _p in _st.points:
            _co = _to2d(_r, _rv, _o.matrix_world @ _p.position)
            if _co is not None:
                result.append([_co.x + _r.x, _co.y + _r.y])
'''


def _floats(text, name, n):
    m = re.search(re.escape(name) + r"((?: -?[0-9.]+){%d})" % n, text or "")
    return [float(v) for v in m.group(1).split()] if m else None


def _check_layout(b, what):
    """Armed on this layout; the layer covers exactly the arm's clip (whole px), its view sits
    there on the screen, a real stroke runs without withdrawing, and every point of Blender's
    line is where the ink draws that point."""
    armed = _ink(b, "arm")
    assert armed.startswith("armed"), "%s: refused: %r" % (what, armed)
    clip = _floats(armed, "clip", 4)
    window_h = int(_floats(armed, "window_height", 1)[0])
    _ink(b, "stats_reset")
    b.pencil_path(_path(b), ms=1500, pressure=0.7)
    time.sleep(0.8)
    stats = _ink(b, "stats")
    after = _ink(b, "snapshot", "")
    _note("%s: arm, stats" % what, armed + "\n" + stats)
    assert _count(stats, "deliveries") > 10 and _count(stats, "presented") > 0, stats
    assert _count(stats, "withdrawn") == 0, "%s: the ink withdrew: %r" % (what, stats)
    assert _count(after, "covered") == 0, after
    m = re.search(r"layer (\d+)x(\d+) px at (\d+) (\d+) window (\d+)x(\d+) scale ([0-9.]+) "
                  r"drawables_mb ([0-9.]+)", stats)
    lw, lh, lx, ly, ww, wh = (int(m.group(i)) for i in range(1, 7))
    scale = float(m.group(7))
    # The layer is the clip in whole px (window y up -> the layer's y down), not the window.
    # (The clip can end a px past the window: Blender's region rect is inclusive.)
    x0, x1 = max(0, math.floor(clip[0])), min(ww, math.ceil(clip[2]))
    y0, y1 = max(0, math.floor(window_h - clip[3])), min(wh, math.ceil(window_h - clip[1]))
    assert (lx, lw, ly, lh) == (x0, x1 - x0, y0, y1 - y0), (clip, m.group(0))
    assert lw * lh < ww * wh, "the layer is as big as the window: %s" % m.group(0)
    points = b.py(POINTS_PX)
    assert points, "no stroke drawn"
    for x, y in points[:: max(1, len(points) // 12)]:
        if not (clip[0] + 6 < x < clip[2] - 6 and clip[1] + 6 < y < clip[3] - 6):
            continue  # (The clip cuts a dot at its edge.)
        dot = _ink(b, "dot", "%f %f" % (x, y))
        got = _floats(dot, "dot", 2)
        assert got and abs(got[0] - x) < 0.25 and abs(got[1] - y) < 0.25, (what, x, y, dot)
        frame = _floats(dot, "frame_pt", 4)
        base = _floats(dot, "window_frame_pt", 2)
        # On the screen the layer starts where its px start in the window.
        assert abs(frame[0] - (base[0] + lx / scale)) < 0.01, dot
        assert abs(frame[1] - (base[1] + ly / scale)) < 0.01, dot
        assert abs(frame[2] - lw / scale) < 0.01 and abs(frame[3] - lh / scale) < 0.01, dot
    return float(m.group(8))


def test_live_ink_layer_follows_the_3d_view(b):
    """The layer is the 3D view's clip, not the window: on the template as it opens and with the
    3D view split and resized, the layer moves with it and the ink still lands on Blender's line."""
    g._open(b)
    try:
        assert _ink(b, "switch", "1") == "gp_live_ink on"
        whole = _check_layout(b, "the template")
        assert b.py(SPLIT % 0.55) == 1
        time.sleep(1.0)
        b.views(refresh=True)
        split = _check_layout(b, "the 3D view split")
        _note("drawables_mb: template, split", "%s %s" % (whole, split))
    finally:
        _ink(b, "clear")
        _ink(b, "switch", "-1")
        g._close(b)
