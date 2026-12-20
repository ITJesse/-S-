# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Tool tests made from Blender's own data (sculpt, 12-15; the plan review's stage 4, T1).

Not from memory: a mode's tools are read from Blender's tool system
(`VIEW3D_PT_tools_active.tools_from_context`) with each tool's keymap and its items (the default
keyconfig), and one bench test is made per tool:

1. pick the tool at its handle in Touch's tool column (the button that carries the tool's id; a
   tool inside a group: a long press on the group's button, then its row; a button below the
   column's fold: the column scrolled to it first);
2. check Blender's active tool is that tool;
3. do the tool's basic gesture with the Pencil, as its keymap's first plain left-button item
   says: a CLICK (or a PRESS that the same operator also has as a CLICK) is a tap, a PRESS or a
   CLICK_DRAG is a drag (a small bent path, so a lasso encloses something);
4. check that one of the tool's own operators ran or the data changed: the operator is modal
   now (`Window.modal_operators`), or it is the window manager's last operator, or the undo
   stack has a new step, or the mode's data differs (`Mode.fingerprint`).

A brush tool has no keymap of its own: its operators are the mode's paint keymap's
(`Mode.brush_keymaps`), read from the same keyconfig.

The list of tools a test file was made from is kept beside it (`tool_lists/<mode>.json`, written
by `write_list`, which only a person runs: `SHARIT_TOOLS_WRITE=1`); a test checks it is still what
Blender says, so a tool Blender adds or drops fails loudly, and the tests never drift from the
data. `make(mode, globals())` in a test file defines the tests.
"""

import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))

AREA = ("import bpy\n_w = bpy.context.window\n"
        "_a = max((a for a in _w.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)\n"
        "_r = [r for r in _a.regions if r.type == 'WINDOW'][0]\n")

# The mode's tools as Blender's toolbar lists them (None: a separator; a group's tools share a
# `group` number above 0), each with its keymap's items from the default keyconfig.
TOOLS = AREA + r'''
from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active as _T
_kc = bpy.context.window_manager.keyconfigs.default
def _items(name):
    k = _kc.keymaps.get(name) if name else None
    return [[i.idname, i.type, i.value, int(i.shift), int(i.ctrl), int(i.alt)]
            for i in k.keymap_items if i.active] if k else []
_out = []
def _one(t, group):
    km = t.keymap[0] if t.keymap else None
    _out.append({"id": t.idname, "label": t.label, "group": group, "keymap": km, "items": _items(km),
                 "brush": bool(t.options and "USE_BRUSHES" in t.options)})
with bpy.context.temp_override(window=_w, area=_a, region=_r):
    _g = 0
    for item in _T.tools_from_context(bpy.context):
        if item is None:
            continue
        if type(item) is tuple:
            _g += 1
            for t in item:
                if t is not None:
                    _one(t, _g)
        else:
            _one(item, 0)
result = {"mode": bpy.context.mode, "tools": _out,
          "brush_items": [i for name in %(brush_keymaps)r for i in _items(name)]}
'''

ACTIVE = AREA + ("from bl_ui.space_toolsystem_common import ToolSelectPanelHelper as _H\n"
                 "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
                 "    _t = _H.tool_active_from_context(bpy.context)\n"
                 "result = _t.idname if _t else None\n")

# What ran: the modal operators now, the last operator, the undo stack.
RAN = ("import bpy, _sharit_frame\n_w = bpy.context.window\n_o = bpy.context.window_manager.operators\n"
       "_names, _at = _sharit_frame.undo_steps()\n"
       "result = {'modal': [m.bl_idname for m in _w.modal_operators],\n"
       "          'last': _o[-1].bl_idname if len(_o) else None, 'count': len(_o),\n"
       "          'undo': list(_names), 'undo_at': _at}\n")


def _op_id(rna_id):
    """`GREASE_PENCIL_OT_brush_stroke` as the keymap spells it, `grease_pencil.brush_stroke`."""
    if "_OT_" not in rna_id:
        return rna_id
    module, name = rna_id.split("_OT_", 1)
    return module.lower() + "." + name


class Mode:
    """One mode's set-up for its tool tests. `key`: the list's file name. `open(b)` leaves Touch
    in the mode with something to work on, `close(b)` puts Blender back. `brush_keymaps`: the
    mode's paint keymaps (a brush tool's operators). `fingerprint`: Python whose `result` is the
    mode's data a tool can change. `tap` and `drag`: where the gestures go, as fractions of the
    3D view (left to right, top to bottom). `prepare`: for the tools that need more than the
    mode's scene (the manual says what), a tool's id to a function of `b` run before the tool is
    picked (set up, not under test). `changes`: a tool's id to the fingerprint's keys its gesture
    must change, for a tool whose operator and undo step alone would not show it did its job (a
    select tool must change the selection). `start`: a tool's id to a function of `b`, run after
    the pick, that sets up and returns where its drag starts (fractions of the 3D view), for a gizmo tool whose
    gizmo Blender draws at a place the test can find; the drag keeps `drag`'s shape. `not_yet`:
    a tool's id to why it is not yet proven by touch; its test passes only while the tool still
    fails that way (the fallback select ran), and fails, asking to be moved to the passes, the
    day it works."""

    def __init__(self, key, context_mode, open, close, brush_keymaps, fingerprint, tap, drag,
                 prepare=None, changes=None, start=None, not_yet=None):
        self.key, self.context_mode = key, context_mode
        self.open, self.close = open, close
        self.brush_keymaps, self.fingerprint = brush_keymaps, fingerprint
        self.tap, self.drag = tap, drag
        self.prepare = prepare or {}
        self.changes = changes or {}
        self.start = start or {}
        self.not_yet = not_yet or {}

    @property
    def list_path(self):
        return os.path.join(HERE, "tool_lists", self.key + ".json")

    def read(self, b):
        """The mode's tools from the running Blender (the mode open)."""
        return b.py(TOOLS % {"brush_keymaps": tuple(self.brush_keymaps)})

    def listed(self):
        with open(self.list_path) as f:
            return json.load(f)


def operators_of(tool, data):
    """The operators a tool's gesture may run: its keymap's left-button items, or for a brush
    tool with no keymap the mode's paint keymap's."""
    items = tool["items"] or (data["brush_items"] if tool["brush"] else [])
    return [i for i in items if i[1] == "LEFTMOUSE"]


def gesture_of(tool, data):
    """ "tap" or "drag", from the first left-button item with no modifier key."""
    # (A modifier is 1 when the item wants the key held, 0 when it wants it up and -1 when it
    # takes either: Blender's "any". Only a wanted key keeps an item from a plain gesture.)
    items = [i for i in operators_of(tool, data) if not (i[3] > 0 or i[4] > 0 or i[5] > 0)]
    if not items:
        return None
    op, _type, value = items[0][:3]
    if value == "CLICK":
        return "tap"
    if value == "PRESS" and any(i[0] == op and i[2] == "CLICK" for i in items):
        return "tap"
    return "drag"


def _button(b, ident):
    """The tool column's button with this id, scrolled into view when it is below the column's
    fold (the column is a list a person scrolls: `SHToolScrollView`); [] when there is none."""
    found = b.find(ident=ident)
    if found or not b.find(ident=ident, shown=False, refresh=False):
        return found
    column = b.find(cls="SHToolScrollView", refresh=False)
    assert column, "%s's button is out of sight and the tool column is no list to scroll" % ident
    return [b.scroll_to(column[0], step=200.0, ident=ident)]


def pick(b, tool, tools):
    """The tool picked at its handle in Touch's tool column; returns how ("button" or "group")."""
    found = _button(b, tool["id"])
    how = "button"
    if not found:
        assert tool["group"], "%s has no button in the tool column" % tool["label"]
        mates = [t["id"] for t in tools if t["group"] == tool["group"]]
        shown = [v for m in mates for v in _button(b, m)]
        assert shown, "no button of %s's group (%s) is in the tool column" % (tool["label"], mates)
        before = {v["a"] for v in b.views()}
        b.long_press(shown[0], ms=900, settle=0.6)
        rows = [v for v in b.find(text=tool["label"]) if v["a"] not in before] or \
               [v for v in b.find(ident=tool["id"]) if v["a"] not in before]
        assert rows, "a long press on %s's group button showed no row for it" % tool["label"]
        b.tap(rows[0])
        how = "group"
    else:
        b.tap(found[0])
    time.sleep(0.5)
    active = b.py(ACTIVE)
    assert active == tool["id"], "picked %s at its handle; Blender's active tool is %r" % (
        tool["label"], active)
    return how


def _is_select(op):
    """A select operator (`view3d.select_box`, `mesh.select_all`, `gpencil.select_lasso`...)."""
    return op.split(".", 1)[-1].startswith("select")


def _did(tool_ops, before, after, data_before, data_after):
    """Why the tool is judged to have worked: a list of reasons, empty when nothing shows it."""
    why = []
    modal = [_op_id(m) for m in after["modal"]]
    for op in tool_ops:
        if op in modal:
            why.append("%s is running (modal)" % op)
    if after["count"] != before["count"] or after["last"] != before["last"]:
        if after["last"] and _op_id(after["last"]) in tool_ops:
            why.append("%s is the last operator" % _op_id(after["last"]))
    if after["undo"] != before["undo"] or after["undo_at"] != before["undo_at"]:
        new = after["undo"][len(before["undo"]):] or after["undo"][-1:]
        why.append("a new undo step (%s)" % ", ".join(new))
    if data_before != data_after:
        why.append("the data changed (%s)" % ", ".join(
            k for k in data_before if data_before[k] != data_after.get(k)))
    return why


def run_tool(b, mode, tool, data):
    """One tool's test: pick, gesture, check. Returns a line for the record."""
    ops = sorted({i[0] for i in operators_of(tool, data)})
    gesture = gesture_of(tool, data)
    assert gesture, "%s has no left-button keymap item to make a gesture from (keymap %r)" % (
        tool["label"], tool["keymap"])
    if tool["id"] in mode.prepare:
        mode.prepare[tool["id"]](b)
    how = pick(b, tool, data["tools"])
    path = mode.drag
    if tool["id"] in mode.start:
        # After the pick: a tool's gizmo is drawn only while the tool is active.
        x, y = mode.start[tool["id"]](b)
        path = [(x + px - mode.drag[0][0], y + py - mode.drag[0][1]) for px, py in mode.drag]
    before, data_before = b.py(RAN), b.py(mode.fingerprint)
    if gesture == "tap":
        b.pencil_tap(b.view3d_point(*mode.tap))
    else:
        b.pencil_path([b.view3d_point(*p) for p in path], ms=700, pressure=0.6, settle=0.2)
    time.sleep(0.6)
    after = b.py(RAN)
    if after["modal"]:
        # A tool that waits for a confirm (a primitive): Return confirms it, as on a keyboard.
        b.key("RETURN")
        time.sleep(0.5)
    data_after = b.py(mode.fingerprint)
    why = _did(ops, before, after, data_before, data_after)
    if b.py(RAN)["modal"]:
        b.key("ESC")
    assert why, ("%s (%s, picked by its %s): a Pencil %s did nothing: none of %s ran, no undo "
                 "step, the data is the same" % (tool["label"], tool["id"], how, gesture, ops))
    # A drag that misses a gizmo tool's gizmo goes to the fallback select tool (Blender's design):
    # its undo step and selection change are not the tool's work.
    last = _op_id(after["last"]) if after["last"] else None
    if last and last not in ops and _is_select(last) and not any(_is_select(o) for o in ops):
        raise AssertionError("%s (%s, picked by its %s): a Pencil %s ran %s, the fallback select "
                             "tool, not the tool (%s)" % (tool["label"], tool["id"], how, gesture,
                                                          last, ops))
    unchanged = [k for k in mode.changes.get(tool["id"], ())
                 if data_before.get(k) == data_after.get(k)]
    assert not unchanged, ("%s (%s, picked by its %s): a Pencil %s ran (%s) but did not change "
                           "%s: %r" % (tool["label"], tool["id"], how, gesture, "; ".join(why),
                                       unchanged, [data_before.get(k) for k in unchanged]))
    return "%s: %s by its %s, a %s: %s" % (tool["label"], tool["id"], how, gesture, "; ".join(why))


def _not_yet(b, mode, tool, data):
    """A tool not yet proven by touch: it must still fail as known (the fallback select ran)."""
    try:
        line = run_tool(b, mode, tool, data)
    except AssertionError as e:
        if "the fallback select tool" not in str(e):
            raise
        return "%s: NOT YET PROVEN BY TOUCH (%s): %s" % (
            tool["label"], mode.not_yet[tool["id"]], str(e).split(": ", 1)[-1])
    raise AssertionError("%s (%s) now works by touch (%s): move it from `not_yet` to the passes"
                         % (tool["label"], tool["id"], line))


def write_list(b, mode):
    """(A person's step, `SHARIT_TOOLS_WRITE=1`.) The mode's tools from Blender to its list."""
    mode.open(b)
    try:
        data = mode.read(b)
    finally:
        mode.close(b)
    with open(mode.list_path, "w") as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.write("\n")
    return data


def make(mode, scope):
    """Defines in `scope` (a test file's `globals()`) the list's check and one test per tool."""
    name = mode.key

    def list_is_blenders(b):
        """The list the tests were made from is what Blender's tool system and keyconfig say
        now (the tools, their order and groups, their keymaps' items)."""
        if os.environ.get("SHARIT_TOOLS_WRITE"):
            write_list(b, mode)
        b.reset("TOUCH")
        mode.open(b)
        try:
            now = mode.read(b)
        finally:
            mode.close(b)
        listed = mode.listed()
        assert now["mode"] == mode.context_mode, "the mode is %r" % now["mode"]
        mine = [t["id"] for t in listed["tools"]]
        theirs = [t["id"] for t in now["tools"]]
        assert mine == theirs, "Blender's tools changed: added %s, dropped %s" % (
            [t for t in theirs if t not in mine], [t for t in mine if t not in theirs])
        assert listed == now, "a tool's keymap or group changed: %s" % (
            [t["id"] for t, u in zip(listed["tools"], now["tools"]) if t != u] or "the brush keymap")
    scope["test_tools_%s_list_is_blenders" % name] = list_is_blenders

    if not os.path.exists(mode.list_path):
        return
    data = mode.listed()
    for tool in data["tools"]:
        def test(b, _tool=tool):
            b.reset("TOUCH")
            mode.open(b)
            try:
                if _tool["id"] in mode.not_yet:
                    line = _not_yet(b, mode, _tool, data)
                else:
                    line = run_tool(b, mode, _tool, data)
            finally:
                mode.close(b)
            record = os.environ.get("SHARIT_TOOLS_OUT")
            if record:
                with open(record, "a") as f:
                    f.write(line + "\n")
        test.__doc__ = "%s (%s): picked in Touch's tool column, its basic gesture works." % (
            tool["label"], tool["id"])
        if tool["id"] in mode.not_yet:
            test.__doc__ = "%s (%s): NOT YET PROVEN BY TOUCH: %s" % (
                tool["label"], tool["id"], mode.not_yet[tool["id"]])
        scope["test_tools_%s_%s" % (name, tool["id"].replace(".", "_").replace(" ", "_").lower())] = test
