# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The overlay's Grease Pencil draws joined (12-10, switch `gp_overlay_batch`,
`overlay_grease_pencil.hh` `draw_grease_pencil`): where the overlay draws the strokes itself (its
depth prepass when the view's pixel size is not 1, as on the iPad, and the selected object's
outline), consecutive strokes go in one draw instead of one or two each. The same triangles in
the same order, so the picture must be the same to the pixel, and so must what a click selects.

Each case: the switch on and off, the picture compared with no tolerance, and the overlay's draw
count (`_sharit_frame.gp_counters("gp_overlay_batch.")`) showing the joining happened."""

import time

import test_gpencil_strokes as g
import test_gpencil_stroke_split as s
import test_gpencil_draw_cost as cost

SWITCH = ("import _sharit_frame\n_sharit_frame.gp_switch('gp_overlay_batch', %s)\n"
          "_sharit_frame.gp_counters('gp_overlay_batch.', True)\n")
DEFAULT = ("import _sharit_frame\n_sharit_frame.gp_switch('gp_overlay_batch', None)\n"
           "_sharit_frame.gp_counters('gp_overlay_batch.', True)\n")
COUNTS = ("import _sharit_frame\n_c = _sharit_frame.gp_counters('gp_overlay_batch.', True)\n"
          "result = [_c.get('gp_overlay_batch.calls', 0), _c.get('gp_overlay_batch.draws', 0)]\n")
PIXEL_SIZE = "bpy.context.scene.render.preview_pixel_size = %r\n"
SHADING = g.AREA + "_a.spaces.active.shading.type = %r\n"
# Strokes of two materials, one of them hidden, a filled shape, so the joined runs break where
# Blender's own draws skip a stroke.
MIXED = r'''
_o = bpy.context.object
_d = _o.data.layers.active.current_frame().drawing
_mats = [m for m in _o.data.materials if m is not None]
_n = len(_d.strokes)
_mi = _d.attributes.get("material_index") or _d.attributes.new("material_index", 'INT', 'CURVE')
_vals = [0] * _n
_mi.data.foreach_get("value", _vals)
for _i in range(0, _n, 7):
    _vals[_i] = 1 % len(_mats)
_mi.data.foreach_set("value", _vals)
_o.data.update_tag()
result = [len(_mats), [m.name for m in _mats]]
'''
HIDE_MATERIAL = r'''
_o = bpy.context.object
_mats = [m for m in _o.data.materials if m is not None]
_mats[1 %% len(_mats)].grease_pencil.hide = %s
'''
OBJECT_MODE = "bpy.ops.object.mode_set(mode='OBJECT')\nresult = bpy.context.object.mode\n"
SELECT_AT = g.AREA + r'''
bpy.ops.object.select_all(action='DESELECT')
with bpy.context.temp_override(window=_w, area=_a, region=_r):
    bpy.ops.view3d.select(location=(%d - _r.x, %d - _r.y))
result = [o.name for o in bpy.context.selected_objects]
'''


def _settled(b, tag, tries=8):
    """The screen once it has stopped changing: redrawn until two pictures in a row are the same
    to the pixel. (12-12, run 69: in Solid, two pictures of the same state differed in 80 pixels,
    whole red points there in one and not in the other, up to 212 levels: the view was still
    refining its picture over its redraws, so a picture after a fixed count of frames caught it
    at different moments. Nothing is tolerated for it: the picture is taken when it stands.)"""
    picture = b.picture(tag)
    for _ in range(tries):
        s._frames(b, 2)
        again = b.picture(tag)
        moving = s._differ(b, picture, again, tol=0)
        picture = again
        if moving == 0:
            return picture
    raise AssertionError("%s: the screen never stood still: after %d more pictures the last two "
                         "still differ in %d pixels" % (tag, tries, moving))


def _picture(b, tag, on, n=3):
    b.py(SWITCH % on)
    s._frames(b, 2)
    time.sleep(1.5)
    b.py(COUNTS)
    s._frames(b, n)
    counts = b.py(COUNTS)
    return _settled(b, tag), counts


def _same_on_and_off(b, tag, what, expect_calls=True):
    on1, c_on = _picture(b, tag + "_on", "True")
    off, c_off = _picture(b, tag + "_off", "False")
    on2, _ = _picture(b, tag + "_on2", "True")
    noise = s._differ(b, on1, on2, tol=0)
    diff = s._differ(b, on1, off, tol=0)
    assert noise == 0, "%s: two pictures of the same differ in %d pixels" % (what, noise)
    assert diff == 0, "%s: joined draws differ from Blender's in %d pixels: %s" % (
        what, diff, b.last_picture)
    if expect_calls:
        assert c_on[0] > 0 and c_off[0] > 0, "%s: the overlay did not draw the strokes (%r, %r)" % (
            what, c_on, c_off)
        assert c_on[1] * 4 < c_off[1], "%s: the draws were not joined: on %r, off %r" % (
            what, c_on, c_off)
    return c_on, c_off


def test_the_prepass_with_joined_draws_looks_the_same(b):
    g._open(b)
    try:
        b.py(cost.FILL % (500, 100), timeout=60.0)
        b.py(SHADING % "MATERIAL")
        b.py(PIXEL_SIZE % "2")  # the overlay's depth prepass draws the strokes
        _same_on_and_off(b, "ovbatch_px2", "pixel size 2, Material Preview")
        b.py(MIXED)
        _same_on_and_off(b, "ovbatch_mixed", "two materials")
        b.py(HIDE_MATERIAL % "True")
        _same_on_and_off(b, "ovbatch_hidden", "a hidden material")
        b.py(HIDE_MATERIAL % "False")
        b.py(SHADING % "SOLID")
        _same_on_and_off(b, "ovbatch_solid", "Solid", expect_calls=False)
        # Pixel size 1 in Material Preview: EEVEE's depth is used, the overlay draws no strokes.
        b.py(SHADING % "MATERIAL")
        b.py(PIXEL_SIZE % "1")
        b.py(SWITCH % "True")
        s._frames(b, 3)
        b.py(COUNTS)
        s._frames(b, 3)
        calls, draws = b.py(COUNTS)
        assert calls == 0, "pixel size 1: the overlay drew the strokes %d times" % calls
    finally:
        b.py(DEFAULT)
        g._close(b)


def test_the_outline_and_a_click_select_the_same(b):
    g._open(b)
    try:
        b.py(cost.FILL % (300, 100), timeout=60.0)
        b.py(PIXEL_SIZE % "1")
        assert b.py(OBJECT_MODE) == "OBJECT"
        # The selected object's outline is drawn from the strokes by the overlay.
        _same_on_and_off(b, "ovbatch_outline", "the outline in Object Mode")
        # A click on a stroke and one beside every stroke, on and off.
        strokes = b.py(g.STROKES)
        x0, y0, x1, y1 = strokes[len(strokes) // 2][1:5]
        on_stroke = (int((x0 + x1) / 2), int((y0 + y1) / 2))
        off_canvas = (int(x0) - 400, int(y1) + 400)  # window pixels, away from every stroke
        picks = {}
        for on in ("True", "False"):
            b.py(SWITCH % on)
            picks[on] = [b.py(SELECT_AT % on_stroke), b.py(SELECT_AT % off_canvas)]
        assert picks["True"] == picks["False"], "a click selects differently: %r" % (picks,)
        assert picks["True"][0], "the click on a stroke selected nothing: %r" % (picks,)
    finally:
        b.py(DEFAULT)
        g._close(b)
