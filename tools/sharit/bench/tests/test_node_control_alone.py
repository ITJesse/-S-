# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-10) One of a node's own controls, alone (`panel_row_open_alone`,
`sharit_popups.mm`): the user, 12-10, on the iPad: a tap on Vector Math's operation pull-down on
the node opened the whole node inspector, a copy of the node, where it had to be changed again.
A control tapped on the node now does what it does in Blender (the manual,
`interface/controls/buttons`): a pull-down opens its menu, a number field takes a typed value
(the number pad), a checkbox flips, each where it is.

The node canvas' tap (editors, `sharit_node_gestures.cc`) calls the function; these tests call it
through the bench's request (`sharit_row_alone_request`: the button by its property and label, at
its middle), so they hold the function apart from the gesture's tests."""

import os
import time

import test_node_walk as walk
from test_node_walk import GROUP, TREE

NODES = TREE + """
_m = _g.nodes.new("ShaderNodeVectorMath"); _m.location = (-60, 120)
_s = _g.nodes.new("ShaderNodeVectorMath"); _s.location = (-60, -120); _s.operation = 'SCALE'
_c = _g.nodes.new("ShaderNodeMath"); _c.location = (200, -120); _c.use_clamp = False
_c.operation = 'SUBTRACT'  # (Math shows "Add" too: Vector Math's pull-down is the one "Add".)
for _n in _g.nodes:
    _n.select = False
"""


# (The tree itself may go with the undo, the modifier with it.)
SCALE_NODE = ("_m = bpy.context.object.modifiers\n"
              "_g = _m[0].node_group if len(_m) else None\n"
              "result = _g is not None and 'Vector Math.001' in _g.nodes")


def _alone(b, prop, label=""):
    """The node editor's button of `prop` whose label holds `label`, tapped alone: the app's
    answer ("opened", or "refused: ...")."""
    out = os.path.join(b.run, "sharit_row_alone.txt")
    b._remove(out)
    b._write(os.path.join(b.docs, "sharit_row_alone_request"), "%s|%s" % (prop, label))
    b._wait_file(out, 10.0, "the answer to the tap")
    time.sleep(0.1)
    with open(out) as f:
        return f.read().strip()


def _pad(b, step):
    """The app's number pad (`number_pad_request`: Blender's own field's pad is in a window of its
    own over every other): "read" its state, "type:<text>", "done"."""
    out = os.path.join(b.run, "number_pad.txt")
    b._remove(out)
    b._write(os.path.join(b.docs, "number_pad_request"), "alone|%s" % step)
    b._wait_file(out, 10.0, "the pad's answer")
    time.sleep(0.2)
    with open(out) as f:
        return f.read().strip().split(": ", 1)[-1]


def test_a_pull_down_on_a_node_opens_its_menu_and_a_pick_sets_it(b):
    """Vector Math's operation: its menu at once (Blender's operations), Multiply picked is the
    node's operation."""
    walk._open(b, NODES)
    answer = _alone(b, "operation", "Add")
    assert answer == "opened", answer
    item = b.wait_at_rest(text="Multiply")
    b.tap(item)
    b.wait_until(lambda: b.py("result = %s.nodes['Vector Math'].operation" % GROUP) == "MULTIPLY",
                 what="Vector Math's operation Multiply")


def test_a_number_on_a_node_takes_a_typed_value(b):
    """Scale's value on the Scale node: the number pad, 2 typed and Done: the socket is 2."""
    walk._open(b, NODES)
    answer = _alone(b, "default_value", "Scale")
    assert answer == "opened", answer
    state = _pad(b, "read")
    assert state.startswith("pad up"), state
    assert _pad(b, "type:2") == "typed"
    assert _pad(b, "done") == "applied"
    b.wait_until(lambda: b.py("result = %s.nodes['Vector Math.001'].inputs['Scale']"
                              ".default_value" % GROUP) == 2.0,
                 what="the Scale socket 2")


def test_an_undo_under_the_pad_leaves_nothing_to_set(b):
    """The pad open on Scale, then an undo (the setup's: the nodes go), then 2 and Done: nothing
    is set and the app is alive. (The property is found again from its key at Done, never through
    the button's pointers, which the undo freed: `sharit_keys`, the master's check_pointers.)"""
    walk._open(b, NODES)
    answer = _alone(b, "default_value", "Scale")
    assert answer == "opened", answer
    state = _pad(b, "read")
    assert state.startswith("pad up"), state
    b.py("bpy.ops.ed.undo()")
    b.wait_until(lambda: b.py(SCALE_NODE) is False, what="the setup's nodes gone by the undo")
    _pad(b, "type:2")
    _pad(b, "done")
    time.sleep(0.6)
    assert b.alive(), "the app is gone"
    assert b.py(SCALE_NODE) is False


def test_a_checkbox_on_a_node_flips_with_one_undo_step(b):
    """Math's Clamp: on after the tap; one undo puts it back off."""
    walk._open(b, NODES)
    answer = _alone(b, "use_clamp")
    assert answer == "opened", answer
    clamp = "result = %s.nodes['Math'].use_clamp" % GROUP
    b.wait_until(lambda: b.py(clamp) is True, what="Clamp on")
    b.py("bpy.ops.ed.undo()")
    b.wait_until(lambda: b.py(clamp) is False, what="Clamp off after one undo")


def test_a_label_is_not_taken(b):
    """No button for a property that isn't on the node: refused, nothing done (the caller opens
    the inspector)."""
    walk._open(b, NODES)
    assert _alone(b, "no_such_property").startswith("refused")
