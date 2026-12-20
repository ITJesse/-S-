# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""A touch lands where it is when the window's pixels per point are not the screen's scale
(GitHub issue 34, the master's X2, 12-14).

The report (iPad Air 11-inch): the finger and the Pencil land off in the 3D view and in Sculpt
Mode, right in the node editor. The reporter's screenshots are 2745 x 1908 where that iPad is
2360 x 1640: Display Zoom set to "More Space". There the Metal view's drawable, which is Blender's
window, is not points x the screen's scale, and GHOST turned a touch's points into pixels with the
screen's scale (`scalePointToWindow`), so every touch landed off by their ratio, more the further
from the top left. The node canvas measures its own ratio and was right.

The bench has the case by setting the window view's content scale apart from the screen's
(`_sharit_frame.view_scale`, 1.72 = 2360 / 1373, the iPad's More Space ratio): Blender's window
becomes points x 1.72 pixels. A finger tap on an object near the bottom right of the 3D view (a
left click, Blender's `view3d.select`) must select that object.
"""

import time

ZOOM = 1.72
SETUP = (
    "from bpy_extras import view3d_utils\n"
    "bpy.ops.object.select_all(action='DESELECT')\n"
    "_a = max((a for a in bpy.context.window.screen.areas if a.type == 'VIEW_3D'),"
    " key=lambda a: a.width * a.height)\n"
    "_r = next(r for r in _a.regions if r.type == 'WINDOW')\n"
    "_rv = _a.spaces.active.region_3d\n"
    "_m = bpy.data.meshes.new('ZoomFar')\n"
    "import bmesh\n_bm = bmesh.new()\nbmesh.ops.create_cube(_bm, size=0.4)\n_bm.to_mesh(_m)\n_bm.free()\n"
    "_o = bpy.data.objects.new('ZoomFar', _m)\n"
    "bpy.context.scene.collection.objects.link(_o)\n"
    "_p = (_r.width * 0.78, _r.height * 0.22)\n"
    "_o.location = view3d_utils.region_2d_to_location_3d(_r, _rv, _p, (0.0, 0.0, 0.0))\n"
    "bpy.ops.ed.undo_push(message='zoom far')\n"
    "result = 1\n")
POINT = (
    "from bpy_extras import view3d_utils\n"
    "_a = max((a for a in bpy.context.window.screen.areas if a.type == 'VIEW_3D'),"
    " key=lambda a: a.width * a.height)\n"
    "_r = next(r for r in _a.regions if r.type == 'WINDOW')\n"
    "_p = view3d_utils.location_3d_to_region_2d(_r, _a.spaces.active.region_3d,"
    " bpy.data.objects['ZoomFar'].matrix_world.translation)\n"
    "result = [_r.x + _p.x, _r.y + _p.y, bpy.context.window.width]\n")
WIDTH = "result = bpy.context.window.width"
SELECTED = "result = sorted(o.name for o in bpy.context.selected_objects)"
SCALE = "import _sharit_frame\nresult = _sharit_frame.view_scale(%r)"
REMOVE = ("_o = bpy.data.objects.get('ZoomFar')\n"
          "if _o:\n    bpy.data.objects.remove(_o)\nresult = 1\n")


def _screen_point(b, x_px, y_px, per_point):
    """Blender's window pixels (y up) as screen points, with the window's own pixels per point."""
    b.views()
    sx, sy, sw, sh = b.screen
    return (sx + x_px / per_point, sy + sh - y_px / per_point)


def test_a_tap_lands_where_it_is_under_display_zoom(b):
    b.reset()
    width_pt = None
    try:
        b.views()
        width_pt = b.screen[2]
        b.py(SCALE % ZOOM)
        # Blender's window follows the drawable: points x 1.72 pixels wide.
        b.wait_until(lambda: abs(b.py(WIDTH) - width_pt * ZOOM) < 4.0, timeout=8.0,
                     what="Blender's window at %.2f pixels a point (%r px)" % (ZOOM, b.py(WIDTH)))
        # (Measured: Blender's window width over the screen's points, not GHOST's own answer.)
        per_point = b.py(WIDTH) / width_pt
        time.sleep(0.6)
        assert b.py(SETUP) == 1
        time.sleep(0.6)
        x, y, _w = b.py(POINT)
        b.tap(_screen_point(b, x, y, per_point), settle=0.6)
        assert b.py(SELECTED) == ["ZoomFar"], (
            "a tap on ZoomFar near the 3D view's bottom right selected %r" % b.py(SELECTED))
    finally:
        b.py(REMOVE)
        b.py(SCALE % 0.0)
        if width_pt:
            b.wait_until(lambda: abs(b.py(WIDTH) - width_pt * 2.0) < 4.0, timeout=8.0,
                         what="Blender's window back at the screen's scale")
