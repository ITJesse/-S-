# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The iPad's own file picker and Save sheet in every interface style (GitHub issues 12, 30, 37).

Blender asks for a file through its File Browser (`WM_event_add_fileselect`). On the iPad that
browser sees only the app's own folders: in Desktop style (and the -=S=- style) nothing on the
iPad, in iCloud Drive or another provider could be opened, saved to or loaded as an image, as
testers reported. Touch answers such a request with the system's document picker, the Save sheet
and the Import and library sheets (`sharit_files.mm`, #fileselect_native); they are the answer in
every style now.

By touch, at the buttons Blender lays out in Desktop style (`blender_ui`, as Blender's manual
reaches them: File > Open, Save As, Import, Link; Image > Open in the Image Editor; an Image
Texture node's Open button), and read from the app's file selector (`touch_files_request`): its
kind and operator, then Cancel, which ends the operator as the picker's Cancel does."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_modifier_reach as picker  # noqa: E402  (the file selector's development request)

CLASSIC = "CLASSIC"


def _buttons(b):
    return [(block, but) for block in b.blender_ui() for but in block.get("buttons", [])]


def _find(b, **want):
    for _block, but in _buttons(b):
        if but.get("shown", 1) and all(but.get(k) == v for k, v in want.items()):
            return but
    return None


def _centre(but):
    x, y, w, h = but["f"]
    return (x + w / 2.0, y + h / 2.0)


def _tap(b, what, **want):
    b.wait_until(lambda: _find(b, **want), timeout=8.0, what=what)
    b.tap(_centre(_find(b, **want)), settle=0.6)


def _file_menu(b):
    """Desktop's Menus button (beside the S), then File."""
    _tap(b, "Desktop's Menus button", menu="TOPBAR_MT_sharit_menus")
    _tap(b, "File in the Menus list", menu="TOPBAR_MT_file")


def _selector_then_cancel(b, kind, idname):
    answer = picker.wait_selector(b, kind, timeout=8.0)
    try:
        # (The selector names the operator as Blender's type does: WM_OT_open_mainfile.)
        module, name = idname.split(".")
        assert (" for %s_OT_%s;" % (module.upper(), name)) in answer, answer
    finally:
        picker.files(b, "cancel")
    b.wait_until(lambda: picker.files(b, "read").startswith("none"), timeout=6.0,
                 what="the selector gone after Cancel")
    return answer


def test_desktop_file_open_uses_the_ipad_picker(b):
    """File > Open... in Desktop style: the iPad's document picker, not Blender's File Browser."""
    b.reset(CLASSIC)
    try:
        _file_menu(b)
        _tap(b, "File > Open...", op="wm.open_mainfile")
        answer = _selector_then_cancel(b, "open file", "wm.open_mainfile")
        assert "system picker shown" in answer, answer
        # No File Browser was opened for it.
        assert b.py("result = [a.type for w in bpy.context.window_manager.windows\n"
                    "          for a in w.screen.areas if a.type == 'FILE_BROWSER']") == []
    finally:
        b.reset("TOUCH")


def test_desktop_save_as_uses_the_save_sheet(b):
    """File > Save As... in Desktop style: the Save sheet (name, place, Blender's options)."""
    b.reset(CLASSIC)
    try:
        _file_menu(b)
        _tap(b, "File > Save As...", op="wm.save_as_mainfile")
        answer = _selector_then_cancel(b, "save", "wm.save_as_mainfile")
        assert "sheet shown" in answer, answer
    finally:
        b.reset("TOUCH")


def test_desktop_import_uses_the_ipad_picker(b):
    """File > Import > Wavefront (.obj) in Desktop style: the picker for the file to import."""
    b.reset(CLASSIC)
    try:
        _file_menu(b)
        _tap(b, "File > Import", menu="TOPBAR_MT_file_import")
        _tap(b, "Import > Wavefront (.obj)", op="wm.obj_import")
        _selector_then_cancel(b, "open file", "wm.obj_import")
    finally:
        b.reset("TOUCH")


def test_desktop_link_uses_the_library_picker(b):
    """File > Link... in Desktop style: the picker for the .blend whose contents are linked."""
    b.reset(CLASSIC)
    try:
        _file_menu(b)
        _tap(b, "File > Link...", op="wm.link")
        _selector_then_cancel(b, "library", "wm.link")
    finally:
        b.reset("TOUCH")


def test_desktop_image_editor_open_uses_the_ipad_picker(b):
    """Image > Open... in the Image Editor's header (Desktop style): the picker, for an image."""
    b.reset(CLASSIC)
    try:
        # (The 3D View made an Image Editor, as Blender's editor type menu does.)
        b.py("_a = max(bpy.context.screen.areas, key=lambda a: a.width * a.height)\n"
             "_a.type = 'IMAGE_EDITOR'\nresult = 0")
        _tap(b, "the Image Editor's Image menu", menu="IMAGE_MT_image")
        _tap(b, "Image > Open...", op="image.open")
        _selector_then_cancel(b, "open file", "image.open")
    finally:
        b.reset("TOUCH")


def test_desktop_image_texture_node_open_uses_the_ipad_picker(b):
    """An Image Texture node's Open button in the Shader Editor (Desktop style): the picker."""
    b.reset(CLASSIC)
    try:
        b.py("_ob = bpy.data.objects['Cube']\n"
             "_m = _ob.active_material or bpy.data.materials.new('Mat')\n"
             "_m.use_nodes = True\n"
             "if not _ob.material_slots:\n"
             "    _ob.data.materials.append(_m)\n"
             "_t = _m.node_tree.nodes.new('ShaderNodeTexImage')\n"
             "_t.location = (-300, 300)\n"
             "_m.node_tree.nodes.active = _t\n"
             "bpy.context.view_layer.objects.active = _ob\n"
             "_a = max(bpy.context.screen.areas, key=lambda a: a.width * a.height)\n"
             "_a.type = 'NODE_EDITOR'\n"
             "_a.spaces.active.tree_type = 'ShaderNodeTree'\n"
             "result = 0")
        b.py("_a = [a for a in bpy.context.screen.areas if a.type == 'NODE_EDITOR'][0]\n"
             "_r = [r for r in _a.regions if r.type == 'WINDOW'][0]\n"
             "with bpy.context.temp_override(area=_a, region=_r):\n"
             "    bpy.ops.node.select_all(action='DESELECT')\n"
             "    _a.spaces.active.node_tree.nodes.active.select = True\n"
             "    bpy.ops.node.view_selected()\n"
             "result = 0")
        _tap(b, "the Image Texture node's Open button", op="image.open")
        _selector_then_cancel(b, "open file", "image.open")
    finally:
        b.reset("TOUCH")


def test_sharit_style_import_and_save_use_the_ipad_picker(b):
    """The -=S=- style too: an importer and Image > Open (Blender's operators, invoked as their
    menu items invoke them) are answered by the iPad's picker, and Save As by the Save sheet.
    (Not File > Open here: this style's start file counts as changed, so Open asks about saving
    first.)"""
    b.reset("NATIVE_IOS")
    try:
        b.py("bpy.ops.wm.obj_import('INVOKE_DEFAULT')\nresult = None")
        answer = _selector_then_cancel(b, "open file", "wm.obj_import")
        assert "system picker shown" in answer, answer
        b.py("bpy.ops.image.open('INVOKE_DEFAULT')\nresult = None")
        _selector_then_cancel(b, "open file", "image.open")
        b.py("bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT')\nresult = None")
        answer = _selector_then_cancel(b, "save", "wm.save_as_mainfile")
        assert "sheet shown" in answer, answer
    finally:
        b.reset("TOUCH")
