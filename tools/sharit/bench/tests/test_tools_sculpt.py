# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Sculpt Mode's tools in Touch, one test per tool, made from Blender's tool system and
keymaps (`tool_tests.py`; the list: `tool_lists/sculpt.json`).

The scene: the default cube, subdivided and made larger so it fills the middle of the view (by
script: set up, not under test), in Sculpt Mode. A tap lands on the cube; a drag is a bent path
across its front, so a brush sculpts it, a box or a lasso encloses part of it, a line crosses it
and a filter has something to change."""

import time

import tool_tests
import test_audit_probe as probe

MAKE = ("import bmesh\n_bm = bmesh.new()\n_bm.from_mesh(ob.data)\n"
        "bmesh.ops.subdivide_edges(_bm, edges=_bm.edges[:], cuts=15, use_grid_fill=True)\n"
        "_bm.to_mesh(ob.data)\n_bm.free()\nob.scale = (2.4, 2.4, 2.4)\n")

# What a Sculpt Mode tool can change: where the vertices are and how many, the mask, the face
# sets, what is hidden, the colors, the object's place, the 3D cursor.
FINGERPRINT = r'''
import bpy
_o = bpy.context.object
_m = _o.data
def _sum(name, key="value"):
    _a = _m.attributes.get(name)
    if _a is None:
        return None
    _t = 0.0
    for _d in _a.data:
        _v = getattr(_d, key if hasattr(_d, key) else "color")
        _t += sum(_v) if hasattr(_v, "__len__") else float(_v)
    return round(_t, 3)
_co = 0.0
for _v in _m.vertices:
    _co += abs(_v.co[0]) + 2.0 * abs(_v.co[1]) + 3.0 * abs(_v.co[2])
_fs = _m.attributes.get(".sculpt_face_set")
result = {"shape": round(_co, 3), "counts": [len(_m.vertices), len(_m.polygons)],
          "mask": _sum(".sculpt_mask"),
          "face_sets": [len(set(d.value for d in _fs.data)), sum(d.value for d in _fs.data)] if _fs else None,
          "hidden": [_sum(".hide_vert"), _sum(".hide_poly")],
          "colors": [_sum(a.name) for a in _m.color_attributes],
          "object": [round(v, 4) for v in list(_o.location) + list(_o.rotation_euler) + list(_o.scale)],
          "cursor": [round(v, 4) for v in bpy.context.scene.cursor.location]}
'''


# Edit Face Set (the manual, `sculpt_paint/sculpting/tools/edit_face_set.rst`): its default mode
# "grows the face sets boundary by one face": a mesh that is one face set has no boundary. The
# cube is given a face set per side (by script: Face Sets > Initialize by Normals; set up, not
# under test), and the drag starts on one side.
FACE_SETS = (tool_tests.AREA + "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
             "    bpy.ops.sculpt.face_sets_init(mode='NORMALS')\n"
             "_fs = bpy.context.object.data.attributes.get('.sculpt_face_set')\n"
             "result = len(set(d.value for d in _fs.data)) if _fs else 0\n")


def _face_sets(b):
    count = b.py(FACE_SETS)
    assert count > 1, "the set-up's cube has %r face sets, not one per side" % (count,)


def _open(b):
    b.py(probe.SETUP_3D % {"make": probe._indent(MAKE), "mode": "SCULPT", "after": probe._indent("pass\n")})
    time.sleep(1.0)
    b.views()


def _close(b):
    b.key("ESC")
    b.py(probe.SETUP_3D % {"make": probe._indent("pass\n"), "mode": "", "after": probe._indent("pass\n")})


MODE = tool_tests.Mode(
    key="sculpt", context_mode="SCULPT", open=_open, close=_close,
    brush_keymaps=("Sculpt",), fingerprint=FINGERPRINT,
    tap=(0.50, 0.50), drag=((0.46, 0.46), (0.56, 0.50), (0.47, 0.55)),
    prepare={"builtin.face_set_edit": _face_sets})

tool_tests.make(MODE, globals())


HAS_FACE_SETS = "import bpy\nresult = '.sculpt_face_set' in bpy.context.object.data.attributes\n"


def test_tools_sculpt_edit_face_set_without_face_sets_does_nothing(b):
    """Edit Face Set on a mesh with no face sets (the cube as it comes): Blender's own Grow does
    nothing there, so the tool test's set-up gives the cube a face set per side. Blender's code
    (`edit_is_operation_valid`, `sculpt_face_set.cc`): "If a mesh does not have the face set
    attribute, growing or shrinking the face set will have no effect, exit early": the operator
    is cancelled, with no report and no undo step. Picked and used by touch as in the tool test;
    this test holds Blender to that, so the tool test's set-up is not hiding a fault. (A touch
    that never reached Blender would look the same: the tool test is what proves the route.)"""
    data = MODE.listed()
    tool = [t for t in data["tools"] if t["id"] == "builtin.face_set_edit"][0]
    b.reset("TOUCH")
    _open(b)
    try:
        assert b.py(HAS_FACE_SETS) is False, "the cube as it comes has a face set attribute"
        tool_tests.pick(b, tool, data["tools"])
        before, data_before = b.py(tool_tests.RAN), b.py(FINGERPRINT)
        b.pencil_path([b.view3d_point(*p) for p in MODE.drag], ms=700, pressure=0.6, settle=0.2)
        time.sleep(0.6)
        after, data_after = b.py(tool_tests.RAN), b.py(FINGERPRINT)
        assert not after["modal"], "Edit Face Set is still running: %r" % (after["modal"],)
        assert after["undo"] == before["undo"] and after["undo_at"] == before["undo_at"], (
            "Edit Face Set on a mesh with no face sets made an undo step %r: Blender's Grow "
            "exits early there" % (after["undo"][len(before["undo"]):],))
        assert data_after == data_before, (
            "Edit Face Set on a mesh with no face sets changed %s" % [
                k for k in data_before if data_before[k] != data_after.get(k)])
        assert b.py(HAS_FACE_SETS) is False, "Edit Face Set made face sets where there were none"
    finally:
        _close(b)
