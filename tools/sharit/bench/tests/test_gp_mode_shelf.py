# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Grease Pencil's paint modes in the -=S=- style, entered from Draw Mode (sculpt, 12-11).

The -=S=- style keeps the 3D view without an asset shelf (the pie picks brushes): every tick of
the native interface turns `show_region_asset_shelf` off where it is on. A mode that opens with
its brush shelf showing (Grease Pencil's Sculpt Mode in the 2D Animation template) made that
tick hide the shelf's regions with no window or area in the context, and the app crashed in
`ED_region_visibility_change_update_ex`. Each mode is entered by Blender's own operator (set up,
not under test); the app must still answer, be in that mode, and show no shelf.
"""

import time

import sculpt_steps as s
import test_gpencil_strokes as g

MODES = ("SCULPT_GREASE_PENCIL", "WEIGHT_GREASE_PENCIL", "VERTEX_GREASE_PENCIL",
         "PAINT_GREASE_PENCIL")

SHELVES = (g.AREA + "result = [_s.show_region_asset_shelf for _a in _w.screen.areas "
                    "if _a.type == 'VIEW_3D' for _s in _a.spaces if _s.type == 'VIEW_3D']\n")


def test_grease_pencils_modes_open_without_a_shelf_in_the_sharit_style(b):
    """Sculpt Mode, Weight Paint, Vertex Paint and back to Draw Mode, one after another."""
    g._open(b)
    try:
        for mode in MODES:
            b.py(g.AREA + "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
                          "    bpy.ops.object.mode_set(mode=%r)\n" % mode)
            b.wait_until(lambda: b.py("result = bpy.context.object.mode") == mode,
                         what="%s (it is %r)" % (mode, b.py("result = bpy.context.object.mode")))
            # Some ticks of the native interface, which hide the shelf the mode opened with.
            b.wait_until(lambda: not any(b.py(SHELVES)),
                         what="no asset shelf in %s (%r)" % (mode, b.py(SHELVES)))
            time.sleep(0.5)
            assert b.py("result = bpy.context.object.mode") == mode
    finally:
        g._close(b)


test_grease_pencils_modes_open_without_a_shelf_in_the_sharit_style.style = s.SHARIT


MESH_MODES = ("SCULPT", "VERTEX_PAINT", "WEIGHT_PAINT", "TEXTURE_PAINT", "OBJECT")


def test_a_meshs_paint_modes_open_without_a_shelf_in_the_sharit_style(b):
    """A mesh of the start file through Sculpt Mode, Vertex, Weight and Texture Paint and back to Object
    Mode: each of the paint modes opens with its brush shelf showing (as Grease Pencil's Sculpt
    Mode does), which the native tick hides."""
    # (The -=S=- style opens a file in the Sculpting workspace and its mode: Object Mode first.)
    b.py(g.AREA + "_m = next(o for o in bpy.context.view_layer.objects if o.type == 'MESH')\n"
                  "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
                  "    if bpy.context.object and bpy.context.object.mode != 'OBJECT':\n"
                  "        bpy.ops.object.mode_set(mode='OBJECT')\n"
                  "bpy.context.view_layer.objects.active = _m\n"
                  "result = _m.name\n")
    for mode in MESH_MODES:
        b.py(g.AREA + "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
                      "    bpy.ops.object.mode_set(mode=%r)\n" % mode)
        b.wait_until(lambda: b.py("result = bpy.context.object.mode") == mode,
                     what="%s (it is %r)" % (mode, b.py("result = bpy.context.object.mode")))
        b.wait_until(lambda: not any(b.py(SHELVES)),
                     what="no asset shelf in %s (%r)" % (mode, b.py(SHELVES)))
        time.sleep(0.5)
        assert b.py("result = bpy.context.object.mode") == mode


test_a_meshs_paint_modes_open_without_a_shelf_in_the_sharit_style.style = s.SHARIT
