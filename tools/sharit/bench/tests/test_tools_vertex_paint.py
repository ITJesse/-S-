# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Vertex Paint's tools in Touch, one test per tool, made from Blender's tool system and
keymaps (`tool_tests.py`; the list: `tool_lists/vertex_paint.json`).

The scene: the default cube, subdivided and made larger so it fills the middle of the view, in
Vertex Paint, its color attribute made stripes of dark gray (by script: set up, not under test) so
the brush's default white shows and the brushes that even colors out have something to do. A tap
lands on the cube; a drag is a bent path across its front."""

import time

import tool_tests
import test_audit_probe as probe

MAKE = ("import bmesh\n_bm = bmesh.new()\n_bm.from_mesh(ob.data)\n"
        "bmesh.ops.subdivide_edges(_bm, edges=_bm.edges[:], cuts=15, use_grid_fill=True)\n"
        "_bm.to_mesh(ob.data)\n_bm.free()\nob.scale = (2.4, 2.4, 2.4)\n")

# Entering Vertex Paint makes a color attribute (white). Dark stripes of gray, so a white stroke
# changes it and Average, Blur and Smear have differences to even out or drag along.
AFTER = ("_ca = ob.data.color_attributes.active_color\n"
         "if _ca is not None:\n"
         "    for _i, _d in enumerate(_ca.data):\n"
         "        _g = 0.1 + 0.08 * (_i % 5)\n"
         "        _d.color = (_g, _g, _g, 1.0)\n"
         "    ob.data.update()\n")

# What a Vertex Paint tool can change: the colors, the selection masks, where the vertices are,
# the object's place, the 3D cursor.
FINGERPRINT = r'''
import bpy
_o = bpy.context.object
_m = _o.data
def _colors(a):
    _t = 0.0
    for _d in a.data:
        _t += sum(_d.color)
    return round(_t, 3)
result = {"colors": [[a.name, _colors(a)] for a in _m.color_attributes],
          "masks": [_m.use_paint_mask, _m.use_paint_mask_vertex,
                    sum(1 for v in _m.vertices if v.select), sum(1 for p in _m.polygons if p.select)],
          "hidden": [sum(1 for v in _m.vertices if v.hide), sum(1 for p in _m.polygons if p.hide)],
          "counts": [len(_m.vertices), len(_m.polygons)],
          "object": [round(v, 4) for v in list(_o.location) + list(_o.rotation_euler) + list(_o.scale)],
          "cursor": [round(v, 4) for v in bpy.context.scene.cursor.location]}
'''


def _open(b):
    b.py(probe.SETUP_3D % {"make": probe._indent(MAKE), "mode": "VERTEX_PAINT",
                           "after": probe._indent(AFTER)})
    time.sleep(1.0)
    b.views()


def _close(b):
    b.key("ESC")
    b.py(probe.SETUP_3D % {"make": probe._indent("pass\n"), "mode": "", "after": probe._indent("pass\n")})


MODE = tool_tests.Mode(
    key="vertex_paint", context_mode="PAINT_VERTEX", open=_open, close=_close,
    brush_keymaps=("Vertex Paint",), fingerprint=FINGERPRINT,
    tap=(0.50, 0.50), drag=((0.46, 0.46), (0.56, 0.50), (0.47, 0.55)),
    # An undo step alone does not prove a brush worked: these must change the colors.
    changes={t: ("colors",) for t in ("builtin.brush", "builtin_brush.average",
                                      "builtin_brush.blur", "builtin_brush.smear")})

tool_tests.make(MODE, globals())
