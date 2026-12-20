# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-16; the master: on Build 9's fix list) The strips beside an inset main
editor show that editor's own background, never a frozen piece of the editor that was there.

In Touch the frame insets a main editor that is not a 3D view: right of the native tool column,
left of the dock, under the top rows (`sharit_screen_frame.cc`, the main role). Blender's window
draw does not clear the window ("we draw on all pixels", `wm_draw_window_onscreen`), which holds
for Blender's tiling and not for the inset: the strips kept the last picture drawn there (the old
3D view's grid beside a render, a band of Compositing's old Image Editor bar): the frame's gap fill
(`frame_draw_gaps`) skipped a full-screen screen, and elsewhere painted the 3D view's gray. Now it
fills a full-screen screen too, with the inset editor's own background (its theme's Back), so the
strips read as the editor running on under the glass columns, as the 3D view does.

By touch: the Render button, the drawer's Fill Screen, the workspace button, the Editors list's
Full Screen rows and ctrl-space on a hardware keyboard. The strips are read from the app's
picture of its window, at points no native view covers."""

import os
import struct
import subprocess
import time

import test_canvas_touches as tc
import test_channel_search as search
import test_render_view as rv
import workspace_steps as ws

MAIN = ("w = bpy.context.window_manager.windows[0]\n"
        "_a = [a for a in w.screen.areas if a.width > 1]\n"
        "_a = max(_a, key=lambda a: a.width * a.height)\n"
        "_t = bpy.context.preferences.themes[0]\n"
        "_k = {'IMAGE_EDITOR': 'image_editor', 'NODE_EDITOR': 'node_editor',\n"
        "      'SEQUENCE_EDITOR': 'sequence_editor', 'TEXT_EDITOR': 'text_editor',\n"
        "      'CLIP_EDITOR': 'clip_editor'}.get(_a.type)\n"
        "result = {'type': _a.type, 'rect': [_a.x, _a.y, _a.width, _a.height],\n"
        "          'win': [w.width, w.height],\n"
        "          'back': list(getattr(_t, _k).space.back) if _k else None}\n")
TRACE = "sharit_trace.log"


def _pixels(path):
    """(width, height, px(x, y) -> (r, g, b)) of a PNG, top-left origin (through `sips`)."""
    bmp = path[:-4] + ".bmp"
    subprocess.run(["sips", "-s", "format", "bmp", path, "--out", bmp], capture_output=True,
                   check=True)
    with open(bmp, "rb") as f:
        data = f.read()
    offset, = struct.unpack_from("<I", data, 10)
    width, height = struct.unpack_from("<ii", data, 18)
    bpp, = struct.unpack_from("<H", data, 28)
    step = bpp // 8
    row = ((width * step + 3) // 4) * 4
    bottom_up = height > 0
    height = abs(height)

    def px(x, y):
        o = offset + ((height - 1 - y) if bottom_up else y) * row + x * step
        return data[o + 2], data[o + 1], data[o]
    return width, height, px


def _strips(b, main):
    """The window's pixels beside the main editor, left and right, at its height, where no
    native view (the tool column, the dock, the puck) lies over them."""
    path = b.shot("inset_gutters")
    width, height, px = _pixels(path)
    views = [v for v in b.views() if v.reachable and v.frame[2] > 0 and v.frame[3] > 0]
    points = max(v.frame[0] + v.frame[2] for v in views)
    scale = width / points
    covered = [(v.frame[0] * scale, v.frame[1] * scale, (v.frame[0] + v.frame[2]) * scale,
                (v.frame[1] + v.frame[3]) * scale) for v in views
               if v.frame[2] * scale < width * 0.5]  # (the small views, not the window's own)
    x0, y0, w, h = main["rect"]
    top, bottom = height - (y0 + h), height - y0
    xs = [x for x in range(4, x0 - 4, 12)] + [x for x in range(x0 + w + 4, width - 4, 12)]
    got = []
    for y in range(top + 20, bottom - 20, 40):
        for x in xs:
            if not any(c[0] - 6 <= x <= c[2] + 6 and c[1] - 6 <= y <= c[3] + 6 for c in covered):
                got.append(px(x, y))
    return got


def _shows_its_background(b, state):
    main = b.py(MAIN, window=False)
    assert main["type"] != "VIEW_3D", "%s: the main editor is a 3D view (%r)" % (state, main)
    assert main["back"], "%s: no theme for %r" % (state, main)
    assert main["rect"][0] > 0, "%s: the main editor is not inset (%r)" % (state, main)
    time.sleep(0.5)
    got = _strips(b, main)
    assert len(got) >= 20, "%s: too few points beside the editor (%d)" % (state, len(got))
    want = tuple(round(c * 255) for c in main["back"][:3])
    off = [p for p in got if max(abs(a - c) for a, c in zip(p, want)) > 4]
    assert not off, ("%s: %d of %d points beside the %s show something other than its "
                     "background %r: %r" % (state, len(off), len(got), main["type"], want,
                                            sorted(set(off))[:8]))


def test_beside_a_render_the_strips_are_the_image_editors_background(b):
    b.reset()
    try:
        b.py(rv.SCENE)
        rv._render(b, "Render Image")
        _shows_its_background(b, "the render view")
    finally:
        b.reset()


def test_beside_a_drawer_editor_put_full_screen_the_strips_are_its_background(b):
    b.reset()
    try:
        tc._uv_editor(b)
        b.tap(b.one(ident=search.FILL))
        b.wait_for(ident=search.MAIN_BAR)
        time.sleep(0.8)
        _shows_its_background(b, "Fill Screen")
    finally:
        b.reset()


def test_beside_compositings_node_editor_the_strips_are_its_background(b):
    """No full screen at all: a workspace whose main editor is not a 3D view."""
    b.reset()
    try:
        ws.switch_workspace(b, "Compositing")
        _shows_its_background(b, "Compositing")
    finally:
        b.reset()


def test_beside_an_image_editor_made_main_and_maximized_the_strips_are_its_background(b):
    """The Editors list's Full Screen row puts the Image Editor main (UV Editing has one); then
    ctrl-space, Blender's Toggle Maximize Area, on a hardware keyboard."""
    b.reset()
    try:
        ws.switch_workspace(b, "UV Editing")
        ws.full_screen(b, "UV Editor")
        _shows_its_background(b, "an Image Editor made main")
        b.key("SPACE", ctrl=True)
        time.sleep(1.0)
        assert b.py("result = bpy.context.window.screen.show_fullscreen"), "ctrl-space did nothing"
        _shows_its_background(b, "ctrl-space")
    finally:
        b.reset()


def test_the_desktop_style_clears_nothing(b):
    """In the Desktop style Blender's own tiling draws every pixel: the frame's gap fill never
    runs (the app's trace says what it fills when that changes)."""
    b.reset("CLASSIC")
    try:
        start = os.path.getsize(os.path.join(b.run, TRACE)) if os.path.exists(
            os.path.join(b.run, TRACE)) else 0
        b.py("w = bpy.context.window_manager.windows[0]\n"
             "w.workspace = bpy.data.workspaces['Compositing']\nresult = 1", window=False)
        time.sleep(1.5)
        with open(os.path.join(b.run, TRACE), "rb") as f:
            f.seek(start)
            text = f.read().decode("utf-8", "replace")
        assert "frame gaps:" not in text, [
            line for line in text.splitlines() if "frame gaps" in line]
    finally:
        b.reset()
