# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-16) A part of a popover that opens and closes is there, and opens.

In a popover Blender lays out every child panel, and every `layout.panel()`, as a part that
opens and closes; a part closed at first has no rows in Blender's block. The native popovers
were read from that block and so came short, with nothing to open: the Timeline's Playback
(`TIME_PT_playback`, `space_time.py`) lacked the nine Play In switches of its Editors part, and
its switches for Limit to Frame Range and Subframes were named by their columns' headings,
"Playback" and "Show", with Follow Current Frame last instead of third. By touch, from the
drawer's own header button."""

import time

import test_drawer_regions as dr

PLAY_IN = ("Active Editor", "3D Viewport", "Animation Editors", "Image Editor",
           "Properties and Sidebars", "Movie Clip Editor", "Node Editors", "Video Sequencer",
           "Spreadsheet")
SCREEN = "result = bpy.context.window_manager.windows[0].screen.%s"


def _playback(b):
    b.reset()
    dr._drawer(b, "TIMELINE")
    found = [v for v in b.views() if v.cls == "SKButton" and v.text == "Playback"]
    assert found, "the Timeline's header has no Playback button"
    b.tap(max(found, key=lambda v: v.frame[1]), settle=0.9)
    holds = b.native_popup_contents()
    assert holds and holds[-1]["rows"] > 0, "Playback: no native popover with rows (%r)" % holds
    return [v for v in b.views(refresh=False) if v.cls in b.POPUP_CLASSES][-1]


def _all(b, popover, cls=None):
    return [v for v in b.find(inside=popover, shown=False, cls=cls) if v.text]


def test_playbacks_editors_part_opens_with_its_nine_play_in_switches(b):
    popover = _playback(b)
    try:
        header = b.scroll_to(popover, text="Editors")
        assert header is not None, "Playback has no Editors part (it shows %r)" % sorted(
            {v.text for v in _all(b, popover)})
        shown = {v.text for v in _all(b, popover, "SKSwitch")}
        open_at_first = sorted(shown & set(PLAY_IN))
        assert not open_at_first, \
            "Editors is closed at first in Blender; open here with %r" % open_at_first
        b.tap(header, settle=0.8)
        names = {v.text for v in _all(b, popover, "SKSwitch")}
        missing = [n for n in PLAY_IN if n not in names]
        assert not missing, "Editors, opened, lacks %r (switches: %r)" % (missing, sorted(names))
        # A switch reaches Blender.
        before = b.py(SCREEN % "use_play_image_editors", window=False)
        switch = b.scroll_to(popover, text="Image Editor", cls="SKSwitch")
        b.tap(switch, settle=0.6)
        b.wait_until(lambda: b.py(SCREEN % "use_play_image_editors", window=False) != before,
                     what="Image Editor's Play In switch to reach Blender")
        b.tap(b.scroll_to(popover, text="Image Editor", cls="SKSwitch"), settle=0.6)
    finally:
        b.tap((40, 200))


def test_playbacks_switches_keep_their_own_names_and_blenders_order(b):
    popover = _playback(b)
    try:
        names = [v.text for v in _all(b, popover, "SKSwitch")]
        for name in ("Limit to Frame Range", "Follow Current Frame", "Subframes"):
            assert name in names, "Playback has no %r switch (switches: %r)" % (name, names)
        assert "Playback" not in names and "Show" not in names, \
            "a switch is named by its column's heading: %r" % names
        place = {v.text: v.frame[1] for v in _all(b, popover)}
        assert place["Limit to Frame Range"] < place["Follow Current Frame"] < place["Subframes"], \
            "Follow Current Frame is not where Blender has it: %r" % sorted(
                place.items(), key=lambda kv: kv[1])
    finally:
        b.tap((40, 200))


CONTENTS = ("Object Data", "Vertex Groups", "Shape Keys", "Animation Data", "Constraints",
            "Modifiers", "Bone Collections", "Grease Pencil Effects", "Pose Bones", "Materials")
# (`OUTLINER_PT_options_object_data`, `space_outliner.py`: a child panel of the filter's Filter
# panel, closed at first, its header the Object Contents check box.)
SPACE = ("result = [a for a in bpy.context.window_manager.windows[0].screen.areas "
         "if a.type == 'OUTLINER'][0].spaces.active.%s")


def test_object_contents_opens_with_its_filters(b):
    b.reset()
    b.tap(b.one(text="Outliner", cls="SKToggleButton"))  # (The dock's scene list.)
    b.wait_for(text="Cube", cls="SHOutlinerRowView")
    found = b.find(ident="SHARiTOutlinerFilter")
    assert found, "the scene list has no Filter button"
    b.tap(found[0], settle=0.9)
    try:
        holds = b.native_popup_contents()
        assert holds and holds[-1]["rows"] > 0, "Filter: no native popover with rows (%r)" % holds
        popover = [v for v in b.views(refresh=False) if v.cls in b.POPUP_CLASSES][-1]
        header = b.scroll_to(popover, text="Object Contents")
        assert header is not None, "the Filter popover has no Object Contents part"
        names = {v.text for v in _all(b, popover, "SKSwitch")}
        if not set(CONTENTS[1:]) & names:
            b.tap(header, settle=0.8)  # (Closed at first, as Blender's.)
            names = {v.text for v in _all(b, popover, "SKSwitch")}
        missing = [n for n in CONTENTS[1:] if n not in names]
        assert not missing, "Object Contents, opened, lacks %r (switches: %r)" % (
            missing, sorted(names))
        before = b.py(SPACE % "use_filter_object_shape_keys", window=False)
        b.tap(b.scroll_to(popover, text="Shape Keys", cls="SKSwitch"), settle=0.6)
        b.wait_until(lambda: b.py(SPACE % "use_filter_object_shape_keys", window=False) != before,
                     what="the Shape Keys filter to reach Blender")
        b.tap(b.scroll_to(popover, text="Shape Keys", cls="SKSwitch"), settle=0.6)
    finally:
        b.tap((40, 200))
