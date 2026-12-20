# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Three small header popovers in Touch are native (sculpt, 12-15; the ledger's
Blender-drawn popovers `VIEW3D_PT_slots_vertex_groups`, `TOPBAR_PT_gpencil_primitive` and
`VIEW3D_PT_tools_imagepaint_options_cavity`).

From Blender's scripts and manual:
- Vertex Groups (Weight Paint's header, `sculpt_paint/weight_paint/`): the vertex group list; a
  click on a group makes it the active one, the one painted.
- Primitives (Grease Pencil Draw, the Line, Arc, Curve, Box and Circle tools' "Thickness
  Profile"): one curve, the thickness along the primitive's stroke.
- Cavity Mask (Texture Paint's Masking): a check box and the cavity curve.

Each: opened where Touch has a button by a tap on it, else as Blender opens it
(`wm.call_panel`); the popover is native with its rows, nothing Blender-drawn shows, and a touch
on a row changes the data (the curves: shown; a drag of a curve point is cancelled by the scroll
view around it today, a fault in the kit reported 12-15, so it is not tested here).
"""

import time

import test_audit_probe as probe
import test_gpencil_header_popovers as p
import test_gpencil_strokes as g

GROUPS = ("import bpy\n_o = bpy.context.object\n"
          "result = {'names': [v.name for v in _o.vertex_groups], 'active': _o.vertex_groups.active_index,\n"
          "          'mode': _o.mode}\n")
MAKE_GROUPS = ("for _v in list(ob.vertex_groups):\n    ob.vertex_groups.remove(_v)\n"
               "ob.vertex_groups.new(name='Arm')\nob.vertex_groups.new(name='Leg')\nob.vertex_groups.new(name='Head')\n"
               "ob.vertex_groups.active_index = 0\n")
DROP_GROUPS = "for _v in list(ob.vertex_groups):\n    ob.vertex_groups.remove(_v)\n"
CURVE = ("import bpy\n_c = bpy.context.scene.tool_settings.%s.curves[0]\n"
         "result = [[round(q.location[0], 3), round(q.location[1], 3)] for q in _c.points]\n")
CAVITY = "import bpy\nresult = bool(bpy.context.scene.tool_settings.image_paint.use_cavity)\n"


def _mesh(b, mode, make="pass\n", body=None):
    b.reset("TOUCH")
    b.py(probe.SETUP_3D % {"make": probe._indent(make), "mode": mode, "after": probe._indent("pass\n")})
    time.sleep(0.8)
    try:
        body(b)
    finally:
        if b.find(cls="SKPopoverContainer"):
            b.tap(b.view3d_point(0.15, 0.9))
        b.key("ESC")
        b.py(probe.SETUP_3D % {"make": probe._indent(DROP_GROUPS), "mode": "", "after": probe._indent("pass\n")})


def _tap_mode_button(b, text):
    button = b.find(text=text, cls="SKButton")
    if not button:
        # (A narrow window folds the mode's popovers into Mode Options.)
        b.tap(b.one(text="Mode Options", cls="SKButton"))
        time.sleep(0.5)
        button = b.find(text=text)
    assert button, "the mode's row has no %s button" % text
    b.tap(button[0])
    time.sleep(0.8)


def test_vertex_groups_popover_is_native_and_picks_the_active_group(b):
    def body(b):
        before = b.py(GROUPS)
        assert before["mode"] == "WEIGHT_PAINT" and before["names"] == ["Arm", "Leg", "Head"], before
        _tap_mode_button(b, "Vertex Groups")
        popover = p._native_popover(b, "Vertex Groups")
        rows = [v.text for v in b.find(cls="SKListRowCell", inside=popover)]
        for name in before["names"]:
            assert name in rows, "the Vertex Groups popover has no row for %r (rows: %r)" % (name, rows)
        b.tap(b.one(text="Head", cls="SKListRowCell", inside=popover))
        time.sleep(0.6)
        after = b.py(GROUPS)
        assert after["active"] == 2, "a tap on Head's row left group %d active" % after["active"]
        assert not p._drawn_popups(b), "Blender draws a popup after the tap: %r" % (p._drawn_popups(b),)
    _mesh(b, "WEIGHT_PAINT", MAKE_GROUPS, body)


def test_cavity_mask_popover_is_native_and_its_switch_sets_the_mask(b):
    def body(b):
        before = b.py(CAVITY)
        b.py(p.CALL % "VIEW3D_PT_tools_imagepaint_options_cavity")
        time.sleep(0.8)
        popover = p._native_popover(b, "Cavity Mask")
        assert b.find(cls="SKCurveView", inside=popover), "the Cavity Mask popover has no curve"
        switch = b.find(cls="SKSwitch", inside=popover)
        assert switch, "the Cavity Mask popover has no switch"
        b.tap(switch[0])
        time.sleep(0.6)
        assert b.py(CAVITY) != before, "a tap on the Cavity Mask switch left use_cavity %r" % before
        assert not p._drawn_popups(b), "Blender draws a popup after the tap: %r" % (p._drawn_popups(b),)
        b.tap(b.find(cls="SKSwitch", inside=popover)[0])
        time.sleep(0.4)
    _mesh(b, "TEXTURE_PAINT", body=body)


def test_gpencil_primitive_popover_is_native_with_its_curve(b):
    # (A drag of a curve point is not tested here: the scroll view around a native curve cancels
    # the touch, in the kit, reported 12-15; `notes/sculpt-1215-popovers/CURVE_DRAG.md`.)
    def body(b):
        b.py(p.CALL % "TOPBAR_PT_gpencil_primitive")
        time.sleep(0.8)
        popover = p._native_popover(b, "Primitives")
        curve = b.one(cls="SKCurveView", inside=popover)
        assert curve.shown_fully, "the thickness curve is cut off in its popover: %r" % (curve.visible,)
        assert not p._drawn_popups(b), "Blender draws a popup too: %r" % (p._drawn_popups(b),)
    p._run(b, body)
