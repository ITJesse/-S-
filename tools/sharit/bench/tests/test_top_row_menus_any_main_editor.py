# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The top row's menus with another editor than the 3D view as the main editor (interface,
12-15; the master's fault: "the top row's Render menu opens nothing while the main editor is
full screen"). Blender's top bar belongs to the window, not to an editor: its Render and Help
menus (`TOPBAR_MT_render`, `TOPBAR_MT_help`, `space_topbar.py`) open whatever the editors are.
Touch asked for them "in the main 3D view" and did nothing when the main editor was another one
(an Image Editor after Render Image, or the UV Editor made full screen).

By touch: the UV Editor made the main editor (UV Editing's drawer, full screen), a tap on the
top row's Render, the rows show, Render Image renders (Blender's `render.render`: the manual's
Render > Render Image)."""

import time

import test_image_editor_tools as im

ROW = "SKOverlayRowCell"
RENDERS = "result = bpy.app.driver_namespace.get('bench_renders', 0)"
SMALL = ("import bpy\n"
         "def _count(*_a):\n"
         "    ns = bpy.app.driver_namespace\n"
         "    ns['bench_renders'] = ns.get('bench_renders', 0) + 1\n"
         "bpy.app.driver_namespace['bench_renders'] = 0\n"
         "bpy.app.handlers.render_complete.append(_count)\n"
         "s = bpy.context.scene\n"
         "s.render.engine = 'BLENDER_WORKBENCH'\n"
         "s.render.resolution_x = 64; s.render.resolution_y = 64\n"
         "s.render.resolution_percentage = 100\n"
         # (The bench's start scene has no camera: Render Image would only report that.)
         "if s.camera is None:\n"
         "    cam = bpy.data.objects.new('Bench Camera', bpy.data.cameras.new('Bench Camera'))\n"
         "    s.collection.objects.link(cam)\n"
         "    cam.location = (0.0, -8.0, 2.0); cam.rotation_euler = (1.4, 0.0, 0.0)\n"
         "    s.camera = cam\n"
         "result = 1")
DONE = ("bpy.app.handlers.render_complete[:] = [h for h in bpy.app.handlers.render_complete\n"
        "                                       if h.__name__ != '_count']\nresult = 1")


def _rows(b):
    return [v.text for v in b.find(cls=ROW)]


def _menu(b, button, row):
    b.tap(b.one(text=button, cls="SKButton"))
    try:
        return b.wait_for(text=row, cls=ROW, timeout=5.0)
    except AssertionError:
        raise AssertionError("a tap on the top row's %s shows no '%s' row with the UV Editor as "
                             "the main editor (rows: %r)" % (button, row, _rows(b)))


def test_render_opens_and_renders_with_the_uv_editor_as_the_main_editor(b):
    b.reset()
    b.py(SMALL)
    try:
        im._main(b)
        row = _menu(b, "Render", "Render Image")
        b.tap(row, settle=0.5)
        b.wait_until(lambda: b.py(RENDERS) >= 1, timeout=60.0,
                     what="Render Image rendering (render_complete)")
    finally:
        b.py(DONE)


def test_help_opens_with_the_uv_editor_as_the_main_editor(b):
    b.reset()
    im._main(b)
    _menu(b, "Help", "Report a Bug")


def test_the_menus_list_opens_render_with_the_uv_editor_as_the_main_editor(b):
    b.reset()
    im._main(b)
    # (The editor's own bar has a Menus button too: the top row's is the upper one.)
    b.tap(min(b.find(text="Menus", cls="SKButton"), key=lambda v: v.frame[1]))
    b.tap(b.wait_for(text="Render", cls=ROW, timeout=5.0), settle=0.5)
    try:
        b.wait_for(text="Render Image", cls=ROW, timeout=5.0)
    except AssertionError:
        raise AssertionError("Menus > Render shows no 'Render Image' row with the UV Editor as "
                             "the main editor (rows: %r)" % _rows(b))


MTIME = "import os\nresult = [os.path.getmtime(bpy.data.filepath), bpy.data.is_dirty]"
CUBE_X = "result = round(bpy.data.objects['Cube'].location.x, 2)"
UV_SUM = ("import bmesh\nbm = bmesh.from_edit_mesh(bpy.data.objects['Cube'].data)\n"
          "l = bm.loops.layers.uv.active\n"
          "result = round(sum(lp[l].uv.x for f in bm.faces for lp in f.loops), 3)")
UV_MOVE = ("w = bpy.context.window\n"
           "a = max((a for a in w.screen.areas if a.type == 'IMAGE_EDITOR'),\n"
           "        key=lambda a: a.width * a.height)\n"
           "r = [r for r in a.regions if r.type == 'WINDOW'][0]\n"
           "with bpy.context.temp_override(window=w, area=a, region=r):\n"
           "    bpy.ops.uv.select_all(action='SELECT')\n"
           "    bpy.ops.transform.translate(value=(0.25, 0.0, 0.0))\nresult = 1")


def _button(b, name):
    found = b.find(text=name, cls="SKButton")
    assert found, "no %s button with the UV Editor as the main editor" % name
    return min(found, key=lambda v: v.frame[1])


def test_save_saves_with_the_uv_editor_as_the_main_editor(b):
    """The top row's Save (Blender's File > Save, `wm.save_mainfile`): the changed file is
    written again and is no longer marked changed."""
    b.reset()
    b.py("import os\np = os.path.join(bpy.app.tempdir, 'bench_top_row_save.blend')\n"
         "bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False)\nresult = 1", timeout=60.0)
    im._main(b)
    time.sleep(1.2)  # (A file's time is in whole seconds on some volumes.)
    b.py("bpy.data.objects['Cube'].location.x = 1.0\nbpy.ops.ed.undo_push(message='changed')\n"
         "result = 1")
    before = b.py(MTIME)
    b.tap(_button(b, "Save"), settle=1.0)
    b.wait_until(lambda: b.py(MTIME)[0] > before[0] and not b.py(MTIME)[1], timeout=20.0,
                 what="the top row's Save writing the file (the UV Editor is the main editor)")


def test_undo_and_redo_work_with_the_uv_editor_as_the_main_editor(b):
    """Touch's Undo and Redo buttons (Blender's Edit > Undo / Redo, `ed.undo`, `ed.redo`)."""
    b.reset()
    im._main(b)
    b.py("bpy.ops.object.mode_set(mode='OBJECT')\nbpy.ops.ed.undo_push(message='before')\n"
         "bpy.data.objects['Cube'].location.x = 3.0\nbpy.ops.ed.undo_push(message='moved')\n"
         "result = 1")
    b.tap(_button(b, "Undo"), settle=0.8)
    b.wait_until(lambda: abs(b.py(CUBE_X)) < 0.01, timeout=10.0,
                 what="Undo taking the cube back (the UV Editor is the main editor)")
    b.tap(_button(b, "Redo"), settle=0.8)
    b.wait_until(lambda: abs(b.py(CUBE_X) - 3.0) < 0.01, timeout=10.0,
                 what="Redo moving the cube again (the UV Editor is the main editor)")


def test_undo_takes_back_a_uv_edit_with_the_uv_editor_as_the_main_editor(b):
    """Blender's undo in Edit Mode covers the mesh's UVs: UVs moved in the UV Editor
    (`transform.translate` there) go back on Undo."""
    b.reset()
    im._main(b)
    # The move is made by script, so the test writes the undo steps a hand's move would:
    # one before it and one after it, both in Edit Mode.
    b.py("if bpy.context.mode != 'EDIT_MESH':\n    bpy.ops.object.mode_set(mode='EDIT')\n"
         "bpy.ops.mesh.select_all(action='SELECT')\n"
         "bpy.ops.ed.undo_push(message='before the UV move')\nresult = 1")
    before = b.py(UV_SUM)
    b.py(UV_MOVE)
    b.py("bpy.ops.ed.undo_push(message='the UV move')\nresult = 1")
    assert abs(b.py(UV_SUM) - before) > 1.0, "the test's UV move moved nothing"
    b.tap(_button(b, "Undo"), settle=0.8)
    b.wait_until(lambda: abs(b.py(UV_SUM) - before) < 0.01, timeout=10.0,
                 what="Undo taking the UVs back (the UV Editor is the main editor)")
    assert b.py("result = bpy.context.mode") == 'EDIT_MESH', "Undo left Edit Mode"


def test_the_file_menu_lists_its_saves_with_the_uv_editor_as_the_main_editor(b):
    """Menus > File (`TOPBAR_MT_file`): Save As and Save Incremental are its rows."""
    b.reset()
    im._main(b)
    b.tap(min(b.find(text="Menus", cls="SKButton"), key=lambda v: v.frame[1]))
    b.tap(b.wait_for(text="File", cls=ROW, timeout=5.0), settle=0.8)
    rows = _rows(b)
    for name in ("Save As...", "Save Incremental"):
        assert name in rows, "Menus > File has no '%s' row with the UV Editor as the main " \
            "editor (rows: %r)" % (name, rows)
