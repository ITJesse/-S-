# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-18; the master: "nothing Blender-drawn in Touch") A main editor's toolbar
and asset shelf, full screen: the Editors list offers neither "Blender's Toolbar" nor
"Blender's Asset Shelf", and Blender's own tool region and asset shelf are never shown or drawn.
What they held is native elsewhere: the tool column (the Image Editor's tools and brushes), the
canvas's tool control (the Video Sequencer's and the node editors'), the dock's Tool tab (the
Movie Clip editor's panels).

By touch: the drawer made that editor, the bar's Fill Screen, the Editors list. Each test writes
to the run folder (`main_editor_tools_shelves.txt`) Blender's tools for the editor now (its
toolbar's `tools_from_context`, by group) and which groups a native control on screen names,
and the
asset shelves Blender would show there (their `poll`)."""

import json
import os
import time

import test_channel_search as search
import test_drawer_regions as dr
import test_editors_native_chrome as chrome
import test_main_editor_sidebars as mes
import workspace_steps as steps

FILL, MAIN_BAR, MAIN_EXIT = search.FILL, search.MAIN_BAR, search.MAIN_EXIT
NOTE = "main_editor_tools_shelves.txt"
ALIASES = {"Links Cut": "Cut Links"}

# Blender's toolbar tools for the main editor now, and its asset shelves that poll.
BLENDER = """
from bl_ui.space_toolsystem_common import ToolSelectPanelHelper, ToolDef
w = bpy.context.window_manager.windows[0]
a = max([a for a in w.screen.areas if a.ui_type == %r], key=lambda a: a.width * a.height)
r = next(r for r in a.regions if r.type == 'WINDOW')
tools, shelves = [], []
with bpy.context.temp_override(window=w, area=a, region=r):
    cls = ToolSelectPanelHelper._tool_class_from_space_type(a.type)
    def walk(items):
        for t in items:
            if t is None:
                continue
            if isinstance(t, ToolDef):
                yield t
            elif isinstance(t, tuple):
                yield from walk(t)
            elif callable(t):
                yield from walk(t(bpy.context))
            else:
                yield t
    if cls is not None:
        # (A group, as the toolbar shows it: its tools' labels, the first as the button.)
        for item in cls.tools_from_context(bpy.context):
            group = [t.label for t in walk((item,)) if getattr(t, 'label', None)]
            if group:
                tools.append(group)
    for s in bpy.types.AssetShelf.__subclasses__():
        if getattr(s, 'bl_space_type', None) != a.type:
            continue
        try:
            ok = s.poll(bpy.context) if hasattr(s, 'poll') else True
        except Exception:
            ok = False
        if ok:
            shelves.append(s.__name__)
result = [tools, shelves]
"""


def _record(b, line):
    with open(os.path.join(b.docs, "run", NOTE), "a") as f:
        f.write(json.dumps(line) + "\n")


def _region_drawn(b, space, region):
    return [d for d in b.blender_drawn() if d["area"] == space and d["region"] == region]


def _main_tools_shelves(b, ui_type, setup=None):
    b.reset()
    dr._drawer(b, ui_type)
    code = setup if setup is not None else mes.SETUP.get(ui_type)
    if code:
        b.py(code)
        time.sleep(1.0)
    b.tap(b.wait_for(ident=FILL))
    b.wait_for(ident=MAIN_BAR)
    time.sleep(0.8)
    space = b.py("w = bpy.context.window_manager.windows[0]\n"
                 "result = max([a for a in w.screen.areas if a.ui_type == %r],"
                 " key=lambda a: a.width * a.height).type" % ui_type)
    line = {"editor": ui_type}
    try:
        tools, shelves = b.py(BLENDER % ui_type)
        names = {(v.get("l") or v.get("t") or "") for v in b.views(refresh=True)}
        # (The node canvas's tool control says "Cut Links" for Blender's "Links Cut".)
        names |= {blender for blender, native in ALIASES.items() if native in names}
        # A group is native when a control on screen names one of its tools, or the group's kind
        # ("Select" for Tweak, Select Box, Circle and Lasso, as the canvas's segment says).
        line["tools"] = tools
        line["native_groups"] = [g for g in tools
                                 if any(t in names for t in g) or
                                 any(t.split(" ")[0] in names for t in g)]
        line["left_out_groups"] = [g for g in tools if g not in line["native_groups"]]
        line["shelves"] = shelves
        own = [r.text for r in steps.editors_list(b).get("Blender's Own", [])]
        steps.close_list(b)
        line["rows"] = own
        for region, row in (("TOOLS", "Blender's Toolbar"), ("ASSET_SHELF", "Blender's Asset Shelf")):
            assert row not in own, "the Editors list offers %s: %r" % (row, own)
            assert not chrome._region_shown(b, space, region), "Blender's %s is shown" % region
            assert not _region_drawn(b, space, region), "Blender's %s is drawn" % region
        return line
    finally:
        _record(b, line)
        b.tap(b.wait_for(ident=MAIN_EXIT))
        b.wait_for(ident=search.headers.BAR)


def test_the_image_editors_toolbar_and_shelf_full_screen(b):
    _main_tools_shelves(b, "IMAGE_EDITOR")


def test_the_image_editor_in_paint_mode_full_screen(b):
    _main_tools_shelves(b, "IMAGE_EDITOR", mes.SETUP["IMAGE_EDITOR"] +
                        "_a.spaces.active.ui_mode = 'PAINT'\nresult = 1\n")


def test_the_uv_editors_toolbar_and_shelf_full_screen(b):
    _main_tools_shelves(b, "UV")


def test_the_movie_clip_editors_toolbar_full_screen(b):
    _main_tools_shelves(b, "CLIP_EDITOR")


def test_the_sequencers_toolbar_full_screen(b):
    _main_tools_shelves(b, "SEQUENCE_EDITOR")


def test_the_shader_editors_toolbar_and_shelf_full_screen(b):
    _main_tools_shelves(b, "ShaderNodeTree")


def test_the_geometry_node_editors_toolbar_and_shelf_full_screen(b):
    _main_tools_shelves(b, "GeometryNodeTree")


def test_the_compositors_toolbar_and_shelf_full_screen(b):
    _main_tools_shelves(b, "CompositorNodeTree")


def test_the_texture_node_editors_shelf_full_screen(b):
    _main_tools_shelves(b, "TextureNodeTree")


def test_the_file_browsers_bookmarks_full_screen_are_left_out(b):
    """-=S=- (editors, 12-18) The File Browser full screen: its tool region (the bookmarks:
    System, Favorites, Recent) is Blender-drawn and nothing native stands in for it yet, so it is
    left out of Touch for 1.05, as in the drawer (interface, 12-18); the folder is the native
    header's path. Desktop keeps it."""
    _main_tools_shelves(b, "FILES")
