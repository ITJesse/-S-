# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-15: "Fix them first") Open Drivers Editor shows the Drivers editor in the
drawer in Touch, not in one of Blender's windows.

Blender's manual (Animation > Drivers > Usage): Add Driver on a property (its context menu, or
Ctrl-D) "will add a driver and open a popover" to set it up; the popover's "Show in Drivers
Editor" opens the Drivers Editor, with the driver's curve the active one. Blender opens that
editor in a temporary window (`screen.drivers_editor_show`, `screen_ops.cc`); on the iPad that
was a floating panel with Blender's own editor inside. In Touch the drawer shows it.

By touch from Location X in the Properties editor's Object tab: its long-press menu's Add Driver
(a system menu: `Bench.held_menu`), then the native driver popover's "Show in Drivers Editor"."""

import time

import test_row_actions as rows

STATE = ("result = [[w.screen.name, [a.ui_type for a in w.screen.areas if a.width > 1]] "
         "for w in bpy.context.window_manager.windows]")
DRIVERS = ("ob = bpy.data.objects['Cube']\n"
           "ad = ob.animation_data\n"
           "result = [[d.data_path, d.array_index, d.select] for d in ad.drivers] if ad else []")

def test_show_in_drivers_editor_opens_the_drawer_not_a_window(b):
    rows._object_tab(b)
    try:
        field = b.one(text="Location X", cls="SKNumberField")
        titles = rows._titles(b.held_menu(field))
        assert "Add Driver" in titles, "the menu lacks Add Driver: %r" % (titles,)
        b.held_menu(field, pick="Add Driver")
        b.wait_until(lambda: len(b.py(DRIVERS)) > 0, timeout=6.0, what="a driver on Location")
        b.tap(b.wait_for(text="Show in Drivers Editor", cls="SKButton", timeout=6.0), settle=0.5)
        b.wait_until(lambda: "DRIVERS" in b.py(STATE, window=False)[0][1], timeout=8.0,
                     what="the Drivers editor in the main window (%r)" % (b.py(STATE, window=False),))
        state = b.py(STATE, window=False)
        assert len(state) == 1, "a second Blender window opened: %r" % (state,)
        assert not b.find(ident="SHARiTPanelDone", shown=False), "a Blender window's panel is up"
        other = [r for r in b.blender_drawn() if r.get("window")]
        assert not other, "another window's regions in the ledger: %r" % (other,)
        # The drawer, open, with the Drivers editor's own native bar and channel list.
        bar = b.wait_for(ident="drawer.bar", timeout=6.0)
        assert b.find(text="Drivers", cls="SKButton", inside=bar), "the drawer's bar is not Drivers'"
        b.wait_until(lambda: "X Location" in [v.text for v in b.find(cls="SHAnimChannelRowView")],
                     timeout=6.0, what="the driver's channel in the native list (%r)" % (
                         [v.text for v in b.find(cls="SHAnimChannelRowView")],))
        # (Not checked: Blender also makes the driver's curve the active one, from the button the
        # popover came from; Touch's native popover has no such button, so none is made active.
        # Told to the master 12-15.)
    finally:
        b.reset()


ACTIVE = """
w = bpy.context.window_manager.windows[0]
a = next(a for a in w.screen.areas if a.ui_type == 'DRIVERS')
r = next(r for r in a.regions if r.type == 'WINDOW')
with bpy.context.temp_override(window=w, area=a, region=r):
    f = bpy.context.active_editable_fcurve
    result = [f.data_path, f.array_index] if f else None
"""
THREE = ("ob = bpy.data.objects['Cube']\n"
         "for i in range(3):\n"
         "    ob.driver_add('location', i).driver.expression = 'frame * 0.1'")


def test_a_driven_settings_menu_offers_open_drivers_editor(b):
    """Blender's menu on a driven property has Open Drivers Editor (`interface_context_menu.cc`)
    beside Delete Driver; it opens the editor with that property's driver the active curve."""
    rows._object_tab(b)
    try:
        b.py(THREE)
        time.sleep(0.6)
        field = b.one(text="Location Y", cls="SKNumberField")
        titles = rows._titles(b.held_menu(field))
        assert "Open Drivers Editor" in titles, "the menu lacks Open Drivers Editor: %r" % (titles,)
        assert "Delete Driver" in titles, "the menu lacks Delete Driver: %r" % (titles,)
        b.held_menu(field, pick="Open Drivers Editor")
        b.wait_until(lambda: "DRIVERS" in b.py(STATE, window=False)[0][1], timeout=8.0,
                     what="the Drivers editor in the main window (%r)" % (b.py(STATE, window=False),))
        state = b.py(STATE, window=False)
        assert len(state) == 1, "a second Blender window opened: %r" % (state,)
        assert not [r for r in b.blender_drawn() if r.get("window")], "another window in the ledger"
        bar = b.wait_for(ident="drawer.bar", timeout=6.0)
        assert b.find(text="Drivers", cls="SKButton", inside=bar), "the drawer's bar is not Drivers'"
        b.wait_until(lambda: b.py(ACTIVE, window=False) == ["location", 1], timeout=6.0,
                     what="Location Y's driver the active curve (%r)" % (b.py(ACTIVE, window=False),))
    finally:
        b.reset()


def test_a_setting_with_no_driver_does_not_offer_it(b):
    rows._object_tab(b)
    titles = rows._titles(b.held_menu(b.one(text="Location X", cls="SKNumberField")))
    assert "Open Drivers Editor" not in titles, "offered with no driver: %r" % (titles,)
    assert "Add Driver" in titles, "the menu lacks Add Driver: %r" % (titles,)
