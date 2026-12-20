# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- A point of a native curve can be dragged where the curve sits in something that scrolls
(sculpt, 12-15).

Blender's curve widget (the manual, `interface/controls/templates/curve.rst`): click and drag a
control point to move it. In Touch the curve (`SKCurveView`) sits in a panel or a popover, both of
which scroll; the scroll view took the touch back as soon as the finger moved, so the point was
selected and never moved. Now a touch that begins on a point is the curve's
(`SKTouchClaiming`), and a touch on the empty part of the square is not.

- In a popover (Texture Paint's Masking, its Cavity Mask curve): a finger drag on a point moves
  it in Blender's data and the popover stays open; the Pencil does the same.
- A drag that begins on the empty part of the curve moves no point.
- In a panel (Properties, Touch's Scene tab > Color Management > Curves): a drag on a point moves it.
"""

import time

import test_audit_probe as probe
import test_gpencil_strokes as g

CALL = (g.AREA + "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
        "    bpy.ops.wm.call_panel(name=%r)\nresult = 1\n")
CAVITY = ("import bpy\n_c = bpy.context.scene.tool_settings.image_paint.cavity_curve.curves[0]\n"
          "result = [[round(q.location[0], 3), round(q.location[1], 3)] for q in _c.points]\n")
CAVITY_SET = ("import bpy\n_p = bpy.context.scene.tool_settings.image_paint\n_p.use_cavity = %r\n"
              "_m = _p.cavity_curve\n_m.curves[0].points[-1].location = (1.0, 1.0)\n_m.update()\nresult = 1\n")
VIEW = ("import bpy\n_v = bpy.context.scene.view_settings\n"
        "result = {'use': _v.use_curve_mapping, 'points': [[[round(q.location[0], 3), round(q.location[1], 3)]\n"
        "          for q in c.points] for c in _v.curve_mapping.curves]}\n")
VIEW_SET = ("import bpy\n_v = bpy.context.scene.view_settings\n_v.use_curve_mapping = %r\n"
            "for _c in _v.curve_mapping.curves:\n    _c.points[-1].location = (1.0, 1.0)\n"
            "_v.curve_mapping.update()\nresult = 1\n")


def _setup(b, mode):
    b.py(probe.SETUP_3D % {"make": probe._indent("pass\n"), "mode": mode, "after": probe._indent("pass\n")})
    time.sleep(0.8)


def _spot(curve, point):
    """Where a curve-space point (0..1) is on screen: the canvas sits 7 points inside the view."""
    x, y, w, h = curve.frame
    return (x + 7 + point[0] * (w - 14), y + h - 7 - point[1] * (h - 14))


def _masking(b, body):
    b.reset("TOUCH")
    _setup(b, "TEXTURE_PAINT")
    b.py(CAVITY_SET % True)
    try:
        b.py(CALL % "VIEW3D_PT_mask")
        b.wait_until(lambda: b.find(cls="SKPopoverContainer"), timeout=5.0, what="the Masking popover")
        time.sleep(0.6)
        popover = b.one(cls="SKPopoverContainer")
        curve = b.scroll_to(b.find(cls="SKScrollView", inside=popover)[0], cls="SKCurveView", inside=popover)
        body(b, curve)
        assert b.find(cls="SKPopoverContainer"), "the drag closed the Masking popover"
    finally:
        if b.find(cls="SKPopoverContainer"):
            b.tap(b.view3d_point(0.85, 0.9))
        b.key("ESC")
        b.py(CAVITY_SET % False)
        _setup(b, "")


def _moved_down(before, after, what):
    assert len(after) == len(before) and after[:-1] == before[:-1] and abs(after[-1][1] - 0.7) < 0.08, \
        "%s: the point at (1, 1) dragged down by 0.3 of the height: %r -> %r" % (what, before, after)


def test_a_finger_drags_a_curve_point_in_a_popover(b):
    def body(b, curve):
        before = b.py(CAVITY)
        start = _spot(curve, before[-1])
        b.drag(start, (start[0], start[1] + 0.3 * (curve.frame[3] - 14)), ms=600)
        time.sleep(0.6)
        _moved_down(before, b.py(CAVITY), "a finger")
    _masking(b, body)


def test_the_pencil_drags_a_curve_point_in_a_popover(b):
    def body(b, curve):
        before = b.py(CAVITY)
        start = _spot(curve, before[-1])
        end = (start[0], start[1] + 0.3 * (curve.frame[3] - 14))
        b.pencil_path([start, ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2), end], ms=600, pressure=0.6)
        time.sleep(0.6)
        _moved_down(before, b.py(CAVITY), "the Pencil")
    _masking(b, body)


def test_a_drag_on_the_curves_empty_part_moves_no_point(b):
    def body(b, curve):
        before = b.py(CAVITY)
        start = _spot(curve, (0.25, 0.8))  # (far from the line from (0, 0) to (1, 1) and its points)
        b.drag(start, (start[0], start[1] + 0.25 * (curve.frame[3] - 14)), ms=600)
        time.sleep(0.6)
        assert b.py(CAVITY) == before, "a drag on the empty part changed the curve: %r -> %r" % (
            before, b.py(CAVITY))
    _masking(b, body)


def test_a_finger_drags_a_curve_point_in_a_properties_panel(b):
    b.reset("TOUCH")
    _setup(b, "")
    b.py(VIEW_SET % True)
    try:
        if not b.dock_tabs():
            b.tap(b.one(text="Properties", cls="SKToggleButton"))
        b.tap(b.wait_for(text="Scene", cls="SKTabButton"))
        time.sleep(0.8)
        hosts = [h for h in b.find(cls="SHPanelHost") if h.visible[2] > 200]
        host = max(hosts, key=lambda h: h.visible[2] * h.visible[3])
        if not b.find(cls="SKCurveView", inside=host, shown=False):
            header = b.scroll_to(host, text="Color Management", cls="SKSectionHeader", inside=host)
            if header.get("v") != "Expanded":
                b.tap(header)
                time.sleep(0.6)
            # (The tab has two "Curves": hair's, higher up, and Color Management's, which sits
            # right above White Balance.)
            below = b.scroll_to(host, text="White Balance", cls="SKSectionHeader", inside=host)
            header = max((h for h in b.find(text="Curves", cls="SKSectionHeader", inside=host)
                          if h.frame[1] < below.frame[1]), key=lambda h: h.frame[1])
            if header.get("v") != "Expanded":
                b.tap(header)
                time.sleep(0.6)
        curve = b.scroll_to(host, cls="SKCurveView", inside=host)
        before = b.py(VIEW)["points"]
        start = _spot(curve, (1.0, 1.0))
        b.drag(start, (start[0], start[1] + 0.3 * (curve.frame[3] - 14)), ms=600)
        time.sleep(0.6)
        after = b.py(VIEW)["points"]
        changed = [i for i in range(len(before)) if after[i] != before[i]]
        assert len(changed) == 1, "a drag on the point at (1, 1) changed the channels %r: %r -> %r" % (
            changed, before, after)
        _moved_down(before[changed[0]], after[changed[0]], "a finger, in the Scene tab")
    finally:
        b.py(VIEW_SET % False)
