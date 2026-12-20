# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-17; GitHub issue 19, "Trackball setting does nothing": the master, Build 9)
Preferences > Navigation > Orbit Method for the sticks: the puck's on-screen stick and a game
controller's left stick.

The manual (`editors/preferences/navigation.rst`, Orbit Method): Turntable "Rotates the view
keeping the horizon horizontal"; Trackball "Is less restrictive, allowing any orientation". A
finger's orbit and the navigation gizmo's ball follow it (`test_orbit_trackball.py`); the sticks
turned like Turntable whatever the setting (`gamepad_orbit`: yaw about the world's up). With
Trackball they now turn about the view's own up and right axes.

Judged by the view: a push to the right. With Turntable the horizon stays level (the view's x axis
keeps no part along the world's up); with Trackball the view turns about its own up, which leans
in the default view, so its x axis tilts out of the floor plane. Both turn the view."""

import time

import test_orbit_trackball as ot
import test_puck_stick as ps


def _push(b, by):
    if by == "controller":
        b.gamepad(stick=(0.7, 0.0), hold=0.8, settle=0.4)
        b.gamepad_off()
    else:
        c = ps._shown(b)
        mx, my = ps._mid(c["stick"])
        ps._hold(b, [((mx, my), (mx + 0.7 * c["travel"], my))], 800)
        time.sleep(0.5)


def _turn(b, method, by):
    b.reset()
    assert b.py(ps.NAV_ON) is True, "gamepad navigation is off"
    old = ot._method(b, method)
    try:
        before = b.py(ot.VIEW)
        _push(b, by)
        after = b.py(ot.VIEW)
    finally:
        ot._method(b, old)
        b.gamepad_off()
        ps._done(b)
    assert after["quat"] != before["quat"], "%s, %s: the stick did not turn the view" % (method, by)
    return before, after


def test_turntable_keeps_the_horizon_level_by_the_controllers_stick(b):
    before, after = _turn(b, "TURNTABLE", "controller")
    assert abs(after["x_up"]) < 1e-3, ("the horizon tilted", before, after)


def test_trackball_turns_the_view_freely_by_the_controllers_stick(b):
    before, after = _turn(b, "TRACKBALL", "controller")
    assert abs(after["x_up"]) > 0.02, ("the view turned as Turntable does", before, after)


def test_turntable_keeps_the_horizon_level_by_the_on_screen_stick(b):
    before, after = _turn(b, "TURNTABLE", "puck")
    assert abs(after["x_up"]) < 1e-3, ("the horizon tilted", before, after)


def test_trackball_turns_the_view_freely_by_the_on_screen_stick(b):
    before, after = _turn(b, "TRACKBALL", "puck")
    assert abs(after["x_up"]) > 0.02, ("the view turned as Turntable does", before, after)
