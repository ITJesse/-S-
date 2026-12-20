# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Grease Pencil's Draw Mode: the stroke grows in a small geometry of its own while the Pencil is
down and goes into the drawing once, at the lift (switch `gp_live_stroke`, off by default,
`editors/sculpt_paint/grease_pencil/sharit_gp_live_paint.hh`, 12-10).

Blender's draw tool resizes the whole drawing for every sample of the Pencil: every attribute array
of every stroke allocated again and copied, and the object evaluated again. Live, a sample costs
what the stroke costs. What the lift leaves must be what Blender's tool leaves, to the bit: the
same curve offsets, the same attributes in the same order with the same values, the stroke's time
stamps and random values included (`gp_test_fixed_clock` makes those repeatable), and Undo and
Redo give the same drawings."""

import test_gpencil_draw_cost as cost
import test_gpencil_stroke_split as split
import test_gpencil_strokes as g
import test_gpencil_sync_bounds as sb

SWITCH = sb.SWITCH
NAMES = ("gp_live_stroke", "gp_test_fixed_clock")
UNDO = "bpy.ops.ed.undo()\nresult = True\n"
REDO = "bpy.ops.ed.redo()\nresult = True\n"


def _reset(b):
    for name in NAMES:
        b.py(SWITCH % (name, None))


def _drawn(b, on, setup, undo=False):
    """The drawings after two strokes with the switch \\a on; and with \\a undo, after Undo of the
    second stroke and Redo of it."""
    g._open(b)
    try:
        _reset(b)
        b.py(SWITCH % ("gp_test_fixed_clock", True))
        b.py(SWITCH % ("gp_live_stroke", on))
        b.py(sb.RANDOM)
        if setup:
            setup()
        split._frames(b)
        sb._stroke(b, 0)
        first = b.py(sb.DIGEST, timeout=60.0)
        sb._stroke(b, 2, pressure=0.4)
        seen = [first, b.py(sb.DIGEST, timeout=60.0)]
        if undo:
            b.py(UNDO)
            split._frames(b)
            seen.append(b.py(sb.DIGEST, timeout=60.0))
            b.py(REDO)
            split._frames(b)
            seen.append(b.py(sb.DIGEST, timeout=60.0))
        return seen
    finally:
        _reset(b)
        g._close(b)


CASES = [
    ("an empty canvas", None),
    ("over 500 strokes", lambda b: b.py(cost.FILL % (500, 100), timeout=60.0)),
    ("over thick half-clear strokes", lambda b: b.py(split.UNDER)),
    ("on the middle of three layers", lambda b: b.py(split.LAYERS)),
]


def test_the_lifted_drawing_is_blenders_to_the_bit(b):
    """In four setups, two strokes each with the switch on and off: after each lift every drawing
    of the object is the same, offsets and every attribute, in the same order."""
    for what, setup in CASES:
        on = _drawn(b, True, setup and (lambda: setup(b)))
        off = _drawn(b, False, setup and (lambda: setup(b)))
        for i, (a, c) in enumerate(zip(on, off)):
            assert a == c, "%s, after stroke %d: the drawings differ:\n%r\nagainst\n%r" % (
                what, i + 1, a, c)


def test_undo_and_redo_give_blenders_drawings(b):
    """Undo of the second stroke and Redo of it, with the switch on and off: the same drawings
    (and Undo gives the drawing after the first stroke)."""
    on = _drawn(b, True, lambda: b.py(split.UNDER), undo=True)
    off = _drawn(b, False, lambda: b.py(split.UNDER), undo=True)
    assert on == off, "the drawings differ:\n%r\nagainst\n%r" % (on, off)
    assert on[2] == on[0], "Undo did not give the drawing after the first stroke"
    assert on[3] == on[1], "Redo did not give the drawing after the second stroke"


def _held(b, on, tag, setup):
    """Pictures with the Pencil held down (two, for the noise between pictures of the same) and
    the drawings after the lift, the switch \a on."""
    g._open(b)
    try:
        _reset(b)
        b.py(SWITCH % ("gp_test_fixed_clock", True))
        b.py(SWITCH % ("gp_live_stroke", on))
        b.py(split.UNDER)
        if setup:
            setup(b)
        split._frames(b)
        empty = b.picture(tag + "_before")
        seen = []

        def body():
            split._frames(b)
            seen.append(b.picture(tag + "_down_0"))
            split._frames(b)
            seen.append(b.picture(tag + "_down_1"))

        split._stroke_held(b, body, 9000)
        split._frames(b)
        return empty, seen, b.py(sb.DIGEST, timeout=60.0)
    finally:
        _reset(b)
        g._close(b)


def test_the_growing_stroke_looks_as_blenders_does(b):
    """The same touches held down with the switch on and off: the screen with the Pencil down is
    the same (to the noise between two pictures of one screen), and the stroke is in it."""
    for tag, setup in (("live_over", None), ("live_layers", lambda b: b.py(split.LAYERS))):
        empty, (on0, on1), on_after = _held(b, True, tag + "_on", setup)
        _, (off0, off1), off_after = _held(b, False, tag + "_off", setup)
        noise = max(split._differ(b, on0, on1), split._differ(b, off0, off1))
        diff = split._differ(b, on0, off0)
        assert split._differ(b, on0, empty) > 200, "%s: the growing stroke is not drawn" % tag
        assert diff <= noise + 50, (
            "%s: with the Pencil down the screen differs in %d pixels from Blender's (noise %d)"
            % (tag, diff, noise))
        assert on_after == off_after, "%s: the lifted drawings differ" % tag


def test_the_stroke_shows_while_it_grows(b):
    """Live, the growing stroke is drawn: the screen during the stroke changes where the Pencil
    goes, as with the switch off."""
    g._open(b)
    try:
        _reset(b)
        b.py(SWITCH % ("gp_live_stroke", True))
        split._frames(b)
        before = b.py(g.STROKES)
        sb._stroke(b, 0)
        after = b.py(g.STROKES)
        assert len(after) == len(before) + 1, (len(before), len(after))
    finally:
        _reset(b)
        g._close(b)


READ = sb.READ
VIEW3D = ("for _area in bpy.context.screen.areas:\n"
          "    if _area.type == 'VIEW_3D':\n"
          "        _area.spaces.active.%s\n"
          "result = True\n")
REFUSALS = [
    ("drawn on back", split.ON_BACK % True),
    ("with a fill", split.FILL_BRUSH % "BOTH"),
    ("with a modifier",
     "bpy.context.object.modifiers.new('Offset', 'GREASE_PENCIL_OFFSET')\nresult = True\n"),
    ("on a tinted layer",
     "_l = bpy.context.object.data.layers.active\n_l.tint_factor = 0.5\n"
     "_l.tint_color = (1.0, 0.2, 0.2)\nresult = True\n"),
    ("on a moved layer",
     "bpy.context.object.data.layers.active.translation = (0.1, 0.0, 0.05)\nresult = True\n"),
    ("with the wireframe overlay", VIEW3D % "overlay.show_wireframes = True"),
    ("with the object shown as wire", "bpy.context.object.display_type = 'WIRE'\nresult = True\n"),
    ("with a depsgraph handler of a script",
     "def _sharit_test_handler(*args):\n    pass\n"
     "bpy.app.handlers.depsgraph_update_post.append(_sharit_test_handler)\nresult = True\n"),
    ("with an onion skin of the drawing in sight", split.ONION),
]
CLEAN = ("for _h in list(bpy.app.handlers.depsgraph_update_post):\n"
         "    if getattr(_h, '__name__', '') == '_sharit_test_handler':\n"
         "        bpy.app.handlers.depsgraph_update_post.remove(_h)\n"
         "result = True\n")


def test_where_the_stroke_cant_be_blenders_it_is_never_live(b):
    """Each case the live stroke refuses: the stroke never goes live, the screen with the Pencil
    down is Blender's (switch on against off, the same touches), and so is the lifted drawing."""
    for what, script in REFUSALS:
        def setup(b, script=script):
            b.py(script)
            b.py(SWITCH % ("gp_live_stroke_used", None))
        try:
            empty, (on0, on1), on_after = _held(b, True, "refuse_on", setup)
            used = b.py(READ % "gp_live_stroke_used")
        finally:
            b.py(CLEAN)
            b.py(split.ON_BACK % False)
        try:
            _, (off0, off1), off_after = _held(b, False, "refuse_off", setup)
        finally:
            b.py(CLEAN)
            b.py(split.ON_BACK % False)
        assert used is not True, "%s: the stroke went live" % what
        noise = max(split._differ(b, on0, on1), split._differ(b, off0, off1))
        diff = split._differ(b, on0, off0)
        assert diff <= noise + 50, (
            "%s: with the Pencil down the screen differs in %d pixels (noise %d)" % (
                what, diff, noise))
        assert on_after == off_after, "%s: the lifted drawings differ" % what


def test_a_plain_stroke_goes_live(b):
    """Without any of those, the stroke does go live (so the tests above test the live path)."""
    def setup(b):
        b.py(SWITCH % ("gp_live_stroke_used", None))
    _held(b, True, "live_used", setup)
    assert b.py(READ % "gp_live_stroke_used") is True, "the stroke did not go live"


IBO = ("import _sharit_frame\n"
       "result = _sharit_frame.gp_counters('gp_live_stroke.ibo_', %s)\n")


def test_the_live_draw_stays_inside_its_index_buffer(b):
    """Live, the stroke's draw calls ask its batch for no index past its index buffer's end
    (12-12: the first formula counted the builder's vertex before and after the points and asked
    for 12 more: at times a stray shape on the screen). Counted at every draw of a held stroke,
    in both setups; the first formula's count shows the check sees an over-read."""
    for tag, layers in (("live_ibo_over", None), ("live_ibo_layers", lambda b: b.py(split.LAYERS))):
        def setup(b):
            if layers:
                layers(b)
            b.py(IBO % True)
        _held(b, True, tag, setup)
        c = b.py(IBO % False) or {}
        assert c.get("gp_live_stroke.ibo_checked", 0) > 0, "%s: no live draw was checked (%r)" % (tag, c)
        assert not c.get("gp_live_stroke.ibo_overread"), "%s: indices past the buffer (%r)" % (tag, c)
        assert c.get("gp_live_stroke.ibo_overread_first_formula", 0) > 0, (
            "%s: the check does not see the first formula's over-read (%r)" % (tag, c))


def test_a_save_while_the_stroke_grows_writes_it(b):
    """Saved as a copy with the Pencil down: the copy's drawing holds the stroke so far, as
    Blender's would (the drawing's points with the stroke's)."""
    import os
    path = os.path.join(b.docs, "sharit_bench_gp_live_copy.blend")
    g._open(b)
    try:
        _reset(b)
        b.py(SWITCH % ("gp_live_stroke", True))
        split._frames(b)
        before = b.py("_g = bpy.context.object.data\n"
                      "result = sum(len(_f.drawing.strokes) for _l in _g.layers for _f in _l.frames)\n")
        seen = {}

        def body():
            b.py("bpy.ops.wm.save_as_mainfile(filepath=%r, copy=True)\nresult = True\n" % path,
                 timeout=30.0)
            seen["n"] = b.py(
                "import bpy as _bpy\n"
                "with _bpy.data.libraries.load(%r, link=True) as (_src, _dst):\n"
                "    _dst.grease_pencils = [%r]\n"
                "_x = _dst.grease_pencils[0]\n"
                "result = sum(len(_f.drawing.strokes) for _l in _x.layers for _f in _l.frames)\n"
                % (path, b.py("result = bpy.context.object.data.name\n")), timeout=30.0)

        split._stroke_held(b, body, 9000)
        assert seen["n"] == before + 1, (
            "the copy saved with the Pencil down has %r strokes, not %d" % (seen["n"], before + 1))
    finally:
        _reset(b)
        g._close(b)
        if os.path.exists(path):
            os.remove(path)
