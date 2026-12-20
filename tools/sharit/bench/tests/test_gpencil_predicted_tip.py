# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Grease Pencil's Draw Mode: the predicted tip (switch `gp_predicted_tip`, off by default,
`editors/sculpt_paint/grease_pencil/sharit_gp_predicted_tip.hh`, 12-11).

While the Pencil is down, the paint cursor draws a short segment from the newest real sample to
UIKit's predicted position (`WM_sharit_pencil_predicted`), in the stroke's colour and radius,
clamped to ~1.5 refreshes of motion. It is display only: the drawings are the same to the bit with it on
and off, and once the Pencil is up the screen is the same. The bench's touches carry no
predictions, so gp-input's stand-in (`GHOST_iosPencilPredictedBench`) makes them, by the same path
as the Pencil's."""

import test_gpencil_live_stroke as live
import test_gpencil_stroke_split as split
import test_gpencil_strokes as g
import test_gpencil_sync_bounds as sb

SWITCH = sb.SWITCH
NAMES = ("gp_predicted_tip", "gp_test_fixed_clock", "gp_live_ink")
# gp-input's bench stand-in: n predicted samples step_s apart, carrying the delivery's motion on.
BENCH = ("import ctypes\n"
         "_f = ctypes.CDLL(None).GHOST_iosPencilPredictedBench\n"
         "_f.argtypes = [ctypes.c_int, ctypes.c_double]\n_f.restype = None\n"
         "_f(%d, %r)\nresult = True\n")
COUNTERS = ("import _sharit_frame\n"
            "result = _sharit_frame.gp_counters('gp_predicted_tip.', %s)\n")


def _reset(b):
    for name in NAMES:
        b.py(SWITCH % (name, None))
    b.py(BENCH % (0, 0.0))


def _counters(b, reset=False):
    return b.py(COUNTERS % reset) or {}


def _held(b, on, tag, setup=None, n=3, step=0.008):
    """Pictures with the Pencil held down, after the lift, and the drawings after it, with the
    switch \\a on and the stand-in making \\a n predictions."""
    g._open(b)
    try:
        _reset(b)
        b.py(SWITCH % ("gp_test_fixed_clock", True))
        b.py(SWITCH % ("gp_predicted_tip", on))
        b.py(BENCH % (n, step))
        if setup:
            setup(b)
        split._frames(b)
        _counters(b, True)
        seen = []

        def body():
            split._frames(b)
            seen.append(b.picture(tag + "_down_0"))
            split._frames(b)
            seen.append(b.picture(tag + "_down_1"))
            seen.append(_counters(b))

        split._stroke_held(b, body, 9000)
        split._frames(b, 4)
        after = b.picture(tag + "_after")
        return seen, after, b.py(sb.DIGEST, timeout=60.0)
    finally:
        _reset(b)
        g._close(b)


def test_off_by_default_it_draws_nothing(b):
    """With the switch at its default, the tip is never drawn, predictions or not."""
    g._open(b)
    try:
        _reset(b)
        assert b.py(sb.READ % "gp_predicted_tip") in (None, False)
        b.py(BENCH % (3, 0.008))
        _counters(b, True)
        sb._stroke(b, 0)
        assert not _counters(b).get("gp_predicted_tip.drawn"), _counters(b)
    finally:
        _reset(b)
        g._close(b)


def test_the_tip_is_drawn_ahead_and_never_stored(b):
    """On: the tip is drawn while the Pencil is down (the screen differs from off ahead of the
    stroke), and after the lift the screen and the drawings are the same as with it off."""
    (on0, on1, on_c), on_after, on_drawn = _held(b, True, "tip_on")
    (off0, off1, off_c), off_after, off_drawn = _held(b, False, "tip_off")
    assert on_c.get("gp_predicted_tip.drawn", 0) > 0, on_c
    assert not off_c.get("gp_predicted_tip.drawn"), off_c
    noise = max(split._differ(b, on0, on1), split._differ(b, off0, off1))
    assert split._differ(b, on0, off0) > noise + 20, "the tip is not on the screen"
    assert on_drawn == off_drawn, "the drawings differ: the tip was stored"
    assert split._differ(b, on_after, off_after) <= 50, "the screen after the lift differs"


def test_the_tip_is_clamped(b):
    """Predictions far ahead (8 of 20 ms) are drawn only ~1.5 refreshes long: the drawn length
    is below the predicted one, and at most 1.5 / 120 s of the predictions' own speed."""
    (_, _, c), _, _ = _held(b, True, "tip_clamp", n=8, step=0.020)
    assert c.get("gp_predicted_tip.drawn", 0) > 0, c
    drawn, full = (float(v) for v in c["gp_predicted_tip.length"].split())
    assert full > 0 and drawn < full * 0.5, (drawn, full)


REFUSALS = [
    ("a textured stroke material",
     "_m = bpy.context.object.active_material.grease_pencil\n_m.stroke_style = 'TEXTURE'\n"
     "result = True\n"),
    ("a multiply layer", "bpy.context.object.data.layers.active.blend_mode = 'MULTIPLY'\n"
                         "result = True\n"),
    ("the stabilizer",
     "_b = bpy.context.tool_settings.gpencil_paint.brush\n_b.use_smooth_stroke = True\n"
     "result = True\n"),
]


def test_refused_cases_draw_nothing_and_store_nothing(b):
    """Each refusal: no tip drawn, the reason noted, and the drawings as with the switch off."""
    for what, script in REFUSALS:
        (_, _, c), _, on_drawn = _held(b, True, "tip_refuse", setup=lambda b: b.py(script))
        (_, _, _), _, off_drawn = _held(b, False, "tip_refuse_off", setup=lambda b: b.py(script))
        assert not c.get("gp_predicted_tip.drawn"), "%s: the tip was drawn (%r)" % (what, c)
        assert c.get("gp_predicted_tip.refused", 0) > 0, "%s: not refused (%r)" % (what, c)
        assert on_drawn == off_drawn, "%s: the drawings differ" % what


def test_no_tip_without_predictions(b):
    """On, with no predictions (the stand-in off): nothing drawn, and the screen is Blender's."""
    (on0, on1, c), _, on_drawn = _held(b, True, "tip_none", n=0)
    (off0, off1, _), _, off_drawn = _held(b, False, "tip_none_off", n=0)
    assert not c.get("gp_predicted_tip.drawn"), c
    noise = max(split._differ(b, on0, on1), split._differ(b, off0, off1))
    assert split._differ(b, on0, off0) <= noise + 50
    assert on_drawn == off_drawn
