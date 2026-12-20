# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-14: "Fix them first", A2) Rename Active Item over the node editor is the
iPad's own rename too.

Blender's keymap (Window): F2 runs `wm.call_panel` with `TOPBAR_PT_name` (Rename Active Item);
over a node editor its field is the active node's `label` (`space_topbar.py`). In Touch that
popover is the native rename (interface's `rename_native`, 12-14). The node is made active by a
real tap; the panel is then called in the node editor as the key calls it, because the bench has
no way to put a hardware keyboard's pointer over a canvas (its `hover` reaches native lists
only). The field, Rename and Undo are real touches and keys."""

import test_node_row_tap as row
import test_node_walk as walk
import test_search

FIELD = "rename.field"
LABEL = "result = %s.nodes['Math'].label" % row.GROUP
CALL = """
_a = next(a for a in bpy.context.screen.areas if a.type == 'NODE_EDITOR')
_r = next(r for r in _a.regions if r.type == 'WINDOW')
with bpy.context.temp_override(area=_a, region=_r):
    bpy.ops.wm.call_panel(name='TOPBAR_PT_name', keep_open=False)
"""
UNDO_STEPS = "import _sharit_frame\nn, i = _sharit_frame.undo_steps()\nresult = n[:i + 1]"


def _blender_popups(b):
    return [(r.get("blocks"), r.get("points")) for r in b.blender_drawn() if r.get("popup")]


def test_rename_active_item_on_a_node_is_the_native_rename(b):
    walk._open(b, row.WITH_MATH)
    row._active(b, "Math")
    before = b.py(UNDO_STEPS)
    b.py(CALL)
    field = b.wait_for(ident=FIELD, timeout=6.0)
    assert field.text == "Math", field.text
    assert not _blender_popups(b), "Blender's popover drawn: %r" % (_blender_popups(b),)
    b.key("A", cmd=True)
    test_search.keys(b, "Sum")
    b.tap(b.wait_for(text="Rename", cls="UILabel", timeout=4.0), settle=0.8)
    b.wait_gone(ident=FIELD, timeout=6.0)
    b.wait_until(lambda: b.py(LABEL) == "Sum", timeout=5.0, what="the node's label Sum")
    after = b.py(UNDO_STEPS)
    assert len(after) - len(before) == 1, "the rename made %r" % (after[len(before):],)
    assert not _blender_popups(b), "a Blender popup left: %r" % (_blender_popups(b),)
    b.tap(b.one(text="Undo", cls="SKButton"), settle=0.8)
    b.wait_until(lambda: b.py(LABEL) == "Math", timeout=5.0, what="Undo giving the label Math back")
