# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (usd, 12-16, GitHub issues 12 and 30) A video can come from Photos.

Blender's manual (Video Editing > Sequencer > Add > Movie): the file browser asks for the movie.
On an iPad a person's videos are in Photos, not in a folder: an operator that takes movies (Add >
Movie, a Movie Clip's Open) is first asked "Photos" or "Files", as one that takes pictures is
(`test_photos_source.py`). Photos is the system's photo picker, showing videos; the clip is handed
over as it is (no conversion), copied into `Documents/Photos`, and that copy is the answer. A
hand-over that takes long (a clip still in iCloud) shows "Getting “name” from Photos" with
Cancel; cancelled, nothing is left in `Documents/Photos` and no strip is made. The same clip
taken twice is one file.

The system's picker runs out of process: the bench presses the choice's buttons and hands a clip
over as the picker's answer does (`photo:` at once; `photowait:` through the hand-over itself,
held by `hold:on` as Photos holds a clip it is still preparing). The menu, Confirm and the rest
are by touch. The clip is rendered by script: 12 frames, 64 x 64, MP4 with H.264."""

import glob
import os
import shutil
import time

import test_photos_source as photos
import test_render_save as render_save
import test_usd as usd

picker = photos.picker
ROW = usd.MENU_ROW
NAME = "IMG_0500.mp4"

WIN = "_w = bpy.context.window_manager.windows[0]\n"
SEQUENCER = ("a = max([a for a in bpy.context.screen.areas if a.type == 'VIEW_3D'],"
             " key=lambda a: a.width * a.height)\na.type = 'SEQUENCE_EDITOR'\n"
             "a.spaces.active.view_type = 'SEQUENCER'\n"
             "bpy.context.workspace.sequencer_scene = bpy.context.scene\nresult = 0")
STRIPS = (WIN + "import os\ned = _w.workspace.sequencer_scene.sequence_editor\n"
          "result = [[s.type, s.frame_final_duration, os.path.relpath(bpy.path.abspath(s.filepath),"
          " os.path.expanduser('~/Documents'))] for s in ed.strips] if ed else []")


def _held(b):
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(b.docs, "Photos", "IMG_0500*")))


def _forget(b):
    for path in glob.glob(os.path.join(b.docs, "Photos", "IMG_0500*")):
        os.remove(path)
    shutil.rmtree(os.path.join(b.docs, "bench_photos"), ignore_errors=True)


def _clip(b, pad=0):
    """A movie in `Documents/bench_photos` under a camera's kind of name (`pad`: bytes added
    after its end, as a long clip's size), and the Sequencer on screen with its scene."""
    folder = os.path.join(b.docs, "bench_photos")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    b.py(render_save.SCENE)
    b.py("import os\n_r = bpy.context.scene.render\n_r.image_settings.media_type = 'VIDEO'\n"
         "_r.ffmpeg.format = 'MPEG4'\n_r.ffmpeg.codec = 'H264'\n"
         "bpy.context.scene.frame_end = 12\n"
         "_r.filepath = os.path.expanduser('~/Documents/bench_photos/clip_')\n"
         "bpy.ops.render.render(animation=True)\nresult = 0", timeout=120.0)
    made = [n for n in os.listdir(folder) if n.startswith("clip_")]
    assert len(made) == 1 and made[0].endswith(".mp4"), made
    os.rename(os.path.join(folder, made[0]), os.path.join(folder, NAME))
    if pad:
        with open(os.path.join(folder, NAME), "ab") as f:
            f.write(b"\0" * pad)
    b.py(SEQUENCER)
    b.wait_for(text="Sequencer", cls="UILabel", timeout=6.0)


def _row(b, has):
    b.wait_until(lambda: [r for r in b.find(cls=ROW) if r.text == has], timeout=4.0,
                 what="the menu's %r row" % has)
    b.wait_at_rest(cls=ROW)
    return [r for r in b.find(cls=ROW) if r.text == has][0]


def _add(b, row):
    """The Sequencer's own Menus, Add, `row`, by touch; the selector's state."""
    name = b.one(text="Sequencer", cls="UILabel")
    menus = [v for v in b.find(text="Menus", cls="SKButton") if abs(v.center[1] - name.center[1]) < 12]
    assert menus, "the Sequencer has no Menus button beside its name"
    b.tap(menus[0])
    b.tap(_row(b, "Add"))
    b.tap(_row(b, row))
    return picker.wait_selector(b, "open file")


def _confirm(b):
    """The strip arrives held by Blender's placing tool: Confirm on the tool's bar."""
    b.wait_for(text="Confirm", cls="SKButton", timeout=8.0)
    b.wait_at_rest(cls="SHRunningToolBar")
    time.sleep(0.5)
    b.tap(b.one(text="Confirm", cls="SKButton"))
    b.wait_gone(text="Confirm", timeout=6.0)


def _waiting(b):
    """The wait is up, naming the clip (the selector's own state: the bench does not read a system
    alert's words)."""
    return "waiting for '%s'" % NAME in picker.files(b, "read")


def _close(b):
    if not picker.files(b, "read").startswith("none"):
        picker.files(b, "cancel")


def test_add_movie_offers_photos_or_files(b):
    b.reset()
    try:
        b.py(SEQUENCER)
        b.wait_for(text="Sequencer", cls="UILabel", timeout=6.0)
        answer = _add(b, "Movie...")
        assert "SEQUENCER_OT_movie_strip_add" in answer and "source choice shown" in answer, answer
        assert picker.files(b, "source:photos") == "photos", "the choice's Photos button"
        b.wait_until(lambda: "photos picker shown" in picker.files(b, "read"), timeout=6.0,
                     what="the system's photo picker")
    finally:
        _close(b)
        b.reset()


def test_add_sound_is_not_offered_photos(b):
    b.reset()
    try:
        b.py(SEQUENCER)
        b.wait_for(text="Sequencer", cls="UILabel", timeout=6.0)
        answer = _add(b, "Sound...")
        assert "source choice" not in answer and "system picker shown" in answer, answer
    finally:
        _close(b)
        b.reset()


def test_a_video_from_photos_becomes_a_strip(b):
    b.reset()
    _forget(b)
    try:
        _clip(b)
        _add(b, "Movie...")
        answer = picker.files(b, "photo:bench_photos/" + NAME)
        assert answer.startswith("photo taken") and answer.endswith("Photos/" + NAME), answer
        b.wait_until(lambda: b.py(STRIPS, window=False), timeout=20.0, what="the movie strip")
        _confirm(b)
        assert b.py(STRIPS) == [["MOVIE", 12, "Photos/" + NAME]], b.py(STRIPS)
        assert _held(b) == [NAME], _held(b)
    finally:
        _close(b)
        _forget(b)
        b.reset()


def test_the_same_big_clip_twice_is_one_file(b):
    """A clip over the size where the two files' ends are compared, not every byte."""
    b.reset()
    _forget(b)
    try:
        _clip(b, pad=9 << 20)
        for count in (1, 2):
            _add(b, "Movie...")
            assert picker.files(b, "photo:bench_photos/" + NAME).endswith("Photos/" + NAME)
            b.wait_until(lambda: len(b.py(STRIPS, window=False)) == count, timeout=20.0,
                         what="strip %d" % count)
            _confirm(b)
        assert _held(b) == [NAME], "the same clip twice left %r" % _held(b)
        # A clip of the same name and size whose end differs is another clip.
        with open(os.path.join(b.docs, "bench_photos", NAME), "r+b") as f:
            f.seek(-8, os.SEEK_END)
            f.write(b"another!")
        _add(b, "Movie...")
        picker.files(b, "photo:bench_photos/" + NAME)
        b.wait_until(lambda: len(b.py(STRIPS, window=False)) == 3, timeout=20.0, what="strip 3")
        _confirm(b)
        assert _held(b) == ["IMG_0500 2.mp4", NAME], _held(b)
    finally:
        _close(b)
        _forget(b)
        b.reset()


def test_a_long_hand_over_shows_its_wait_and_cancel_leaves_nothing(b):
    b.reset()
    _forget(b)
    picker.files(b, "hold:off")
    try:
        _clip(b)
        _add(b, "Movie...")
        assert picker.files(b, "hold:on") == "holding"
        assert picker.files(b, "photowait:bench_photos/" + NAME) == "photo handed over"
        b.wait_until(lambda: _waiting(b), timeout=6.0,
                     what="the wait, with the clip's name")
        assert picker.files(b, "wait:cancel") == "cancelled"
        picker.files(b, "hold:off")
        b.wait_until(lambda: picker.files(b, "read").startswith("none"), timeout=6.0,
                     what="the selector ended")
        time.sleep(1.0)
        assert _held(b) == [], "the cancelled hand-over left %r" % _held(b)
        assert b.py(STRIPS) == [], b.py(STRIPS)
        assert not b.find(text="Confirm"), "a tool runs after the cancel"
        # And let go without Cancel, the same hand-over arrives.
        _add(b, "Movie...")
        picker.files(b, "hold:on")
        picker.files(b, "photowait:bench_photos/" + NAME)
        b.wait_until(lambda: _waiting(b), timeout=6.0,
                     what="the wait again")
        picker.files(b, "hold:off")
        b.wait_until(lambda: b.py(STRIPS, window=False), timeout=20.0, what="the movie strip")
        _confirm(b)
        assert b.py(STRIPS) == [["MOVIE", 12, "Photos/" + NAME]] and _held(b) == [NAME]
        assert not _waiting(b), "the wait stays"
    finally:
        picker.files(b, "hold:off")
        _close(b)
        _forget(b)
        b.reset()


def test_a_copy_under_way_when_cancelled_is_removed(b):
    """Photos handed the clip over and its copy into Documents/Photos is under way when the
    wait's Cancel comes: the copy is finished, then removed; no strip is made."""
    b.reset()
    _forget(b)
    picker.files(b, "holdcopy:off")
    try:
        _clip(b)
        _add(b, "Movie...")
        assert picker.files(b, "holdcopy:on") == "holding the copy"
        assert picker.files(b, "photowait:bench_photos/" + NAME) == "photo handed over"
        b.wait_until(lambda: _waiting(b), timeout=6.0, what="the wait, with the clip's name")
        assert picker.files(b, "wait:cancel") == "cancelled"
        assert picker.files(b, "holdcopy:off") == "copy let go"
        b.wait_until(lambda: picker.files(b, "read").startswith("none"), timeout=6.0,
                     what="the selector ended")
        # (The copy is a clone of a small file: done well within this.)
        time.sleep(1.5)
        assert _held(b) == [], "the copy made in spite of Cancel stays: %r" % _held(b)
        assert b.py(STRIPS) == [], b.py(STRIPS)
        assert not b.find(text="Confirm"), "a tool runs after the cancel"
    finally:
        picker.files(b, "holdcopy:off")
        _close(b)
        _forget(b)
        b.reset()
