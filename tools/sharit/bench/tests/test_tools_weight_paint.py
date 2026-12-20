# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Weight Paint's tools in Touch, one test per tool, made from Blender's tool system and
keymaps (`tool_tests.py`; the list: `tool_lists/weight_paint.json`).

The scene: the default cube, subdivided and made larger so it fills the middle of the view, given
one vertex group with weights in stripes from 0.1 to 0.5 (by script: set up, not under test), in
Weight Paint. A stroke at the brush's default weight (1.0) changes it, Average, Blur and Smear have
differences to even out, a gradient has something to set, and a sample has a weight to read. A tap
lands on the cube; a drag is a bent path across its front."""

import os
import time

import tool_tests
import test_audit_probe as probe

MAKE = ("import bmesh\n_bm = bmesh.new()\n_bm.from_mesh(ob.data)\n"
        "bmesh.ops.subdivide_edges(_bm, edges=_bm.edges[:], cuts=15, use_grid_fill=True)\n"
        "_bm.to_mesh(ob.data)\n_bm.free()\nob.scale = (2.4, 2.4, 2.4)\n"
        "ob.vertex_groups.clear()\n_vg = ob.vertex_groups.new(name='Group')\n"
        "for _i in range(len(ob.data.vertices)):\n"
        "    _vg.add([_i], 0.1 + 0.1 * (_i % 5), 'REPLACE')\n")

# What a Weight Paint tool can change: the vertex groups and their weights, the active group,
# the selection masks, the brush's weight (a sample sets it), the object, the 3D cursor.
FINGERPRINT = r'''
import bpy
_o = bpy.context.object
_m = _o.data
_w = {}
for _v in _m.vertices:
    for _g in _v.groups:
        _w[_g.group] = _w.get(_g.group, 0.0) + _g.weight
_ts = bpy.context.scene.tool_settings
_br = _ts.weight_paint.brush
# Blender 5: the unified settings are each paint mode's own (`Paint.unified_paint_settings`).
_u = _ts.weight_paint.unified_paint_settings
result = {"groups": [[g.name, round(_w.get(g.index, 0.0), 3)] for g in _o.vertex_groups],
          "active": _o.vertex_groups.active_index,
          "masks": [_m.use_paint_mask, _m.use_paint_mask_vertex,
                    sum(1 for v in _m.vertices if v.select), sum(1 for p in _m.polygons if p.select)],
          "weight": [round(_u.weight, 4) if _u.use_unified_weight else None,
                     round(_br.weight, 4) if _br else None],
          "counts": [len(_m.vertices), len(_m.polygons)],
          "object": [round(v, 4) for v in list(_o.location) + list(_o.rotation_euler) + list(_o.scale)],
          "cursor": [round(v, 4) for v in bpy.context.scene.cursor.location]}
'''


def _open(b):
    b.py(probe.SETUP_3D % {"make": probe._indent(MAKE), "mode": "WEIGHT_PAINT",
                           "after": probe._indent("pass\n")})
    time.sleep(1.0)
    b.views()


def _close(b):
    b.key("ESC")
    b.py(probe.SETUP_3D % {"make": probe._indent("ob.vertex_groups.clear()\n"), "mode": "",
                           "after": probe._indent("pass\n")})


MODE = tool_tests.Mode(
    key="weight_paint", context_mode="PAINT_WEIGHT", open=_open, close=_close,
    brush_keymaps=("Weight Paint",), fingerprint=FINGERPRINT,
    tap=(0.50, 0.50), drag=((0.46, 0.46), (0.56, 0.50), (0.47, 0.55)),
    # An undo step alone does not prove a brush worked: these must change the weights.
    changes={t: ("groups",) for t in ("builtin.brush", "builtin_brush.average",
                                      "builtin_brush.blur", "builtin_brush.smear",
                                      "builtin.gradient")})

tool_tests.make(MODE, globals())


# Sample Vertex Group answers a press with a menu of the vertex groups under the Pencil
# (`weight_sample_group_invoke`, `paint_vertex_weight_ops.cc`: OPERATOR_INTERFACE, no operator
# left behind, no undo step). A person's pick is the menu's row: `object.vertex_group_set_active`.
# So its test is the whole gesture: a second group on every vertex (by script: set up), a tap on
# the cube, then a tap on the second group's row; the active group must become it.
SECOND_GROUP = ("import bpy\n_o = bpy.context.object\n"
                "_g = _o.vertex_groups.new(name='Second')\n"
                "_g.add(range(len(_o.data.vertices)), 0.5, 'REPLACE')\n"
                "_o.vertex_groups.active_index = 0\n_o.data.update()\n"
                "result = [g.name for g in _o.vertex_groups]\n")
ACTIVE_GROUP = ("import bpy\n_o = bpy.context.object\n"
                "result = _o.vertex_groups.active.name if _o.vertex_groups.active else None\n")


def test_tools_weight_paint_builtin_sample_vertex_group(b):
    """Sample Vertex Group (builtin.sample_vertex_group): picked in Touch's tool column, a Pencil
    tap on the cube shows the groups under it, and a tap on one makes it the active group."""
    data = MODE.listed()
    tool = [t for t in data["tools"] if t["id"] == "builtin.sample_vertex_group"][0]
    b.reset("TOUCH")
    _open(b)
    try:
        assert b.py(SECOND_GROUP) == ["Group", "Second"]
        how = tool_tests.pick(b, tool, data["tools"])
        assert b.py(ACTIVE_GROUP) == "Group"
        b.pencil_tap(b.view3d_point(*MODE.tap))
        time.sleep(0.6)
        rows = [v for v in b.find(text="Second") if v.visible[2] > 0]
        assert rows, ("Sample Vertex Group (picked %s): a Pencil tap on the cube showed no row "
                      "'Second' (Blender's menu of the groups under the Pencil)" % how)
        b.tap(rows[0])
        time.sleep(0.6)
        active = b.py(ACTIVE_GROUP)
        assert active == "Second", (
            "Sample Vertex Group: a tap on the menu's row 'Second' left the active group %r" % active)
        line = ("Sample Vertex Group: builtin.sample_vertex_group by its %s, a tap: Blender's menu "
                "of the groups under the Pencil; a tap on its row 'Second' made it the active "
                "group" % how)
        record = os.environ.get("SHARIT_TOOLS_OUT")
        if record:
            with open(record, "a") as f:
                f.write(line + "\n")
    finally:
        _close(b)
