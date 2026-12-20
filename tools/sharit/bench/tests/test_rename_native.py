# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-14, "Fix them first") Rename Active Item in Touch is the iPad's own rename.

Blender's keymap: F2 over an editor runs `wm.call_panel` with `TOPBAR_PT_name` (Rename Active
Item), a popover with one text field on the active item's name (`space_topbar.py`); Rename Marker
is `TOPBAR_PT_name_marker`. Before, Blender's popover was drawn in Touch (audit 12-13, item 11).
Now an alert with a text field holding the name, Cancel and Rename (Return renames): the name is
set as Blender's field sets it, with an undo step.

By a hardware keyboard's keys (the bench's), read from Blender (the object's name, undo) and from
the native alert (its text field)."""

import time

import test_search as ts

FIELD = "rename.field"
NAMES = "import bpy\nresult = [o.name for o in bpy.data.objects]"


def _f2_over_the_view(b):
    b.tap(b.view3d_point(0.5, 0.5), settle=0.3)
    b.hover(b.view3d_point(0.5, 0.5))
    b.key("F2", settle=0.8)
    b.hover_end()


def _blender_popups(b):
    return [(r.get("blocks"), r.get("points")) for r in b.blender_drawn() if r.get("popup")]


def _active_name(b):
    return b.py("import bpy\nresult = bpy.context.view_layer.objects.active.name")


def test_f2_renames_the_active_object_natively_and_undo_takes_it_back(b):
    b.reset()
    b.py("import bpy\nob = bpy.data.objects['Cube']\nbpy.context.view_layer.objects.active = ob\n"
         "ob.select_set(True)\nresult = 1")
    try:
        _f2_over_the_view(b)
        field = b.wait_for(ident=FIELD, timeout=6.0)
        assert field.text == "Cube", field.text
        assert not _blender_popups(b), "Blender's popover drawn: %r" % (_blender_popups(b),)
        b.key("A", cmd=True)
        ts.keys(b, "Rock{RETURN}")
        b.wait_gone(ident=FIELD, timeout=6.0)
        b.wait_until(lambda: _active_name(b) == "Rock", timeout=5.0, what="the cube renamed Rock")
        assert not _blender_popups(b), "a Blender popup left: %r" % (_blender_popups(b),)
        # Undo, as a person taps it: the old name back.
        b.tap(b.one(text="Undo", cls="SKButton"), settle=0.8)
        b.wait_until(lambda: "Cube" in b.py(NAMES),
                     timeout=5.0, what="Undo gave the name Cube back")
    finally:
        b.reset()


def test_cancel_keeps_the_name(b):
    b.reset()
    try:
        _f2_over_the_view(b)
        b.wait_for(ident=FIELD, timeout=6.0)
        ts.keys(b, "xyz")
        b.tap(b.wait_for(text="Cancel", cls="UILabel", timeout=4.0), settle=0.8)
        b.wait_gone(ident=FIELD, timeout=6.0)
        time.sleep(0.5)
        assert _active_name(b) == "Cube", _active_name(b)
        assert not _blender_popups(b), "a Blender popup left: %r" % (_blender_popups(b),)
    finally:
        b.reset()
