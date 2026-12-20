# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-11) The sidebar's Active Tool panel, read natively.

Blender's Active Tool panel (`ToolActivePanelHelper`, `space_toolsystem_common.py`) draws the
active tool's own settings, kept in the editor's tool: Circle Select's (`_defs_view3d_select.circle`
in `space_toolsystem_toolbar.py`) are its mode, expanded icon-only, and Radius, both properties of
`view3d.select_circle` as the tool keeps them (`tool.operator_properties("view3d.select_circle")`).
They belong to no data-block, so the layout reader named the panel "Not shown here yet" in every
editor that has it. Now the reader names them by the editor's tool, and a value typed in the native
row is the tool's (read back from Blender's tool, not from the row)."""

import test_sidebar_blender_buttons as sb

TOOL_PROPS = ("_t = bpy.context.workspace.tools.from_space_view3d_mode(bpy.context.mode)\n"
              "result = _t.operator_properties('view3d.select_circle').radius\n")


def test_circle_selects_radius_shows_natively_and_typing_sets_the_tools_radius(b):
    b.reset()
    assert b.py(sb.OBJECT) == "OBJECT"
    b.py("bpy.ops.wm.tool_set_by_id(name='builtin.select_circle', space_type='VIEW_3D')\nresult = 1")
    sb._open_sidebar(b)
    strip = b.one(ident="view3d-sidebar.tabs")
    b.tap(b.one(text="Tool", cls="SKTabButton", inside=strip), settle=0.6)
    side = b.one(ident="view3d-sidebar")
    b.wait_for(text="Active Tool", inside=side, shown=False)
    radius = b.wait_for(text="Radius", cls="SKNumberField", inside=side, shown=False)
    before = b.py(TOOL_PROPS)
    target = 37 if before != 37 else 41
    panels = b.one(ident="view3d-sidebar.panels")
    field = b.scroll_to(b.first(cls="SKScrollView", inside=panels), ident=radius.get("id")) \
        if radius.get("id") else radius
    b.type_number(field, str(target))
    b.wait_until(lambda: b.py(TOOL_PROPS) == target, timeout=5.0,
                 what="the tool's radius %d (it is %r)" % (target, b.py(TOOL_PROPS)))
