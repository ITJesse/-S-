# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""A render can be saved (GitHub issue 6).

Blender's manual (Render > Output; Editors > Image Editor > Image > Save As): Render Animation
writes each frame to the scene's Output path; Render Image shows the result in an Image Editor,
whose Image > Save As asks where to save it. On the iPad a new file's Output path is Blender's
"/tmp/", which the app may not write to: every frame failed with "cannot save".

By touch: Touch's Render button and its rows, the render view's Image menu at the buttons Blender
lays out (`blender_ui`), and the iPad's Save sheet."""

import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_desktop_files as desktop  # noqa: E402  (Blender's own buttons, tapped)
import test_reports as reports  # noqa: E402  (the session's reports, read)
import test_usd as usd  # noqa: E402

picker = usd.picker

SCENE = ("bpy.ops.object.camera_add(location=(0, -8, 0), rotation=(1.5708, 0, 0))\n"
         "_s = bpy.context.scene\n_s.camera = bpy.context.object\n"
         "_s.render.resolution_x = 64\n_s.render.resolution_y = 64\n"
         "_s.render.resolution_percentage = 100\n_s.frame_start = 1\n_s.frame_end = 2\nresult = 0")

RUNNING = "result = bpy.app.is_job_running('RENDER')"


def _render(b, row):
    menu = usd._menu_rows(b, "Render")
    rows = [r for r in menu if r.text == row]
    assert rows, [r.text for r in menu]
    b.tap(rows[0])
    time.sleep(1.0)
    b.wait_until(lambda: not b.py(RUNNING, window=False), timeout=60.0, what="%s done" % row)


def _image_save_as(b):
    """Image > Save As in the view the render shows in. Where Blender draws that view's header
    (its own "Blender Render" window), its Image menu's button is tapped; where the render shows
    in the main editor with the native header (editors, 12-15), that header's Menus > Image >
    Save As."""
    time.sleep(1.0)
    if desktop._find(b, menu="IMAGE_MT_image"):
        desktop._tap(b, "the render view's Image menu", menu="IMAGE_MT_image")
        desktop._tap(b, "Image > Save As...", op="image.save_as")
        return
    menus = [v for v in b.find(text="Menus", cls="SK*")
             if v.cls in ("SKButton", "SKToggleButton", "SKPullDownButton") and
             40.0 < v.frame[1] < 100.0]
    assert menus, "the render's view has neither Blender's Image menu nor a native Menus button"
    b.tap(menus[0])
    b.tap(b.wait_for(text="Image", cls=usd.MENU_ROW, timeout=4.0))
    b.wait_until(lambda: [r for r in b.find(cls=usd.MENU_ROW) if r.text.startswith("Save As")],
                 timeout=4.0, what="Save As in the Image menu")
    b.tap([r for r in b.find(cls=usd.MENU_ROW) if r.text.startswith("Save As")][0])


def _is_png(path):
    with open(path, "rb") as f:
        return f.read(8) == b"\x89PNG\r\n\x1a\n"


def _renders(b):
    """The folder a render goes to when its Output path can't be written: the file is not saved,
    so "Untitled"."""
    return os.path.join(b.docs, "Renders", "Untitled")


def _forget_renders(b):
    shutil.rmtree(_renders(b), ignore_errors=True)


def _frames_written(folder, names):
    for name in names:
        path = os.path.join(folder, name)
        assert os.path.exists(path), "the frame %r was not written (there: %r)" % (
            path, sorted(os.listdir(folder)) if os.path.isdir(folder) else "no such folder")
        assert _is_png(path), "%r is not a PNG" % path


def test_render_animation_writes_its_frames_where_files_shows_them(b):
    b.reset()
    _forget_renders(b)
    try:
        b.py(SCENE)
        stored = b.py("result = bpy.context.scene.render.filepath", window=False)
        assert stored == "/tmp/", "the new file's Output path is no longer Blender's: %r" % stored
        _render(b, "Render Animation")
        _frames_written(_renders(b), ("0001.png", "0002.png"))
        assert b.py("result = bpy.context.scene.render.filepath", window=False) == stored, (
            "the Output path stored in the file was changed")
        b.wait_until(lambda: "Render saved to On My iPad > " in reports._session_reports(b)
                     and " > Renders > Untitled" in reports._session_reports(b), timeout=6.0,
                     what="the report that says where the render went, in Files' words")
    finally:
        _forget_renders(b)
        b.reset()


def test_an_output_folder_that_can_be_written_is_used_as_it_is(b):
    b.reset()
    _forget_renders(b)
    folder = os.path.join(b.docs, "render_bench", "kept")
    shutil.rmtree(folder, ignore_errors=True)
    try:
        b.py(SCENE)
        b.py("bpy.context.scene.render.filepath = %r\nresult = 0" % (folder + "/f_"))
        _render(b, "Render Animation")
        _frames_written(folder, ("f_0001.png", "f_0002.png"))
        assert not os.path.isdir(_renders(b)), "a render that could be written was sent elsewhere"
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        b.reset()


def test_desktop_style_render_goes_to_the_same_folder(b):
    b.reset("CLASSIC")
    _forget_renders(b)
    try:
        b.py(SCENE)
        b.py("bpy.context.scene.render.filepath = '/tmp/shot_'\n"
             "bpy.ops.render.render(animation=True)\nresult = 0", timeout=60.0)
        _frames_written(_renders(b), ("shot_0001.png", "shot_0002.png"))
        b.py("bpy.context.scene.frame_set(1)\n"
             "bpy.ops.render.render(write_still=True)\nresult = 0", timeout=60.0)
        _frames_written(_renders(b), ("shot_.png",))
    finally:
        _forget_renders(b)
        b.reset()


def test_a_movie_goes_to_the_same_folder(b):
    b.reset()
    _forget_renders(b)
    try:
        b.py(SCENE)
        if not b.py("result = bpy.app.build_options.codec_ffmpeg", window=False):
            raise AssertionError("this build writes no movies: nothing to test")
        b.py("_r = bpy.context.scene.render\n"
             "_r.image_settings.media_type = 'VIDEO'\n"
             "_r.filepath = '/tmp/clip_'\n"
             "bpy.ops.render.render(animation=True)\nresult = 0", timeout=90.0)
        there = sorted(os.listdir(_renders(b))) if os.path.isdir(_renders(b)) else []
        movies = [n for n in there if n.startswith("clip_") and os.path.getsize(
            os.path.join(_renders(b), n)) > 0]
        assert movies, "no movie in %s: %r" % (_renders(b), there)
    finally:
        _forget_renders(b)
        b.reset()


def test_render_image_then_save_as_writes_the_picture(b):
    b.reset()
    out = os.path.join(b.docs, "render_bench", "still.png")
    if os.path.exists(out):
        os.remove(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    try:
        usd._selector_closed(b)
        b.py(SCENE)
        _render(b, "Render Image")
        _image_save_as(b)
        answer = picker.wait_selector(b, "save", timeout=8.0)
        assert " for IMAGE_OT_save_as;" in answer, answer
        assert picker.files(b, "name:still.png") == "name set"
        assert picker.files(b, "folder:render_bench") == "folder set"
        b.tap(usd._sheet_button(b, "Save"))
        b.wait_until(lambda: os.path.exists(out), timeout=20.0, what="the picture saved")
        assert _is_png(out), "the saved picture is not a PNG"
    finally:
        if not picker.files(b, "read").startswith("none"):
            picker.files(b, "cancel")
        b.reset()
