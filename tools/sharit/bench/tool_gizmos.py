# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Where a gizmo tool's drag starts in a tool test (sculpt, 12-18; `tool_tests.Mode.start`).

A gizmo tool runs only when its drag starts on its gizmo; a drag elsewhere goes to the fallback
select tool (Blender's design). Blender draws the gizmo at the selection: `at_selection` starts
the drag at the selection's middle (the transform gizmo's middle: the view-plane move, the
trackball, the uniform scale); `on_gizmo` asks Blender's own gizmo pick
(`_sharit_frame.gizmo_part_at`, Edit Mesh's scan) around the selection's middle and starts at the
middle of the largest part that takes hold, for a gizmo whose middle takes nothing (a cage, a
handle off the selection)."""

import time

import tool_tests
import test_tools_edit_mesh as edit_mesh

# Any gizmo group, not one by name (`_want` None).
SCAN_ANY = edit_mesh.SCAN.replace("_g[0] == _want", "(_want is None or _g[0] == _want)")

# `%s`: Python that leaves `_c`, the selection's middle in world space.
MIDDLE = tool_tests.AREA + r'''
from bpy_extras.view3d_utils import location_3d_to_region_2d
%s
_p = location_3d_to_region_2d(_r, _a.spaces.active.region_3d, _c)
result = [_r.x + _p.x, _r.y + _p.y, _r.x, _r.y, _r.width, _r.height]
'''


def at_selection(middle):
    """A start at the selection's middle; `middle` leaves `_c` (world space)."""
    def start(b):
        x, y, rx, ry, rw, rh = b.py(MIDDLE % middle)
        time.sleep(0.5)
        return (x - rx) / rw, 1.0 - (y - ry) / rh
    return start


def on_gizmo(middle, want=None):
    """A start on the gizmo (`want`: its group's idname, or any), found around the selection."""
    def start(b):
        x0, y0, rx, ry, rw, rh = b.py(MIDDLE % middle)
        time.sleep(0.5)
        b.views()
        parts = b.py(SCAN_ANY % ((x0, y0, 400.0 * b.scale, 8.0 * b.scale, want),), timeout=120.0)
        assert parts, "no gizmo (%s) takes hold near the selection" % (want or "any")
        k, px0, py0, px1, py1 = max(parts, key=lambda p: (p[3] - p[1]) * (p[4] - p[2]))
        cx, cy = (px0 + px1) / 2.0, (py0 + py1) / 2.0
        return (cx - rx) / rw, 1.0 - (cy - ry) / rh
    return start
