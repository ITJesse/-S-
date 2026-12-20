# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Render > Save to Photos (GitHub issue 6): the last render goes to the photo library.

One row in Blender's Render menu, under View Render, in Touch and in the Desktop style. After
Render Image it saves the Render Result as it is seen, as a PNG; after a Render Animation that
wrote a movie, that movie file. It can't be used before anything was rendered. The app asks for
permission to add to Photos (never to read) at the first use; when that was refused, Touch says so
with "Open Settings" and Cancel.

The bench never reaches the real photo library (it would ask a person for permission): a file
`Documents/photos_save_stub` holding "authorized" or "denied" stands in for the library's answer,
and what would be handed over is copied to `run/` and described in `run/photos_save.txt`. So this
tests up to the hand-over; the library itself is for a person's hands."""

import os
import shutil
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_core as core  # noqa: E402
import test_desktop_files as desktop  # noqa: E402
import test_render_save as render_save  # noqa: E402
import test_reports as reports  # noqa: E402
import test_usd as usd  # noqa: E402

ROW = "Save to Photos"
POLL = "result = bpy.ops.render.save_to_photos.poll()"


def _stub(b, status):
    b._write(os.path.join(b.docs, "photos_save_stub"), status)
    b._remove(os.path.join(b.run, "photos_save.txt"))


def _unstub(b):
    b._remove(os.path.join(b.docs, "photos_save_stub"))
    b._remove(os.path.join(b.run, "photos_save.txt"))
    shutil.rmtree(os.path.join(b.run, "photos_saved"), ignore_errors=True)


def _handed_over(b, timeout=20.0):
    """What the app would have given the photo library: [kind, path of the copy, the rest]."""
    answer = os.path.join(b.run, "photos_save.txt")
    b._wait_file(answer, timeout, "the hand-over to Photos")
    time.sleep(0.2)
    with open(answer) as f:
        return f.read().strip().split("\n")[-1].split("|")


def _png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "%r is not a PNG" % path
    return struct.unpack(">II", head[16:24])


def _leave_render_view(b):
    """Back to the workspace from the view a render shows in: Done of Blender's "Blender Render"
    panel, or Back of the native Image view's header (editors, 12-15: while that view shows, the
    top row's Render menu does not open). The Render Result stays."""
    time.sleep(0.8)
    done = b.find(ident="SHARiTPanelDone")
    if done:
        b.tap(done[0])
        time.sleep(0.8)
        return
    back = [v for v in b.find(text="Back", cls="SK*") if 40.0 < v.frame[1] < 100.0]
    if back:
        b.tap(back[0])
        time.sleep(0.8)


def _tap_row(b):
    _leave_render_view(b)
    menu = usd._menu_rows(b, "Render")
    rows = [r for r in menu if r.text == ROW]
    assert rows, "no %r row in the Render menu: %r" % (ROW, [r.text for r in menu])
    b.tap(rows[0])


def test_the_row_is_in_touchs_render_menu_under_view_render(b):
    b.reset()
    rows = [r.text for r in usd._menu_rows(b, "Render")]
    assert ROW in rows, rows
    assert rows.index(ROW) > rows.index("View Render"), rows
    b.reset()


def test_the_row_is_in_desktops_render_menu(b):
    b.reset("CLASSIC")
    try:
        desktop._tap(b, "Desktop's Menus button", menu="TOPBAR_MT_sharit_menus")
        desktop._tap(b, "Render in the Menus list", menu="TOPBAR_MT_render")
        b.wait_until(lambda: desktop._find(b, op="render.save_to_photos"), timeout=6.0,
                     what="Save to Photos in Desktop's Render menu")
    finally:
        b.reset()


def test_it_cannot_be_used_before_a_render(b):
    b.reset()
    b.py("import bpy\n"
         "for _i in [i for i in bpy.data.images if i.type == 'RENDER_RESULT']:\n"
         "    bpy.data.images.remove(_i)\n"
         "result = 0")
    assert b.py(POLL) is False, "Save to Photos can be used with nothing rendered"
    b.reset()


def test_after_render_image_a_png_of_the_renders_size_is_handed_over(b):
    b.reset()
    _stub(b, "authorized")
    try:
        b.py(render_save.SCENE)
        render_save._render(b, "Render Image")
        assert b.py(POLL, window=False) is True
        _tap_row(b)
        kind, copy, _rest = _handed_over(b)
        assert kind == "photo", kind
        assert _png_size(copy) == (64, 64), "the picture handed over is %r, the render 64 x 64" % (
            _png_size(copy),)
        b.wait_until(lambda: "Saved to Photos" in reports._session_reports(b), timeout=6.0,
                     what="the report that it was saved")
    finally:
        _unstub(b)
        b.reset()


def test_refused_permission_says_so_with_open_settings(b):
    b.reset()
    _stub(b, "denied")
    try:
        b.py(render_save.SCENE)
        render_save._render(b, "Render Image")
        _tap_row(b)
        b.wait_until(lambda: "Open Settings" in core._header_step(b, "dialog:read"), timeout=8.0,
                     what="the alert about Photos access")
        asked = core._header_step(b, "dialog:read")
        assert "Cancel" in asked, asked
        assert core._header_step(b, "dialog:button:Cancel") == "pressed"
        assert not os.path.exists(os.path.join(b.run, "photos_save.txt")), (
            "something was handed over though the permission is refused")
    finally:
        _unstub(b)
        b.reset()


def _movie_then_save(b, settings):
    """Render Animation to a movie with `settings`, the report names its file, then Save to
    Photos: ["video", the copy handed over, the movie's path] or ["refused"]."""
    render_save._forget_renders(b)
    b._remove(os.path.join(b.run, "photos_save.txt"))
    b.py("_r = bpy.context.scene.render\n"
         "_r.image_settings.media_type = 'VIDEO'\n" + settings +
         "_r.filepath = '/tmp/clip_'\nresult = 0")
    render_save._render(b, "Render Animation")
    there = sorted(os.listdir(render_save._renders(b)))
    assert len(there) == 1, "one movie file expected: %r" % there
    # The redirect's report ends with the one file's name.
    b.wait_until(lambda: " > Renders > Untitled > " + there[0] in reports._session_reports(b),
                 timeout=6.0, what="the report naming the movie file %r" % there[0])
    movie = os.path.join(render_save._renders(b), there[0])
    _tap_row(b)

    def done():
        return (os.path.exists(os.path.join(b.run, "photos_save.txt")) or
                "Photos can't add this kind of movie" in reports._session_reports(b))
    b.wait_until(done, timeout=20.0, what="the movie handed over, or refused with a report")
    if not os.path.exists(os.path.join(b.run, "photos_save.txt")):
        return ["refused", there[0]]
    kind, copy, _rest = _handed_over(b)
    assert kind == "video", kind
    assert os.path.getsize(copy) == os.path.getsize(movie), "not the movie that was written"
    return [kind, there[0]]


def test_after_a_movie_render_the_movie_is_what_is_handed_over(b):
    b.reset()
    _stub(b, "authorized")
    try:
        b.py(render_save.SCENE)
        # An MP4 with H.264: a movie Photos takes.
        answer = _movie_then_save(b, "_r.ffmpeg.format = 'MPEG4'\n_r.ffmpeg.codec = 'H264'\n")
        assert answer[0] == "video" and answer[1].endswith(".mp4"), answer
        # A Matroska file (Blender's own default container): Photos takes none, and the row says
        # where the file is instead.
        b.reset()
        _stub(b, "authorized")
        b.py(render_save.SCENE)
        answer = _movie_then_save(b, "_r.ffmpeg.format = 'MKV'\n")
        assert answer[0] == "refused" and answer[1].endswith(".mkv"), answer
    finally:
        _unstub(b)
        render_save._forget_renders(b)
        b.reset()
