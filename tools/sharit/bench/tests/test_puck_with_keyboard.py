# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-11) Touch's puck with a hardware keyboard attached. The user, on build 6
with a keyboard connected: no puck at all, not even its dot at the lower left, and the Gizmos
popover's Puck switch did nothing (the puck hid itself while iPadOS reported a hardware keyboard,
`SKPuck.hidesWithHardwareKeyboard`, and the switch only sets `userHidden`). Their answer: "Keep
the dot". With a keyboard the puck starts as its dot as without one, a tap opens it, and the
person's switch alone shows and hides it.

The Mac the bench runs on always has a hardware keyboard (`GCKeyboard.coalescedKeyboard`), so
these run with one attached; nothing here asks the app to set its keyboard rule aside (the
`touch_puck_request` "show" the other puck checks send)."""

import os
import sys
import time

import test_default_startup as ds
import test_hidden_by_default as hb
import test_puck_option as po
import test_puck_stick as ps

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import layout_check  # noqa: E402


def test_with_a_keyboard_a_launch_starts_the_puck_as_its_dot_and_a_tap_opens_it(b):
    """Quit and launched again (the place a check dragged it to forgotten, as on a new iPad):
    the dot at the lower left, right of Undo and Redo; a tap opens the puck."""
    hb._forget_place(b)
    b.quit()
    b.launch()
    b.reset()
    window = b.one(cls="SHTouchLayoutView")["f"]

    def placed():
        c = ps._controls(b)
        if c.get("hidden"):
            return False
        dot, undo = c["group"], c["undo"]
        gap = dot[0] - (undo[0] + undo[2])
        below = window[1] + window[3] - (dot[1] + dot[3])
        return c["collapsed"] and 4.0 <= gap <= 20.0 and 4.0 <= below <= 40.0
    b.wait_until(placed, timeout=8.0,
                 what="the dot at the bottom left with the keyboard (%r)" % ps._controls(b))
    try:
        b.tap(ds._mid(ps._controls(b)["group"]), settle=0.8)
        b.wait_until(lambda: ps._controls(b)["shown"], timeout=5.0,
                     what="the puck opened by a tap")
        _close(b)
    finally:
        _as_launched(b)


def test_with_a_keyboard_the_gizmos_switch_hides_and_shows_the_puck_and_is_kept(b):
    """The Gizmos popover's Puck off: the puck goes, and the change is marked for the
    preferences' save; on again: it is back."""
    b.wait_until(lambda: bool(po._puck(b)), timeout=10.0, what="the puck shown with the keyboard")
    assert b.py(po.PREF) is True, "the option is off to begin with"
    try:
        b.py("bpy.context.preferences.is_dirty = False")
        b.tap(po._puck_row(b), settle=0.6)
        b.wait_until(lambda: b.py(po.PREF) is False, what="show_touch_puck off")
        assert b.py("result = bpy.context.preferences.is_dirty"), \
            "the change is not marked for the preferences' save"
        po._close(b)
        b.wait_until(lambda: not po._puck(b), what="the puck gone")
        b.tap(po._puck_row(b), settle=0.6)
        b.wait_until(lambda: b.py(po.PREF) is True, what="show_touch_puck on")
        po._close(b)
        b.wait_until(lambda: bool(po._puck(b)), timeout=10.0, what="the puck back")
        time.sleep(0.3)
    finally:
        b.py("bpy.context.preferences.view.show_touch_puck = True")


def _clear_of_bars(b, what):
    """What the puck shows now (the app's own report: the dot, or the open puck with its stick and
    L1/L2) overlaps no Undo, Redo or tab of the drawer's bar that shows, and the layout check
    finds nothing over the puck."""
    x, y, w, h = ps._controls(b)["group"]
    for v in b.views():
        names = {v.get("l"), v.get("id")} & {"Undo", "Redo", "drawer.bar.tabs"}
        if not names:
            continue
        name = names.pop()
        vx, vy, vw, vh = v.get("vis", [0, 0, 0, 0])
        if vw < 1.0 or vh < 1.0:
            continue
        ow = min(x + w, vx + vw) - max(x, vx)
        oh = min(y + h, vy + vh) - max(y, vy)
        assert ow <= 1.0 or oh <= 1.0, "%s over %s: %r / %r" % (what, name, (x, y, w, h), v["vis"])
    found = [f for f in layout_check.findings(b.views()) if "SKPuck" in f[1]]
    assert not found, "%s: %r" % (what, found)


def test_in_the_node_editor_the_dot_and_the_open_puck_are_clear_of_undo_redo_and_the_bar(b):
    """Geometry Nodes, the node editor in the drawer (its bar along the drawer's top, Undo and
    Redo above it): the dot sits clear of them, and so does the puck opened by a tap (run 52's
    layout check counted the puck over all three)."""
    import test_node_walk as walk
    try:
        _in_the_node_editor(b, walk)
    finally:
        _as_launched(b)


def _close(b):
    """A tap on the open puck's centre (the circle, at the bottom of the group with the stick and
    L1 / L2 above it): its dot again."""
    x, y, w, h = ps._controls(b)["group"]
    b.tap((x + w / 2.0, y + h - w / 2.0), settle=1.0)
    b.wait_until(lambda: ps._controls(b)["collapsed"], timeout=5.0, what="the puck's dot again")


def _as_launched(b):
    """The puck as a launch has it, its dot, whatever a failing step left (the app's
    `touch_puck_request` "hide": run 54, an open puck left behind pushed the next modules' tools
    out of the column)."""
    ps._request(b, "hide")


def _in_the_node_editor(b, walk):
    walk._open(b)
    if not ps._controls(b)["collapsed"]:
        _close(b)  # (Left open before: closed as a person does.)
    b.wait_until(lambda: ps._controls(b)["collapsed"] and not ps._controls(b)["hidden"],
                 timeout=8.0, what="the dot shown")
    dot = ps._controls(b)["group"]
    _clear_of_bars(b, "the dot")
    _taps_reach_undo_redo_and_the_tabs(b)
    b.shot("puck_clear_dot")
    b.tap(ds._mid(dot), settle=1.0)
    b.wait_until(lambda: ps._controls(b)["shown"], timeout=5.0, what="the puck opened by a tap")
    _clear_of_bars(b, "the open puck")
    b.shot("puck_clear_open")
    _close(b)
    # Closed: its dot back beside the column (the height the open puck was lifted to above the
    # drawer, it keeps while the drawer shows), clear of them again.
    b.wait_until(lambda: abs(ps._controls(b)["group"][0] - dot[0]) <= 2.0, timeout=3.0,
                 what="the dot back beside the column (%r, %r)" % (dot, ps._controls(b)["group"]))
    _clear_of_bars(b, "the dot after closing")


def _node_bar(b, y):
    """The node editor's header in the drawer's bar (its "New", the tree's): it shows there."""
    return any(abs(v.frame[1] - y) < 30.0 for v in b.find(text="New") if v.reachable)


def _shown(b, name):
    found = [v for v in b.views() if name in (v.get("l"), v.get("id"))
             and v.get("vis", [0, 0, 0, 0])[2] > 1.0]
    assert found, "no %s showing" % name
    return found[0]


def _taps_reach_undo_redo_and_the_tabs(b):
    """The puck's view is the open puck's size around its dot: Undo and Redo under that frame
    still take a tap (Blender's undo and redo happen), and so does a tab of the drawer's bar."""
    x = b.py("result = bpy.context.object.location.x")
    b.py("bpy.context.object.location.x = %r\nbpy.ops.ed.undo_push(message='Puck check')\n"
         "result = 0" % (x + 1.0))
    b.tap(ds._mid(_shown(b, "Undo")["vis"]), settle=0.8)
    b.wait_until(lambda: abs(b.py("result = bpy.context.object.location.x") - x) < 1e-4,
                 what="Undo's tap undid the move")
    b.tap(ds._mid(_shown(b, "Redo")["vis"]), settle=0.8)
    b.wait_until(lambda: abs(b.py("result = bpy.context.object.location.x") - x - 1.0) < 1e-4,
                 what="Redo's tap redid it")
    b.py("bpy.ops.ed.undo()")
    # The drawer's first tab (its editor, the node editor) lies under the puck's frame (the view
    # reaches x 176 from the window's left): Spreadsheet's tab (beyond it), then a tap at x 140 on
    # the first: the node editor is back in the drawer.
    tabs = _shown(b, "drawer.bar.tabs")
    tx, ty, tw, th = tabs["vis"]
    b.tap(b.wait_for(text="Spreadsheet"), settle=1.2)
    b.wait_until(lambda: not _node_bar(b, ty), what="the Spreadsheet in the drawer")
    b.tap((140.0, ty + th / 2.0), settle=1.2)
    b.wait_until(lambda: _node_bar(b, ty), what="the tap on the tab under the puck's frame took")
