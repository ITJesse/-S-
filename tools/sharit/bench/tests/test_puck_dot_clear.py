# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-18; the master, for Build 9: "a control that blocks a tool button is a 1.05
fault") The puck's dot never covers a native control. A puck closed where it stood, or a dot
dragged and let go, stays where the person put it only while that spot is free. Otherwise it is
shown moved clear: into the 3D view's free room, off the tool column, Undo and Redo, the top
row, the drawer and its bar, by the shortest way. That happens on every layout: a workspace
switch, the drawer opened or closed, another window size. It is never saved, so the person's
spot comes back when it is free again. Its touch target is its circle, at least 44 pt across,
never the open puck's whole square (`SKPuck`'s `pointInside`).

Found by `workspace_opening.uv_editing_opens_with_its_second_editor_beside` after
`undo_above_drawer` (12-18): the puck opened in Animation and closed there left its dot where
UV Editing's 3D view has its tool column, over Annotate and Measure.

All by touch: the dot dragged by a finger, the workspace button, the dock's Drawer, the tool
buttons."""

import os
import sys
import time

import test_hidden_by_default as hb
import test_puck_stick as ps
import workspace_steps as steps

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import layout_check  # noqa: E402

TARGET = 22.0  # (Half the 44 pt touch target the dot keeps, `SKTheme.minimumHitSize`.)
# The workspaces whose main editor is a 3D view with a tool column.
WITH_COLUMN = ("Layout", "Modeling", "Sculpting", "UV Editing", "Texture Paint", "Shading",
               "Animation")


def _dot(b):
    c = ps._controls(b)
    assert not c.get("hidden") and c.get("collapsed"), "the puck is not its dot: %r" % (c,)
    return c["group"]


def _mid(r):
    return r[0] + r[2] / 2.0, r[1] + r[3] / 2.0


def _target(dot):
    x, y = _mid(dot)
    return (x - TARGET, y - TARGET, 2.0 * TARGET, 2.0 * TARGET)


def _covered(b):
    """The native controls the dot's touch target lies over (not the puck's own)."""
    views = [v if isinstance(v, dict) else dict(v) for v in b.views()]
    chain = layout_check._ancestors(views)
    puck = [v["i"] for v in views if v.get("c") == "SKPuck"]
    t = _target(_dot(b))
    out = []
    for v in views:
        if not layout_check._touchable(v) or v.get("c") == "SKPuck" or \
                any(p in chain(v["i"]) for p in puck):
            continue
        x, y, w, h = v["vis"]
        if min(x + w, t[0] + t[2]) - max(x, t[0]) > 0.5 and \
                min(y + h, t[1] + t[3]) - max(y, t[1]) > 0.5:
            out.append("%s %r %r" % (v.get("c"), v.get("id") or v.get("l"), v["vis"]))
    return out


def _settled_clear(b, what):
    b.wait_until(lambda: not _covered(b), timeout=4.0,
                 what="%s: the dot clear of native controls (it covers %r, at %r)" % (
                     what, _covered(b), ps._controls(b).get("group")))


def _drag_dot_to(b, at):
    """A finger drags the dot from its middle to `at` and lets go there."""
    b.drag(_mid(_dot(b)), at, ms=500, settle=0.8)


def _tool_column(b):
    """The main 3D view's tool buttons on screen (the column's), by their ids."""
    return [v for v in b.views() if v.cls == "SKButton" and str(v.get("id") or "").startswith(
        "builtin.") and v.get("vis", [0, 0, 0, 0])[2] > 1.0]


def _start(b):
    """A fresh start, the puck as its dot (as a launch has it) at no saved place."""
    b.reset()
    hb._forget_place(b)
    ps._request(b, "hide")
    b.wait_until(lambda: ps._controls(b).get("collapsed"), timeout=5.0, what="the puck's dot")


def _as_before(b):
    hb._forget_place(b)
    ps._request(b, "hide")


def test_a_dot_left_where_uv_editings_tool_column_comes_lets_annotate_be_tapped(b):
    """The order that failed: the dot dragged in Layout to the open room where UV Editing's 3D
    view will have its tool column, then UV Editing opened: the dot is shown clear of the column,
    and a tap on Annotate makes it the tool."""
    _start(b)
    try:
        steps.switch_workspace(b, "UV Editing")
        annotate = [v for v in _tool_column(b) if v.get("id") == "builtin.annotate"]
        assert annotate, "UV Editing shows no Annotate in its tool column"
        spot = _mid(max(annotate, key=lambda v: v.frame[0]).frame)
        steps.switch_workspace(b, "Layout")
        _drag_dot_to(b, spot)
        steps.switch_workspace(b, "UV Editing")
        _settled_clear(b, "UV Editing after Layout")
        annotate = max([v for v in _tool_column(b) if v.get("id") == "builtin.annotate"],
                       key=lambda v: v.frame[0])
        assert annotate.reachable, "Annotate cannot be reached: %r" % (annotate,)
        b.tap(annotate, settle=0.6)
        b.wait_until(lambda: b.py(
            "w = bpy.context.window_manager.windows[0]\n"
            "result = bpy.context.workspace.tools.from_space_view3d_mode("
            "bpy.context.mode).idname") == "builtin.annotate",
            timeout=5.0, what="Annotate is the tool")
        # Back in Layout, where the spot is free: the dot is where the person left it.
        steps.switch_workspace(b, "Layout")
        b.wait_until(lambda: abs(_mid(_dot(b))[0] - spot[0]) <= 3.0 and
                     abs(_mid(_dot(b))[1] - spot[1]) <= 3.0, timeout=4.0,
                     what="the dot back at the person's spot %r (%r)" % (spot, _dot(b)))
    finally:
        _as_before(b)


def test_a_dot_let_go_on_the_tool_column_moves_clear_of_it(b):
    """In UV Editing, the dot dragged onto Annotate and let go there: it is shown clear of every
    native control, and every tool button can be reached."""
    _start(b)
    try:
        steps.switch_workspace(b, "UV Editing")
        column = _tool_column(b)
        annotate = max([v for v in column if v.get("id") == "builtin.annotate"],
                       key=lambda v: v.frame[0])
        _drag_dot_to(b, _mid(annotate.frame))
        _settled_clear(b, "let go on Annotate")
        unreachable = [v.get("id") for v in _tool_column(b) if not v.reachable]
        assert not unreachable, "tool buttons cannot be reached: %r" % unreachable
    finally:
        _as_before(b)


def _spots(b):
    """Where a person might leave the dot: on a tool button, on Undo, on the top row's
    workspace button, on the dock's Drawer button."""
    out = []
    column = _tool_column(b)
    if column:
        out.append(("the tool column", _mid(column[len(column) // 2].frame)))
    c = ps._controls(b)
    if c.get("undo"):
        out.append(("Undo", _mid(c["undo"])))
    out.append(("the workspace button", _mid(b.one(ident="workspace", cls="SKButton").frame)))
    out.append(("the Drawer button", _mid(b.one(text="Drawer", cls="SKToggleButton").frame)))
    return out


def _sweep(b, name, sample):
    """`name`, the drawer closed then open; the dot let go on each spot of `_spots` whose index
    is in `sample[drawer]` (a sample: the master, 12-18, a few minutes in all)."""
    steps.switch_workspace(b, name)
    for drawer in (False, True):
        if (b.one(text="Drawer", cls="SKToggleButton").get("v") == "1") != drawer:
            steps.toggle(b, "Drawer")
            time.sleep(0.6)
        _settled_clear(b, "%s, the drawer %s" % (name, "open" if drawer else "closed"))
        spots = _spots(b)
        for i in sample[drawer]:
            what, at = spots[i % len(spots)]
            _drag_dot_to(b, at)
            _settled_clear(b, "%s, the drawer %s, let go on %s" % (
                name, "open" if drawer else "closed", what))


def test_the_dot_covers_no_native_control_in_a_workspace_with_a_tool_column(b):
    """Each workspace whose main editor has a tool column, the drawer closed and open: the dot
    let go on a sample of spots (the column, Undo, the workspace button, the dock's Drawer
    button) is shown clear of every native control."""
    _start(b)
    try:
        # (Each workspace a different pair of spots, the drawer closed and open: every spot in
        # both states over the seven.)
        for n, name in enumerate(WITH_COLUMN):
            _sweep(b, name, {False: (n, n + 1), True: (n + 2,)})
    finally:
        _as_before(b)


def test_the_dot_covers_no_native_control_at_the_smaller_ipad_size(b):
    """The 11-inch iPad's window (1194 x 834): the same, in Layout and UV Editing, and the dot
    left on the column at the larger size is clear after the window changes."""
    _start(b)
    window = b.one(cls="SHTouchLayoutView")["f"]
    try:
        steps.switch_workspace(b, "UV Editing")
        column = _tool_column(b)
        _drag_dot_to(b, _mid(column[0].frame))
        b.size_window(1194, 834)
        time.sleep(1.0)
        _settled_clear(b, "after the window became 1194 x 834")
        for n, name in enumerate(("Layout", "UV Editing")):
            _sweep(b, name, {False: (n, n + 2), True: (n + 1,)})
    finally:
        b.size_window(window[2], window[3])
        _as_before(b)
