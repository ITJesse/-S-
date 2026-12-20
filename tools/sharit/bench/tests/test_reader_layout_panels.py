# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-11) The layout reader and a panel with a part that opens and closes.

Since Blender 4.1 a panel may lay out a part of its own that opens and closes with
`layout.panel(idname)` (Blender's layout panels, `Layout::panel`, `interface_layout.cc`): the
part's open state is kept in the panel the layout is drawn for. The layout reader drew panels into
a block with no panel, and Blender's code took the missing panel's state: the app crashed (seen on
the Node Editor's sidebar, Node > Properties, whose node inputs are such parts; an add-on panel in
the 3D view's sidebar or the dock does the same). Now the reader draws into a panel of its own.
-=S=- (interface, 12-12) and reads the part too: the part's open state is that panel's own
(`LayoutPanelState`, nobody's data), so the reader opens every part and draws again; the part's
header is a label and its rows follow, natively."""

PANEL = '''
import bpy

class SHARIT_PT_bench_layout_panel(bpy.types.Panel):
    bl_label = "Bench Parts"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Item"

    def draw(self, context):
        layout = self.layout
        layout.prop(context.object, "pass_index")
        header, body = layout.panel("SHARIT_bench_part", default_closed=False)
        header.label(text="Bench Part")
        if body:
            body.prop(context.object, "hide_select")

bpy.utils.register_class(SHARIT_PT_bench_layout_panel)
result = 1
'''

GONE = ("_c = getattr(bpy.types, 'SHARIT_PT_bench_layout_panel', None)\n"
        "if _c:\n    bpy.utils.unregister_class(_c)\nresult = 1\n")


def test_a_panel_with_a_part_that_opens_is_read_natively_not_a_crash(b):
    import test_sidebar_blender_buttons as sb
    b.py("bpy.context.view_layer.objects.active = bpy.data.objects['Cube']\n"
         "bpy.ops.object.mode_set(mode='OBJECT')\nresult = 1")
    b.py(PANEL)
    try:
        sb._open_sidebar(b)
        sb._item_tab(b)
        side = b.one(ident="view3d-sidebar")
        panels = b.one(ident="view3d-sidebar.panels")
        b.scroll_to(b.first(cls="SKScrollView", inside=panels), text="Bench Parts")
        b.wait_for(text="Bench Parts", inside=side, shown=False)
        b.wait_for(text="Bench Part", inside=side, shown=False)
        # (A panel the reader doesn't read whole is named, its rows not drawn: the part's row is.)
        b.wait_for(text="Disable Selection", inside=side, shown=False)
        # (The app is still there and still answers.)
        assert b.py("result = bpy.context.object.name") == "Cube"
    finally:
        b.py(GONE)
