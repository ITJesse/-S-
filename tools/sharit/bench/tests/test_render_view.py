# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-15: "Fix them first") A render shows in Touch with nothing of Blender's
drawn around it.

Blender's manual (Render > "Render Image": the result shows in an Image Editor; Preferences >
Interface > Temporary Editors > Render In: New Window by default). On the iPad that window was a
floating panel whose whole header row was Blender's (the editor-type button, View, Image, the
Render Result picker, Slot, View Layer and the pass cut off at the edge). In Touch the render now
shows as Blender's "Full Screen" choice does: the Image Editor as the main editor, with its native
header (slot, layer and pass pickers, the Image menu with Save As), and Back returns
(`screen.back_to_previous`).

By touch: Touch's Render button and its rows, the header's controls, Back."""

import time

import test_editors_native_chrome as chrome
import test_usd as usd
from workspace_steps import MENU_ROW

SCENE = ("bpy.ops.object.camera_add(location=(0, -8, 0), rotation=(1.5708, 0, 0))\n"
         "_s = bpy.context.scene\n_s.camera = bpy.context.object\n"
         "_s.render.resolution_x = 64\n_s.render.resolution_y = 64\n"
         "_s.render.resolution_percentage = 100\nresult = 0")
RUNNING = "result = bpy.app.is_job_running('RENDER')"
PASS = ("result = bpy.context.window_manager.windows[0].screen.areas[0].spaces.active"
        ".image_user.multilayer_pass")
WINDOWS = ("result = [[w.screen.name, [a.type for a in w.screen.areas if a.width > 1]] "
           "for w in bpy.context.window_manager.windows]")


def _render(b, row):
    menu = usd._menu_rows(b, "Render")
    rows = [r for r in menu if r.text == row]
    assert rows, [r.text for r in menu]
    b.tap(rows[0])
    time.sleep(1.0)
    b.wait_until(lambda: not b.py(RUNNING, window=False), timeout=60.0, what="%s done" % row)
    time.sleep(1.0)


def _header(b, text):
    """A control of the main editor's native header (the row under the top row)."""
    found = [v for v in b.find(text=text, cls="SK*")
             if v.cls in ("SKButton", "SKToggleButton", "SKPullDownButton") and
             40.0 < v.frame[1] < 100.0]
    assert found, "the render's header has no %r" % text
    return found[0]


def _shown_natively(b):
    """The render as it must show: one window (no temporary one, no panel), the Image Editor as
    the main editor, nothing of Blender's drawn but the picture."""
    windows = b.py(WINDOWS, window=False)
    assert len(windows) == 1, "a second Blender window opened: %r" % (windows,)
    assert windows[0][1] == ["IMAGE_EDITOR"], windows
    assert not b.find(ident="SHARiTPanelDone", shown=False), "a Blender window's panel is up"
    assert chrome._drawn(b) == [], "Blender draws %r" % (chrome._drawn(b),)
    assert b.py("result = bpy.context.window_manager.windows[0].screen.areas[0].spaces.active"
                ".image.type", window=False) == "RENDER_RESULT"


def test_render_image_shows_in_the_main_editor_with_its_native_header(b):
    """Render > Render Image: no Blender window; the Image Editor's native header with what a
    render needs (the slot and layer pickers, the Image menu with Save As); Back returns to the
    workspace as it was."""
    b.reset()
    try:
        b.py(SCENE)
        _render(b, "Render Image")
        _shown_natively(b)
        for name in ("Back", "Slot", "Layer", "Render Result", "Display Channels"):
            assert _header(b, name).reachable, "%r is not reachable" % name
        assert not b.find(text="Editor Type"), "the editor-type button shows"
        # The slot picker: Blender's eight slots.
        b.tap(_header(b, "Slot"))
        b.wait_until(lambda: [r for r in b.find(cls=MENU_ROW) if r.text == "Slot 2"], timeout=4.0,
                     what="the slot picker's rows")
        b.tap([r for r in b.find(cls=MENU_ROW) if r.text == "Slot 2"][0])
        b.wait_until(lambda: b.py("result = bpy.data.images['Render Result'].render_slots.active_index",
                                  window=False) == 1, timeout=4.0, what="Slot 2 chosen")
        # Image > Save As, natively.
        b.tap(_header(b, "Menus"))
        b.tap(b.wait_for(text="Image", cls=MENU_ROW, timeout=4.0))
        b.wait_until(lambda: [r for r in b.find(cls=MENU_ROW) if r.text.startswith("Save As")],
                     timeout=4.0, what="Image > Save As")
        # (The menu closed by a touch outside it, as on any iPad: Esc would also be Blender's
        # own way back from the render.)
        for _ in range(3):
            if not b.find(cls=MENU_ROW):
                break
            b.tap((700, 900), settle=0.5)
        assert not b.find(cls=MENU_ROW)
        b.tap(_header(b, "Back"))
        b.wait_until(lambda: b.py(WINDOWS, window=False) == [["Layout", ["VIEW_3D"]]], timeout=6.0,
                     what="Back returning to Layout's 3D view (%r)" % (b.py(WINDOWS, window=False),))
        assert not b.find(text="Back", cls="SKButton"), "Back stays after returning"
    finally:
        b.reset()


def test_a_second_pass_gives_the_render_its_native_pass_picker(b):
    """With a second pass on (the view layer's Z pass), the header has the pass picker, and a
    pick from it shows that pass (the Image Editor's `image_user.multilayer_pass`)."""
    b.reset()
    try:
        b.py(SCENE + "\nbpy.context.view_layer.use_pass_z = True")
        _render(b, "Render Image")
        _shown_natively(b)
        was = b.py(PASS, window=False)
        b.tap(_header(b, "Pass"))
        b.wait_until(lambda: len(b.find(cls=MENU_ROW)) >= 2, timeout=4.0,
                     what="the pass picker's rows")
        rows = [r.text for r in b.find(cls=MENU_ROW)]
        assert "Combined" in rows and "Depth" in rows, rows
        b.tap([r for r in b.find(cls=MENU_ROW) if r.text == "Depth"][0])
        b.wait_until(lambda: b.py(PASS, window=False) != was, timeout=4.0,
                     what="the Depth pass chosen (%r)" % (b.py(PASS, window=False),))
        assert chrome._drawn(b) == [], "Blender draws %r" % (chrome._drawn(b),)
    finally:
        b.reset()


def test_view_render_and_render_animation_show_the_same_way(b):
    """Render > Render Animation and Render > View Render use the same view."""
    b.reset()
    try:
        b.py(SCENE + "\n_s.frame_start = 1\n_s.frame_end = 2")
        _render(b, "Render Animation")
        _shown_natively(b)
        b.tap(_header(b, "Back"))
        b.wait_until(lambda: b.py(WINDOWS, window=False) == [["Layout", ["VIEW_3D"]]], timeout=6.0,
                     what="Back after the animation")
        menu = usd._menu_rows(b, "Render")
        b.tap([r for r in menu if r.text == "View Render"][0])
        b.wait_until(lambda: b.py(WINDOWS, window=False)[0][1] == ["IMAGE_EDITOR"], timeout=6.0,
                     what="View Render showing the render")
        _shown_natively(b)
        b.tap(_header(b, "Back"))
        b.wait_until(lambda: b.py(WINDOWS, window=False) == [["Layout", ["VIEW_3D"]]], timeout=6.0,
                     what="Back after View Render")
    finally:
        b.reset()


def test_render_in_image_editor_has_back_too(b):
    """Preferences > Interface > Render In = Image Editor, in a workspace with no Image Editor:
    the same view as Full Screen, so Back is there and returns (Blender's own way back from a
    replaced area is Esc, which a touch has not)."""
    b.reset()
    try:
        b.py(SCENE + "\nbpy.context.preferences.view.render_display_type = 'AREA'")
        _render(b, "Render Image")
        _shown_natively(b)
        b.tap(_header(b, "Back"))
        b.wait_until(lambda: b.py(WINDOWS, window=False) == [["Layout", ["VIEW_3D"]]], timeout=6.0,
                     what="Back returning to Layout's 3D view (%r)" % (b.py(WINDOWS, window=False),))
    finally:
        b.py("bpy.context.preferences.view.render_display_type = 'WINDOW'")
        b.reset()
