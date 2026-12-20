# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-16) A popover or panel is native only with every control Blender lays out.

The rule everything rests on (the master, 12-16): the layout reader shows a panel or popover
natively only if every control of Blender's layout is there; otherwise it refuses and says why,
and Blender's own shows. Editors' probe found one that broke it: the Asset Browser's Filter
popover (`ASSETBROWSER_PT_filter`, `space_filebrowser.py`: the eight data-block type switches of
`params.filter_asset_id`, then Access) opened natively with Access alone."""

import time

import test_drawer_regions as dr

TYPES = ("filter_action", "filter_brush", "filter_group", "filter_material", "filter_node_tree",
         "filter_object", "filter_scene", "filter_world")


def test_the_asset_browsers_filter_popover_shows_every_type_or_is_blenders(b):
    b.reset()
    dr._drawer(b, "ASSETS")
    names = b.py("_p = bpy.types.FileAssetSelectIDFilter.bl_rna.properties\n"
                 "result = [_p[n].name for n in %r]" % (TYPES,))
    b.py("_a = [a for a in bpy.context.screen.areas if a.ui_type == 'ASSETS'][0]\n"
         "_r = [r for r in _a.regions if r.type == 'WINDOW'][0]\n"
         "with bpy.context.temp_override(area=_a, region=_r):\n"
         "    bpy.ops.wm.call_panel(name='ASSETBROWSER_PT_filter', keep_open=True)\n"
         "result = 1")
    time.sleep(1.2)
    native = b.native_popup_contents()
    drawn = [d for d in b.blender_drawn() if d.get("popup")]
    assert native or drawn, "the Filter popover did not open at all"
    if native:
        popover = [v for v in b.views(refresh=False) if v.cls in b.POPUP_CLASSES][-1]
        texts = [v.text for v in b.find(inside=popover, shown=False) if v.text]
        missing = [n for n in names if n not in texts]
        assert not missing, ("the native Filter popover dropped %d of Blender's %d type "
                             "switches: %r (it shows %r)" % (len(missing), len(names), missing,
                                                             texts))
        b.tap((40, 200))


def test_the_clip_display_popover_called_by_name_shows_render_undistorted_or_is_blenders(b):
    """(editors' probe, 12-16) `CLIP_PT_display` with no clip, called by its name: Blender's
    `col.prop(sc.clip_user, "use_render_undistorted")` is a setting of a struct inside the
    space, with no path of its own; it went missing without a word (7 of 8 controls)."""
    b.reset()
    dr._drawer(b, "CLIP_EDITOR")
    b.py("_a = [a for a in bpy.context.screen.areas if a.ui_type == 'CLIP_EDITOR'][0]\n"
         "_r = [r for r in _a.regions if r.type == 'WINDOW'][0]\n"
         "with bpy.context.temp_override(area=_a, region=_r):\n"
         "    bpy.ops.wm.call_panel(name='CLIP_PT_display', keep_open=True)\n"
         "result = 1")
    time.sleep(1.2)
    native = b.native_popup_contents()
    drawn = [d for d in b.blender_drawn() if d.get("popup")]
    assert native or drawn, "the Clip Display popover did not open at all"
    if native:
        popover = [v for v in b.views(refresh=False) if v.cls in b.POPUP_CLASSES][-1]
        texts = [v.text for v in b.find(inside=popover, shown=False) if v.text]
        assert "Render Undistorted" in texts, (
            "the native Clip Display popover dropped Render Undistorted (it shows %r)" % texts)
        b.tap((40, 200))
