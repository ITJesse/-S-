# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- The Edit Curves tools in Touch, one test per tool, made from Blender's tool system and
keymaps (`tool_tests.py`; the list: `tool_lists/edit_curves.json`).

The scene: the default cube made larger so it fills the middle of the view, with Blender's Empty
Hair bound to it (Add > Curves > Empty Hair) and a grid of short curves made by script standing out
of its front, toward the view (set up, not under test), in Edit Curves with all of it selected. A
tap lands on the curves; a drag is a bent path across them, so a box or a lasso encloses some, and
a transform moves them.

The select tools start from all selected, so a tap or a box that picks part of them changes the
selection; their tests require that change (`changes`)."""

import time

import tool_gizmos
import tool_tests
import test_audit_probe as probe

HAIR = ("bpy.ops.object.select_all(action='DESELECT')\n"
        "ob.select_set(True)\nbpy.context.view_layer.objects.active = ob\n"
        "bpy.ops.object.curves_empty_hair_add()\n"
        "_h = bpy.context.object\n_c = _h.data\n"
        "_c.add_curves([4] * 144)\n"
        "for _i in range(144):\n"
        "    _x = -0.8 + 1.6 * (_i % 12) / 11.0\n"
        "    _z = -0.8 + 1.6 * (_i // 12) / 11.0\n"
        "    for _j in range(4):\n"
        "        _c.points[_i * 4 + _j].position = (_x, -1.0 - 0.12 * _j, _z)\n"
        "_c.update_tag()\n")

MAKE = "ob.scale = (2.4, 2.4, 2.4)\n" + HAIR

FINGERPRINT = r'''
import bpy
_o = bpy.context.object
_c = _o.data
_pos = 0.0
for _p in _c.points:
    _v = _p.position
    _pos += abs(_v[0]) + 2.0 * abs(_v[1]) + 3.0 * abs(_v[2])
_sel = _c.attributes.get(".selection")
_s = None
if _sel is not None:
    _s = round(sum(float(d.value) for d in _sel.data), 3)
_rad = _c.attributes.get("radius")
result = {"positions": round(_pos, 3), "counts": [len(_c.curves), len(_c.points)],
          "selection": [_c.selection_domain, _s],
          "radius": round(sum(d.value for d in _rad.data), 4) if _rad else None,
          "object": [round(v, 4) for v in list(_o.location) + list(_o.rotation_euler) + list(_o.scale)],
          "cursor": [round(v, 4) for v in bpy.context.scene.cursor.location]}
'''


def _open(b):
    b.py(probe.SETUP_3D % {"make": probe._indent(MAKE), "mode": "EDIT", "after": probe._indent("bpy.ops.curves.select_all(action='SELECT')\n")})
    time.sleep(1.0)
    b.views()


def _close(b):
    b.key("ESC")
    b.py(probe.SETUP_3D % {"make": probe._indent("pass\n"), "mode": "", "after": probe._indent("pass\n")})


SELECTS = ("builtin.select", "builtin.select_box", "builtin.select_circle", "builtin.select_lasso")

# Radius's and Tilt's gizmos (a handle off the selection) found by Blender's pick around the
# selection's middle (`tool_gizmos`).
MIDDLE = ("_o = bpy.context.object\n"
          "_s = [p.position.copy() for p in _o.data.points]\n"
          "_c = _o.matrix_world @ (sum(_s[1:], _s[0].copy()) / len(_s))\n")

MODE = tool_tests.Mode(
    key="edit_curves", context_mode="EDIT_CURVES", open=_open, close=_close,
    brush_keymaps=(), fingerprint=FINGERPRINT,
    tap=(0.50, 0.50), drag=((0.44, 0.46), (0.56, 0.50), (0.45, 0.55)),
    start={t: tool_gizmos.on_gizmo(MIDDLE) for t in ("builtin.radius", "builtin.tilt")},
    changes=dict({t: ("selection",) for t in SELECTS}, **{"builtin.radius": ("radius",)}))

tool_tests.make(MODE, globals())
