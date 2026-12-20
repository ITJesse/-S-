# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
A Pencil press on the Move gizmo's arrow in Edit Mode (GitHub issue 9, beta 1.02: "a Pencil press
on a move axis makes the vertex jump to the press"). The manual (`editors/3dview/display/gizmo.rst`,
Object Gizmos, Move: "click and drag one of the arrows to move along that axis";
`scene_layout/object/editing/transform/move.rst`): the selection follows the pointer's travel
along the axis, from where the drag began. So the vertex moves by the drag, along X only, and does
not first jump to where the Pencil came down.

Judged by the mesh: the default cube in Edit Mode, one vertex selected, the Move tool (its gizmo at
the vertex). The Pencil comes down on the X arrow (inside Blender's own pick of it) and drags 60 and
then 120 points along the arrow's direction on screen. The vertex follows along X only (its Y and
Z do not change), and ends the same small distance behind the Pencil both times (`LAG_MOST`). Two cases: the Pencil
first in the app (no pointer before it) and after a finger's tap elsewhere (the last pointer far
from the arrow).
"""

import time

import test_input_table as table
import test_work_with_objects as wwo

VERT = (1.0, 1.0, 1.0)

SETUP = r'''
import bpy, bmesh
_o = bpy.data.objects['Cube']
if bpy.context.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT')
_o.select_set(True)
bpy.context.view_layer.objects.active = _o
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_mode(type='VERT')
_bm = bmesh.from_edit_mesh(_o.data)
for _v in _bm.verts:
    _v.select = (_v.co - __import__('mathutils').Vector(%r)).length < 1e-4
_bm.select_flush_mode()
bmesh.update_edit_mesh(_o.data)
_t = bpy.context.scene.tool_settings
_t.use_snap = False
bpy.context.scene.transform_orientation_slots[0].type = 'GLOBAL'
result = [list(v.co) for v in _bm.verts if v.select]
''' % (VERT,)

SELECTED = r'''
import bpy, bmesh
_bm = bmesh.from_edit_mesh(bpy.data.objects['Cube'].data)
result = [[round(c, 5) for c in v.co] for v in _bm.verts if v.select]
'''


def _setup(b):
    b.reset()
    chosen = b.py(SETUP)
    assert len(chosen) == 1, chosen
    wwo._tool(b, "builtin.move")
    time.sleep(0.6)


def _arrow(b):
    """The vertex on screen, the X axis's direction on screen (unit), the points one world unit
    along X spans there, and how far out Blender's own pick takes the X arrow (points)."""
    o = b.world_point(VERT)
    x = b.world_point((VERT[0] + 1.0, VERT[1], VERT[2]))
    d = (x[0] - o[0], x[1] - o[1])
    length = (d[0] ** 2 + d[1] ** 2) ** 0.5
    d = (d[0] / length, d[1] / length)
    reach = wwo._reach(b, o, d)
    assert reach is not None, "no handle along the X axis from the vertex"
    return o, d, length, reach


# -=S=- (sculpt, 12-14) The move starts from where the Pencil came down (`transform_generics.cc`,
# a drag's start), so the arrow stays under the tip: the vertex ends within a few points of the
# drag (the limit below: the pick's own slack and the view's perspective). Before, the vertex
# trailed by a constant 20 points with the Pencil (14 with a finger): the travel before the drag
# was recognized was not given to the move. A jump to the press (GitHub issue 9) would be a
# vertex ahead of the drag, or a distance that changes with the drag's length.
LAG_MOST = 4.0


def _hold_then_drag(b, start, end, hold_ms, ms=700, pressure=0.6):
    """The Pencil down at `start`, still for `hold_ms`, then along to `end` and up."""
    samples = [(0, 1, "b", start[0], start[1], pressure)]
    for t in range(100, hold_ms + 1, 100):
        samples.append((t, 1, "m", start[0], start[1], pressure))
    steps = max(2, ms // 16)
    for i in range(1, steps + 1):
        f = i / steps
        samples.append((hold_ms + int(ms * f), 1, "m", start[0] + (end[0] - start[0]) * f,
                        start[1] + (end[1] - start[1]) * f, pressure))
    samples.append((hold_ms + ms + 60, 1, "e", end[0], end[1], 0.0))
    b.touch(samples)
    time.sleep(0.3)


def _lag(b, after_finger, points, hold_ms=0):
    """The Pencil down on the X arrow (held still `hold_ms` first) and `points` along it: how
    many points the vertex's move along X falls short of the drag."""
    _setup(b)
    if after_finger:
        b.work_with("FINGERS")
        b.tap(table._free_point(b))  # (The last pointer a finger's, away from the arrow.)
        _setup(b)  # (The tap on empty space deselected: chosen again.)
    b.work_with("PENCIL")
    o, d, unit, reach = _arrow(b)
    before = b.py(SELECTED)[0]
    start = (o[0] + d[0] * (reach - 6.0), o[1] + d[1] * (reach - 6.0))
    end = (start[0] + d[0] * points, start[1] + d[1] * points)
    if hold_ms:
        _hold_then_drag(b, start, end, hold_ms)
    else:
        b.pencil_path([start, end], ms=700, pressure=0.6)
    time.sleep(0.6)
    after = b.py(SELECTED)[0]
    moved = [after[i] - before[i] for i in range(3)]
    assert abs(moved[1]) < 1e-3 and abs(moved[2]) < 1e-3, \
        "the arrow's drag moved off X: %r (from %r)" % (moved, before)
    # (The vertex on screen now against the drag's end: the pointer is `reach - 6` points out
    # along the arrow from where it took it, so any more is the lag. Read on screen, so the
    # view's perspective is in it.)
    now = b.world_point(after)
    apart = ((now[0] - end[0]) ** 2 + (now[1] - end[1]) ** 2) ** 0.5
    return apart - (reach - 6.0)


def _drag(b, after_finger, hold_ms=0):
    short, long = _lag(b, after_finger, 60.0, hold_ms), _lag(b, after_finger, 120.0, hold_ms)
    for points, lag in ((60, short), (120, long)):
        assert -4.0 <= lag <= LAG_MOST, (
            "a drag of %d points on the arrow left the vertex %.1f points behind the Pencil "
            "(a jump to the press is a negative one)" % (points, lag))
    assert abs(short - long) <= 5.0, (
        "the vertex's distance behind the Pencil changes with the drag: %.1f points after 60, "
        "%.1f after 120" % (short, long))


def test_a_pencil_drag_on_the_move_arrow_moves_the_vertex_by_the_drag(b):
    """The Pencil, first pointer in the app: down on the X arrow and along it (60 points, then
    120): the vertex follows along X only, the same small distance behind both times, no jump."""
    _drag(b, after_finger=False)


def test_after_a_finger_elsewhere_the_pencil_on_the_arrow_does_not_jump(b):
    """A finger's tap far from the arrow first, then the same two drags: the vertex follows the
    Pencil, not a jump to where it came down."""
    _drag(b, after_finger=True)


def test_a_pencil_held_on_the_move_arrow_then_dragged_does_not_jump(b):
    """The tester's gesture (issue 9: "the vert jumps to the point I click&hold"): the Pencil
    down on the X arrow, held still 800 ms, then along it (60 points, then 120). The vertex
    follows along X only, the same small distance behind both times, no jump to the press."""
    _drag(b, after_finger=False, hold_ms=800)
