# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (usd, 12-16, GitHub issue 12) A movie from a folder into the Video Sequencer, by touch.

Blender's manual (Video Editing > Edit > Montage > Strips > Movie; Sequencer > Add > Movie): the
file browser asks for the movie, the strip arrives under the pointer for placing, and a click
confirms its place. Issue 12: "I can't import video files ... I can't navigate to any folder".
In Touch: the editor's Menus button, Add, "Movie...", the iPad's own file picker, the movie
picked from a folder; the strip arrives with Blender's placing tool running, Confirm on its bar
places it; Play plays the sequence.

The movie is rendered by script (12 frames, 64 x 64, the file's default MP4); every step from the
menu to Play is by touch (the "Photos or Files" question is answered by the bench's step, as in
`test_photos_source.py`: a system alert). Not looked at here: the movie's picture in the preview (this layout has
the timeline only), sound, and a file that comes from a provider (iCloud Drive)."""

import os
import time

import test_one_import as one
import test_render_save as render_save
import test_usd as usd

picker = usd.picker
ROW = usd.MENU_ROW

SEQUENCER = ("a = max([a for a in bpy.context.screen.areas if a.type == 'VIEW_3D'],"
             " key=lambda a: a.width * a.height)\na.type = 'SEQUENCE_EDITOR'\n"
             "a.spaces.active.view_type = 'SEQUENCER'\n"
             "bpy.context.workspace.sequencer_scene = bpy.context.scene\nresult = 0")
WIN = "_w = bpy.context.window_manager.windows[0]\n"
STRIPS = (WIN + "ed = _w.workspace.sequencer_scene.sequence_editor\n"
          "result = [[s.name, s.type, s.frame_final_duration, s.elements[0].orig_width] "
          "for s in ed.strips] if ed else []")
FRAME = WIN + "result = _w.workspace.sequencer_scene.frame_current"
PLAYING = WIN + "result = _w.screen.is_animation_playing"


def _rows(b, has):
    b.wait_until(lambda: [r for r in b.find(cls=ROW) if r.text == has], timeout=4.0,
                 what="the menu's %r row" % has)
    b.wait_at_rest(cls=ROW)
    return [r for r in b.find(cls=ROW) if r.text == has][0]


def test_a_movie_from_a_folder_becomes_a_strip_and_plays(b):
    b.reset()
    folder = os.path.join(usd._mac_dir(b), one.FOLDER)
    os.makedirs(folder, exist_ok=True)
    try:
        b.py(render_save.SCENE)
        b.py("_r = bpy.context.scene.render\n_r.image_settings.media_type = 'VIDEO'\n"
             "bpy.context.scene.frame_end = 12\n_r.filepath = %r\n"
             "bpy.ops.render.render(animation=True)\nresult = 0" % (folder + "/seqclip_"),
             timeout=120.0)
        clips = [n for n in os.listdir(folder) if n.startswith("seqclip_")]
        assert len(clips) == 1 and clips[0].endswith(".mp4"), clips
        b.py(SEQUENCER)
        b.wait_for(text="Sequencer", cls="UILabel", timeout=6.0)
        assert b.py(STRIPS) == []

        # The editor's own menus: the button beside its name.
        name = b.one(text="Sequencer", cls="UILabel")
        menus = [v for v in b.find(text="Menus", cls="SKButton")
                 if abs(v.center[1] - name.center[1]) < 12]
        assert menus, "the Sequencer has no Menus button beside its name"
        b.tap(menus[0])
        b.tap(_rows(b, "Add"))
        b.tap(_rows(b, "Movie..."))
        selector = picker.wait_selector(b, "open files")
        assert "SEQUENCER_OT_movie_strip_add" in selector, selector
        assert " mp4 " in selector and " mov " in selector, selector
        # (-=S=- usd, 12-16: a movie can come from Photos too, `test_photos_video.py`: "Photos" or
        # "Files" is asked first. Files here.)
        assert "source choice shown" in selector, selector
        assert picker.files(b, "source:files") == "files", "the choice's Files button"

        def files_picker():
            answer = picker.files(b, "read")
            return "system picker shown" in answer and "source choice" not in answer
        b.wait_until(files_picker, timeout=6.0, what="the iPad's file picker after Files")
        assert picker.files(b, "pick:usd_bench/%s/%s" % (one.FOLDER, clips[0])).startswith("picked")

        # The strip arrives, held by Blender's placing tool: Confirm on the tool's bar places it.
        b.wait_until(lambda: b.py(STRIPS, window=False), timeout=20.0, what="the movie strip")
        b.wait_for(text="Confirm", cls="SKButton", timeout=6.0)
        b.wait_at_rest(cls="SHRunningToolBar")  # (The bar slides in.)
        time.sleep(0.5)
        b.tap(b.one(text="Confirm", cls="SKButton"))
        b.wait_gone(text="Confirm", timeout=6.0)
        assert b.py(STRIPS) == [[clips[0], "MOVIE", 12, 64]], b.py(STRIPS)

        # Play, by the header's button: the frame moves.
        b.py("bpy.context.workspace.sequencer_scene.frame_current = 1\nresult = 0")
        b.tap(b.wait_for(text="Play", cls="SKButton", timeout=6.0))
        b.wait_until(lambda: b.py(PLAYING, window=False), timeout=4.0, what="playing")
        first = b.py(FRAME, window=False)
        b.wait_until(lambda: b.py(FRAME, window=False) != first, timeout=4.0,
                     what="the frame moving while it plays")
    finally:
        b.py("bpy.ops.screen.animation_cancel(restore_frame=False) "
             "if bpy.context.screen.is_animation_playing else None\nresult = 0")
        usd._selector_closed(b)
        for n in os.listdir(folder):
            if n.startswith("seqclip_"):
                os.remove(os.path.join(folder, n))
        b.reset()
