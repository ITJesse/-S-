# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-17; the master: Build 9's fix list) The dock's Tool tab follows a fallback
tool picked in it: its rows come at once, without leaving the tab.

Blender's tool settings with a tool that has a fallback (Move, Rotate, Scale, ...): Drag is the
active tool or the fallback, and with the fallback, its own settings (Select Circle: its mode and
Radius; `space_toolsystem_toolbar.py`, `draw_settings`). Touch's Tool tab has those rows
(`sharit_tooltab_builtin.cc`, by `tool_fallback`), but picking another fallback tool in the tab
left the rows as they were: the tool system sends no notifier the Properties region hears, and
the native tab refreshes when Blender redraws that region. A person picked Select Circle and
could not set its radius until they left the tab.

By touch: the tool column's Move, the dock's Properties > Tool tab, Drag's segment, the fallback
tool's button."""

import time

TOOL_SETTINGS = ("import bpy\nt = [r for r in bpy.context.workspace.tools if r.mode == 'OBJECT' and "
                 "r.space_type == 'VIEW_3D']\n"
                 "result = [bpy.context.tool_settings.workspace_tool_type, t[0].idname, "
                 "t[0].idname_fallback] if t else None")


def _tool_tab(b):
    b.tap(b.one(text="Properties", cls="SKToggleButton"))
    b.tap(b.wait_for(text="Tool", cls="SKTabButton"))
    time.sleep(1.0)


def _shows(b, cls, text):
    return [v for v in b.find(cls=cls, shown=False) if v.text == text]


def test_a_fallback_tool_picked_in_the_tool_tab_shows_its_settings_at_once(b):
    b.reset()
    try:
        b.tap(b.one(text="Move", cls="SKButton"))
        time.sleep(0.6)
        _tool_tab(b)
        fallback = [v for v in b.find(cls="SKSegmentView", shown=False) if v.text != "Active Tool"]
        assert fallback, "the Tool tab has no Drag segment for the fallback"
        b.tap(fallback[0])
        b.wait_until(lambda: b.py(TOOL_SETTINGS)[0] == "FALLBACK", timeout=4.0,
                     what="Drag on the fallback")
        b.tap(b.wait_for(text="Select Circle", cls="SKButton"))
        b.wait_until(lambda: b.py(TOOL_SETTINGS)[2] == "builtin.select_circle", timeout=4.0,
                     what="Select Circle as the fallback")
        b.wait_until(lambda: _shows(b, "SKNumberField", "Radius"), timeout=3.0,
                     what="Select Circle's Radius in the Tool tab without reopening it (%r)" % (
                         sorted({v.text for v in b.find(shown=False) if v.text and
                                 v.cls in ("SKNumberField", "SKPullDownButton")}),))
        # And back: Select Box as the fallback, Radius goes.
        b.tap(b.wait_for(text="Select Box", cls="SKButton"))
        b.wait_until(lambda: b.py(TOOL_SETTINGS)[2] == "builtin.select_box", timeout=4.0,
                     what="Select Box as the fallback")
        b.wait_until(lambda: not _shows(b, "SKNumberField", "Radius"), timeout=3.0,
                     what="no Radius with Select Box as the fallback")
        assert not [r for r in b.blender_drawn() if r.get("popup")], b.blender_drawn()
    finally:
        b.py("bpy.context.tool_settings.workspace_tool_type = 'DEFAULT'\nresult = 1")
        b.reset()
