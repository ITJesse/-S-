# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- live ink (Grease Pencil): the newest piece of a stroke drawn by -=S=- in its own Metal
layer above the 3D view, the moment the Pencil's samples arrive, and given back to Blender's own
drawing as each of Blender's frames that holds it is ready (`intern/ghost/intern/GHOST_LiveInkIOS.mm`,
`editors/grease_pencil/intern/sharit_gp_live_ink.cc`, `notes/gp-wetink-design-1210.md`).

Switch `gp_live_ink`, OFF by default: it briefly draws the tip differently from Blender.

Step 1 (the layer alone): `_sharit_frame.gp_live_ink("replay", ...)` feeds a figure of eight of
240 Hz samples, delivered at each display refresh as UIKit delivers coalesced touches, with a
stand-in for Blender that hands each piece back `latency` ms after its samples. The milestone's
numbers: sample -> ink on the glass (the ink drawable's `presentedTime` minus the newest sample it
drew) and its present split, the main thread's cost per delivery, the ink's GPU time per frame,
against Blender's own Pencil -> screen measured in the same run.

Step 2 (Blender's side): `gp_live_ink("arm")` arms the ink from the window as the redraw hook will,
through Blender's own functions; the 2D Animation template must be armed, the cases the ink can't
match must be refused, and the radius it draws at must be the one Grease Pencil draws the stored
radius at."""

import os
import re
import time

import test_gpencil_strokes as g

NOTE = os.path.expanduser("~/Developer/sharit_parallel/notes/gp-wetink-milestone1-1210.txt")


def _ink(b, cmd, arg=""):
    return b.py("import _sharit_frame\nresult = _sharit_frame.gp_live_ink(%r, %r)\n" % (cmd, arg))


def _num(text, name, which="p50"):
    m = re.search(re.escape(name) + r" p50 ([0-9.]+) p95 ([0-9.]+) max ([0-9.]+) \w+ n (\d+)", text)
    if not m:
        return None
    return {"p50": float(m.group(1)), "p95": float(m.group(2)), "max": float(m.group(3)),
            "n": int(m.group(4))}[which]


def _count(text, name):
    m = re.search(r"\b" + re.escape(name) + r" (-?\d+)", text)
    return int(m.group(1)) if m else None


def _note(what, text):
    with open(NOTE, "a") as f:
        f.write("%s %s:\n%s\n\n" % (time.strftime("%m-%d %H:%M"), what, text))


def _replay(b, seconds, latency_ms):
    _ink(b, "stats_reset")
    started = _ink(b, "replay", "%g %g" % (seconds, latency_ms))
    assert started.startswith("replay"), started
    # Half way: the layer holds a piece of the stroke.
    time.sleep(seconds * 0.5)
    mid = _ink(b, "snapshot", "")
    b.wait_until(lambda: "replay_done 1" in _ink(b, "stats"), timeout=seconds + 10.0,
                 what="the replay's end")
    time.sleep(0.5)
    return mid, _ink(b, "stats")


def test_live_ink_is_off_by_default(b):
    assert _ink(b, "switch", "-1") == "gp_live_ink off"
    assert _ink(b, "replay", "1 45").startswith("error: gp_live_ink is off")


def _blender_stroke(b, k):
    """Blender's own Pencil -> screen in this run (`_sharit_frame.latency()`): the bench Pencil's
    1,200 pt stroke in 3 s on the empty template, as gp-present measures it."""
    path = [b.view3d_point(0.3, 0.35 + 0.02 * k), b.view3d_point(0.65, 0.4 + 0.02 * k),
            b.view3d_point(0.35, 0.6 + 0.02 * k), b.view3d_point(0.65, 0.65 + 0.02 * k)]
    b.py("import _sharit_frame\n_sharit_frame.latency(True)\n")
    try:
        b.pencil_path(path, ms=3000, pressure=0.7)
        time.sleep(0.5)
    finally:
        text = b.py("import _sharit_frame\nresult = _sharit_frame.latency(False)\n")
    return text


def _row(text, names):
    return " ".join("%s %s/%s" % (label, _num(text, name), _num(text, name, "p95"))
                    for label, name in names)


# Main's probe has "handed over->screen"; the GPU split comes with gp-present's work.
BLENDER = (("pencil->screen", "pencil->screen"), ("handed->screen", "handed over->screen"),
           ("handed->gpu", "handed over->gpu done"), ("gpu->screen", "gpu done->screen"))
INK = (("sample->glass", "sample_to_ink_glass"), ("handed->gpu", "handed_over_to_gpu_done"),
       ("gpu->glass", "gpu_done_to_glass"))


def _milestone(b):
    """Like with like, in one run: Blender's own Pencil -> screen (the real stroke, the probe), then
    the ink's replay with each pacing. Each with the present
    split (handed over -> GPU done, GPU done -> on the glass): on the Mac bench the time after the
    GPU is done is the compositor's floor, which the iPad doesn't have. Checks what is not a
    time; gives back (Blender's numbers, the replays' statistics, the summary's lines)."""
    g._open(b)
    try:
        blender = _blender_stroke(b, 0)
        _note("Blender, main's present path", blender)
        g._close(b)
        g._open(b)
        assert _ink(b, "switch", "1") == "gp_live_ink on"
        assert _ink(b, "test_style", "0.1 0.1 0.1 1 6 1") == "test style set"
        results = {}
        # The pacings (`GHOST_LiveInkIOS.mm`): at most one drawable in flight (the default) and
        # unpaced. The display-link pacings and the layer's format and host were measured 12-10
        # (link 51-60 ms, f16 and sibling no change; notes/gp-wetink-milestone1-1210.txt) and are
        # left to the iPad's probe (notes/gp-wetink-ipad-probe-1210.py): switching them back and
        # forth in one app run can leave the layer unshown for the next replay, every frame
        # dropped (the "f16 child" replay: 12-10 18:38 to 19:06 four times, 12-11 17:23 in run
        # 62). That is the A/B commands' path only; the default never switches.
        assert "pacing held" in _ink(b, "stats"), "the default pacing is not held"
        pacings = ["held", "free"]
        runs = [(pacings[0], "8 child", "fast", 1.0)]
        runs += [(pacing, "8 child", "3 s", 3.0) for pacing in pacings]
        for pacing, layer, name, seconds in runs:
            assert _ink(b, "layer", layer).startswith("layer " + layer), layer
            assert _ink(b, "pacing", pacing) == "pacing " + pacing.split()[0], pacing
            name = "%s, layer %s" % (name, layer)
            mid, stats = _replay(b, seconds, 45.0)
            results[(pacing, name)] = stats
            _note("ink replay %s, pacing %s (%.0f s path, stand-in latency 45 ms), mid-stroke %s"
                  % (name, pacing, seconds, mid), stats)
            assert _count(mid, "covered") > 0, "nothing drawn mid-stroke: %r" % (mid,)
            assert _count(stats, "presented") > 0, stats
            assert _num(stats, "sample_to_ink_glass") is not None, stats
            # The stroke is over: the layer is empty.
            after = _ink(b, "snapshot", "")
            assert _count(after, "covered") == 0, after
        # Drawables: "held" has at most 1 waiting while 1 is shown, so the layer has 2 (36 MB
        # where 3 took 54); the same run with 3 shows whether 2 costs any latency.
        assert _ink(b, "pacing", "held") == "pacing held"
        assert _ink(b, "layer", "8 child").startswith("layer 8 child")
        assert _ink(b, "drawables", "3") == "drawables 3"
        mid, stats = _replay(b, 3.0, 45.0)
        results[("held", "3 s, layer 8 child, 3 drawables")] = stats
        _note("ink replay 3 s, pacing held, 3 drawables, mid-stroke %s" % (mid,), stats)
        assert _ink(b, "drawables", "2") == "drawables 2"
        summary = ["Blender: " + _row(blender, BLENDER)]
        summary += ["ink %s %s: %s" % (pacing, name, _row(stats, INK))
                    for (pacing, name), stats in results.items()]
        _note("milestone 1 summary (p50/p95 ms)", "\n".join(summary))
        best = results[("held", "3 s, layer 8 child")]
        three = results[("held", "3 s, layer 8 child, 3 drawables")]
        summary.append("held next_drawable_wait over 1 ms: 2 drawables %s, 3 drawables %s" % (
            _count(best, "over_1ms"), _count(three, "over_1ms")))
        _note("milestone 1 drawables (p50/p95 ms)", "\n".join(summary[-1:]))
        return blender, results, summary
    finally:
        _ink(b, "clear")
        _ink(b, "layer", "8 child")
        _ink(b, "drawables", "2")
        _ink(b, "pacing", "held")
        _ink(b, "switch", "-1")
        g._close(b)


def milestone_speed_checks(blender, results, summary):
    """The milestone's checks that are TIMES. Not part of the gating test (12-12: under the
    bench's load, 2 drawables against 3 came out 4.5 and 10 ms apart where 4 are allowed): they
    are run on a quiet Mac only (`quiet.sh`, the held-back `live_ink_milestone_speeds`) and by the
    iPad's probe, and must pass there before `gp_live_ink` is ever turned on."""
    best = results[("held", "3 s, layer 8 child")]
    three = results[("held", "3 s, layer 8 child, 3 drawables")]
    # 2 drawables must not wait in nextDrawable more than 3 do (a couple over 1 ms come from
    # the bench's load either way: 12-10 18:35, 2 against 1, max 1.3 ms), nor cost latency.
    assert (_count(best, "over_1ms") or 0) <= (_count(three, "over_1ms") or 0) + 2, best
    assert _num(best, "next_drawable_wait", "p95") < 1000.0, best
    # (Within 4 ms: the bench's run-to-run spread; 12-10 18:35 and 19:01 gave 2 drawables
    # -4.2 and +2.3 ms against 3.)
    assert _num(best, "sample_to_ink_glass") <= _num(three, "sample_to_ink_glass") + 4.0, (
        summary, best, three)
    assert _num(best, "main_cpu_per_delivery") < 500.0, best
    # The default pacing must put the ink on the glass sooner than Blender's own best path in
    # the same run.
    assert _num(best, "sample_to_ink_glass") < _num(blender, "pencil->screen"), (summary, best)


def test_live_ink_replay_milestone(b):
    """The ink's replay (the layer alone) with the held and the free pacing, and with 2 and 3
    drawables, beside Blender's own stroke in the same run. Gating: what is not a time. Every
    replay draws mid-stroke, presents frames (none of them all dropped), measures its sample ->
    glass time, and leaves the layer empty; the numbers go to the note. The speed comparisons
    are #milestone_speed_checks: a quiet Mac only."""
    _milestone(b)


ARM_STATE = g.AREA + r'''
_o = bpy.context.object
result = [_o.data.layers.active.name, [l.name for l in _o.data.layers],
          bpy.context.tool_settings.gpencil_paint.brush.name]
'''


def test_live_ink_arms_on_the_2d_animation_template(b):
    g._open(b)
    try:
        assert _ink(b, "switch", "1") == "gp_live_ink on"
        state = b.py(ARM_STATE)
        armed = _ink(b, "arm")
        _note("arm on the 2D Animation template (active layer, layers bottom to top, brush %r)"
              % (state,), armed)
        assert armed.startswith("armed"), "the template is refused: %r (%r)" % (armed, state)
        values = [float(v) for v in re.search(r"color ([-0-9. ]+) radius", armed).group(1).split()]
        assert all(0.0 <= v <= 1.0 for v in values), armed
    finally:
        _ink(b, "switch", "-1")
        g._close(b)


# The material the brush draws with (BKE_grease_pencil_object_material_from_brush_get).
BRUSH_MATERIAL = ("_s = bpy.context.tool_settings.gpencil_paint.brush.gpencil_settings\n"
                  "_m = (_s.material if _s.use_material_pin and _s.material else\n"
                  "      bpy.context.object.active_material).grease_pencil\n")

# Each case the ink can't match, set up through Blender's own properties; each must be refused.
REFUSALS = [
    ("layer opacity", "bpy.context.object.data.layers.active.opacity = 0.5\n",
     "bpy.context.object.data.layers.active.opacity = 1.0\n"),
    ("layer blend mode", "bpy.context.object.data.layers.active.blend_mode = 'ADD'\n",
     "bpy.context.object.data.layers.active.blend_mode = 'REGULAR'\n"),
    ("flat caps",
     "bpy.context.tool_settings.gpencil_paint.brush.gpencil_settings.caps_type = 'FLAT'\n",
     "bpy.context.tool_settings.gpencil_paint.brush.gpencil_settings.caps_type = 'ROUND'\n"),
    ("material", BRUSH_MATERIAL + "_m.mode = 'DOTS'\n", BRUSH_MATERIAL + "_m.mode = 'LINE'\n"),
    ("modifier", "bpy.context.object.modifiers.new('ink_test', 'GREASE_PENCIL_THICKNESS')\n",
     "bpy.context.object.modifiers.remove(bpy.context.object.modifiers['ink_test'])\n"),
]


def test_live_ink_refuses_what_it_cannot_match(b):
    g._open(b)
    try:
        assert _ink(b, "switch", "1") == "gp_live_ink on"
        assert _ink(b, "arm").startswith("armed")
        for name, setup, undo in REFUSALS:
            b.py(setup)
            try:
                b.py("bpy.context.view_layer.update()\n")
                answer = _ink(b, "arm")
            finally:
                b.py(undo)
            assert answer.startswith("refused"), "%s was armed: %r" % (name, answer)
            assert _ink(b, "arm").startswith("armed"), "not armed again after %s" % (name,)
    finally:
        _ink(b, "switch", "-1")
        g._close(b)


# The radius Grease Pencil draws a stored radius at, from Blender's own matrices in Python
# (draw_grease_pencil_lib.glsl: object scale, winmat[1][1], the viewport height, over w, halved),
# at the window pixels of a stroke's points; the stroke drawn by the Pencil on the bench.
RADII = g.AREA + r'''
import math
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as _to2d
_o = bpy.context.object
_b = bpy.context.tool_settings.gpencil_paint.brush
_s = 1.0 / math.sqrt(3.0)
_out = []
_drawing = _o.data.layers.active.current_frame().drawing
_st = _drawing.strokes[-1]
for _p in _st.points[::max(1, len(_st.points) // 8)]:
    _world = _o.matrix_world @ _p.position
    _co = _to2d(_r, _rv, _world)
    _w = (_rv.perspective_matrix @ _world.to_4d()).w
    _scaled = (_o.matrix_world.to_3x3() @ Vector((_s, _s, _s))).length
    _px = _scaled * _rv.window_matrix[1][1] * _r.height / 2.0 / _w
    _out.append([_co.x + _r.x, _co.y + _r.y, _px * _p.radius, _p.radius, _b.use_locked_size])
result = _out
'''


# A stroke's points as Blender stored them: the window pixels, the radius Grease Pencil draws
# there (as RADII), and the stored opacity.
WIDTHS = RADII.replace("_px * _p.radius, _p.radius, _b.use_locked_size",
                       "_px * _p.radius, _p.opacity")
SOFTNESS = "bpy.context.preferences.inputs.pressure_softness"


def test_live_ink_follows_the_preferences_pressure_curve(b):
    """The ink gets the Pencil's raw pressure; Blender's stroke gets it through the Preferences'
    Input > Tablet curve (`wm_pressure_curve`). With a softness that is not the default, the
    ink's width and opacity at half pressure are the ones Blender stores for a stroke drawn at
    half pressure: the ink's tables hold the curve."""
    g._open(b)
    started = b.py("result = %s\n" % SOFTNESS)
    print("preferences pressure_softness at the start: %r" % (started,))
    try:
        assert _ink(b, "switch", "1") == "gp_live_ink on"
        assert b.py("result = bpy.context.tool_settings.gpencil_paint.brush.use_pressure_size\n")
        halves = {}
        for softness in (0.0, 0.5):
            b.py("%s = %r\n" % (SOFTNESS, softness))
            armed = _ink(b, "arm")
            assert armed.startswith("armed"), armed
            halves[softness] = (
                float(re.search(r"radius_curve_half (\S+)", armed).group(1)),
                float(re.search(r"opacity_curve_half (\S+)", armed).group(1)), armed)
        # The curve changes what half pressure draws (else this test shows nothing).
        assert abs(halves[0.5][0] - halves[0.0][0]) > 0.05, halves
        radius_half, opacity_half, armed = halves[0.5]
        a, bb, c = [float(v) for v in re.search(r"radius_affine (\S+) (\S+) (\S+)", armed).groups()]
        # Blender's own stroke at half pressure, softness 0.5, the ink on.
        b.pencil_path([b.view3d_point(0.3, 0.4), b.view3d_point(0.7, 0.6)], ms=800, pressure=0.5)
        time.sleep(0.5)
        rows = b.py(WIDTHS)
        assert len(rows) >= 5, ("no stroke", rows)
        # The ends are Blender's own (the first sample, the lift): the middle is the pressure's.
        middle = rows[2:-2]
        for x, y, expected, opacity in middle:
            ink = (a * x + bb * y + c) * radius_half
            assert abs(ink - expected) <= 0.02 * expected + 0.05, (x, y, ink, expected, rows, armed)
            assert abs(opacity_half - opacity) <= 0.02, (opacity_half, opacity, rows, armed)
            # And not the width without the curve.
            plain = (a * x + bb * y + c) * halves[0.0][0]
            assert abs(plain - expected) > 0.05 * expected, (plain, expected)
        print("half pressure, softness 0.5: ink radius factor %.4f (%.4f without the curve), "
              "opacity %.4f; Blender's stroke %r" % (radius_half, halves[0.0][0], opacity_half,
                                                     middle[len(middle) // 2]))
    finally:
        b.py("%s = %r\n" % (SOFTNESS, started))
        print("preferences pressure_softness at the end: %r" % (b.py("result = %s\n" % SOFTNESS),))
        _ink(b, "switch", "-1")
        g._close(b)


def test_live_ink_radius_is_grease_pencils(b):
    g._open(b)
    was = True
    try:
        assert _ink(b, "switch", "1") == "gp_live_ink on"
        # Without size pressure the stored radius is the brush's at every pressure, so the ink's
        # radius at a point is the whole comparison.
        was = b.py("result = bpy.context.tool_settings.gpencil_paint.brush.use_pressure_size\n")
        b.py("bpy.context.tool_settings.gpencil_paint.brush.use_pressure_size = False\n")
        armed = _ink(b, "arm")
        assert armed.startswith("armed"), armed
        assert "radius_curve_1 1.000000" in armed, armed
        a, bb, c = [float(v) for v in re.search(r"radius_affine (\S+) (\S+) (\S+)", armed).groups()]
        b.pencil_path([b.view3d_point(0.3, 0.4), b.view3d_point(0.7, 0.6)], ms=500, pressure=1.0)
        rows = b.py(RADII)
        assert rows, "no stroke"
        for x, y, expected, stored, locked in rows:
            assert locked == "SCENE", rows
            ink = a * x + bb * y + c
            assert abs(ink - expected) <= 0.01 * expected + 0.05, (x, y, ink, expected, armed)
    finally:
        b.py("bpy.context.tool_settings.gpencil_paint.brush.use_pressure_size = %r\n" % (was,))
        _ink(b, "switch", "-1")
        g._close(b)
