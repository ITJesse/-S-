# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-12) Any editor's sidebar category, natively, read in that editor.

The set `sharit_area_sidebar:<category>` reads a sidebar category (Blender's N panel tabs) in the
host's own editor, as the 3D view's native sidebar reads the main view's: a panel the layout
reader doesn't read whole yet is left out (12-16; it was named "Not shown here yet"), not drawn.
Editors' drawer bar button opens it for the drawer's editor (not in this patch: a bench request
opens the same popover from the drawer bar here; everything after it is touches).

The UV Editor's Tool category is Blender's Active Tool panel (`IMAGE_PT_active_tool`,
`ToolActivePanelHelper`): for Circle Select (`_defs_image_uv_select.circle`,
`space_toolsystem_toolbar.py`) its mode and Radius, properties of `uv.select_circle` as the Image
Editor's tool keeps them (`tool.operator_properties("uv.select_circle")`), not the 3D view's."""

import time

import test_drawer_regions as dr
import test_puck_stick as ps

IMAGE_AREA = "_a = [a for a in bpy.context.screen.areas if a.type == 'IMAGE_EDITOR'][0]\n"
UV_RADIUS = ("result = bpy.context.workspace.tools.from_space_image_mode('UV')"
             ".operator_properties('uv.select_circle').radius\n")


def _open(b, category):
    assert ps._request(b, "area_sidebar:" + category) == "shown"
    return b.wait_for(ident="area-sidebar", timeout=5.0)


def test_the_uv_editors_tool_category_types_the_uv_tools_radius(b):
    b.reset()
    b.py("bpy.context.view_layer.objects.active = bpy.data.objects['Cube']\n"
         "bpy.ops.object.mode_set(mode='EDIT')\nresult = 1")
    dr._drawer(b, "UV")
    b.py(IMAGE_AREA +
         "_r = [r for r in _a.regions if r.type == 'WINDOW'][0]\n"
         "with bpy.context.temp_override(area=_a, region=_r):\n"
         "    bpy.ops.wm.tool_set_by_id(name='builtin.select_circle', space_type='IMAGE_EDITOR')\n"
         "result = 1")
    time.sleep(0.6)
    side = _open(b, "Tool")
    radius = b.wait_for(text="Radius", cls="SKNumberField", inside=side, shown=False)
    before = b.py(UV_RADIUS)
    target = 37 if before != 37 else 41
    b.type_number(radius, str(target))
    b.wait_until(lambda: b.py(UV_RADIUS) == target, timeout=5.0,
                 what="the UV tool's radius %d (it is %r)" % (target, b.py(UV_RADIUS)))


def test_the_graph_editors_modifiers_category_opens_with_its_list_named(b):
    """Blender's Graph Editor sidebar has one modifier panel per F-Curve modifier (instanced
    panels, drawn with their modifier): read bare they crashed the app. They're left out, as
    Blender's `panel_add_check` leaves them out. -=S=- (interface, 12-16: the user's rule of
    12-14) The Modifiers panel itself is not read whole yet (its Add Modifier menu): left out of
    Touch, not named "Not shown here yet" as before; the category opens with nothing of it."""
    b.reset()
    b.py("from bpy_extras import anim_utils\n_o = bpy.data.objects['Cube']\n"
         "_o.keyframe_insert('location', frame=1)\n_o.location.x = 2\n"
         "_o.keyframe_insert('location', frame=20)\n"
         "_ad = _o.animation_data\n"
         "_cb = anim_utils.action_get_channelbag_for_slot(_ad.action, _ad.action_slot)\n"
         "_cb.fcurves[0].modifiers.new('NOISE')\nresult = 1")
    dr._drawer(b, "FCURVES")
    time.sleep(0.6)
    side = _open(b, "Modifiers")
    time.sleep(0.8)
    texts = [v.text for v in b.find(inside=side, shown=False) if v.text]
    assert "Not shown here yet" not in texts and "Add Modifier" not in texts, texts
    assert b.py("result = bpy.context.object.name") == "Cube"


def test_several_categories_show_in_their_order_in_one_set(b):
    """`sharit_area_sidebar:Tool,View`: the UV Editor's Tool category, then its View category, in
    one set (editors' dock Tool tab for a main Image Editor, as Blender's sidebar tabs): the active
    tool's Radius and the View tab's Display panel (`IMAGE_PT_view_display`) both natively, Tool's
    above View's."""
    b.reset()
    b.py("bpy.context.view_layer.objects.active = bpy.data.objects['Cube']\n"
         "bpy.ops.object.mode_set(mode='EDIT')\nresult = 1")
    dr._drawer(b, "UV")
    b.py(IMAGE_AREA +
         "_r = [r for r in _a.regions if r.type == 'WINDOW'][0]\n"
         "with bpy.context.temp_override(area=_a, region=_r):\n"
         "    bpy.ops.wm.tool_set_by_id(name='builtin.select_circle', space_type='IMAGE_EDITOR')\n"
         "result = 1")
    time.sleep(0.6)
    side = _open(b, "Tool,View")
    radius = b.wait_for(text="Radius", cls="SKNumberField", inside=side, shown=False)
    display = b.wait_for(text="Display", cls="SKSectionHeader", inside=side, shown=False)
    assert radius.frame[1] < display.frame[1], "Tool's rows are not above View's"
