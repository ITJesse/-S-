# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Edit Curve's tools (a Bézier curve) in Touch, one test per tool, made from Blender's tool
system and keymaps (`tool_tests.py`; the list: `tool_lists/edit_curve.json`).

The scene: a Bézier curve (Blender's Add > Curve > Bézier) stood up to face the view, cut into
more points and made larger so it spans the middle of the view (by script: set up, not under
test), in Edit Mode with all of it selected. A tap lands on the curve; a drag is a bent path
across it, so a box or a lasso encloses part of it and a draw or a pen tool has room for a curve
of its own.

The select tools start from all selected, so a tap or a box that picks part of the curve changes
the selection; their tests require that change (`changes`)."""

import time

import tool_gizmos
import tool_tests
import test_audit_probe as probe

# Blender's own Add (not under test): the curve lies on the ground along X; stood up toward the
# view (the -Y side faces it), cut into more points.
MAKE = ("bpy.ops.object.select_all(action='DESELECT')\n"
        "bpy.ops.curve.primitive_bezier_curve_add(location=(0.0, 0.0, 0.0), rotation=(1.5708, 0.0, 0.0))\n"
        "ob = bpy.context.object\nob.scale = (2.6, 2.6, 2.6)\n"
        "bpy.ops.object.mode_set(mode='EDIT')\n"
        "bpy.ops.curve.select_all(action='SELECT')\n"
        "bpy.ops.curve.subdivide(number_cuts=6)\n"
        "bpy.ops.object.mode_set(mode='OBJECT')\n")
SELECT_ALL = "bpy.ops.curve.select_all(action='SELECT')\n"

# What an Edit Curve tool can change: the points (where, how many, their handles, radius and
# tilt), which are selected, how many splines, the object's place, the 3D cursor. Read from the
# edit curve (Blender keeps Edit Mode's points in the curve's splines).
FINGERPRINT = r'''
import bpy
_o = bpy.context.object
_d = _o.data
_co = _h = _rad = _tilt = 0.0
_sel = []
_n = 0
for _s in _d.splines:
    for _p in _s.bezier_points:
        _co += abs(_p.co[0]) + 2.0 * abs(_p.co[1]) + 3.0 * abs(_p.co[2])
        _h += sum(abs(c) for c in _p.handle_left) + sum(abs(c) for c in _p.handle_right)
        _rad += _p.radius
        _tilt += _p.tilt
        if _p.select_control_point or _p.select_left_handle or _p.select_right_handle:
            _sel.append(_n)
        _n += 1
    for _p in _s.points:
        _co += abs(_p.co[0]) + 2.0 * abs(_p.co[1]) + 3.0 * abs(_p.co[2])
        _rad += _p.radius
        _tilt += _p.tilt
        if _p.select:
            _sel.append(_n)
        _n += 1
result = {"shape": round(_co, 3), "handles": round(_h, 3), "counts": [len(_d.splines), _n],
          "selection": [len(_sel), sum(_sel)], "radius": round(_rad, 3), "tilt": round(_tilt, 3),
          "object": [round(v, 4) for v in list(_o.location) + list(_o.rotation_euler) + list(_o.scale)],
          "cursor": [round(v, 4) for v in bpy.context.scene.cursor.location]}
'''


def _open(b):
    b.py(probe.SETUP_3D % {"make": probe._indent(MAKE), "mode": "EDIT",
                           "after": probe._indent(SELECT_ALL)})
    time.sleep(1.0)
    b.views()


def _close(b):
    b.key("ESC")
    b.py(probe.SETUP_3D % {"make": probe._indent("pass\n"), "mode": "", "after": probe._indent("pass\n")})


SELECTS = ("builtin.select", "builtin.select_box", "builtin.select_circle", "builtin.select_lasso")

# The gizmo tools' starts: Move's view-plane move at the selection's middle; the others' gizmos
# (Radius, Tilt and Randomize a handle off the selection, Scale Cage a cage) found by Blender's
# pick around it (`tool_gizmos`).
MIDDLE = ("_o = bpy.context.object\n"
          "_s = [p.co.copy() for sp in _o.data.splines for p in sp.bezier_points if p.select_control_point]\n"
          "_c = _o.matrix_world @ (sum(_s[1:], _s[0].copy()) / len(_s))\n")
STARTS = dict({"builtin.move": tool_gizmos.at_selection(MIDDLE)},
              **{t: tool_gizmos.on_gizmo(MIDDLE) for t in (
                  "builtin.radius", "builtin.tilt", "builtin.randomize", "builtin.scale_cage")})

MODE = tool_tests.Mode(
    key="edit_curve", context_mode="EDIT_CURVE", open=_open, close=_close,
    brush_keymaps=(), fingerprint=FINGERPRINT,
    tap=(0.50, 0.50), drag=((0.40, 0.46), (0.56, 0.50), (0.44, 0.55)),
    start=STARTS,
    changes=dict({t: ("selection",) for t in SELECTS},
                 **{"builtin.move": ("shape",), "builtin.radius": ("radius",), "builtin.tilt": ("tilt",),
                    "builtin.randomize": ("shape",), "builtin.scale_cage": ("shape",)}))

tool_tests.make(MODE, globals())
