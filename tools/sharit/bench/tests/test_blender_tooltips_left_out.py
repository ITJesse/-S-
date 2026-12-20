# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-16; the master, with the user's rule that nothing Blender-drawn shows in
Touch) Blender's own tooltips are left out of Touch; the Desktop style keeps them.

A Blender tooltip came up where Blender's pointer rested over Blender's own drawing: the Apple
Pencil's hover moves that pointer (over the Asset Browser's grid it showed an asset's name and
description), and so did a native control that left it 40 pt below itself. The native controls
have their own help. `wm_tooltip.cc`: in Touch no tooltip timer starts and no tooltip is made.

The bench cannot make the system's hover event: `pointer_hover` puts Blender's pointer where a
hovering Pencil would and sends the mouse move, so Blender's own tooltip timer runs as it would
under the Pencil; the app says whether a tooltip of Blender's is up."""

import time

import test_asset_browser_bar as ab

WIN = "result = [bpy.context.window_manager.windows[0].width, bpy.context.window_manager.windows[0].height]"
WAIT = 1.6  # (Blender's tooltip delay is 0.5 s; a quick one 0.1 s.)


def _pointer(b, lines):
    words = b._answered("sharit_pointer_request", "sharit_pointer.txt", lines, "the pointer")
    return "tooltip=1" in words


def _hover_and_wait(b, x, y):
    _pointer(b, ["hover %d %d" % (x, y)])
    time.sleep(0.1)
    _pointer(b, ["hover %d %d" % (x + 1, y)])  # (A small move, as a hover's.)
    end = time.time() + WAIT
    up = False
    while time.time() < end and not up:
        time.sleep(0.2)
        up = _pointer(b, ["ask"])
    return up


def _asset_point(b):
    """An asset tile of the Asset Browser's grid (Blender's drawing in the drawer), in window
    pixels from the bottom left."""
    ui = [blk for blk in b.blender_ui() if blk.get("area") == "FILE_BROWSER" and
          blk.get("region") == "WINDOW"]
    buttons = [but for blk in ui for but in blk.get("buttons", []) if but.get("f")]
    assert buttons, "no button of Blender's in the Asset Browser's grid"
    f = buttons[len(buttons) // 2]["f"]
    width, height = b.py(WIN, window=False)
    points = max(v.frame[0] + v.frame[2] for v in b.views() if v.reachable)
    s = width / points
    return int((f[0] + f[2] / 2.0) * s), int(height - (f[1] + f[3] / 2.0) * s)


def test_a_hover_over_the_asset_grid_shows_no_blender_tooltip_in_touch(b):
    ab._open(b)
    x, y = _asset_point(b)
    assert not _hover_and_wait(b, x, y), "Blender's tooltip came up over the asset grid in Touch"
    assert not [r for r in b.blender_drawn() if r.get("region") == "TEMPORARY"], b.blender_drawn()


def test_the_desktop_style_keeps_blenders_tooltips(b):
    """Over the 3D view's first tool in Blender's own toolbar (Desktop: Blender's drawing)."""
    b.reset("CLASSIC")
    try:
        place = b.py("w = bpy.context.window_manager.windows[0]\n"
                     "a = max((x for x in w.screen.areas if x.type == 'VIEW_3D'), key=lambda x: x.width * x.height)\n"
                     "r = [g for g in a.regions if g.type == 'TOOLS'][0]\n"
                     "result = [r.x + r.width // 2, r.y + int(r.height * 0.93)]", window=False)
        assert _hover_and_wait(b, place[0], place[1]), "no tooltip of Blender's in the Desktop style"
    finally:
        b.reset()
