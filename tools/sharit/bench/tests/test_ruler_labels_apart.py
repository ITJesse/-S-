# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-18; the master, after usd's picture of a 12-frame clip) A time ruler's
labels stand apart in Touch at every zoom.

Blender spaces the labels of a time ruler by a label's width plus 6 pixels
(`view2d_draw.cc`, `get_label_width`). At Touch's interface scale 6 pixels is next to nothing, so
where a frame was just wider than its label, a label stood on every frame and they ran into one
another ("00:00+0200:00+03"). In Touch the padding grows with the scale; Desktop keeps Blender's.

Judged from the app's picture: the Sequencer full screen, its strip framed so a frame is just
wider than a label, timecodes on; the ruler's light pixels split where a gap is wide; no run of
them is wider than one label and a half (two labels run together would be)."""

import time

import test_drawer_headers_anim as anim
import test_inset_editor_gutters as gutters

SETUP = ("import bpy\n_s = bpy.context.scene\n_s.frame_start = 1\n_s.frame_end = %(frames)d\n"
         "_s.frame_current = -100\n"
         "_e = _s.sequence_editor_create()\n"
         "for _x in list(_e.strips):\n    _e.strips.remove(_x)\n"
         "_e.strips.new_effect(name='C', type='COLOR', channel=7, frame_start=1, length=%(frames)d)\n"
         "w = bpy.context.window_manager.windows[0]\nw.workspace.sequencer_scene = _s\n"
         "a = max((x for x in w.screen.areas if x.type == 'SEQUENCE_EDITOR'), key=lambda x: x.width * x.height)\n"
         "a.spaces.active.show_seconds = True\n"
         "r = [g for g in a.regions if g.type == 'WINDOW'][0]\n"
         "with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r):\n"
         "    bpy.ops.sequencer.view_all()\n"
         "a.tag_redraw()\n"
         "result = [r.x, r.y, r.width, r.height, w.height, bpy.context.preferences.system.ui_scale,\n"
         "          r.width / (r.view2d.region_to_view(r.width, 0)[0] - r.view2d.region_to_view(0, 0)[0])]")


def _runs(columns, gap):
    """The x ranges of light pixels, split where `gap` or more columns hold none."""
    runs, start, last = [], None, None
    for x in columns:
        if start is None:
            start = last = x
        elif x - last >= gap:
            runs.append((start, last))
            start = x
        last = x
    if start is not None:
        runs.append((start, last))
    return runs


def _ruler(b, frames):
    rx, ry, rw, rh, wh, scale, per_frame = b.py(SETUP % {"frames": frames}, window=False)
    time.sleep(1.0)
    width, height, px = gutters._pixels(b.shot("ruler_labels"))
    # The ruler: the region's near-black band at its top (in Touch below the native rows over it):
    # the rows whose pixels across the region are nearly all dark.
    xs = range(rx + 20, rx + rw - 20, 16)
    top = max(0, height - (ry + rh))
    dark = [y for y in range(top, min(height, top + int(400 * scale / 2.5)))
            if sum(1 for x in xs if max(px(x, y)) < 24) > 0.8 * len(xs)]
    assert dark, "no ruler band found"
    first = dark[0]
    band = [y for y in dark if y - first < int(40 * scale)]
    band = range(band[0], band[-1] + 1)
    light = sorted({x for x in range(rx + 4, rx + rw - 4) for y in band
                    if min(px(x, y)) > 120})
    return scale, per_frame, light


def test_the_rulers_labels_stand_apart_when_a_frame_is_just_wider_than_a_label(b):
    b.reset()
    try:
        anim._layout_with(b, "Video Sequencer", "SEQUENCE_EDITOR")
        b.tap(b.one(text="Fill Screen", cls="SKButton"))
        time.sleep(1.0)
        # (From a frame far wider than a label to one narrower: on the way, a frame is just wider
        # than a label, where the labels stood on every frame and touched.)
        seen = []
        for frames in range(10, 26):
            scale, per_frame, light = _ruler(b, frames)
            assert light, "%d frames: no label on the ruler" % frames
            # (Inside a label the gaps are a letter's; between two labels, at least the padding.)
            runs = _runs(light, max(3, int(3 * scale)))
            widths = sorted(e - s for s, e in runs if e - s > 10 * scale)
            label = widths[len(widths) // 2]  # (A label's width: the middle one; the ends are cut.)
            gaps = [b2[0] - a[1] for a, b2 in zip(runs, runs[1:])]
            seen.append((frames, round(per_frame), label, min(gaps) if gaps else None, len(runs)))
            merged = [(s, e) for s, e in runs if e - s > 1.5 * label]
            assert not merged, ("%d frames (%.0f px a frame, scale %.2f): labels run together at "
                                "%r (one label is %d px); so far %r" % (
                                    frames, per_frame, scale, merged, label, seen))
        print("ruler: (frames, px a frame, label px, smallest gap, runs) %r" % (seen,))
    finally:
        b.reset()
