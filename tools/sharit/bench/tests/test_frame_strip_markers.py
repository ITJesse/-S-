# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Blender's time markers by touch on the native frame strip (`SHFrameStripView`, the ruler under
the Dope Sheet's, Timeline's, Graph Editor's and NLA's canvas, which lies over Blender's marker
row and takes its touches).

What a person does, read against Blender's own rules for a mouse:

- The manual, Animation > Markers: "Click on a marker to select it"; markers are moved with G or
  by dragging; F2 or a double click renames one; the Marker menu holds the rest.
- The keymap, `km_markers` in `blender_default.py` (1198): `marker.select` on the left PRESS,
  `marker.move` with "tweak" on CLICK_DRAG, `TOPBAR_PT_name_marker` on DOUBLE_CLICK.
- `anim_markers.cc`: `ed_marker_select` (a click selects the marker alone), `ed_marker_move_*`
  (the selected markers move together), the operators' names ("Select Time Marker", "Move Time
  Marker") and `OPTYPE_UNDO`; `ed_markers_poll_selected_no_locked_markers` (Lock Markers: nothing
  moves).
- The editors' Marker menus: `DOPESHEET_MT_marker` (`space_dopesheet.py`), `GRAPH_MT_marker`
  (`space_graph.py`), `NLA_MT_marker` (`space_nla.py`), each `marker_menu_generic`
  (`space_time.py`).

The strip's touch rule (the master, 12-02 11:40): a drag that starts on a mark moves that marker,
any other drag scrubs; a tap on a mark is Blender's click; a long press on a mark is the editor's
marker menu.
"""

import time

import test_search

import workspace_steps as steps

UNDO_STEPS = "import _sharit_frame\nn, i = _sharit_frame.undo_steps()\nresult = n[:i + 1]"
FRAME = "result = bpy.context.scene.frame_current"
MARKERS = ("result = sorted([m.name, m.frame, m.select] "
           "for m in bpy.context.scene.timeline_markers)")

# The drawer's editor: the lowest of the time editors (Layout's Timeline, turned).
DRAWER = """
_a = min([a for a in bpy.context.screen.areas if a.ui_type in ('TIMELINE', 'DOPESHEET', 'FCURVES',
         'NLA_EDITOR')], key=lambda a: a.y)
_r = [r for r in _a.regions if r.type == 'WINDOW'][0]
"""
TURN = DRAWER + "_a.ui_type = %r\n"

SETUP = """
_s = bpy.context.scene
_s.tool_settings.lock_markers = False
for _m in list(_s.timeline_markers):
    _s.timeline_markers.remove(_m)
_s.timeline_markers.new('M_20', frame=20).select = False
_s.timeline_markers.new('M_60', frame=60).select = False
_s.frame_set(1)
bpy.ops.ed.undo_push(message='markers set')
"""

MARK_X = DRAWER + "result = _r.x + _r.view2d.view_to_region(%d, 0, clip=False)[0]\n"
STRIP = DRAWER + ("import _sharit_frame\n"
                  "result = [l for l in _sharit_frame.canvas_text(_r.as_pointer()).splitlines()\n"
                  "          if l.startswith('strip: ')]\n")


def _editor(b, ui_type):
    """The drawer's editor (Layout's Timeline) as `ui_type`, two markers in the scene, none
    selected, frame 1; its strip."""
    steps.switch_workspace(b, "Layout")
    if not b.find(ident="drawer.bar"):
        b.tap(b.one(text="Drawer", cls="SKToggleButton"))
    b.wait_for(ident="drawer.bar")
    b.py(TURN % ui_type)
    b.py(SETUP)
    time.sleep(1.2)
    strip = b.wait_for(cls="SHFrameStripView")
    b.wait_until(lambda: "markers 2" in _strip_state(b), what="the strip showing two marks (%r)" % (
        _strip_state(b)))
    return strip


def _strip_state(b):
    """The strip's own account ("strip: frames 1-250 at 1, 0 ranges, ruler ..., markers 2 (0
    selected)")."""
    lines = b.py(STRIP)
    return lines[0] if lines else ""


def _mark(b, ui_type, frame):
    """Where the strip draws the marker of `frame`, in screen points: Blender's own place for the
    frame across the region (the ruler puts each frame where the view has it), at the strip's
    middle."""
    x_px = b.py(MARK_X % frame)
    x, _ = b.region_point(x_px, 0)
    sx, sy, sw, sh = b.one(cls="SHFrameStripView").visible
    return (x, sy + sh / 2.0)


def _markers(b):
    return b.py(MARKERS)


def _new_steps(b, before):
    """The undo steps after `before` (the stack compared at the end: it drops its oldest)."""
    after = b.py(UNDO_STEPS)
    assert after[:len(before)][-1:] == before[-1:], (before[-3:], after[-5:])
    return after[len(before):]


def test_a_tap_on_a_mark_is_blenders_click(b):
    """A tap on a mark selects that marker alone, as Blender's click on it (`marker.select`), with
    its one undo step "Select Time Marker"; the frame does not move. The finger's, then the
    Pencil's (on the other mark)."""
    _editor(b, "DOPESHEET")
    for who, tap, frame, other in (("finger", b.tap, 20, 60), ("Pencil", b.pencil_tap, 60, 20)):
        before = b.py(UNDO_STEPS)
        tap(_mark(b, "DOPESHEET", frame))
        b.wait_until(lambda: [m for m in _markers(b) if m[2]] == [["M_%d" % frame, frame, True]],
                     what="the %s's tap selecting M_%d alone (%r)" % (who, frame, _markers(b)))
        time.sleep(0.5)
        assert _new_steps(b, before) == ["Select Time Marker"], b.py(UNDO_STEPS)[-3:]
        assert b.py(FRAME) == 1, "the tap on a mark scrubbed to %r" % b.py(FRAME)


def test_a_finger_a_little_beside_a_mark_takes_it(b):
    """A finger's reach (22 points, half of Apple's 44-point target): a tap 12 points beside a mark
    is a tap on it."""
    _editor(b, "DOPESHEET")
    x, y = _mark(b, "DOPESHEET", 20)
    b.tap((x + 12.0, y))
    b.wait_until(lambda: [m[0] for m in _markers(b) if m[2]] == ["M_20"],
                 what="the tap beside M_20 selecting it (%r)" % _markers(b))
    assert b.py(FRAME) == 1


def test_a_drag_from_a_mark_moves_that_marker(b):
    """A drag from a mark that is not selected: Blender's press selects it alone, its drag moves it
    by the frames the finger went ("Select Time Marker", then "Move Time Marker"); the frame stays.
    Then, both selected, a drag from one moves both (Blender moves the selected markers): one step,
    "Move Time Marker"."""
    _editor(b, "DOPESHEET")
    start = _mark(b, "DOPESHEET", 20)
    end = (_mark(b, "DOPESHEET", 40)[0], start[1])
    before = b.py(UNDO_STEPS)
    b.drag(start, end, ms=500)
    b.wait_until(lambda: _markers(b)[0][1] != 20, what="M_20 moving (%r)" % _markers(b))
    time.sleep(0.5)
    moved = _markers(b)
    assert moved[0][0] == "M_20" and 36 <= moved[0][1] <= 44 and moved[0][2], moved
    assert moved[1] == ["M_60", 60, False], moved
    assert _new_steps(b, before) == ["Select Time Marker", "Move Time Marker"], (
        b.py(UNDO_STEPS)[-4:])
    assert b.py(FRAME) == 1, "the drag from a mark scrubbed to %r" % b.py(FRAME)

    b.py("for _m in bpy.context.scene.timeline_markers:\n    _m.select = True\n"
         "bpy.ops.ed.undo_push(message='both selected')")
    time.sleep(0.8)
    first = _markers(b)
    start = _mark(b, "DOPESHEET", 60)
    end = (_mark(b, "DOPESHEET", 50)[0], start[1])
    before = b.py(UNDO_STEPS)
    b.drag(start, end, ms=500)
    b.wait_until(lambda: _markers(b)[1][1] != 60, what="M_60 moving (%r)" % _markers(b))
    time.sleep(0.5)
    after = _markers(b)
    shift = after[1][1] - 60
    assert shift < 0 and after[0][1] == first[0][1] + shift, (first, after)
    assert _new_steps(b, before) == ["Move Time Marker"], b.py(UNDO_STEPS)[-3:]


def test_a_drag_beside_the_marks_scrubs(b):
    """A drag that starts away from the marks scrubs, as before: the frame follows, no marker
    moves or is selected."""
    _editor(b, "DOPESHEET")
    _, y = _mark(b, "DOPESHEET", 20)
    start = (_mark(b, "DOPESHEET", 40)[0], y)
    end = (_mark(b, "DOPESHEET", 45)[0], y)
    b.drag(start, end, ms=500)
    b.wait_until(lambda: 42 <= b.py(FRAME) <= 48, what="the scrub (%r)" % b.py(FRAME))
    assert _markers(b) == [["M_20", 20, False], ["M_60", 60, False]], _markers(b)


def test_with_lock_markers_a_drag_from_a_mark_scrubs(b):
    """Lock Markers on (Blender's marker operators then move nothing): a drag from a mark scrubs
    like any other; the marker stays."""
    _editor(b, "DOPESHEET")
    # (Set from Python, nothing redraws the editor: a person's toggle in the Marker menu does.)
    b.py("bpy.context.scene.tool_settings.lock_markers = True\n" + DRAWER + "_a.tag_redraw()")
    b.wait_until(lambda: "locked" in _strip_state(b), what="the strip knowing (%r)" % (
        _strip_state(b)))
    start = _mark(b, "DOPESHEET", 20)
    end = (_mark(b, "DOPESHEET", 30)[0], start[1])
    b.drag(start, end, ms=500)
    b.wait_until(lambda: 26 <= b.py(FRAME) <= 34, what="the scrub (%r)" % b.py(FRAME))
    assert [m[:2] for m in _markers(b)] == [["M_20", 20], ["M_60", 60]], _markers(b)
    b.py("bpy.context.scene.tool_settings.lock_markers = False")


RENAME_FIELD = "rename.field"


def _blender_popups(b):
    return [(r.get("blocks"), r.get("points")) for r in b.blender_drawn() if r.get("popup")]


def _rename_by_double_tap(b):
    """A double tap on M_60: the native rename's field, with the mark selected and the frame
    where it was."""
    _editor(b, "DOPESHEET")
    b.double_tap(_mark(b, "DOPESHEET", 60))
    field = b.wait_for(ident=RENAME_FIELD, timeout=6.0)
    assert field.text == "M_60", field.text
    assert [m[0] for m in _markers(b) if m[2]] == ["M_60"], _markers(b)
    assert b.py(FRAME) == 1
    assert not _blender_popups(b), "Blender's popover drawn: %r" % (_blender_popups(b),)
    return field


def test_a_double_tap_on_a_mark_is_the_native_rename(b):
    """A double tap on a mark: its first tap Blender's click (selects it), its second Blender's
    double click there, Rename Marker (`marker.rename` by the keymap's double click: the marker's
    name panel, `TOPBAR_PT_name_marker`). In Touch that panel is the iPad's own rename
    (-=S=-, interface 12-14, `rename_native`): an alert with the mark's name in its field. Rename
    sets the name with one undo step, and Undo gives the old name back; the frame stays; nothing
    of Blender's is drawn."""
    _rename_by_double_tap(b)
    before = b.py(UNDO_STEPS)
    b.key("A", cmd=True)
    test_search.keys(b, "Beat")
    b.tap(b.wait_for(text="Rename", cls="UILabel", timeout=4.0), settle=0.8)
    b.wait_gone(ident=RENAME_FIELD, timeout=6.0)
    b.wait_until(lambda: [m[:2] for m in _markers(b)] == [["Beat", 60], ["M_20", 20]], timeout=5.0,
                 what="the mark renamed Beat (%r)" % _markers(b))
    steps_made = _new_steps(b, before)
    assert len(steps_made) == 1, "the rename made %r, not one undo step" % (steps_made,)
    assert b.py(FRAME) == 1
    assert not _blender_popups(b), "a Blender popup left: %r" % (_blender_popups(b),)
    b.tap(b.one(text="Undo", cls="SKButton"), settle=0.8)
    b.wait_until(lambda: [m[:2] for m in _markers(b)] == [["M_20", 20], ["M_60", 60]], timeout=5.0,
                 what="Undo giving the name M_60 back (%r)" % _markers(b))


def test_cancel_in_the_marks_rename_keeps_its_name(b):
    _rename_by_double_tap(b)
    before = b.py(UNDO_STEPS)
    test_search.keys(b, "xyz")
    b.tap(b.wait_for(text="Cancel", cls="UILabel", timeout=4.0), settle=0.8)
    b.wait_gone(ident=RENAME_FIELD, timeout=6.0)
    time.sleep(0.5)
    assert [m[:2] for m in _markers(b)] == [["M_20", 20], ["M_60", 60]], _markers(b)
    assert _new_steps(b, before) == [], _new_steps(b, before)
    assert b.py(FRAME) == 1
    assert not _blender_popups(b), "a Blender popup left: %r" % (_blender_popups(b),)


def test_a_long_press_on_a_mark_opens_the_marker_menu(b):
    """A long press on a mark selects it (as a held finger's click) and opens the editor's Marker
    menu there (the Dope Sheet's `DOPESHEET_MT_marker`, `marker_menu_generic`: "Add Marker" ...)."""
    _editor(b, "DOPESHEET")
    b.long_press(_mark(b, "DOPESHEET", 20))
    b.wait_until(lambda: [m[0] for m in _markers(b) if m[2]] == ["M_20"],
                 what="the long press selecting M_20 (%r)" % _markers(b))
    b.wait_for(timeout=5.0, text="Add Marker")
    assert b.py(FRAME) == 1


def test_the_graph_editors_and_the_nlas_strips_take_marks_too(b):
    """The Graph Editor's and the NLA's strips: a tap on a mark selects it alone (Blender's
    click), the frame stays."""
    for ui_type in ("FCURVES", "NLA_EDITOR"):
        _editor(b, ui_type)
        b.tap(_mark(b, ui_type, 60))
        b.wait_until(lambda: [m[0] for m in _markers(b) if m[2]] == ["M_60"],
                     what="%s: the tap selecting M_60 (%r)" % (ui_type, _markers(b)))
        assert b.py(FRAME) == 1, (ui_type, b.py(FRAME))
