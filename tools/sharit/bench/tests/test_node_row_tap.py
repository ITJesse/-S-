# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""A tap on a control inside the active node opens that control alone, anchored to its row (the
user, 12-10, for build 7: "a tap on the node's own pull-down opens the whole inspector, and I
have to change the copy"). A pull-down gives its menu at once, a number the number pad, and a
toggle flips. A tap on the rows anywhere else (a socket's label, the empty body) opens the
node's inspector, as before. The first tap on a node still only selects it.

Sources:
- `sharit_node_gestures.cc` tap(): the active node's rows;
- `panel_row_open_alone` (interface's, `sharit_internal.hh`): Blender's own button under the
  touch, clicked as a mouse clicks it (its dropdown shown as the kit's menu, `SKMenuPopover`;
  its text edit as the number pad; a checkbox's own undo step), on the next event pass;
- Blender's node layout (`node_draw.cc`: the outputs, then the node's buttons
  (`draw_buttons`: Math's Operation and Clamp, Vector Math's Operation), then the inputs).
"""

import time

import test_node_walk as walk
from test_node_control_alone import _pad
from test_geometry_nodes import TREE

GROUP = walk.GROUP
WITH_MATH = TREE + """
_v = _g.nodes.new("ShaderNodeVectorMath"); _v.name = _v.label = "Vector Math"; _v.location = (-60, 120)
_m = _g.nodes.new("ShaderNodeMath"); _m.name = _m.label = "Math"; _m.location = (200, -120)
_m.inputs[0].default_value = 0.25
for _n in _g.nodes:
    _n.select = False
"""
# (Labels of their own: Blender names a Math node on the canvas by its operation, "Add" for both.)
VOP = "result = %s.nodes['Vector Math'].operation" % GROUP
MATH_CLAMP = "result = %s.nodes['Math'].use_clamp" % GROUP
UNDO = ("with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):\n"
        "    bpy.ops.ed.undo()\n")
MATH_A = "result = round(%s.nodes['Math'].inputs[0].default_value, 3)" % GROUP


def _rows(b, node, inp):
    """The node's first output row and its first input row (canvas points); between them are
    the node's own buttons."""
    items = b.canvas_items("NODE_EDITOR")
    out = [i for i in items if i["label"].endswith("output of %s" % node)][0]["center"]
    first = [i for i in items if i["label"] == "%s, input of %s" % (inp, node)][0]["center"]
    return out, first


def _active(b, node):
    """A tap on the node: it is selected and active (the next tap edits)."""
    b.tap(walk._item(b, "Node %s" % node)["center"])
    time.sleep(0.6)


def _inspector(b, node):
    return bool(b.find(text=node, cls="UILabel"))


def test_a_tap_on_a_nodes_pull_down_opens_its_menu_not_the_inspector(b):
    """Vector Math active, a tap on its Operation: the pull-down's menu at once, anchored there;
    Subtract picked from it sets the operation. No inspector."""
    walk._open(b, WITH_MATH)
    _active(b, "Vector Math")
    out, first = _rows(b, "Vector Math", "Vector")
    b.tap((out[0] - 40.0, (out[1] + first[1]) * 0.5))
    b.wait_for(cls="SKMenuPopover")
    assert not _inspector(b, "Vector Math"), "the inspector opened for the pull-down"
    b.tap(b.wait_at_rest(text="Subtract"))
    b.wait_until(lambda: b.py(VOP) == "SUBTRACT", what="Vector Math set to Subtract")
    assert not _inspector(b, "Vector Math")


def test_a_tap_on_a_nodes_number_opens_the_number_pad(b):
    """Math active, a tap on its first Value field: the number pad, no inspector; 0.5 and Done
    set it."""
    walk._open(b, WITH_MATH)
    _active(b, "Math")
    out, first = _rows(b, "Math", "Value")
    b.tap((out[0] - 40.0, first[1]))
    # (The pad is in a window of its own: the app's `number_pad_request`, as interface's test.)
    b.wait_until(lambda: _pad(b, "read").startswith("pad up"), what="the number pad")
    assert not _inspector(b, "Math"), "the inspector opened for the number"
    assert _pad(b, "type:0.5") == "typed"
    assert _pad(b, "done") == "applied"
    b.wait_until(lambda: b.py(MATH_A) == 0.5, what="Math's first value 0.5")


def test_a_tap_on_a_nodes_toggle_flips_it_with_one_undo_step(b):
    """Math active, a tap on Clamp: it is on, no inspector and no menu; one Undo takes it back."""
    walk._open(b, WITH_MATH)
    _active(b, "Math")
    assert b.py(MATH_CLAMP) is False
    out, first = _rows(b, "Math", "Value")
    # Operation, then Clamp, between the output row and the first input row.
    b.tap((out[0] - 40.0, out[1] + (first[1] - out[1]) * 2.0 / 3.0))
    b.wait_until(lambda: b.py(MATH_CLAMP) is True, what="Clamp on")
    time.sleep(0.5)
    assert not _inspector(b, "Math"), "the inspector opened for the toggle"
    assert not b.find(cls="SKMenuPopover"), "a menu opened for the toggle"
    # (Undo as Command-Z does it: `ed.undo` in the window; the bench has no keyboard.)
    b.py(UNDO)
    b.wait_until(lambda: b.py(MATH_CLAMP) is False, what="Undo taking Clamp off")
    assert b.py(MATH_A) == 0.25, "the one Undo went past the toggle"


def test_a_tap_on_a_nodes_socket_label_still_opens_the_inspector(b):
    """Math active, a tap on its output row (a socket's label, no control): the inspector, as
    before."""
    walk._open(b, WITH_MATH)
    _active(b, "Math")
    out, _ = _rows(b, "Math", "Value")
    b.tap((out[0] - 40.0, out[1]))
    b.wait_until(lambda: _inspector(b, "Math"), what="the Math node's inspector")
