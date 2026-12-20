# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""File > New by touch (GitHub issues 7 and 8, reported on beta 1.02).

Issue 7: with unsaved changes, File > New > General asks about saving; "Don't Save" gave no new
file. Issue 8: File > New > 2D Animation froze the app. Blender's manual (Files > Blend Files >
Open & Save, "New"): New starts a file from the chosen template; unsaved changes are asked about
first. By touch through Touch's Menus > File > New, read from Blender."""

import test_core as core
import test_usd as usd

ROW = usd.MENU_ROW


def _row(b, text, right_of=None):
    def found():
        return [r for r in b.find(cls=ROW) if r.text == text and
                (right_of is None or r.frame[0] > right_of.frame[0] + 1.0)]
    b.wait_until(found, timeout=4.0, what="the %r row" % text)
    b.wait_at_rest(cls=ROW)
    return found()[0]


def _file_new(b, template):
    b.tap(usd._top_button(b, "Menus"))
    b.tap(_row(b, "File"))
    new = _row(b, "New")
    b.tap(new)
    b.tap(_row(b, template, right_of=new))


def _press(b, title):
    assert core._header_step(b, "dialog:button:" + title) == "pressed", \
        "no %r button: %s" % (title, core._header_step(b, "dialog:read"))


def test_file_new_general_dont_save_gives_a_new_file(b):
    b.reset()
    names = "result = sorted(o.name for o in bpy.data.objects)"
    fresh = b.py(names)
    # An unsaved change: a second cube, and the file marked as changed (as an edit by hand does).
    b.py("bpy.ops.mesh.primitive_cube_add(location=(3, 0, 0))\n"
         "bpy.ops.ed.undo_push(message='bench')\nresult = 0")
    b.wait_until(lambda: b.py("result = bpy.data.is_dirty"), timeout=5.0, what="unsaved changes")
    assert len(b.py(names)) == len(fresh) + 1
    _file_new(b, "General")
    b.wait_until(lambda: "Save" in core._header_step(b, "dialog:read"), timeout=6.0,
                 what="the question about unsaved changes")
    _press(b, "Don't Save")
    try:
        b.wait_until(lambda: b.py(names, window=False) == fresh, timeout=20.0,
                     what="the new General file")
    except Exception:
        raise AssertionError("after File > New > General > Don't Save the file holds %r, a new one "
                             "holds %r; dialog: %s" % (b.py(names, window=False), fresh,
                                                       core._header_step(b, "dialog:read")))
    assert b.py("result = [bpy.data.filepath, bpy.data.is_dirty]", window=False) == ["", False]


def test_file_new_2d_animation_loads(b):
    b.reset()
    try:
        _file_new(b, "2D Animation")

        def state():
            return b.py("result = [bpy.context.mode, sorted(o.type for o in bpy.data.objects),\n"
                        "          bpy.data.is_dirty]")
        try:
            b.wait_until(lambda: state()[:2] == ["PAINT_GREASE_PENCIL", ["CAMERA", "GREASEPENCIL"]],
                         timeout=30.0, what="the 2D Animation template in Draw Mode")
        except Exception:
            raise AssertionError("after File > New > 2D Animation: %r; dialog: %s; rows: %r" % (
                state(), core._header_step(b, "dialog:read"),
                [r.text for r in b.find(cls=ROW)][:12]))
        # The app still answers: a view tapped and read.
        b.views(refresh=True)
        assert usd._top_button(b, "Menus") is not None
    finally:
        b.reset()
