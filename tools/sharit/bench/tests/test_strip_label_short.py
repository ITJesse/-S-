# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (usd, 12-16) A strip's label does not show the app container's path.

Blender's manual (Sequencer > Overlays > Source): a strip's text shows its name and its source,
for a movie the file's path. On an iPad a file in the app's own folder has a path that begins
with the app's container ("/var/mobile/Containers/Data/Application/<a long number>/Documents/
..."): it says nothing to a person and pushes the file's name out of the strip. The label shows
such a path from the folder inside the app's own on ("Photos/IMG_0500.mp4"): the Files app
names that place by the app's name and never says "Documents". Any other path is as Blender shows it, and the path the strip
stores is not changed.

Blender draws the label itself (no view holds its words), so the test reads the label's path
from the function the drawing calls (`label:<path>`; "~" is the app's home), and that a strip's
stored path stays whole."""

import test_photos_video as video

picker = video.picker


def test_a_path_in_the_apps_folder_is_shown_from_its_folder_there(b):
    b.reset()
    assert picker.files(b, "label:~/Documents/Photos/IMG_0500.mp4") == "Photos/IMG_0500.mp4"
    assert picker.files(b, "label:/private~/Documents/a b/c.mov") == "a b/c.mov"
    # Not the app's folder: as it is.
    for path in ("//Photos/IMG_0500.mp4", "/Volumes/Drive/clip.mov", "~/Library/x.mov",
                 "~/DocumentsOther/x.mov", "/elsewhere/Documents/x.mov"):
        shown = picker.files(b, "label:" + path)
        assert shown.endswith(path.lstrip("~")) and shown.startswith("/"), (path, shown)


def test_the_strips_own_path_is_not_changed(b):
    b.reset()
    video._forget(b)
    try:
        video._clip(b)
        video._add(b, "Movie...")
        picker.files(b, "photo:bench_photos/" + video.NAME)
        b.wait_until(lambda: b.py(video.STRIPS, window=False), timeout=20.0, what="the movie strip")
        video._confirm(b)
        stored = b.py(video.WIN + "import os\n"
                      "s = _w.workspace.sequencer_scene.sequence_editor.strips[0]\n"
                      "result = [s.filepath, os.path.exists(bpy.path.abspath(s.filepath)),\n"
                      "          os.path.expanduser('~/Documents/Photos/%s')]" % video.NAME)
        assert stored[1] and stored[0] == stored[2], stored
        assert picker.files(b, "label:" + stored[0]) == "Photos/" + video.NAME
    finally:
        video._close(b)
        video._forget(b)
        b.reset()
