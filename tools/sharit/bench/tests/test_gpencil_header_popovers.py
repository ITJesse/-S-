# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Grease Pencil's Layers and Materials header popovers in Touch are native (sculpt, 12-15;
the ledger's Blender-drawn popovers `TOPBAR_PT_grease_pencil_layers` and
`TOPBAR_PT_grease_pencil_materials`).

The manual (`grease_pencil/modes/draw/introduction.rst` and the 3D view's header in Draw Mode):
the Layers popover holds the layer list, where a click makes a layer the active one, the one new
strokes go to; the Materials popover holds the material slots, where a click picks the material
new strokes use.

Layers: in Draw Mode a tap on the mode row's Layers button opens a native popover with a row per
layer; a tap on another layer's row makes it the active layer, with one undo step (Blender's
tree pushes "Active Grease Pencil Layer"); nothing Blender-drawn shows while it is open; and a
Pencil stroke after it lands on that layer.
Add: the list's + opens a native sheet that asks for the new layer's name (the operator's own
prompt); its Add button adds the layer with one undo step; its close button and a tap outside add
nothing. (Blender's + adds at once: the difference is interface's list row, reported 12-15.)
Materials: Touch's mode row has no button for it (Blender's header has), so the popover is opened
as Blender opens it (`wm.call_panel`); it must be native too, with a row per material slot, and a
tap on a row picks the slot.
"""

import time

import test_gpencil_strokes as g

LAYERS = ("import bpy\n_d = bpy.context.object.data\n"
          "result = {'names': [l.name for l in _d.layers], 'active': _d.layers.active.name if _d.layers.active else None,\n"
          "          'strokes': {l.name: (len(l.current_frame().drawing.strokes) if l.current_frame() else 0) for l in _d.layers}}\n")
SLOTS = ("import bpy\n_o = bpy.context.object\n"
         "result = {'names': [s.material.name if s.material else '' for s in _o.material_slots],\n"
         "          'active': _o.active_material_index}\n")
UNDO = "import _sharit_frame\n_n, _at = _sharit_frame.undo_steps()\nresult = [list(_n), _at]\n"
CALL = (g.AREA + "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
        "    bpy.ops.wm.call_panel(name=%r)\n")


def _drawn_popups(b):
    return [r for r in b.blender_drawn() if r.get("popup")]


def _native_popover(b, what):
    """The native popover is up and nothing of Blender's own is drawn over the screen."""
    b.wait_until(lambda: b.find(cls="SKPopoverContainer"), timeout=5.0,
                 what="%s as a native popover (Blender's own popups drawn: %r)" % (
                     what, [r.get("blocks") for r in _drawn_popups(b)]))
    drawn = _drawn_popups(b)
    assert not drawn, "%s is open and Blender draws a popup too: %r" % (what, drawn)
    return b.one(cls="SKPopoverContainer")


def _run(b, body):
    b.reset("TOUCH")
    g._open(b)
    try:
        body(b)
    finally:
        if b.find(cls="SKPopoverContainer"):
            b.tap(b.view3d_point(0.15, 0.9))
        b.key("ESC")
        g._close(b)


def _tap_layers_button(b):
    button = b.find(text="Layers", cls="SKButton")
    if not button:
        # (A narrow window folds the mode's popovers into Mode Options.)
        b.tap(b.one(text="Mode Options", cls="SKButton"))
        time.sleep(0.5)
        button = b.find(text="Layers")
    assert button, "Draw Mode's row has no Layers button"
    b.tap(button[0])
    time.sleep(0.8)


def test_gpencil_layers_popover_is_native_and_picks_the_active_layer(b):
    def body(b):
        before = b.py(LAYERS)
        assert len(before["names"]) >= 2, "the template has layers %r" % (before["names"],)
        other = [n for n in before["names"] if n != before["active"]][0]
        _tap_layers_button(b)
        popover = _native_popover(b, "Layers")
        rows = [v.text for v in b.find(cls="SKListRowCell", inside=popover)]
        for name in before["names"]:
            assert name in rows, "the Layers popover has no row for the layer %r (rows: %r)" % (name, rows)
        undo = b.py(UNDO)
        b.tap(b.one(text=other, cls="SKListRowCell", inside=popover))
        time.sleep(0.6)
        after = b.py(LAYERS)
        assert after["active"] == other, "a tap on %r's row left the active layer %r" % (other, after["active"])
        now = b.py(UNDO)
        assert len(now[0]) == len(undo[0]) + 1, \
            "picking a layer pushed %d undo steps, not one: %r" % (len(now[0]) - len(undo[0]), now[0][-3:])
        assert not _drawn_popups(b), "Blender draws a popup after the tap: %r" % (_drawn_popups(b),)
        # The popover closed by a tap outside it; a stroke goes to the layer picked.
        b.tap(b.view3d_point(0.15, 0.9))
        time.sleep(0.6)
        assert not b.find(cls="SKPopoverContainer"), "a tap outside left the Layers popover open"
        b.pencil_path([b.view3d_point(0.35, 0.4), b.view3d_point(0.6, 0.45)], ms=400, pressure=0.7)
        time.sleep(0.5)
        strokes = b.py(LAYERS)["strokes"]
        assert strokes[other] == before["strokes"][other] + 1, \
            "the stroke did not land on %r: %r (before %r)" % (other, strokes, before["strokes"])
    _run(b, body)


def _add_sheet(b, popover):
    """Taps the list's + and returns the sheet's views (title, Add, close)."""
    known = {v["a"] for v in b.views()}
    b.tap(b.one(text="Add", cls="SKButton", inside=popover))
    # (The sheet takes a moment to come, longer on a busy Mac.)
    try:
        b.wait_until(lambda: [v for v in b.views() if v["a"] not in known and v.frame[2] > 0 and
                              v.text == "Add New Grease Pencil Layer"], timeout=6.0, what="the name sheet")
    except Exception:
        pass  # (The assert below says what did come.)
    time.sleep(1.0)
    new = [v for v in b.views() if v["a"] not in known and v.frame[2] > 0]
    title = [v for v in new if v.text == "Add New Grease Pencil Layer"]
    assert title, "the list's + opened no name sheet: %r" % sorted({v.text for v in new if v.text})[:8]
    assert not _drawn_popups(b), "Blender draws a popup for the name: %r" % (_drawn_popups(b),)
    ty = title[0].center[1]
    add = [v for v in new if v.text == "Add" and abs(v.center[1] - ty) < 30]
    close = sorted([v for v in new if abs(v.center[1] - ty) < 30 and v.center[0] < title[0].frame[0]
                    and v.frame[2] < 80], key=lambda v: v.frame[2] * v.frame[3])
    assert add and close, "the name sheet has no Add or no close button"
    return title[0], add[0], close[-1]


def _sheet_gone(b):
    return not [v for v in b.views() if v.text == "Add New Grease Pencil Layer" and v.frame[2] > 0]


def test_gpencil_layers_popover_adds_a_layer(b):
    def body(b):
        before = b.py(LAYERS)
        _tap_layers_button(b)
        popover = _native_popover(b, "Layers")
        undo = b.py(UNDO)
        # The close button, then a tap outside the sheet: nothing is added.
        _title, _add, close = _add_sheet(b, popover)
        b.tap(close)
        time.sleep(0.8)
        assert _sheet_gone(b), "the sheet's close button left it open"
        title, _add, _close = _add_sheet(b, b.one(cls="SKPopoverContainer"))
        b.tap((title.center[0], title.frame[1] - 220))
        time.sleep(0.8)
        assert _sheet_gone(b), "a tap outside the sheet left it open"
        assert b.py(LAYERS)["names"] == before["names"], "closing the sheet changed the layers"
        assert len(b.py(UNDO)[0]) == len(undo[0]), "closing the sheet pushed an undo step"
        # Its Add button: one more layer, one undo step.
        if not b.find(cls="SKPopoverContainer"):
            _tap_layers_button(b)
        _title, add, _close = _add_sheet(b, b.one(cls="SKPopoverContainer"))
        b.tap(add)
        time.sleep(1.0)
        after = b.py(LAYERS)
        assert len(after["names"]) == len(before["names"]) + 1, \
            "the sheet's Add left the layers %r" % (after["names"],)
        now = b.py(UNDO)
        assert len(now[0]) == len(undo[0]) + 1, \
            "adding a layer pushed %d undo steps, not one: %r" % (len(now[0]) - len(undo[0]), now[0][-3:])
    _run(b, body)


def test_gpencil_materials_popover_is_native_and_picks_the_slot(b):
    def body(b):
        before = b.py(SLOTS)
        assert len(before["names"]) >= 2, "the template has material slots %r" % (before["names"],)
        index = (before["active"] + 1) % len(before["names"])
        b.py(CALL % "TOPBAR_PT_grease_pencil_materials")
        time.sleep(0.8)
        popover = _native_popover(b, "Materials")
        rows = [v.text for v in b.find(cls="SKListRowCell", inside=popover)]
        for name in before["names"]:
            assert name in rows, "the Materials popover has no row for %r (rows: %r)" % (name, rows)
        b.tap(b.one(text=before["names"][index], cls="SKListRowCell", inside=popover))
        time.sleep(0.6)
        after = b.py(SLOTS)
        assert after["active"] == index, "a tap on %r's row left slot %d active" % (
            before["names"][index], after["active"])
        assert not _drawn_popups(b), "Blender draws a popup after the tap: %r" % (_drawn_popups(b),)
    _run(b, body)
