# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Preferences > Navigation > Orbit Method (`view_rotate_method`) for the finger's orbit (GitHub issue
19: "Trackball does nothing"). The manual (`editors/preferences/navigation.rst`, Orbit Method):
Turntable "Rotates the view keeping the horizon horizontal"; Trackball "Is less restrictive,
allowing any orientation".

Judged by the view: one finger drawn round the 3D view's centre (three quarters of a circle). With
Turntable the horizon stays level: the view's x axis keeps no part along the world's up axis. With
Trackball the view turns freely: the same circle rolls the view, its x axis tilts out of the floor
plane. Both methods turn the view (neither is dead). The preference is put back after each test.
"""

import math
import time

import sculpt_steps as s

AREA = ("_w = bpy.context.window\n"
        "_a = max((a for a in _w.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)\n")

# The view's rotation, and how far its x axis leans out of the world's floor plane.
VIEW = (AREA + "import mathutils\n"
        "_q = _a.spaces.active.region_3d.view_rotation\n"
        "_x = _q @ mathutils.Vector((1.0, 0.0, 0.0))\n"
        "result = {'quat': [round(v, 5) for v in _q], 'x_up': round(_x.z, 5)}\n")


def _method(b, method):
    """(Set up, not under test.) The preference, as Preferences sets it; returns the old one."""
    return b.py("import bpy\n_v = bpy.context.preferences.inputs\n"
                "result = _v.view_rotate_method\n"
                "_v.view_rotate_method = %r\n" % method)


def _circle(b):
    """One finger round the view's centre, three quarters of a circle, 200 points across."""
    cx, cy = b.view3d_point(0.5, 0.5)
    r = 100.0
    samples = []
    for i in range(37):
        a = 1.5 * math.pi * i / 36.0
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        samples.append((20 * i, 1, "b" if i == 0 else "m", x, y))
    samples.append((20 * 37 + 100, 1, "e", samples[-1][3], samples[-1][4]))
    b.touch(samples)
    time.sleep(0.8)


def _orbit(b, style, method, mode="OBJECT"):
    b.reset(style)
    if mode != "OBJECT":
        # (Set up, not under test.) The cube in the mode; fingers navigate there with the Pencil
        # as the working tool.
        b.py("import bpy\nbpy.ops.object.mode_set(mode=%r)\n" % mode)
        b.work_with("PENCIL")
        time.sleep(0.5)
    old = _method(b, method)
    try:
        before = b.py(VIEW)
        _circle(b)
        after = b.py(VIEW)
    finally:
        _method(b, old)
    assert after["quat"] != before["quat"], "%s: the finger's circle did not turn the view" % method
    return before, after


def _both(fn):
    for style, tag in s.STYLES:
        def test(b, _style=style):
            fn(b, _style)
        test.__doc__ = fn.__doc__
        test.__name__ = "test_%s_%s" % (fn.__name__.lstrip("_"), tag)
        globals()[test.__name__] = test
    return fn


@_both
def _turntable_keeps_the_horizon_level(b, style):
    """Turntable: a finger circling the view's centre turns the view, and its x axis stays in the
    floor plane (the horizon level)."""
    before, after = _orbit(b, style, "TURNTABLE")
    assert abs(after["x_up"]) < 1e-3, "Turntable tilted the horizon: %r -> %r" % (before, after)


@_both
def _trackball_turns_the_view_freely(b, style):
    """Trackball: the same circle rolls the view: its x axis leans out of the floor plane."""
    before, after = _orbit(b, style, "TRACKBALL")
    assert abs(after["x_up"]) > 0.05, "Trackball kept the horizon level (as Turntable): %r -> %r" % (
        before, after)


@_both
def _trackball_turns_the_view_freely_in_sculpt_mode(b, style):
    """Sculpt Mode (the Pencil sculpts, a finger orbits): Trackball rolls the view there too."""
    before, after = _orbit(b, style, "TRACKBALL", "SCULPT")
    assert abs(after["x_up"]) > 0.05, "Sculpt Mode kept the horizon level: %r -> %r" % (before, after)


@_both
def _trackball_turns_the_view_freely_in_edit_mode(b, style):
    """Edit Mode: the same."""
    before, after = _orbit(b, style, "TRACKBALL", "EDIT")
    assert abs(after["x_up"]) > 0.05, "Edit Mode kept the horizon level: %r -> %r" % (before, after)
