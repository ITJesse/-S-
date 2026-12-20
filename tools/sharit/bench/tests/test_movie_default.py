# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (usd, 12-15, GitHub issue 6) A new file's movie is an MP4.

Blender's manual (Output Properties > Output > Media Type: Video; Encoding > Container). A scene
that never chose a container got Matroska with H.264 when its media type became Video, a file
that Photos, Files' preview and AirDrop do not take. On the iPad it gets MPEG-4 with H.264. A file
that stores a container keeps it: one saved with Matroska still renders an .mkv.

The media type is set by script (the Output panel's own controls are the editors' tests); the
render and Save to Photos are by touch: Touch's Render button and its rows."""

import os
import shutil

import test_render_save as render_save
import test_save_to_photos as photos

CHOSEN = ("_f = bpy.context.scene.render.ffmpeg\nresult = [_f.format, _f.codec]")


def test_a_new_files_movie_is_an_mp4_that_photos_takes(b):
    b.reset()
    photos._stub(b, "authorized")
    try:
        b.py(render_save.SCENE)
        # Nothing chooses a container or a codec: only the media type becomes Video.
        answer = photos._movie_then_save(b, "")
        assert b.py(CHOSEN, window=False) == ["MPEG4", "H264"], b.py(CHOSEN, window=False)
        assert answer[0] == "video" and answer[1].endswith(".mp4"), answer
    finally:
        photos._unstub(b)
        render_save._forget_renders(b)
        b.reset()


def test_a_file_that_stores_matroska_still_renders_an_mkv(b):
    b.reset()
    folder = os.path.join(b.docs, "render_bench", "stored_mkv")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    blend = os.path.join(folder, "stored.blend")
    try:
        b.py(render_save.SCENE)
        # A file as Blender on a desktop saves it: Video, Matroska chosen, and saved.
        b.py("_r = bpy.context.scene.render\n_r.image_settings.media_type = 'VIDEO'\n"
             "_r.ffmpeg.format = 'MKV'\n_r.filepath = %r\n"
             "bpy.ops.wm.save_as_mainfile(filepath=%r)\nresult = 0" % (folder + "/m_", blend),
             timeout=30.0)
        b.reset()
        assert b.py(CHOSEN, window=False)[0] != "MKV", "the new file is not new"
        b.py("bpy.ops.wm.open_mainfile(filepath=%r)\nresult = None" % blend, timeout=60.0,
             window=False)
        assert b.py(CHOSEN, window=False) == ["MKV", "H264"], b.py(CHOSEN, window=False)
        render_save._render(b, "Render Animation")
        movies = sorted(n for n in os.listdir(folder) if n.startswith("m_"))
        assert len(movies) == 1 and movies[0].endswith(".mkv"), movies
        assert os.path.getsize(os.path.join(folder, movies[0])) > 0
        assert b.py(CHOSEN, window=False) == ["MKV", "H264"], "the stored container was changed"
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        b.reset()
