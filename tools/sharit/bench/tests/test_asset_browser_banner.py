# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The Asset Browser's online banner is not drawn in Touch (-=S=-, editors, 12-16; the master, by
the user's rule of 12-14: what is not native is not shown in Touch for 1.05, Desktop keeps it).

Blender's Asset Browser, with online access off and no choice made yet, draws a banner over a
library that is or holds a remote one: "Internet access disabled, only showing assets that are
available offline." with Continue Offline and Allow Online Access (`file_banner_remote_assets.cc`),
and moves the asset list down by the banner's height. Touch draws neither the banner nor its band;
the same switch and the same two buttons are native in Preferences (System > Network; Get
Extensions). Nothing is set on the person's behalf."""

import time

import test_drawer_headers_anim as anim

SPACE = anim.SPACE
HANDLED = "bpy.context.preferences.extensions.use_online_access_handled"
STATE = ("result = (bpy.context.preferences.system.use_online_access, %s)" % HANDLED)
CLASSIC_ASSETS = ("a = min((x for x in bpy.context.window.screen.areas if x.type != 'VIEW_3D'), "
                  "key=lambda x: -x.width * x.height)\n"
                  "a.ui_type = 'ASSETS'\n")
CLASSIC_ALL = ("for a in bpy.context.window.screen.areas:\n"
               "    if a.ui_type == 'ASSETS' and a.spaces.active.params:\n"
               "        a.spaces.active.params.asset_library_reference = 'ALL'\n")


def _blocks(b, name):
    return [blk for blk in b.blender_ui()
            if blk.get("area") == "FILE_BROWSER" and blk.get("name") == name]


def _banner(b):
    return [x.get("text") for blk in _blocks(b, "file_draw_banner") for x in blk.get("buttons", [])]


def _list_top(b):
    """The top of the asset list's first row of tiles (Blender's own buttons, screen points)."""
    tops = [x["f"][1] for blk in _blocks(b, "file_draw_list") for x in blk.get("buttons", [])
            if x.get("f")]
    assert tops, "the asset list holds no tile"
    return min(tops)


def _assets(b):
    anim._layout_with(b, "Asset Browser", "ASSETS")
    b.py(SPACE % "ASSETS" + "_s.params.asset_library_reference = 'ALL'")
    b.wait_until(lambda: _blocks(b, "file_draw_list") and
                 any(blk.get("buttons") for blk in _blocks(b, "file_draw_list")),
                 timeout=10.0, what="the assets of All Libraries")
    time.sleep(1.0)


def test_touch_draws_no_online_banner_and_leaves_no_band(b):
    _assets(b)
    assert b.py(STATE) == [False, False], "not the default preferences: %r" % (b.py(STATE),)
    assert _banner(b) == [], "Touch draws Blender's banner: %r" % _banner(b)
    top = _list_top(b)
    assert b.py(STATE) == [False, False], "a preference was set: %r" % (b.py(STATE),)
    # Where the list starts when Blender itself shows no banner (the choice made): the same.
    try:
        b.py(HANDLED + " = True")
        time.sleep(1.5)
        plain = _list_top(b)
    finally:
        b.py(HANDLED + " = False")
    assert abs(top - plain) < 1.0, "the list starts at %r, without a banner at %r" % (top, plain)


def test_desktop_keeps_the_online_banner(b):
    b.reset("CLASSIC")
    b.py(CLASSIC_ASSETS)
    time.sleep(1.0)  # (the editor's params are made on its first draw)
    b.py(CLASSIC_ALL)
    b.wait_until(lambda: "Continue Offline" in _banner(b), timeout=12.0,
                 what="Blender's banner in Desktop style")
    assert "Allow Online Access" in _banner(b), _banner(b)
