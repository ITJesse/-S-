# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-14, plan stage 3) Sidebar panels about data Blender gives no path to.

A sidebar panel's setting is named by its data-block and the RNA path from it. Some have none: a
keyframe, a driver, an editor's scopes and a clip's proxy have no RNA path, and a material's node
tree is the material's own (not a data-block by name). Their panels were left out of the native
sidebar ("Not shown here yet"). Now they are named from what the editor's panel is about (the
active node, the active F-Curve and its active keyframe, the editor's space, or the way down from
the data-block) and found again by that name at each use.

Blender's panels: Graph Editor > F-Curve > Active Keyframe (`graph_panel_key_properties`,
`graph_buttons.cc`: Interpolation, Frame, Value); Node Editor > Node > Properties
(`NODE_PT_active_node_properties`: the active node's settings and unlinked inputs); Image Editor >
Scopes > Samples (`IMAGE_PT_scope_sample`: Full Sample, Accuracy); Movie Clip Editor > Footage >
Proxy (`CLIP_PT_proxy`, with Proxy on: Quality)."""

import time

import test_area_sidebar as tas
import test_canvas_touches_clip as tcc
import test_drawer_regions as dr

AREA = "_a = [a for a in bpy.context.screen.areas if a.ui_type == %r][0]\n"


def _opened(b, side, header):
    """A panel Blender starts closed: a tap on its header opens it."""
    b.tap(b.wait_for(text=header, cls="SKSectionHeader", inside=side, shown=False))
    time.sleep(0.5)


def _typed(b, side, label, value, read):
    b.wait_for(text=label, cls="SKNumberField", inside=side, shown=False)
    # (A row below the popover's edge: scrolled into reach, as a person does.)
    scroller = (b.find(cls="SKScrollView", inside=side) or [side])[0]
    field = b.scroll_to(scroller, text=label, cls="SKNumberField", inside=side)
    b.type_number(field, str(value))
    b.wait_until(lambda: abs(b.py(read) - value) < 1e-4, timeout=5.0,
                 what="%s typed as %r (it is %r)" % (label, value, b.py(read)))


def test_the_graph_editors_active_keyframe_takes_a_typed_value(b):
    b.reset()
    b.py("_o = bpy.data.objects['Cube']\n_o.keyframe_insert('location', frame=1)\n"
         "_o.location.x = 2\n_o.keyframe_insert('location', frame=20)\nresult = 1")
    dr._drawer(b, "FCURVES")
    time.sleep(0.8)
    side = tas._open(b, "F-Curve")
    b.wait_for(text="Active Keyframe", cls="SKSectionHeader", inside=side, shown=False)
    values = ("from bpy_extras import anim_utils\n_ad = bpy.data.objects['Cube'].animation_data\n"
              "_cb = anim_utils.action_get_channelbag_for_slot(_ad.action, _ad.action_slot)\n"
              "result = max(k.co[1] for f in _cb.fcurves for k in f.keyframe_points)\n")
    _typed(b, side, "Value", 7.5, values)


def test_a_materials_node_takes_a_typed_input(b):
    b.reset()
    dr._drawer(b, "ShaderNodeTree")
    time.sleep(0.8)
    node = ("_n = bpy.data.objects['Cube'].active_material.node_tree.nodes.active\n")
    assert b.py(node + "result = _n.bl_idname") == "ShaderNodeBsdfPrincipled"
    side = tas._open(b, "Node")
    _typed(b, side, "Roughness", 0.25, node + "result = _n.inputs['Roughness'].default_value\n")


def test_the_image_editors_scope_samples_take_a_typed_accuracy(b):
    b.reset()
    dr._drawer(b, "IMAGE_EDITOR")
    b.py(AREA % "IMAGE_EDITOR" + "_a.spaces.active.image = bpy.data.images.new('P', 64, 64)\n"
         "_a.spaces.active.scopes.use_full_resolution = False\n_a.tag_redraw()\nresult = 1")
    time.sleep(0.8)
    side = tas._open(b, "Scopes")
    _opened(b, side, "Samples")
    _typed(b, side, "Accuracy", 55.0,
           AREA % "IMAGE_EDITOR" + "result = _a.spaces.active.scopes.accuracy\n")


def test_a_clips_proxy_takes_a_typed_quality(b):
    b.reset()
    dr._drawer(b, "CLIP_EDITOR")
    b.py(tcc.CLIP + "\n" + AREA % "CLIP_EDITOR" +
         "_a.spaces.active.clip = bpy.data.movieclips[0]\n"
         "bpy.data.movieclips[0].use_proxy = True\n_a.tag_redraw()\nresult = 1")
    time.sleep(0.8)
    side = tas._open(b, "Footage")
    _opened(b, side, "Proxy")
    _typed(b, side, "Quality", 77, "result = bpy.data.movieclips[0].proxy.quality\n")
