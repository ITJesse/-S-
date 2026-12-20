# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-13; for the ledger, stage 3 of the 12-14 plan) The audit probe: what of
Blender's own drawing shows in Touch when menus, header popovers and operator popups open.

Bench only, and it runs only when asked: with `SHARIT_AUDIT_OUT` set to a file, each test appends
one JSON line per thing it opened; without it every test returns at once (an ordinary run costs
nothing). It takes about half an hour for the first four tests; the 3D view's other contexts
(`test_audit_3d_view_other_contexts`, sculpt 12-14) about as long again.

Each menu (`*_MT_*` of the editor) and each header popover (`*_PT_*`, region HEADER) is opened in
its editor, as the main editor, through the hook every Touch button and long press goes through
(`popup_block_native`, here by `wm.call_menu` / `wm.call_panel`); then a sample of every operator
popup kind, tooltips (the Pencil held over a node's buttons) and F2 with a hardware keyboard.
A row: `editor`, `what`, `kind`, `native` (the kit's popup classes up), `sheets` (view classes
that came with it: a native sheet or alert), `blender_rows` and `short` (Blender's own count of the panel's or menu's controls,
`probe_blender_rows.py`, and whether the native popup holds fewer), `rows`, `controls` and `empty` (what the native popups hold:
their row views added up, and whether one holds nothing at all; both null with no native popup:
a row with `native` filled and `empty` true is "opens empty", not native), `blender_drawn` (Blender's popups that show, from
`Bench.blender_drawn`: `blocks`, `points` of 9, `region`), `trace` (the hook's own lines, e.g.
"popover ... kept Blender's: ..."; each reason is traced once per launch) and `error` (a poll that
failed: the menu or operator did not open in that context).

The first audit's rows and table: `notes/interface-1213-blender-drawn-audit.md`."""

import json
import os
import time

import probe_blender_rows as rows_count

OUT = os.environ.get("SHARIT_AUDIT_OUT")
TRACE = "sharit_trace.log"

# (label, area type, ui_type or None, mode, menu prefixes, header-panel space or None)
EDITORS = [
    ("3D Object", "VIEW_3D", None, "OBJECT",
     ("VIEW3D_MT_", "TOPBAR_MT_", "WM_MT_", "SCREEN_MT_"), "VIEW_3D"),
    ("3D Edit Mesh", "VIEW_3D", None, "EDIT",
     ("VIEW3D_MT_edit_mesh", "VIEW3D_MT_select_edit_mesh", "VIEW3D_MT_uv_map"), None),
    ("3D Sculpt", "VIEW_3D", None, "SCULPT",
     ("VIEW3D_MT_sculpt", "VIEW3D_MT_mask", "VIEW3D_MT_face_sets"), None),
    ("Image", "IMAGE_EDITOR", "IMAGE_EDITOR", "OBJECT", ("IMAGE_MT_", "MASK_MT_"),
     "IMAGE_EDITOR"),
    ("UV", "IMAGE_EDITOR", "UV", "EDIT", ("IMAGE_MT_uv", "IMAGE_MT_select"), None),
    ("Shader", "NODE_EDITOR", "ShaderNodeTree", "OBJECT", ("NODE_MT_",), "NODE_EDITOR"),
    ("Geometry", "NODE_EDITOR", "GeometryNodeTree", "OBJECT", ("NODE_MT_",), None),
    ("Sequencer", "SEQUENCE_EDITOR", None, "OBJECT", ("SEQUENCER_MT_",), "SEQUENCE_EDITOR"),
    ("Clip", "CLIP_EDITOR", None, "OBJECT", ("CLIP_MT_",), "CLIP_EDITOR"),
    ("Dope Sheet", "DOPESHEET_EDITOR", None, "OBJECT",
     ("DOPESHEET_MT_", "ANIM_MT_", "MARKER_MT_"), "DOPESHEET_EDITOR"),
    ("Graph", "GRAPH_EDITOR", None, "OBJECT", ("GRAPH_MT_",), "GRAPH_EDITOR"),
    ("NLA", "NLA_EDITOR", None, "OBJECT", ("NLA_MT_",), "NLA_EDITOR"),
    ("Text", "TEXT_EDITOR", None, "OBJECT", ("TEXT_MT_",), "TEXT_EDITOR"),
    ("Console", "CONSOLE", None, "OBJECT", ("CONSOLE_MT_",), None),
    ("Outliner", "OUTLINER", None, "OBJECT", ("OUTLINER_MT_",), "OUTLINER"),
    ("File Browser", "FILE_BROWSER", None, "OBJECT", ("FILEBROWSER_MT_", "ASSETBROWSER_MT_"),
     "FILE_BROWSER"),
    ("Spreadsheet", "SPREADSHEET", None, "OBJECT", ("SPREADSHEET_MT_",), "SPREADSHEET"),
    ("Info", "INFO", None, "OBJECT", ("INFO_MT_",), None),
]

# (label, kind, editor label, call): a sample of each popup kind Blender has.
OPERATORS = [
    ("Delete objects (X)", "confirm (C)", "3D Object",
     "bpy.ops.object.delete('INVOKE_DEFAULT', confirm=True)"),
    ("Purge unused data", "props dialog (C)", "3D Object",
     "bpy.ops.outliner.orphans_purge('INVOKE_DEFAULT')"),
    ("Set Origin", "menu invoke (C)", "3D Object",
     "bpy.ops.object.origin_set('INVOKE_DEFAULT')"),
    ("Link to Collection", "enum search (C)", "3D Object",
     "bpy.ops.object.collection_link('INVOKE_DEFAULT')"),
    ("Select Random", "props popup (C)", "3D Object",
     "bpy.ops.object.select_random('INVOKE_DEFAULT')"),
    ("Apply Transform", "props popup confirm (C)", "3D Object",
     "bpy.ops.object.transform_apply('INVOKE_DEFAULT')"),
    ("Menu Search (F3)", "search", "3D Object", "bpy.ops.wm.search_menu('INVOKE_DEFAULT')"),
    ("Operator Search", "search", "3D Object", "bpy.ops.wm.search_operator('INVOKE_DEFAULT')"),
    ("Rename active (F2's panel)", "panel popup", "3D Object",
     "bpy.ops.wm.call_panel(name='TOPBAR_PT_name', keep_open=False)"),
    ("Delete (Edit Mesh, X)", "menu invoke (C)", "3D Edit Mesh",
     "bpy.ops.mesh.delete('INVOKE_DEFAULT')"),
    ("Bake Action", "props dialog (Python)", "3D Object", "bpy.ops.nla.bake('INVOKE_DEFAULT')"),
    ("A label popup", "popup_menu (Python)", "3D Object",
     "bpy.context.window_manager.popup_menu("
     "lambda self, context: self.layout.label(text='Probe'), title='Probe')"),
    ("Pie (Shading, Z)", "pie", "3D Object",
     "bpy.ops.wm.call_menu_pie(name='VIEW3D_MT_shading_pie')"),
    ("Add Node search", "search", "Shader",
     "bpy.ops.wm.search_single_menu('INVOKE_DEFAULT', menu_idname='NODE_MT_add')"),
    ("Empty Quick Favorites", "menu (empty)", "3D Object",
     "bpy.ops.wm.call_menu(name='SCREEN_MT_user_menu')"),
    ("A Python button's error", "report", "3D Object",
     "bpy.ops.sharit.audit_error('INVOKE_DEFAULT')"),
]

ERROR_OP = """
import bpy
class SHARIT_OT_audit_error(bpy.types.Operator):
    bl_idname = "sharit.audit_error"
    bl_label = "Audit Error"
    def invoke(self, context, event):
        raise ValueError("the probe's error")
if not hasattr(bpy.types, "SHARIT_OT_audit_error"):
    bpy.utils.register_class(SHARIT_OT_audit_error)
result = 1
"""

SETUP = """
import bpy
w = bpy.context.window_manager.windows[0]
a = max(w.screen.areas, key=lambda a: a.width * a.height)
if a.type != %(type)r:
    a.type = %(type)r
if %(ui)r and a.ui_type != %(ui)r:
    a.ui_type = %(ui)r
ob = bpy.data.objects.get('Cube')
v = [x for x in w.screen.areas if x.type == 'VIEW_3D'] or [a]
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    with bpy.context.temp_override(window=w, area=v[0]):
        bpy.ops.object.mode_set(mode='OBJECT')
if ob:
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
if %(mode)r != 'OBJECT' and ob:
    with bpy.context.temp_override(window=w, area=v[0]):
        bpy.ops.object.mode_set(mode=%(mode)r)
result = 1
"""

IN_MAIN = """
import bpy
w = bpy.context.window_manager.windows[0]
a = max(w.screen.areas, key=lambda a: a.width * a.height)
r = [r for r in a.regions if r.type == 'WINDOW'][0]
with bpy.context.temp_override(window=w, area=a, region=r):
%s
result = 1
"""


def _write(row):
    if not OUT:
        return  # (`test_the_probe_says_what_a_native_popover_holds` looks without a rows file.)
    with open(OUT, "a") as f:
        f.write(json.dumps(row) + "\n")


def _trace_size(b):
    try:
        return os.path.getsize(os.path.join(b.run, TRACE))
    except OSError:
        return 0


def _trace_since(b, start):
    try:
        with open(os.path.join(b.run, TRACE), "rb") as f:
            f.seek(start)
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    words = ("Blender's", "stays", "native")
    return [line.split(" ", 1)[-1] for line in text.splitlines()
            if "popup:" in line and any(w in line for w in words)][:6]


def _popups_drawn(b):
    return [{"blocks": r.get("blocks"), "points": r.get("points"), "region": r.get("region")}
            for r in b.blender_drawn() if r.get("popup")]


def _native_holds(b):
    """What the native popups on screen hold (-=S=-, editors, 12-16: a native popover can open
    with nothing in it, or with fewer controls than Blender's panel, and "a native container
    opened" does not say so): `(rows, controls, empty)`, the row views and the controls of every
    native popup added up, and whether one of them holds nothing at all (no row, no control, no
    text: `Bench.native_popup_contents`). All `None` with no native popup, so a Blender-drawn or
    sheet row says nothing about rows."""
    holds = b.native_popup_contents(refresh=False)
    if not holds:
        return None, None, None
    return (sum(h["rows"] for h in holds), max(sum(h["controls"] for h in holds), _controls_all(b)),
            any(h["empty"] for h in holds))


def _menu_entries_scrolled(b):
    """A native menu's entries, the menu dragged to its end: how many different texts its row
    cells showed on the way."""
    seen = set()
    for _ in range(8):
        cells = [v for v in b.views() if v.reachable and v.text and "Cell" in (v.cls or "")]
        new = {v.text for v in cells} - seen
        seen |= new
        if not new or len(cells) < 2:
            break
        ordered = sorted(cells, key=lambda v: v.frame[1])
        low, high = ordered[-1], ordered[0]
        x = low.frame[0] + low.frame[2] / 2.0
        b.drag((x, low.frame[1] + 10.0), (x, high.frame[1] + 10.0), ms=400)
        time.sleep(0.5)
    return len(seen)


_CONTROL_WORDS = ("Button", "Switch", "Toggle", "Slider", "Field", "Segment", "Stepper", "Curve",
                  "Wheel", "Swatch", "Picker")


def _controls_all(b):
    """The native popups' controls, those below a scrolling popover's fold too
    (`native_popup_contents` counts what shows; a tall popover would read as short of rows)."""
    total = 0
    for popup in [v for v in b.views(refresh=False) if v.cls in b.POPUP_CLASSES]:
        total += len([v for v in b.find(inside=popup, shown=False, refresh=False)
                      if v.cls.startswith(("SK", "SH")) and any(k in v.cls for k in _CONTROL_WORDS)])
    return total


BLENDER_ROWS = rows_count.COUNT + """
w = bpy.context.window_manager.windows[0]
a = max(w.screen.areas, key=lambda a: a.width * a.height)
r = [r for r in a.regions if r.type == 'WINDOW'][0]
with bpy.context.temp_override(window=w, area=a, region=r):
    result = blender_rows(__WHAT__, bpy.context)
"""


def _blender_rows(b, what):
    """Blender's own count of controls in the panel or menu `what`, in the editor's context
    (`probe_blender_rows.py` says what counts), and why not when it can't be counted."""
    if "_PT_" not in what and "_MT_" not in what:
        return None, "not a panel or menu type"
    try:
        count, why = b.py(BLENDER_ROWS.replace("__WHAT__", repr(what)), timeout=15.0)
    except Exception as e:  # noqa: BLE001 (a probe: any failure is a row)
        return None, (str(e).splitlines()[-1][:120] if str(e) else type(e).__name__)
    return count, why


def _close(b):
    """Esc, as a keyboard closes Blender's popups and the native ones with them; then a tap
    outside for a native popup that stayed."""
    for _ in range(3):
        if not [v for v in b.views() if v.cls in b.POPUP_CLASSES] and not _popups_drawn(b):
            return
        b.key("ESC", settle=0.4)
    for _ in range(2):
        if not [v for v in b.views() if v.cls in b.POPUP_CLASSES]:
            return
        b.tap((40, 1000), settle=0.5)


def _look(b, editor, what, kind, call):
    blender_rows, blender_rows_why = _blender_rows(b, what)
    start = _trace_size(b)
    before = {v.cls for v in b.views()}
    error = None
    try:
        b.py(IN_MAIN % "\n".join("    " + line for line in call.splitlines()), timeout=15.0)
    except Exception as e:  # noqa: BLE001 (a probe: any failure is a row)
        error = str(e).splitlines()[-1][:160] if str(e) else type(e).__name__
    time.sleep(0.7)
    views = b.views()
    native = sorted({v.cls for v in views if v.cls in b.POPUP_CLASSES})
    sheets = sorted({v.cls for v in views} - before - {None})
    rows, controls, empty = _native_holds(b)
    # "short": the native popup holds fewer rows and fewer controls than Blender's panel has
    # controls (a menu's entries are rows, a popover's settings are controls in rows).
    short = (None if rows is None or blender_rows is None
             else max(rows, controls) < blender_rows)
    if short and kind == "menu":
        # (The master, 12-16) A long menu makes its cells as they scroll into view: scrolled to
        # its end once and its entries counted by their texts, before it is called short.
        rows = max(rows, _menu_entries_scrolled(b))
        short = max(rows, controls) < blender_rows
    row = {"editor": editor, "what": what, "kind": kind, "native": native, "sheets": sheets[:12],
           "rows": rows, "controls": controls, "empty": empty,
           "blender_rows": blender_rows, "blender_rows_why": blender_rows_why, "short": short,
           "blender_drawn": _popups_drawn(b), "trace": _trace_since(b, start), "error": error}
    _write(row)
    _close(b)
    return row


def _editor(b, e):
    _label, area, ui, mode, _prefixes, _space = e
    b.py(SETUP % {"type": area, "ui": ui, "mode": mode}, timeout=30.0)
    time.sleep(1.0)


def test_the_probe_says_what_a_native_popover_holds(b):
    """-=S=- (editors, 12-16) The probe's own check, and the one test here that always runs: a
    row says how many rows a native popover holds and whether it opened empty (12-15: the
    Sequencer's snapping popover and three node-tool popovers opened native and empty, and the
    probe called them native), and says neither for a popover Blender draws."""
    b.reset()
    try:
        _editor(b, ("Sequencer", "SEQUENCE_EDITOR", None, "OBJECT", (), None))
        row = _look(b, "Sequencer", "SEQUENCER_PT_overlay", "header popover",
                    "bpy.ops.wm.call_panel(name='SEQUENCER_PT_overlay')")
        assert row["native"] and not row["blender_drawn"], row
        assert row["empty"] is False and row["rows"] > 0, "a native popover with no rows: %r" % row
        # (Called by name the Sequencer's Snapping popover stays Blender's; its header button
        # opens Touch's own description of it.)
        row = _look(b, "Sequencer", "SEQUENCER_PT_snapping", "header popover",
                    "bpy.ops.wm.call_panel(name='SEQUENCER_PT_snapping')")
        assert row["blender_drawn"] and not row["native"], row
        assert row["rows"] is None and row["empty"] is None, row
        # Blender's count opens the parts that start closed (Playback's "Editors": the nine
        # Play In switches), which Blender's own block does not hold until a click opens them.
        _editor(b, [e for e in EDITORS if e[0] == "Dope Sheet"][0])
        count, why = _blender_rows(b, "TIME_PT_playback")
        assert count is not None and count >= 19, (count, why)
    finally:
        b.reset()


# -=S=- (editors, 12-16) Draws the probe could not count because its editor lacked what they
# read (a brush's mode, a mask, a node tree's interface item, the Sequencer's scene and an active
# effect strip): the same look in a context that has it. Each: (label, the `EDITORS` label to set
# up, Python run in the main area after it (`w`, `a` there), [(name, kind)]).
_MORE = [
    ("3D Sculpt", "3D Sculpt", "pass", [("VIEW3D_PT_mesh_paint_automasking", "header popover")]),
    ("Image (a mask with a layer)", "Image",
     "_m = bpy.data.masks.new('Mask')\n_m.layers.new(name='Layer')\n"
     "a.spaces.active.mode = 'MASK'\na.spaces.active.mask = _m",
     [("MASK_MT_move_to_layer", "menu")]),
    ("Geometry (a group with an interface item)", "Geometry",
     "_t = bpy.data.node_groups.new('Group', 'GeometryNodeTree')\n"
     "_i = _t.interface.new_socket('Value', in_out='INPUT', socket_type='NodeSocketFloat')\n"
     "_t.interface.active = _i\na.spaces.active.pin = True\na.spaces.active.node_tree = _t",
     [("NODE_MT_node_tree_interface_context_menu", "menu"),
      ("NODE_MT_node_tree_interface_new_item", "menu")]),
    ("Sequencer (an effect strip active)", "Sequencer",
     "_s = bpy.context.scene\nw.workspace.sequencer_scene = _s\n"
     "_e = _s.sequence_editor_create()\n"
     "_c = _e.strips.new_effect(name='Color', type='COLOR', channel=1, frame_start=1, length=40)\n"
     "_e.active_strip = _c",
     [("SEQUENCER_MT_strip_effect_change", "menu"), ("SEQUENCER_MT_view_pie", "menu")]),
]


def test_audit_contexts_the_count_needed(b):
    if not OUT:
        return
    for label, editor, make, looks in _MORE:
        b.reset()
        _editor(b, [e for e in EDITORS if e[0] == editor][0])
        b.py(IN_MAIN % "\n".join("    " + line for line in make.splitlines()), timeout=20.0)
        time.sleep(1.0)
        for name, kind in looks:
            call = (_MENU if kind == "menu" else _PANEL) % name
            _look(b, label, name, kind, call)
    b.reset()


def test_audit_menus_and_popovers(b):
    if not OUT:
        return
    b.reset()
    for e in EDITORS:
        label, _area, _ui, _mode, prefixes, space = e
        _editor(b, e)
        names = b.py("import bpy\nresult = sorted(n for n in dir(bpy.types) if n.startswith(%r)"
                     " and '_MT_' in n and issubclass(getattr(bpy.types, n), bpy.types.Menu))"
                     % (prefixes,))
        for name in names:
            _look(b, label, name, "menu", "bpy.ops.wm.call_menu(name=%r)" % name)
        if space:
            panels = b.py("import bpy\nT = bpy.types\nresult = sorted(n for n in dir(T) if '_PT_'"
                          " in n and issubclass(getattr(T, n), T.Panel) and"
                          " getattr(getattr(T, n), 'bl_space_type', '') == %r and"
                          " getattr(getattr(T, n), 'bl_region_type', '') == 'HEADER')" % space)
            for name in panels:
                _look(b, label, name, "header popover", "bpy.ops.wm.call_panel(name=%r)" % name)
        b.reset()


# -=S=- (sculpt, 12-14; the ledger's unmeasured 3D view rows) The 3D view's other contexts: 37 of
# its menus and header popovers did not open in Object, Edit Mesh or Sculpt, their poll wants
# another object, mode or view setting. Each entry: (label, `make`: Python that leaves the object
# to work on active (run in Object Mode, the cube there), mode or None, `after`: Python run in the
# mode (a view setting the poll reads), menu prefixes opened whole, names opened one by one).
# Bench only; set up by Blender's own operators, never under test.
_ADD = ("bpy.ops.object.select_all(action='DESELECT')\n"
        "bpy.ops.object.%s\n")
_GP = ("bpy.ops.object.select_all(action='DESELECT')\n"
       "bpy.ops.object.grease_pencil_add(type='STROKE')\n")
_SHADING = "a.spaces.active.shading.type = %r\n"
CONTEXTS_3D = [
    ("3D Edit Armature", _ADD % "armature_add()", "EDIT", "",
     ("VIEW3D_MT_edit_armature", "VIEW3D_MT_select_edit_armature", "VIEW3D_MT_armature"),
     ("VIEW3D_MT_bone_collections", "VIEW3D_PT_overlay_bones")),
    ("3D Pose", _ADD % "armature_add()", "POSE", "",
     ("VIEW3D_MT_pose", "VIEW3D_MT_select_pose", "VIEW3D_MT_bone"),
     ("VIEW3D_MT_bone_collections", "VIEW3D_PT_overlay_bones")),
    ("3D Edit Curve",
     "bpy.ops.object.select_all(action='DESELECT')\nbpy.ops.curve.primitive_bezier_curve_add()\n",
     "EDIT", "", ("VIEW3D_MT_edit_curve", "VIEW3D_MT_select_edit_curve"),
     ("VIEW3D_PT_overlay_edit_curve",)),
    ("3D Edit Surface",
     "bpy.ops.object.select_all(action='DESELECT')\nbpy.ops.surface.primitive_nurbs_surface_surface_add()\n",
     "EDIT", "", ("VIEW3D_MT_edit_surface", "VIEW3D_MT_select_edit_surface"), ()),
    ("3D Edit Text", "bpy.ops.object.select_all(action='DESELECT')\nbpy.ops.object.text_add()\n",
     "EDIT", "", ("VIEW3D_MT_edit_font", "VIEW3D_MT_select_edit_text"), ()),
    ("3D Edit Metaball",
     "bpy.ops.object.select_all(action='DESELECT')\nbpy.ops.object.metaball_add(type='BALL')\n",
     "EDIT", "", ("VIEW3D_MT_edit_meta", "VIEW3D_MT_select_edit_metaball"), ()),
    ("3D Edit Lattice", _ADD % "add(type='LATTICE')", "EDIT", "",
     ("VIEW3D_MT_edit_lattice", "VIEW3D_MT_select_edit_lattice"), ()),
    ("3D Edit Curves (hair)",
     "bpy.ops.object.select_all(action='DESELECT')\nbpy.ops.object.curves_random_add()\n", "EDIT", "",
     ("VIEW3D_MT_edit_curves", "VIEW3D_MT_select_edit_curves"), ("VIEW3D_PT_overlay_edit_curves",)),
    ("3D Sculpt Curves",
     "bpy.ops.object.select_all(action='DESELECT')\nbpy.ops.object.curves_random_add()\n",
     "SCULPT_CURVES", "", ("VIEW3D_MT_sculpt_curves", "VIEW3D_MT_select_sculpt_curves"),
     ("VIEW3D_PT_overlay_sculpt_curves",)),
    ("3D Edit Mesh overlays", "", "EDIT", "", (),
     ("VIEW3D_PT_overlay_edit_mesh", "VIEW3D_PT_overlay_edit_mesh_shading",
      "VIEW3D_PT_overlay_edit_mesh_measurement", "VIEW3D_PT_overlay_edit_mesh_normals",
      "VIEW3D_PT_overlay_edit_mesh_freestyle")),
    ("3D Sculpt overlays", "", "SCULPT", "", (),
     ("VIEW3D_PT_overlay_sculpt", "VIEW3D_MT_brush_context_menu",
      "VIEW3D_MT_mesh_paint_automasking_pie")),
    ("3D Vertex Paint", "", "VERTEX_PAINT", "", ("VIEW3D_MT_paint_vertex", "VIEW3D_MT_select_paint"),
     ("VIEW3D_PT_overlay_vertex_paint", "VIEW3D_MT_brush_context_menu")),
    ("3D Weight Paint", "", "WEIGHT_PAINT", "", ("VIEW3D_MT_paint_weight",),
     ("VIEW3D_PT_overlay_weight_paint", "VIEW3D_MT_brush_context_menu")),
    ("3D Texture Paint", "", "TEXTURE_PAINT", "", (),
     ("VIEW3D_PT_overlay_texture_paint", "VIEW3D_PT_slots_projectpaint",
      "VIEW3D_PT_stencil_projectpaint", "VIEW3D_PT_slots_paint_canvas",
      "VIEW3D_MT_brush_context_menu")),
    ("3D Grease Pencil Draw", _GP, "PAINT_GREASE_PENCIL", "",
     ("VIEW3D_MT_draw_greasepencil", "VIEW3D_MT_greasepencil"),
     ("TOPBAR_PT_grease_pencil_layers", "TOPBAR_PT_grease_pencil_materials",
      "TOPBAR_PT_grease_pencil_vertex_color", "VIEW3D_PT_overlay_grease_pencil_options",
      "VIEW3D_PT_overlay_grease_pencil_canvas_options")),
    ("3D Grease Pencil Edit", _GP, "EDIT", "",
     ("VIEW3D_MT_edit_greasepencil", "VIEW3D_MT_select_edit_grease_pencil"),
     ("VIEW3D_PT_overlay_grease_pencil_options",)),
    ("3D Grease Pencil Sculpt", _GP, "SCULPT_GREASE_PENCIL", "", (),
     ("VIEW3D_PT_overlay_grease_pencil_options", "TOPBAR_PT_grease_pencil_layers")),
    ("3D Grease Pencil Weight", _GP, "WEIGHT_GREASE_PENCIL", "", ("VIEW3D_MT_weight_grease_pencil",),
     ("VIEW3D_PT_overlay_grease_pencil_options",)),
    ("3D Grease Pencil Vertex", _GP, "VERTEX_GREASE_PENCIL", "",
     ("VIEW3D_MT_paint_vertex_grease_pencil",),
     ("VIEW3D_PT_overlay_grease_pencil_options", "TOPBAR_PT_grease_pencil_vertex_color")),
    ("3D Material shading", "", None, _SHADING % "MATERIAL", (),
     ("VIEW3D_PT_shading_compositor", "VIEW3D_PT_shading_render_pass")),
    ("3D Rendered shading", "", None, _SHADING % "RENDERED", (),
     ("VIEW3D_PT_shading_compositor", "VIEW3D_PT_shading_render_pass",
      "CYCLES_VIEW3D_PT_shading_debug", "CYCLES_VIEW3D_PT_shading_lighting",
      "CYCLES_VIEW3D_PT_shading_render_pass")),
    # (The asset shelf's display popover: its poll wants the shelf's region, which Sculpt Mode shows.)
    ("3D Asset shelf (Sculpt)", "", "SCULPT", "", (), ("ASSETSHELF_PT_display",)),
    ("3D Object (the rest)", "", None, "", (),
     ("WM_MT_operator_presets", "VIEW3D_PT_viewport_debug")),
]

SETUP_3D = """
import bpy
w = bpy.context.window_manager.windows[0]
a = max(w.screen.areas, key=lambda a: a.width * a.height)
if a.type != 'VIEW_3D':
    a.type = 'VIEW_3D'
r = [r for r in a.regions if r.type == 'WINDOW'][0]
with bpy.context.temp_override(window=w, area=a, region=r):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    ob = bpy.data.objects.get('Cube')
    if ob:
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
%(make)s
    if %(mode)r:
        bpy.ops.object.mode_set(mode=%(mode)r)
%(after)s
result = [bpy.context.object.type if bpy.context.object else None,
          bpy.context.object.mode if bpy.context.object else None]
"""


def _indent(code):
    return "\n".join("    " + line for line in code.splitlines())


def test_audit_3d_view_other_contexts(b):
    """-=S=- (sculpt, 12-14) The 3D view's menus and header popovers that want another object,
    mode or view setting (`CONTEXTS_3D`): a row each, as `test_audit_menus_and_popovers` writes."""
    if not OUT:
        return
    b.reset()
    for label, make, mode, after, prefixes, names in CONTEXTS_3D:
        try:
            got = b.py(SETUP_3D % {"make": _indent(make), "mode": mode, "after": _indent(after)},
                       timeout=30.0)
        except Exception as e:  # noqa: BLE001 (a probe: a context that cannot be made is a row)
            _write({"editor": label, "what": "(the context)", "kind": "context", "native": [],
                    "sheets": [], "blender_drawn": [], "trace": [],
                    "error": str(e).splitlines()[-1][:200] if str(e) else type(e).__name__})
            b.reset()
            continue
        time.sleep(1.0)
        _write({"editor": label, "what": "(the context: %s, %s)" % tuple(got), "kind": "context",
                "native": [], "sheets": [], "blender_drawn": [], "trace": [], "error": None})
        found = b.py("import bpy\nT = bpy.types\nresult = sorted(n for n in dir(T) if n.startswith(%r)"
                     " and '_MT_' in n and issubclass(getattr(T, n), T.Menu))" % (prefixes,)) \
            if prefixes else []
        for name in list(found) + [n for n in names if n not in found]:
            if "_MT_" in name:
                _look(b, label, name, "menu", "bpy.ops.wm.call_menu(name=%r)" % name)
            else:
                _look(b, label, name, "header popover", "bpy.ops.wm.call_panel(name=%r)" % name)
        b.reset()


# -=S=- (sculpt, 12-15) The ones that did not open in `CONTEXTS_3D` (nothing native, nothing
# Blender-drawn, no error: their poll said no), each with what its poll reads in Blender's own
# scripts. Entries: (label, make, mode, after, [(name, kind, call or None)]); `call` is Python run
# in the 3D view's context (`w`, `a`, `r` are the window, the area and its main region).
_PANEL = "bpy.ops.wm.call_panel(name=%r)"
_MENU = "bpy.ops.wm.call_menu(name=%r)"
_SHELF = ("_s = [g for g in a.regions if g.type == 'ASSET_SHELF'][0]\n"
          "with bpy.context.temp_override(window=w, area=a, region=_s):\n"
          "    bpy.ops.wm.call_panel(name='ASSETSHELF_PT_display')\n")
_CYCLES = ("bpy.context.scene.render.engine = 'CYCLES'\n"
           "a.spaces.active.shading.type = 'RENDERED'\n")
CONTEXTS_3D_MORE = [
    # `VIEW3D_PT_overlay_bones.poll`: in Edit Mode only when the armature is shown as a wire.
    ("3D Edit Armature (wire)", _ADD % "armature_add()", "EDIT",
     "bpy.context.object.display_type = 'WIRE'\n", [("VIEW3D_PT_overlay_bones", "header popover", None)]),
    # `VIEW3D_PT_slots_paint_canvas.poll`: the experimental "3D texture paint" preference, and
    # Sculpt Mode with a brush of the Paint or Smear kind.
    ("3D Sculpt, a Paint brush (canvas)", "", "SCULPT",
     "bpy.context.preferences.experimental.use_3d_texture_paint = True\n"
     "bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS',\n"
     "    relative_asset_identifier='brushes/essentials_brushes-mesh_sculpt.blend/Brush/Paint Hard')\n",
     [("VIEW3D_PT_slots_paint_canvas", "header popover", None)]),
    # Cycles' three: the engine is Cycles and the view is Rendered; Debug wants the developer
    # extras and Cycles' debug preference too.
    ("3D Rendered shading (Cycles)", "", None, _CYCLES,
     [("CYCLES_VIEW3D_PT_shading_lighting", "header popover", None),
      ("CYCLES_VIEW3D_PT_shading_render_pass", "header popover", None)]),
    ("3D Rendered shading (Cycles, debug)", "", None,
     _CYCLES + "bpy.context.preferences.view.show_developer_ui = True\n"
     "bpy.context.preferences.experimental.use_cycles_debug = True\n",
     [("CYCLES_VIEW3D_PT_shading_debug", "header popover", None)]),
    # `ASSETSHELF_PT_display.poll`: `context.asset_shelf`, which only the shelf's own region has.
    ("3D Asset shelf (Sculpt), from its region", "", "SCULPT", "",
     [("ASSETSHELF_PT_display", "header popover", _SHELF)]),
    ("3D Asset shelf (Pose), from its region", _ADD % "armature_add()", "POSE", "",
     [("ASSETSHELF_PT_display", "header popover", _SHELF)]),
    # `WM_MT_operator_presets.draw` reads `context.active_operator`: an operator has just run
    # (with an undo step, as a person's; Python's plain call leaves no active operator).
    ("3D Object, after an operator", "", None, "bpy.ops.mesh.primitive_uv_sphere_add('EXEC_DEFAULT', True)\n",
     [("WM_MT_operator_presets", "menu", None)]),
    # `VIEW3D_PT_viewport_debug.poll`: the experimental "viewport debug" preference.
    ("3D Object, viewport debug on", "", None,
     "bpy.context.preferences.experimental.use_viewport_debug = True\n",
     [("VIEW3D_PT_viewport_debug", "header popover", None)]),
    # -=S=- (sculpt, 12-18) Touch's header popovers whose panel has no poll but draws what the
    # context holds: each where a person opens it, with what it lists. Vertex Groups in Weight
    # Paint, the cube given a group (in Object Mode it drew no rows: no groups); Color Attributes
    # in Vertex Paint (which makes the cube's color attribute); Cavity Mask, Texture Paint's
    # Masking popover's part; Primitives, the Grease Pencil Draw header with a primitive tool.
    ("3D Weight Paint, a vertex group",
     "ob.vertex_groups.new(name='Group').add(range(len(ob.data.vertices)), 0.5, 'REPLACE')\n",
     "WEIGHT_PAINT", "", [("VIEW3D_PT_slots_vertex_groups", "header popover", None)]),
    ("3D Vertex Paint, a color attribute", "", "VERTEX_PAINT", "",
     [("VIEW3D_PT_slots_color_attributes", "header popover", None)]),
    ("3D Texture Paint, the cavity mask", "", "TEXTURE_PAINT", "",
     [("VIEW3D_PT_tools_imagepaint_options_cavity", "header popover", None)]),
    ("3D Grease Pencil Draw, a primitive tool", _GP, "PAINT_GREASE_PENCIL",
     "bpy.ops.wm.tool_set_by_id(name='builtin.line')\n",
     [("TOPBAR_PT_gpencil_primitive", "header popover", None)]),
]
# (Put back after: a preference kept would change the next test's Blender.)
_PREFS_BACK = ("import bpy\n_p = bpy.context.preferences\n"
               "_p.experimental.use_3d_texture_paint = False\n"
               "_p.experimental.use_viewport_debug = False\n"
               "_p.experimental.use_cycles_debug = False\n"
               "_p.view.show_developer_ui = False\nresult = 1\n")
# What each poll reads, said in the context row (so "did not open" has its reason beside it).
_POLLS = ("import bpy\n_c = bpy.context\n_e = _c.preferences.experimental\n"
          "result = {'engine': _c.scene.render.engine,\n"
          "          'engines': sorted(getattr(e, 'bl_idname', e.__name__) for e in bpy.types.RenderEngine.__subclasses__()),\n"
          "          '3d_texture_paint': _e.use_3d_texture_paint, 'viewport_debug': _e.use_viewport_debug,\n"
          "          'brush': getattr(getattr(_c.tool_settings.sculpt, 'brush', None), 'name', None),\n"
          "          'active_operator': getattr(_c.window_manager.operators[-1], 'bl_idname', None)\n"
          "                             if len(_c.window_manager.operators) else None}\n")

# The asset shelf (Blender's brush and pose shelf along the 3D view's bottom): what stands for it
# in Touch. Blender's own regions of the kind with their sizes and the ledger's "blender-drawn"
# entries for them; then Touch's own shelf (`sharit_asset_shelf.mm`, `SHAssetShelfView`), which
# the tool column's Brushes button opens: is the button there, and what does its tap show.
_SHELF_REGIONS = (IN_MAIN % "    pass").replace(
    "result = 1", "result = [[g.type, g.width, g.height] for g in a.regions if 'ASSET_SHELF' in g.type]")


def _shelf_look(b, label):
    regions = b.py(_SHELF_REGIONS)
    drawn = [{"blocks": r.get("blocks"), "points": r.get("points"), "region": r.get("region"),
              "buttons": r.get("buttons")}
             for r in b.blender_drawn() if "ASSET_SHELF" in (r.get("region") or "")]
    button = b.find(ident="brushes")
    native, popups, tiles = [], [], 0
    if button:
        b.tap(button[0])
        time.sleep(1.5)
        native = sorted({v.cls for v in b.views() if v.cls == "SHAssetShelfView"})
        tiles = len(b.find(cls="SKPreviewTile"))
        popups = _popups_drawn(b)
    shows = [r for r in drawn if (r.get("points") or 0) > 0]
    verdict = ("Blender-drawn (the shelf's region shows)" if shows else
               "Blender-drawn (the Brushes button opens Blender's popup)" if popups and not native else
               "native (the tool column's Brushes button opens SHAssetShelfView, %d tiles)" % tiles
               if native else
               "absent: Blender's shelf region has no size and the tool column has no button for it"
               if not button else "the Brushes button opened nothing the probe knows")
    _write({"editor": label, "what": "(the asset shelf)", "kind": "region",
            "native": native, "sheets": [], "blender_drawn": drawn + popups,
            "trace": ["regions: %r" % (regions,), "the Brushes button: %s" % ("there" if button else "not there"),
                      "verdict: " + verdict], "error": None})
    _close(b)


def test_audit_3d_view_more_contexts(b):
    """-=S=- (sculpt, 12-15) The 3D view's popovers and menus whose poll wants more than a mode
    (`CONTEXTS_3D_MORE`), and the asset shelf's own region in Sculpt Mode and Pose Mode."""
    if not OUT:
        return
    b.reset()
    try:
        for label, make, mode, after, looks in CONTEXTS_3D_MORE:
            error = None
            try:
                got = b.py(SETUP_3D % {"make": _indent(make), "mode": mode, "after": _indent(after)},
                           timeout=30.0)
            except Exception as e:  # noqa: BLE001 (a probe: a context that cannot be made is a row)
                got = (None, None)
                error = str(e).splitlines()[-1][:200] if str(e) else type(e).__name__
            time.sleep(1.0)
            _write({"editor": label, "what": "(the context: %s, %s)" % tuple(got), "kind": "context",
                    "native": [], "sheets": [], "blender_drawn": [],
                    "trace": ["polls read: %r" % (b.py(_POLLS),)], "error": error})
            if "Asset shelf" in label:
                _shelf_look(b, label)
            for name, kind, call in looks:
                _look(b, label, name, kind, call or ((_MENU if kind == "menu" else _PANEL) % name))
            b.py(_PREFS_BACK)
            b.reset()
    finally:
        b.py(_PREFS_BACK)


def test_audit_operator_popups(b):
    if not OUT:
        return
    b.reset()
    b.py(ERROR_OP)
    by_label = {e[0]: e for e in EDITORS}
    for what, kind, editor, call in OPERATORS:
        _editor(b, by_label[editor])
        _look(b, editor, what, kind, call)
        b.reset()


def test_audit_f2_with_a_keyboard(b):
    """F2 with a hardware keyboard, the pointer over the 3D view: Rename Active Item."""
    if not OUT:
        return
    b.reset()
    b.tap(b.view3d_point(0.5, 0.5))
    b.hover(b.view3d_point(0.5, 0.5))
    b.key("F2", settle=0.8)
    _write({"editor": "3D Object", "what": "F2 key (hardware keyboard)", "kind": "panel popup",
            "native": sorted({v.cls for v in b.views() if v.cls in b.POPUP_CLASSES}),
            "sheets": [], "blender_drawn": _popups_drawn(b), "trace": [], "error": None})
    b.hover_end()
    _close(b)


def test_audit_tooltips(b):
    """The Pencil held over Blender-drawn buttons (a node's own, in the Shader editor's canvas):
    does Blender's tooltip show?"""
    if not OUT:
        return
    b.reset()
    _editor(b, {e[0]: e for e in EDITORS}["Shader"])
    buttons = [but for blk in b.blender_ui() if blk.get("area") == "NODE_EDITOR" and
               blk.get("region") == "WINDOW" for but in blk.get("buttons", [])][:6]
    for but in buttons:
        f = but["f"]
        b.hover((f[0] + f[2] / 2.0, f[1] + f[3] / 2.0))
        time.sleep(1.6)
        _write({"editor": "Shader", "what": "tooltip: %s %r" % (but.get("type"), but.get("text")),
                "kind": "tooltip", "native": [], "sheets": [], "blender_drawn": _popups_drawn(b),
                "trace": [], "error": None})
        b.hover_end()
        time.sleep(0.4)
