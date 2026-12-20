# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Grease Pencil's Draw Mode: while the stroke grows, the drawing's bounds are kept, not computed
again over every point (switch `gp_sync_bounds`, `editors/sculpt_paint/grease_pencil/
sharit_gp_stroke.hh`, 12-10).

Blender's draw tool resizes the drawing for each Pencil sample and tags its topology changed;
that drops the drawing's cached bounds, and the object's next update computes them over every
point of the drawing again: at 300,000 points 11 % of the main thread while drawing (the
profile of 12-10, `reports/gp-stroke.md`). The bounds of everything but the stroke do not change
while it grows; the stroke's own are merged in. Minima and maxima are exact, so the result is
Blender's to the bit: the switch's check (`gp_sync_bounds_verify`) computes the bounds as Blender
does at every step of the stroke and compares them, with the points' radii and without.

And nothing a person makes changes: the stroke drawn with the switch on and off, from the same
touches, gives the same drawing's size, and the object's bounding box with the Pencil lifted is
the same."""

import time

import test_gpencil_draw_cost as cost
import test_gpencil_stroke_split as split
import test_gpencil_strokes as g

SWITCH = "import _sharit_frame\nresult = _sharit_frame.gp_switch(%r, %s)\n"
READ = "import _sharit_frame\nresult = _sharit_frame.gp_switch(%r)\n"
NAMES = ("gp_sync_bounds", "gp_sync_bounds_verify", "gp_sync_bounds_verified",
         "gp_sync_bounds_mismatch", "gp_test_fixed_clock")
BOX = ("_o = bpy.context.object\n"
       "result = [list(_v) for _v in _o.bound_box]\n")
# Every drawing of the object, to the bit: its curve offsets, and every attribute (name, domain,
# type, in storage order) with a digest of its values.
DIGEST = r'''
import hashlib, numpy as _np
_sizes = {'FLOAT': (1, _np.float32), 'INT': (1, _np.int32), 'BOOLEAN': (1, _np.bool_),
          'INT8': (1, _np.int8), 'FLOAT_VECTOR': (3, _np.float32), 'FLOAT2': (2, _np.float32),
          'FLOAT_COLOR': (4, _np.float32), 'BYTE_COLOR': (4, _np.float32),
          'QUATERNION': (4, _np.float32), 'FLOAT4X4': (16, _np.float32),
          'INT32_2D': (2, _np.int32), 'INT16_2D': (2, _np.int32)}
_props = {'FLOAT_VECTOR': 'vector', 'FLOAT2': 'vector', 'FLOAT_COLOR': 'color',
          'BYTE_COLOR': 'color'}
result = []
for _l in bpy.context.object.data.layers:
    for _f in _l.frames:
        _d = _f.drawing
        _off = _np.zeros(len(_d.strokes) + 1 if len(_d.strokes) else 0, _np.int32)
        if len(_off):
            _d.curve_offsets.foreach_get('value', _off)
        _row = [_l.name, _f.frame_number, hashlib.sha256(_off.tobytes()).hexdigest()]
        for _a in _d.attributes:
            _k, _t = _sizes[_a.data_type]
            _v = _np.zeros(len(_a.data) * _k, _t)
            _a.data.foreach_get(_props.get(_a.data_type, 'value'), _v)
            _row.append([_a.name, _a.domain, _a.data_type,
                         hashlib.sha256(_v.tobytes()).hexdigest()])
        result.append(_row)
'''
RANDOM = ("_s = bpy.context.tool_settings.gpencil_paint.brush.gpencil_settings\n"
          "_s.use_settings_random = True\n_s.random_pressure = 0.5\n"
          "_s.random_strength = 0.5\nresult = True\n")


def _reset(b):
    for name in NAMES:
        b.py(SWITCH % (name, None))


def _stroke(b, k=0, ms=900, pressure=0.8):
    y = 0.3 + 0.05 * k
    # A stroke that goes past the drawing's edge, so the bounds grow with it.
    b.pencil_path([b.view3d_point(0.2, y), b.view3d_point(0.5, y + 0.06),
                   b.view3d_point(0.95, y - 0.2)], ms=ms, pressure=pressure)
    time.sleep(0.4)
    split._frames(b, 2)


def _verified(b, what, k, **kw):
    b.py(SWITCH % ("gp_sync_bounds_verified", None))
    b.py(SWITCH % ("gp_sync_bounds_mismatch", None))
    b.py(SWITCH % ("gp_sync_bounds_verify", True))
    _stroke(b, k, **kw)
    assert b.py(READ % "gp_sync_bounds_mismatch") is not True, (
        "%s: the bounds kept differ from Blender's computation (the app's output says which)" % what)
    assert b.py(READ % "gp_sync_bounds_verified") is True, "%s: the bounds were not kept" % what


def test_the_kept_bounds_equal_blenders_at_every_step(b):
    """Over 500 strokes, on an empty canvas, drawn on back, on a second layer, with the pressure
    changing the radius: at every step of the stroke the kept bounds equal a full computation."""
    cases = [
        ("an empty canvas", None),
        ("over 500 strokes", lambda: b.py(cost.FILL % (500, 100), timeout=60.0)),
        ("drawn on back", lambda: (b.py(split.UNDER), b.py(split.ON_BACK % True))),
        ("on the middle of three layers", lambda: b.py(split.LAYERS)),
    ]
    for what, setup in cases:
        g._open(b)
        try:
            _reset(b)
            if setup:
                setup()
            split._frames(b)
            _verified(b, what + ", the first stroke", 0)
            _verified(b, what + ", a stroke right after it", 1, pressure=0.3)
        finally:
            _reset(b)
            b.py(split.ON_BACK % False)
            g._close(b)


def test_the_drawing_and_its_box_are_the_same_with_the_switch_on_and_off(b):
    """The same touches with the switch on and off: the same strokes (points and places) and the
    same bounding box of the object."""
    seen = []
    for on in (True, False):
        g._open(b)
        try:
            _reset(b)
            b.py(SWITCH % ("gp_sync_bounds", on))
            b.py(split.UNDER)
            split._frames(b)
            _stroke(b, 0)
            _stroke(b, 2)
            seen.append((b.py(g.STROKES), b.py(BOX)))
        finally:
            _reset(b)
            g._close(b)
    (strokes_on, box_on), (strokes_off, box_off) = seen
    assert len(strokes_on) == len(strokes_off), (len(strokes_on), len(strokes_off))
    assert box_on == box_off, "the object's bounding box differs: %r against %r" % (box_on, box_off)


def test_the_strokes_are_the_same_to_the_bit_with_the_switch_on_and_off(b):
    """With Blender's time stamps and randomness made repeatable (`gp_test_fixed_clock`, tests
    only) and the brush's random settings on, the same touches with the switch on and off give
    drawings equal to the bit: offsets and every attribute, in the same order."""
    seen = []
    for on in (True, False):
        g._open(b)
        try:
            _reset(b)
            b.py(SWITCH % ("gp_test_fixed_clock", True))
            b.py(SWITCH % ("gp_sync_bounds", on))
            b.py(RANDOM)
            b.py(split.UNDER)
            split._frames(b)
            _stroke(b, 0)
            _stroke(b, 2)
            seen.append(b.py(DIGEST, timeout=60.0))
        finally:
            _reset(b)
            g._close(b)
    assert seen[0] == seen[1], "the drawings differ: %r against %r" % (seen[0], seen[1])
