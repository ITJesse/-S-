# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- A finger drags a handle of a native curve's point (sculpt, 12-16).

The curve fix (12-15, `SKCurveView` claims a touch that starts on a point or a handle from the
scroll view around it) was tested by dragging points; a handle is the same claim but nothing had
dragged one. The manual (`modeling/modifiers/generate/bevel.rst`, Custom Profile; the profile
widget, `interface/controls/templates/curve.rst`): a selected point with Free or Aligned handles
shows its two handles, and dragging one bends the profile there.

A cube with a Bevel modifier, Custom profile, one point between the ends with Free handles (made
by script; the drag is the test). In the Properties' Modifiers tab: a tap on the point selects it
and shows its handles; a finger's drag on a handle moves that handle, the profile Blender samples
changes, the point itself and the other handle stay, and the panel does not scroll.
"""

import time

import test_audit_probe as probe

MAKE = ("_m = ob.modifiers.new('Bevel', 'BEVEL')\n_m.segments = 8\n_m.profile_type = 'CUSTOM'\n"
        "_p = _m.custom_profile\n_q = _p.points.add(0.5, 0.5)\n_p.update()\n"
        # (Free only after an update has placed the automatic handles: a Free handle stays
        # where it is.)
        "_q = _p.points[1]\n_q.handle_type_1 = 'FREE'\n_q.handle_type_2 = 'FREE'\n_p.update()\n")
DROP = "for _m in list(ob.modifiers):\n    ob.modifiers.remove(_m)\n"
PROFILE = ("import bpy\n_p = bpy.context.object.modifiers['Bevel'].custom_profile\n"
           "result = {'points': [[round(q.location[0], 3), round(q.location[1], 3)] for q in _p.points],\n"
           "          'path': [[round(_p.evaluate(i / 16.0)[0], 3), round(_p.evaluate(i / 16.0)[1], 3)]\n"
           "                   for i in range(17)]}\n")
# The kit's own read of the curve view at address %d: each point's place and handles in the
# view's points (the profile's handles are not in Blender's Python API).
KIT = ("class _Pt(ctypes.Structure):\n    _fields_ = [('x', ctypes.c_double), ('y', ctypes.c_double)]\n"
       "_v = ctypes.c_void_p(%d)\n_pts = _msg(_msg(_v, b'model'), b'points')\n_out = []\n"
       "for i in range(_msg(_pts, b'count', restype=ctypes.c_ulong)):\n"
       "    _q = _msg(_pts, b'objectAtIndex:', i, argtypes=(ctypes.c_ulong,))\n"
       "    _row = []\n"
       "    for _sel in (b'location', b'handle1', b'handle2'):\n"
       "        _c = _msg(_q, _sel, restype=_Pt)\n"
       "        _s = _msg(_v, b'toView:', _c, restype=_Pt, argtypes=(_Pt,))\n"
       "        _row.append([_s.x, _s.y])\n"
       "    _row.append(bool(_msg(_q, b'isSelected', restype=ctypes.c_bool)))\n"
       "    _out.append(_row)\n"
       "result = _out\n")


def _kit(b, curve):
    return b.py(b._OBJC + KIT % int(curve["a"], 16))


def _host(b):
    hosts = [h for h in b.find(cls="SHPanelHost") if h.visible[2] > 200]
    assert hosts, "no panel host in sight"
    return max(hosts, key=lambda h: h.visible[2] * h.visible[3])


def test_a_finger_drags_a_profile_points_handle(b):
    b.reset("TOUCH")
    b.py(probe.SETUP_3D % {"make": probe._indent(MAKE), "mode": "", "after": probe._indent("pass\n")})
    time.sleep(0.8)
    try:
        if not b.dock_tabs():
            b.tap(b.one(text="Properties", cls="SKToggleButton"))
        b.tap(b.wait_for(text="Modifiers", cls="SKTabButton"))
        time.sleep(0.8)
        curve = b.scroll_to(_host(b), cls="SKCurveView")
        b.wait_still(_host(b))
        curve = b.one(cls="SKCurveView", inside=_host(b))
        x, y = curve.frame[0], curve.frame[1]
        kit = _kit(b, curve)
        assert len(kit) == 3, "the profile shows %d points, not the two ends and one between" % len(kit)
        # A tap on the point between the ends: selected, its handles shown.
        b.tap((x + kit[1][0][0], y + kit[1][0][1]))
        time.sleep(0.6)
        kit = _kit(b, curve)
        assert kit[1][3], "a tap on the point did not select it"
        before, scroll = b.py(PROFILE), _host(b).get("scroll")
        handle = kit[1][1]
        far = abs(handle[0] - kit[1][0][0]) + abs(handle[1] - kit[1][0][1])
        assert far > 12.0, "the point's handle lies on the point (%r): nothing to drag" % (kit[1],)
        start = (x + handle[0], y + handle[1])
        b.drag(start, (start[0] + 4.0, start[1] + 46.0))
        time.sleep(0.8)
        after, now = b.py(PROFILE), _kit(b, b.one(cls="SKCurveView", inside=_host(b)))
        assert _host(b).get("scroll") == scroll, "the drag on the handle scrolled the panel"
        assert after["points"] == before["points"], \
            "the drag on the handle moved a point: %r -> %r" % (before["points"], after["points"])
        moved = now[1][1][1] - handle[1]
        assert 30.0 < moved < 60.0, \
            "the handle went %.0f points down for a 46 point drag (%r -> %r)" % (moved, handle, now[1][1])
        assert abs(now[1][2][0] - kit[1][2][0]) < 1.0 and abs(now[1][2][1] - kit[1][2][1]) < 1.0, \
            "the other handle of a Free pair moved too: %r -> %r" % (kit[1][2], now[1][2])
        assert after["path"] != before["path"], "Blender's profile did not follow the handle"
    finally:
        b.py(probe.SETUP_3D % {"make": probe._indent(DROP), "mode": "", "after": probe._indent("pass\n")})
        b.reset("TOUCH")
