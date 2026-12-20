# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-19, the master's decision for Build 9) A file that already holds a
Preferences or a Project Settings area (made in desktop Blender) shows nothing of it in Touch.

Both editors are all Blender-drawn (decision 40, 12-06: "touch mode should not have any blender
looking windows"), and Touch no longer offers them as editors. A file saved with one keeps it, so
Touch skips such an area: it is no drawer tab and no Full Screen row, and where it is the one
showing (the drawer's editor, or the main editor) the workspace's next editor shows in its place.
The file's data is left as it is (the area is still there, of its type). Preferences stays on the
app menu's native sheet. Desktop is unchanged.

The files are made by script, as desktop Blender would save them (an area's type changed, as its
editor-type menu changes it); they are opened from the bench's folder. What shows is read as a
person sees it: the Editors list's rows, the drawer opened by its button, and Blender's ledger of
what it draws on screen."""

import os
import time

import test_drawer_tabs as dt
import test_open_wait as ow
import workspace_steps as steps

NAMES = ("Preferences", "Project Settings")
TYPES = ("PREFERENCES", "PROJECT")

# The area now of `ui_type` _old (the first) becomes _new; returns how many there are of _new.
RETYPE = ("_old, _new = %r, %r\n"
          "_a = [a for a in bpy.context.screen.areas if a.ui_type == _old][0]\n"
          "_a.ui_type = _new\n"
          "result = len([a for a in bpy.context.screen.areas if a.ui_type == _new])")
SAVE = "bpy.ops.wm.save_as_mainfile(filepath=%r)\nresult = 0"
OPEN = "bpy.ops.wm.open_mainfile(filepath=%r)\nresult = bpy.data.filepath"
TYPES_NOW = "result = sorted(a.ui_type for a in bpy.context.screen.areas)"


def _file_with(b, workspace, old, new, name):
    """Opens a .blend whose `workspace` has its `old` editor (a `ui_type`) made `new`: saved by
    script and opened again, the recent files as they were. Returns the file's area types."""
    history = b.py(ow.HISTORY)
    try:
        steps.switch_workspace(b, workspace)
        assert b.py(RETYPE % (old, new)) == 1
        folder = os.path.join(ow.usd._mac_dir(b), ow.one.FOLDER)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name)
        b.py(SAVE % path, timeout=120.0)
        b.py(ow.NEW, timeout=120.0)
        assert b.py(OPEN % path, timeout=120.0).endswith(name)
    finally:
        b.py(ow.RESTORE % (history,))
    time.sleep(1.0)  # (The frame lays the opened screen out over the next redraws.)
    assert steps.workspace_now(b) == workspace
    types = b.py(TYPES_NOW)
    assert new in types, "the file lost its %s area: %r" % (new, types)
    return types


def _offered(b):
    """Every row of the Editors list's Drawer and Full Screen headings that names Preferences or
    Project Settings."""
    rows = steps.editors_list(b)
    steps.close_list(b)
    return ["%s: %s" % (h, r.text) for h in ("Drawer", "Full Screen") for r in rows.get(h, [])
            if any(r.text.startswith(n) for n in NAMES)]


def _drawn(b):
    """What Blender draws on screen of a Preferences or Project Settings area."""
    return sorted(set("%s %s" % (r.get("area"), r.get("region") or r.get("name") or "")
                      for r in b.blender_drawn()
                      if not r.get("popup") and r.get("area") in TYPES))


def test_a_files_preferences_in_the_drawer_shows_nothing_of_blenders(b):
    b.reset()
    steps.switch_workspace(b, "Shading")
    dt._open_drawer(b)
    was = dt._in_the_drawer(b)[0]
    types = _file_with(b, "Shading", was, "PREFERENCES", "sharit_prefs_in_drawer.blend")
    try:
        assert not _offered(b), "Touch offers the file's Preferences: %r" % _offered(b)
        tabs = [t for t, _ in dt._drawer_rows(b)]
        assert tabs, "Shading has no editor for the drawer left (%r)" % types
        dt._open_drawer(b)
        now = dt._in_the_drawer(b)[0]
        assert now != "PREFERENCES", "the drawer shows the file's Preferences"
        assert not _drawn(b), "Blender draws the file's Preferences: %r" % _drawn(b)
        # The file's data as it was: the area is still there, of its type.
        assert "PREFERENCES" in b.py(TYPES_NOW)
    finally:
        b.py(ow.NEW, timeout=120.0)


def test_a_files_project_settings_as_the_main_editor_shows_nothing_of_blenders(b):
    b.reset()
    types = _file_with(b, "Layout", "VIEW_3D", "PROJECT", "sharit_project_as_main.blend")
    try:
        assert not _offered(b), "Touch offers the file's Project Settings: %r" % _offered(b)
        assert not _drawn(b), "Blender draws the file's Project Settings: %r" % _drawn(b)
        # Another of the workspace's editors fills the screen in its place.
        state = b.py(steps.READ_SCREEN)
        shown = [a["ui_type"] for a in state["areas"] if dt._on_screen(a, state["window"])]
        assert shown and "PROJECT" not in shown, "on screen: %r (file: %r)" % (shown, types)
        assert "PROJECT" in b.py(TYPES_NOW)
    finally:
        b.py(ow.NEW, timeout=120.0)
