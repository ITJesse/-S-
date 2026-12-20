# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-14, "Fix them first" B1) No Blender splash in Touch, and Desktop keeps its
own.

Blender's splash opens when the preferences load in the Desktop style. Touch can come on after it:
a launch whose preferences were saved in Desktop style while the Startup Interface is Touch (the
style is set after the splash opened), or the style changed to Touch without a restart. Before,
the Desktop splash stayed open over Touch (run 78: `popup:splash` in `pencil_after_a_window`).
Now it closes when Touch comes on and Touch's native welcome sheet shows in its place. A launch
whose Startup Interface is Desktop keeps Blender's splash, as Blender does.

Read from the app: Blender's popups (`blender_ui` names the splash's block "splash", shown or
not; `blender_drawn` the ones that show in Touch) and the native welcome sheet's mark."""

import time

SPLASH = "splash"
WELCOME = "SHARiTWelcomeMark"


def _splash_open(b):
    return any(blk.get("name") == SPLASH for blk in b.blender_ui())


def _style(b):
    return b.py("import bpy\nresult = bpy.context.preferences.view.interface_style")


def _saved(b, style, startup, splash=True):
    """Saves the preferences with that style, Startup Interface and Splash Screen (a bench copy's
    preferences may have the splash off: no splash at a launch then). Gives the splash's setting
    as it was."""
    return b.py("import bpy\nv = bpy.context.preferences.view\nresult = v.show_splash\n"
                "if %r is not None:\n    v.show_splash = %r\n"
                "v.startup_interface = %r\nv.interface_style = %r\n"
                "bpy.ops.wm.save_userpref()\n" % (splash, splash, startup, style))


def _no_blender_popup_in_touch(b):
    drawn = [r for r in b.blender_drawn() if r.get("popup")]
    assert not drawn, "Blender's popups in Touch: %r" % (
        [(r.get("blocks"), r.get("points")) for r in drawn],)
    assert not _splash_open(b), "Blender's splash is still open (unseen) in Touch"


def _back(b, splash):
    if b.alive():
        _saved(b, "TOUCH", "TOUCH", splash)
    b.quit()
    b.launch()
    b.reset()


def test_a_desktop_launch_keeps_its_splash_and_touch_takes_it_away(b):
    """Startup Interface Desktop: the launch shows Blender's own splash. Then the style set to
    Touch: the splash goes, Touch's welcome sheet shows, and no Blender popup is left."""
    b.reset()
    splash = None  # (As it was, once read.)
    try:
        splash = _saved(b, "CLASSIC", "CLASSIC")
        b.quit()
        b.launch()
        assert _style(b) == "CLASSIC", _style(b)
        b.wait_until(lambda: _splash_open(b), timeout=20.0,
                     what="Blender's splash at a Desktop launch")
        time.sleep(1.0)
        assert _splash_open(b), "the Desktop launch's splash closed by itself"
        b.py("import bpy\nbpy.context.preferences.view.interface_style = 'TOUCH'\nresult = 1")
        b.wait_for(ident=WELCOME, timeout=10.0)
        _no_blender_popup_in_touch(b)
    finally:
        _back(b, splash)


def test_a_touch_launch_after_desktop_shows_only_the_native_welcome(b):
    """Preferences saved in Desktop style, Startup Interface Touch: the launch comes up in Touch
    with Touch's welcome sheet and no Blender splash."""
    b.reset()
    splash = None  # (As it was, once read.)
    try:
        splash = _saved(b, "CLASSIC", "TOUCH")
        b.quit()
        b.launch()
        b.wait_until(lambda: _style(b) == "TOUCH", timeout=20.0, what="Touch at the launch")
        b.wait_for(ident=WELCOME, timeout=10.0)
        time.sleep(1.0)
        _no_blender_popup_in_touch(b)
    finally:
        _back(b, splash)
