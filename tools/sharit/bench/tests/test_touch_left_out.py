# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-15) Seven rows left out of Touch for 1.05; Desktop keeps them.

The user's decision of 12-15: Close Area, Horizontal Split, Vertical Split, Duplicate Area into
New Window (View > Area), New Window, New Main Window (Window) and Manage Unused Data (File >
Clean Up) are not in Touch. Touch lays out its own areas (one main editor and the drawer), so a
closed or split area left a person with no way back by touch, and the windows and the Manage
Unused Data window are Blender-drawn.

In Touch the rows are not there (not greyed), and the six operators behind them refuse when
reached another way (a keyboard shortcut, a script, an add-on): "Not available in Touch".
Touch's own split, which makes the drawer, still works (`test_drawer_any_editor.py`, the
workspace with no drawer). In Desktop style all of it is Blender's.

Blender's manual: Interface > Window System > Areas ("Splitting", "Closing", "Duplicate Area
into New Window"), Interface > Window System > Topbar (Window menu; File > Clean Up)."""

import time

import test_no_blender_windows as nbw
import test_usd as usd
from layout_check import ledger_name
from workspace_steps import MENU_ROW

AREA_ROWS = ("Horizontal Split", "Vertical Split", "Duplicate Area into New Window", "Close Area")
WINDOW_ROWS = ("New Window", "New Main Window")
OPERATORS = ("screen.area_close", "screen.area_split", "screen.area_dupli", "wm.window_new",
             "wm.window_new_main", "outliner.orphans_manage")

# Each operator's poll and a call, with the largest area's own context (as a shortcut pressed
# over it has); what the screen holds before and after.
CALLS = nbw.IN_MAIN % """
    out = {}
    for name in %r:
        module, function = name.split('.')
        op = getattr(getattr(bpy.ops, module), function)
        entry = {'poll': op.poll()}
        try:
            entry['ran'] = sorted(op('INVOKE_DEFAULT'))
        except RuntimeError as error:
            entry['refused'] = str(error).strip().splitlines()[-1]
        out[name] = entry
    result = out
""" % (OPERATORS,)
POLLS = nbw.IN_MAIN % """
    out = {}
    for name in %r:
        module, function = name.split('.')
        out[name] = getattr(getattr(bpy.ops, module), function).poll()
    result = out
""" % (OPERATORS,)
AREAS = ("result = [sorted(a.ui_type for a in w.screen.areas if a.width > 1) "
         "for w in bpy.context.window_manager.windows]")


def _rows(b):
    return [r for r in b.find(cls=MENU_ROW) if r.text]


def _close_menus(b):
    for _ in range(5):
        if not [v for v in b.views() if v.cls in b.POPUP_CLASSES]:
            return
        b.tap((700, 900), settle=0.5)


def _row(b, name):
    """A menu's row by its text; a long menu is scrolled to it, as a person drags it."""
    for _ in range(6):
        found = [r for r in _rows(b) if r.text == name and r.reachable]
        if found:
            return found[-1]
        shown = sorted([r for r in _rows(b) if r.reachable], key=lambda r: r.frame[1])
        if len(shown) < 2:
            break
        low, high = shown[-1], shown[0]
        x = low.frame[0] + low.frame[2] / 2.0
        b.drag((x, low.frame[1] + 10.0), (x, high.frame[1] + 10.0), ms=400)
        time.sleep(0.5)
    raise AssertionError("no row %r: %r" % (name, [r.text for r in _rows(b)]))


def _submenu(b, start, *names):
    """The rows of the menu reached from the button `start` through the rows `names`: every
    row's text, the menu scrolled through to its end."""
    b.tap(start)
    time.sleep(0.7)
    before = set()
    for name in names:
        row = _row(b, name)
        # (The menus opened so far stay beside or behind the next one: its rows are the new ones.)
        before = {(r.text, round(r.frame[0]), round(r.frame[1])) for r in _rows(b)}
        b.tap(row)
        time.sleep(0.7)
    seen = []
    for _ in range(6):
        rows = [r for r in _rows(b) if r.reachable and
                (r.text, round(r.frame[0]), round(r.frame[1])) not in before]
        new = [r.text for r in rows if r.text not in seen]
        seen += new
        if not new or len(rows) < 2:
            break
        ordered = sorted(rows, key=lambda r: r.frame[1])
        low, high = ordered[-1], ordered[0]
        x = low.frame[0] + low.frame[2] / 2.0
        b.drag((x, low.frame[1] + 10.0), (x, high.frame[1] + 10.0), ms=400)
        time.sleep(0.5)
    return seen


def _view_menu_button(b):
    found = [v for v in b.find(cls="SKButton") if v.text.startswith("View,") and v.reachable]
    assert found, "the 3D view's menus button"
    return found[0]


def test_view_area_has_no_split_duplicate_or_close_in_touch(b):
    b.reset()
    try:
        rows = _submenu(b, _view_menu_button(b), "View", "Area")
        assert "Maximize Area" in rows and "Focus Mode" in rows, rows
        there = [name for name in AREA_ROWS if name in rows]
        assert not there, "left out of Touch, but in View > Area: %r" % (there,)
    finally:
        _close_menus(b)
        b.reset()


def test_the_window_menu_has_no_new_window_in_touch(b):
    b.reset()
    try:
        rows = _submenu(b, usd._top_button(b, "Menus"), "Window")
        assert rows, "the Window menu is empty"
        there = [name for name in WINDOW_ROWS if name in rows]
        assert not there, "left out of Touch, but in Window: %r" % (there,)
    finally:
        _close_menus(b)
        b.reset()


def test_clean_up_has_no_manage_unused_data_in_touch(b):
    b.reset()
    try:
        rows = _submenu(b, usd._top_button(b, "Menus"), "File", "Clean Up")
        assert "Purge Unused Data..." in rows, rows
        assert "Manage Unused Data..." not in rows, rows
    finally:
        _close_menus(b)
        b.reset()


def test_the_operators_refuse_in_touch_and_change_nothing(b):
    """Reached another way (a shortcut, a script, an add-on): each refuses, and the screen is as
    it was: the same areas, one window, nothing of Blender's drawn that was not before."""
    b.reset()
    try:
        areas = b.py(AREAS, window=False)
        drawn = sorted(ledger_name(r) for r in b.blender_drawn())
        got = b.py(CALLS, window=False)
        time.sleep(1.5)
        bad = {name: entry for name, entry in got.items() if entry["poll"] or "ran" in entry}
        assert not bad, "not refused in Touch: %r" % (bad,)
        for name, entry in got.items():
            assert "Not available in Touch" in entry["refused"], (name, entry)
        assert b.py(AREAS, window=False) == areas, (areas, b.py(AREAS, window=False))
        nbw._one_window(b)
        after = sorted(ledger_name(r) for r in b.blender_drawn())
        assert after == drawn, "the ledger changed: %r -> %r" % (drawn, after)
    finally:
        b.reset()


def test_desktop_keeps_all_of_them(b):
    """Desktop style: the six operators are Blender's as before; a split and Close Area work."""
    b.reset("CLASSIC")
    try:
        polls = b.py(POLLS, window=False)
        refused = [name for name, ok in polls.items() if not ok]
        assert not refused, "refused in Desktop style: %r" % (refused,)
        before = b.py(AREAS, window=False)
        b.py(nbw.IN_MAIN % "bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)",
             window=False)
        time.sleep(0.8)
        split = b.py(AREAS, window=False)
        assert len(split[0]) == len(before[0]) + 1, (before, split)
        b.py(nbw.IN_MAIN % "bpy.ops.screen.area_close()", window=False)
        time.sleep(0.8)
        assert len(b.py(AREAS, window=False)[0]) == len(before[0])
    finally:
        b.reset()
