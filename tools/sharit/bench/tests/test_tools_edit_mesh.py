# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Edit Mesh's tools in Touch, one test per tool, made from Blender's tool system and
keymaps (`tool_tests.py`; the list: `tool_lists/edit_mesh.json`).

The scene: the default cube, cut three times along each edge and made larger so it fills the
middle of the view (by script: set up, not under test), in Edit Mode with all of it selected. A
tap lands on the cube; a drag is a bent path across its front, so a box or a lasso encloses part
of it, a knife or a loop cut crosses it, and a transform moves what is selected.

The select tools start from all selected, so a tap or a box that picks part of the cube changes
the selection; their tests require that change (`changes`), not only the operator and its undo
step."""

import json
import os
import time

import tool_tests
import test_audit_probe as probe

MAKE = ("import bmesh\n_bm = bmesh.new()\n_bm.from_mesh(ob.data)\n"
        "bmesh.ops.subdivide_edges(_bm, edges=_bm.edges[:], cuts=3, use_grid_fill=True)\n"
        "_bm.to_mesh(ob.data)\n_bm.free()\nob.scale = (2.4, 2.4, 2.4)\n")
SELECT_ALL = ("bpy.ops.mesh.select_mode(type='VERT')\n"
              "bpy.ops.mesh.select_all(action='SELECT')\n")

# What an Edit Mesh tool can change: where the vertices are and how many edges and faces, what is
# selected (how many of each, and which), what is hidden, the edges' marks, the object's place,
# the 3D cursor. Read from the edit mesh (bmesh), as the mesh data lags in Edit Mode.
FINGERPRINT = r'''
import bpy, bmesh
_o = bpy.context.object
_bm = bmesh.from_edit_mesh(_o.data)
_co = 0.0
for _v in _bm.verts:
    _co += abs(_v.co[0]) + 2.0 * abs(_v.co[1]) + 3.0 * abs(_v.co[2])
def _sel(_seq):
    _s = [_e.index for _e in _seq if _e.select]
    return [len(_s), sum(_s)]
_seam = sum(1 for _e in _bm.edges if _e.seam)
_sharp = sum(1 for _e in _bm.edges if not _e.smooth)
result = {"shape": round(_co, 3), "counts": [len(_bm.verts), len(_bm.edges), len(_bm.faces)],
          "selection": [_sel(_bm.verts), _sel(_bm.edges), _sel(_bm.faces)],
          "hidden": [sum(1 for _v in _bm.verts if _v.hide), sum(1 for _f in _bm.faces if _f.hide)],
          "marks": [_seam, _sharp],
          "object": [round(v, 4) for v in list(_o.location) + list(_o.rotation_euler) + list(_o.scale)],
          "cursor": [round(v, 4) for v in bpy.context.scene.cursor.location]}
# No reference to the edit mesh may outlive this read: a BMesh wrapper the collector frees later,
# after a tool has changed the mesh or Edit Mode has ended, crashed Blender (`bpy_bmesh_dealloc`).
del _bm, _v
'''


# Rip Region (`mesh.rip_move`) rips vertices and edges: with faces selected Blender cancels it
# ("Cannot rip faces", `editmesh_rip.cc`), and the scene has all selected. The vertex at the
# middle of the cube's front (the -Y side, toward the view) is selected alone (by script: set up,
# not under test), and the drag starts beside it.
ONE_VERTEX = r'''
import bpy, bmesh
_o = bpy.context.object
_bm = bmesh.from_edit_mesh(_o.data)
for _e in list(_bm.verts) + list(_bm.edges) + list(_bm.faces):
    _e.select_set(False)
_v = min(_bm.verts, key=lambda v: (v.co.x) ** 2 + (v.co.y + 1.0) ** 2 + (v.co.z) ** 2)
_v.select_set(True)
_bm.select_flush_mode()
bmesh.update_edit_mesh(_o.data)
result = [0, sum(1 for v in _bm.verts if v.select), [round(c, 3) + 0.0 for c in _v.co]]
del _bm, _v, _e
'''


# A gizmo tool runs only when the drag starts on its gizmo; a drag elsewhere goes to the fallback
# select tool (Blender's design). Move's, Inset's, Extrude Region's and Shear's gizmos take a drag
# from the selection's middle: one face on the cube's front is selected and made active (by
# script: set up, not under test), and the drag starts at its center.
ACTIVE_FACE = tool_tests.AREA + r'''
import bmesh, mathutils
from bpy_extras.view3d_utils import location_3d_to_region_2d
_o = bpy.context.object
_bm = bmesh.from_edit_mesh(_o.data)
for _e in list(_bm.verts) + list(_bm.edges) + list(_bm.faces):
    _e.select_set(False)
_f = min(_bm.faces, key=lambda f: (f.calc_center_median() - mathutils.Vector((-0.25, -1.0, 0.25))).length)
_f.select_set(True)
_bm.faces.active = _f
_bm.select_history.clear()
_bm.select_history.add(_f)
_c = _o.matrix_world @ _f.calc_center_median()
bmesh.update_edit_mesh(_o.data)
del _bm, _f, _e
_p = location_3d_to_region_2d(_r, _a.spaces.active.region_3d, _c)
result = [_p.x / _r.width, 1.0 - _p.y / _r.height]
'''


def _active_face(b):
    x, y = b.py(ACTIVE_FACE)
    assert 0.2 < x < 0.8 and 0.2 < y < 0.8, "the active face's center is at %r, not in the view" % ((x, y),)
    time.sleep(0.3)
    return x, y


def _one_vertex(b):
    got = b.py(ONE_VERTEX)
    assert got[1] == 1 and got[2] == [0.0, -1.0, 0.0], "the set-up selected %r" % (got,)


def _open(b):
    b.py(probe.SETUP_3D % {"make": probe._indent(MAKE), "mode": "EDIT",
                           "after": probe._indent(SELECT_ALL)})
    time.sleep(1.0)
    b.views()


def _close(b):
    b.key("ESC")
    b.py(probe.SETUP_3D % {"make": probe._indent("pass\n"), "mode": "", "after": probe._indent("pass\n")})


FROM_FACE = ("builtin.move", "builtin.inset_faces", "builtin.extrude_region", "builtin.shear")
# The gizmo tools: Blender draws each one's gizmo off the selection (the handle-normal gizmo is a 2D
# button drawn off the active element along its normal, `view3d_gizmo_tool_generic.cc`), and its
# drag runs only when it starts on the gizmo. After the tool is picked, the test asks Blender's
# own gizmo pick (`_sharit_frame.gizmo_part_at`) at every point around the selection and keeps
# where the tool's gizmo takes hold, twice: with Work with set to Pencil (the plain pick, what
# Blender takes from a mouse or the Pencil) and set to Fingers with a finger the last pointer
# (the pick with Touch's finger reach, `WM_ios_gizmo_finger_reach_px`: what a finger takes). The
# Pencil's drag starts at the middle of the plain pick's largest part. Each part's size in
# points, both ways, goes to `SHARIT_GIZMO_OUT`.
WIDGETS = {t: "VIEW3D_GGT_tool_generic_handle_normal" for t in (
    "builtin.bevel", "builtin.edge_slide", "builtin.extrude_along_normals",
    "builtin.extrude_individual", "builtin.extrude_manifold", "builtin.push_pull",
    "builtin.randomize", "builtin.shrink_fatten", "builtin.smooth")}
WIDGETS["builtin.rip_region"] = "VIEW3D_GGT_tool_generic_handle_free"
WIDGETS["builtin.spin"] = "MESH_GGT_spin"

SELECTED = tool_tests.AREA + r'''
import bmesh
from bpy_extras.view3d_utils import location_3d_to_region_2d
_o = bpy.context.object
_bm = bmesh.from_edit_mesh(_o.data)
_s = [_v.co.copy() for _v in _bm.verts if _v.select]
del _bm
_c = _o.matrix_world @ (sum(_s[1:], _s[0].copy()) / len(_s))
_p = location_3d_to_region_2d(_r, _a.spaces.active.region_3d, _c)
result = [_r.x + _p.x, _r.y + _p.y, _r.x, _r.y, _r.width, _r.height]
'''

# Coarse, then every pixel around what the coarse pass hit (window pixels, y up). Each gizmo is a
# patch of hits: the patches of one group's part are told apart by touching (a group's gizmos can
# share a part number: Spin's six buttons are all part 0). Each patch: its part, its box.
SCAN = r'''
import _sharit_frame
_x0, _y0, _reach, _coarse, _want = %r
_seen = set()
def _hit(_x, _y):
    _g = _sharit_frame.gizmo_part_at(int(_x), int(_y))
    return _g[1] if _g and _g[0] == _want else None
_n = int(_reach / _coarse)
_seeds = [(int(_x0 + _i * _coarse), int(_y0 + _j * _coarse))
          for _i in range(-_n, _n + 1) for _j in range(-_n, _n + 1)]
_seeds = [(_x, _y, _hit(_x, _y)) for _x, _y in _seeds]
_patches = []
for _sx, _sy, _sp in _seeds:
    if _sp is None or (_sx, _sy) in _seen:
        continue
    _box, _todo = [_sx, _sy, _sx, _sy], [(_sx, _sy)]
    _seen.add((_sx, _sy))
    while _todo:
        _x, _y = _todo.pop()
        _box = [min(_box[0], _x), min(_box[1], _y), max(_box[2], _x), max(_box[3], _y)]
        for _q in ((_x + 1, _y), (_x - 1, _y), (_x, _y + 1), (_x, _y - 1)):
            if _q not in _seen and _hit(*_q) == _sp:
                _seen.add(_q)
                _todo.append(_q)
    _patches.append([_sp] + _box)
result = sorted(_patches)
'''


# Both toggles: Spin's gizmo goes with Active Tools (V3D_GIZMO_HIDE_TOOL), the generic handles
# with Active Object (V3D_GIZMO_HIDE_CONTEXT, `view3d_gizmo_tool_generic.cc`'s poll).
GIZMO_TOOL_SHOWN = (tool_tests.AREA + "_a.spaces.active.show_gizmo_tool = %r\n"
                    "_a.spaces.active.show_gizmo_context = %r\n_a.tag_redraw()\nresult = None\n")

# Spin's "+" buttons shown: two for each axis in the tool's Axis setting (Blender's default: Z only,
# `editmesh_extrude_spin_gizmo.cc`: `RNA_def_enum_flag(... "axis" ..., (1 << 2))`).
SPIN_AXES = (tool_tests.AREA + "_t = bpy.context.workspace.tools.from_space_view3d_mode("
             "'EDIT_MESH', create=False)\n"
             "_g = _t.gizmo_group_properties('MESH_GGT_spin')\n_was = sorted(_g.axis)\n"
             "_g.axis = set(%r)\n_a.tag_redraw()\nresult = _was\n")


def _drawn(b, patches):
    """How big each gizmo is drawn, in points: the box of the pixels of the app's own picture
    (`b.picture`) that change when the tool's gizmo is hidden (the 3D view's Tool gizmo toggle),
    within 12 points of where Blender's pick takes it."""
    import pixels  # noqa: F401 (the bench's PNG reader, through b.picture)
    shown = b.picture("gizmo_shown")
    b.py(GIZMO_TOOL_SHOWN % (False, False))
    time.sleep(1.0)
    try:
        hidden = b.picture("gizmo_hidden")
    finally:
        b.py(GIZMO_TOOL_SHOWN % (True, True))
        time.sleep(0.3)
    width, height, rows, bpp, bpc = shown
    rows_h = hidden[2]
    per_pt = b.picture_scale(shown, b.screen[2])
    # Anywhere on the picture (every 4th pixel), to tell "the toggle changed nothing on the screen"
    # from "it changed something away from the pick".
    anywhere = sum(1 for py in range(0, height, 4) for px in range(0, width * bpp, 4 * bpp)
                   if max(abs(rows[py][px + i * bpc] - rows_h[py][px + i * bpc])
                          for i in range(3)) > 24)
    out = []
    for part, x0, y0, x1, y1 in patches:
        (l, t), (r, bot) = b.region_point(x0, y1), b.region_point(x1, y0)
        box = None
        for py in range(max(0, int((t - 12) * per_pt)), min(height, int((bot + 12) * per_pt))):
            a, c = rows[py], rows_h[py]
            for px in range(max(0, int((l - 12) * per_pt)), min(width, int((r + 12) * per_pt))):
                at = px * bpp
                if max(abs(a[at + i * bpc] - c[at + i * bpc]) for i in range(3)) > 24:
                    box = [px, py, px, py] if box is None else [
                        min(box[0], px), min(box[1], py), max(box[2], px), max(box[3], py)]
        out.append({"part": part, "w": round((box[2] - box[0] + 1) / per_pt, 1) if box else 0,
                    "h": round((box[3] - box[1] + 1) / per_pt, 1) if box else 0,
                    "changed_anywhere": anywhere})
    return out


def _on_gizmo(tool_id, own_selection=False):
    """A start: the tool's gizmo, found by Blender's pick around the selection (an active face on
    the front, or the tool's own set-up's selection)."""
    def start(b):
        if not own_selection:
            b.py(ACTIVE_FACE)
        time.sleep(0.5)
        b.views()
        x0, y0, rx, ry, rw, rh = b.py(SELECTED)
        how = (x0, y0, (400.0 if os.environ.get("SHARIT_GIZMO_OUT") else 220.0) * b.scale,
               (8.0 if os.environ.get("SHARIT_GIZMO_OUT") else 6.0) * b.scale, WIDGETS[tool_id])
        b.work_with("FINGERS")
        try:
            finger = b.py(SCAN % (how,), timeout=120.0)
        finally:
            b.work_with(b.WORK_WITH)
        parts = b.py(SCAN % (how,), timeout=120.0)
        assert parts, "no part of %s's gizmo (%s) is near the selection" % (
            tool_id, WIDGETS[tool_id])

        def sizes(found):
            return [{"part": k, "w": round((x1 - x0_ + 1) / b.scale, 1),
                     "h": round((y1 - y0_ + 1) / b.scale, 1)} for k, x0_, y0_, x1, y1 in found]
        record = os.environ.get("SHARIT_GIZMO_OUT")
        if record:
            with open(record, "a") as f:
                f.write(json.dumps({"tool": tool_id, "gizmo": WIDGETS[tool_id], "axes": "default",
                                    "plain": sizes(parts), "finger": sizes(finger),
                                    "drawn": _drawn(b, parts), "pixels_per_point": b.scale})
                        + "\n")
            if tool_id == "builtin.spin":
                # All six "+" buttons, an axis at a time, so each patch is known by its axis.
                was = b.py(SPIN_AXES % (("X",),))
                try:
                    for axis in "XYZ":
                        b.py(SPIN_AXES % ((axis,),))
                        time.sleep(0.5)
                        b.work_with("FINGERS")
                        try:
                            finger_a = b.py(SCAN % (how,), timeout=120.0)
                        finally:
                            b.work_with(b.WORK_WITH)
                        plain_a = b.py(SCAN % (how,), timeout=120.0)
                        with open(record, "a") as f:
                            f.write(json.dumps({"tool": tool_id, "gizmo": WIDGETS[tool_id],
                                                "axes": axis, "plain": sizes(plain_a),
                                                "finger": sizes(finger_a),
                                                "drawn": _drawn(b, plain_a),
                                                "pixels_per_point": b.scale}) + "\n")
                finally:
                    b.py(SPIN_AXES % (tuple(was),))
                    time.sleep(0.5)
        k, x0_, y0_, x1, y1 = max(parts, key=lambda p: (p[3] - p[1]) * (p[4] - p[2]))
        cx, cy = (x0_ + x1) / 2.0, (y0_ + y1) / 2.0
        return (cx - rx) / rw, 1.0 - (cy - ry) / rh
    return start


SELECTS = ("builtin.select", "builtin.select_box", "builtin.select_circle", "builtin.select_lasso")

MODE = tool_tests.Mode(
    key="edit_mesh", context_mode="EDIT_MESH", open=_open, close=_close,
    brush_keymaps=(), fingerprint=FINGERPRINT,
    tap=(0.50, 0.50), drag=((0.46, 0.46), (0.56, 0.50), (0.47, 0.55)),
    prepare={"builtin.rip_region": _one_vertex},
    start=dict({t: _active_face for t in FROM_FACE},
               **{t: _on_gizmo(t, own_selection=(t == "builtin.rip_region")) for t in WIDGETS}),
    changes={t: ("selection",) for t in SELECTS})

tool_tests.make(MODE, globals())
