# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The playback row of the Sequencer's and the Timeline's header at every iPad window width.

Blender's manual (Editors > Timeline > Header, Playback; Video Sequencer > Header): the header
holds the playback buttons (Jump to Start, Jump to Keyframe, Play Reversed, Play, Jump to End),
then the current frame and the Start and End of the range. In Touch each of these is a glass
group; at 18 December the frame group was drawn on top of the playback group at every iPad width
but 1376 (13-inch, landscape), so a finger on Jump to End or Play Reversed met the frame field.
Here: at each width the frame group overlaps neither the playback group nor the Keyframing group,
and a real tap at the center of Jump to End and of Play Reversed does what that button does.

(The Mac's screen holds about 1100 points of height: an upright window is 1080 tall, with the
iPad's width. The header is laid out by width.)"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

WIDTHS = [("13in_landscape", 1376, 1032), ("13in_portrait", 1032, 1080),
          ("11in_landscape", 1194, 834), ("11in_portrait", 834, 1080),
          ("11in_air_landscape", 1180, 820), ("11in_air_portrait", 820, 1080)]
EDITORS = {
    "sequencer": ("a = max([a for a in bpy.context.screen.areas if a.type == 'VIEW_3D'],"
                  " key=lambda a: a.width * a.height)\na.type = 'SEQUENCE_EDITOR'\n"
                  "a.spaces.active.view_type = 'SEQUENCER'\n"
                  "bpy.context.workspace.sequencer_scene = bpy.context.scene\nresult = 0"),
    "timeline": ("a = max([a for a in bpy.context.screen.areas if a.type == 'VIEW_3D'],"
                 " key=lambda a: a.width * a.height)\na.ui_type = 'TIMELINE'\nresult = 0"),
}
PLAYBACK = ("Jump to Start", "Jump Back", "Previous Keyframe", "Play Reversed", "Play",
            "Next Keyframe", "Jump Forward", "Jump to End", "Playback Options")
KEYFRAMING = ("Playback", "Auto Keying", "Keyframing")
FRAMES = ("Current Frame", "Use Preview Range", "Start", "End")
ROW_TOP = 100  # (The editor's header row sits at y 53 in Touch, under the top row at y 10.)

SCENE = "_s = bpy.context.scene\n"
PLAYING = "result = bool(bpy.context.screen.is_animation_playing)"
STOP = ("for _w in bpy.context.window_manager.windows:\n"
        "    for _a in _w.screen.areas:\n"
        "        if _w.screen.is_animation_playing:\n"
        "            with bpy.context.temp_override(window=_w, area=_a):\n"
        "                bpy.ops.screen.animation_cancel(restore_frame=False)\n"
        "            break\nresult = 0")


def _row(b):
    """The header row's buttons by name: their frames (x, y, w, h) in points."""
    row = {}
    for v in b.views(refresh=True):
        if v.text and 40 < v.frame[1] < ROW_TOP and v.frame[2] > 0 and v.frame[3] > 0:
            if v.text in PLAYBACK + KEYFRAMING + FRAMES and v.text not in row:
                row[v.text] = v.frame
    return row


def _row_at_rest(b, timeout=6.0):
    """The row once two reads 0.3 s apart agree (a window just sized lays its header out again)."""
    end = time.time() + timeout
    last = _row(b)
    while True:
        time.sleep(0.3)
        now = _row(b)
        if now == last:
            return now
        if time.time() > end:
            raise AssertionError("the header row did not come to rest: %r" % (now,))
        last = now


def _span(row, names):
    got = [row[n] for n in names if n in row]
    if not got:
        return None
    return (min(f[0] for f in got), max(f[0] + f[2] for f in got))


def _centre(frame):
    return (frame[0] + frame[2] / 2.0, frame[1] + frame[3] / 2.0)


def _check(b, editor, width, height):
    start = b.py(b._OBJC + "result = _sizes()")
    b.reset()
    try:
        b.py(EDITORS[editor])
        b.py(SCENE + "_s.frame_start = 1\n_s.frame_end = 40\n_s.frame_current = 1\nresult = 0")
        b.size_window(width, height)
        time.sleep(1.0)
        b.wait_until(lambda: all(n in _row(b) for n in ("Jump to End", "Play Reversed",
                                                         "Current Frame")),
                     timeout=8.0, what="the %s header's playback and frame buttons" % editor)
        row = _row_at_rest(b)
        frames, playback, keys = _span(row, FRAMES), _span(row, PLAYBACK), _span(row, KEYFRAMING)
        left = sorted([round(v.frame[0]), round(v.frame[2]), v.text] for v in b.views(refresh=False)
                      if v.text and 40 < v.frame[1] < ROW_TOP and v.frame[0] < (playback or (0, 0))[0]
                      and v.cls in ("SKButton", "SKToggleButton"))
        where = "%s at %d wide: left of the playback %r; frames %r, playback %r, keyframing %r" % (
            editor, width, left, frames, playback, keys)
        for other in (playback, keys):
            if other is not None:
                assert frames[0] >= other[1] - 0.5 or frames[1] <= other[0] + 0.5, \
                    "the frame group covers another group: " + where
        # A finger on Jump to End: the frame goes to the range's end.
        b.tap(_centre(row["Jump to End"]), settle=0.6)
        try:
            b.wait_until(lambda: b.py(SCENE + "result = _s.frame_current") == 40, timeout=4.0,
                         what="Jump to End")
        except Exception:
            raise AssertionError("a tap at Jump to End's center did not jump (frame %r): %s" % (
                b.py(SCENE + "result = _s.frame_current"), where))
        # A finger on Play Reversed: playback runs (backwards from the end).
        b.tap(_centre(_row_at_rest(b)["Play Reversed"]), settle=0.6)
        try:
            b.wait_until(lambda: b.py(PLAYING), timeout=4.0, what="Play Reversed")
            assert b.py(SCENE + "result = _s.frame_current") < 40, "playback ran forward: " + where
        except Exception as e:
            raise AssertionError("a tap at Play Reversed's center: %s; %s" % (e, where))
        finally:
            b.py(STOP)
    finally:
        b.py(STOP)
        b.reset()
        b.size_window(int(start[2]), int(start[3]))


def _make(editor, name, width, height):
    def test(b):
        _check(b, editor, width, height)
    test.__name__ = "test_%s_playback_row_at_%s_%d" % (editor, name, width)
    test.__doc__ = "%s header, %d x %d: no group covered; Jump to End and Play Reversed by touch." % (
        editor, width, height)
    return test


for _editor in EDITORS:
    for _name, _w, _h in WIDTHS:
        _t = _make(_editor, _name, _w, _h)
        globals()[_t.__name__] = _t
