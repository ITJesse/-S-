# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Grease Pencil's Color Attribute header popover in Touch is native (sculpt, 12-15; the
ledger's Blender-drawn popover `TOPBAR_PT_grease_pencil_vertex_color`).

The manual (`grease_pencil/modes/draw/tool_settings/color.rst`, the brush's Color Attribute): the
colour's popover holds the colour picker, the primary and secondary colours, the palette, where a
click on a swatch makes it the brush's colour, and the Mix Factor.

Blender's header opens it from the colour's swatch, in Draw Mode (Color Attribute) and in Vertex
Paint Mode; here it is opened as Blender opens it (`wm.call_panel`). It must be a native popover
with the wheel and the palette's swatches, nothing Blender-drawn while it is open, and a tap on a
palette swatch must change the colour the brush paints with.
"""

import time

import test_gpencil_header_popovers as p

PANEL = "TOPBAR_PT_grease_pencil_vertex_color"
# (The colour's owner as Blender's script picks it: the unified settings or the brush.)
COLOR = ("import bpy\n_t = bpy.context.scene.tool_settings\n_p = _t.%(paint)s\n_b = _p.brush\n"
         "_o = _p.unified_paint_settings if _b.use_unified_color else _b\n%(set)s"
         "result = [round(c, 3) for c in _o.color]\n")
ODD = "_o.color = (0.123, 0.456, 0.789)\n"
MODE = "import bpy\nbpy.ops.object.mode_set(mode=%r)\nresult = bpy.context.mode\n"
VERTEX = "import bpy\nbpy.context.scene.tool_settings.gpencil_paint.color_mode = 'VERTEXCOLOR'\nresult = 1\n"


def _palette_swatches(b, popover):
    """The palette's swatches (44 pt squares) in full sight, the popover scrolled to them."""
    scroller = b.find(cls="SKScrollView", inside=popover)[0]
    for _ in range(5):
        found = [v for v in b.find(cls="SKColorSwatch", inside=popover)
                 if abs(v.frame[2] - 44.0) < 1.0 and abs(v.frame[3] - 44.0) < 1.0 and v.shown_fully]
        if len(found) >= 3:
            return found
        x, y, w, h = scroller.visible
        b.drag((x + 12, y + h * 0.8), (x + 12, y + h * 0.4), ms=350, end_hold_ms=250)
        b.wait_still(scroller)
    raise AssertionError("the popover shows no palette swatches: %r" % (
        [(v.cls, v.frame) for v in b.find(cls="SKColorSwatch", inside=popover, shown=False)],))


def _check(b, paint, what):
    b.py(p.CALL % PANEL + "result = 1\n")
    time.sleep(0.8)
    popover = p._native_popover(b, what)
    assert b.find(cls="SKInlineColorPicker", inside=popover, shown=False), \
        "%s has no colour wheel: %r" % (what, sorted(set(v.cls for v in b.find(inside=popover, shown=False))))
    before = b.py(COLOR % {"paint": paint, "set": ODD})
    swatches = _palette_swatches(b, popover)
    b.tap(swatches[len(swatches) // 2])
    time.sleep(0.6)
    after = b.py(COLOR % {"paint": paint, "set": ""})
    assert after != before, "%s: a tap on a palette swatch left the brush's colour at %r" % (what, before)
    assert not p._drawn_popups(b), "%s: Blender draws a popup too: %r" % (what, p._drawn_popups(b))
    assert b.find(cls="SKPopoverContainer"), "%s: the swatch tap closed the popover" % what


def test_gpencil_draw_color_popover_is_native_and_a_swatch_sets_the_color(b):
    def body(b):
        b.py(VERTEX)
        _check(b, "gpencil_paint", "Draw Mode's Color Attribute popover")
    p._run(b, body)


def test_gpencil_vertex_paint_color_popover_is_native_and_a_swatch_sets_the_color(b):
    def body(b):
        assert b.py(MODE % "VERTEX_GREASE_PENCIL") == "VERTEX_GREASE_PENCIL"
        time.sleep(0.8)
        _check(b, "gpencil_vertex_paint", "Vertex Paint's Color popover")
    p._run(b, body)
