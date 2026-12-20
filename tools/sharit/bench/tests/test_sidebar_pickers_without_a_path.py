# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-15, plan stage 3) Sidebar panels whose data-block picker had no name.

A picker row is named by its data-block and the RNA path from it. Two kinds had none, and their
panels were left out of the native sidebar ("Not shown here yet"):

- An Action picker (`template_action`) on a data-block with no animation data yet: Blender gives
  the picker a typed pointer with no data. Now named `animation_data.action` and found the same
  way at each use; choosing an Action makes the animation data, as in Blender.
- A picker inside another data-block's own data (a material's node tree's annotation): named from
  the material, through `node_tree`.

Blender's panels: Movie Clip Editor > Footage > Animation (`CLIP_PT_animation`), Node Editor >
Group > Animation (`NODE_PT_node_tree_animation`), both
`anim.draw_action_and_slot_selector_for_id`; Node Editor > View > Annotations
(`NODE_PT_annotation`: `template_ID(owner, "annotation")`)."""

import time

import test_area_sidebar as tas
import test_canvas_touches_clip as tcc
import test_drawer_regions as dr
import test_sidebar_settings_without_a_path as wp


def _opened(b, side, header):
    """A panel's header scrolled into reach (it may be below the popover's edge), and tapped when
    the panel is closed (Blender starts some closed)."""
    b.wait_for(text=header, cls="SKSectionHeader", inside=side, shown=False)
    scroller = (b.find(cls="SKScrollView", inside=side) or [side])[0]
    b.scroll_to(scroller, text=header, cls="SKSectionHeader", inside=side)
    time.sleep(0.5)
    view = b.one(text=header, cls="SKSectionHeader", inside=side)
    if view.get("v") != "Expanded":
        b.tap(view)
        time.sleep(0.5)


def _picked(b, side, name, read):
    """The picker's field tapped, `name` chosen from its list, read back from Blender."""
    b.wait_for(cls="SKSearchField", inside=side, shown=False)
    scroller = (b.find(cls="SKScrollView", inside=side) or [side])[0]
    field = b.scroll_to(scroller, cls="SKSearchField", inside=side)
    b.tap(field)
    b.wait_for(cls="SKSearchList", timeout=4.0)
    time.sleep(0.2)
    rows = [r for r in b.find(cls="SKOverlayRowCell") if r.reachable and r.text == name]
    assert rows, "%r is not offered: %r (field %r)" % (
        name, [(r.text, r.reachable) for r in b.find(cls="SKOverlayRowCell")], field.text)
    b.tap(rows[0])
    b.wait_until(lambda: b.py(read) == name, timeout=5.0,
                 what="%r picked (it is %r)" % (name, b.py(read)))


def test_a_clip_with_no_animation_takes_a_picked_action(b):
    b.reset()
    dr._drawer(b, "CLIP_EDITOR")
    b.py(tcc.CLIP + "\n" + wp.AREA % "CLIP_EDITOR" +
         "_a.spaces.active.clip = bpy.data.movieclips[0]\n"
         "bpy.data.actions.new('Bench Act')\n_a.tag_redraw()\nresult = 1")
    assert b.py("result = bpy.data.movieclips[0].animation_data is None")
    time.sleep(0.8)
    side = tas._open(b, "Footage")
    _opened(b, side, "Animation")
    _picked(b, side, "Bench Act",
            "_d = bpy.data.movieclips[0].animation_data\n"
            "result = _d.action.name if _d and _d.action else None\n")


def test_a_geometry_node_group_with_no_animation_takes_a_picked_action(b):
    b.reset()
    b.py("m = bpy.context.object.modifiers.new('GN', 'NODES')\n"
         "t = bpy.data.node_groups.new('G', 'GeometryNodeTree')\n"
         "t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')\n"
         "m.node_group = t\nbpy.data.actions.new('Bench Act')\nresult = 1")
    dr._drawer(b, "GeometryNodeTree")
    time.sleep(0.8)
    assert b.py("result = bpy.data.node_groups['G'].animation_data is None")
    side = tas._open(b, "Group")
    _opened(b, side, "Animation")
    _picked(b, side, "Bench Act",
            "_d = bpy.data.node_groups['G'].animation_data\n"
            "result = _d.action.name if _d and _d.action else None\n")


def test_a_materials_node_tree_takes_a_picked_annotation(b):
    b.reset()
    dr._drawer(b, "ShaderNodeTree")
    time.sleep(0.8)
    # An annotation data-block the picker's poll accepts is one made by Blender's New
    # (`gpencil.annotation_add` marks it as annotations; `bpy.data.annotations.new` does not):
    # made that way, named, then taken off the node tree again.
    b.py(wp.AREA % "ShaderNodeTree" +
         "with bpy.context.temp_override(area=_a, region=_a.regions[-1]):\n"
         "    bpy.ops.gpencil.annotation_add()\n"
         "_t = bpy.data.objects['Cube'].active_material.node_tree\n"
         "_t.annotation.name = 'Bench Notes'\n_t.annotation.use_fake_user = True\n"
         "_t.annotation = None\n_a.tag_redraw()\nresult = 1")
    assert b.py("result = [a.name for a in bpy.data.annotations]") == ["Bench Notes"]
    time.sleep(0.5)
    side = tas._open(b, "View")
    _opened(b, side, "Annotations")
    _picked(b, side, "Bench Notes",
            "_n = bpy.data.objects['Cube'].active_material.node_tree.annotation\n"
            "result = _n.name if _n else None\n")
