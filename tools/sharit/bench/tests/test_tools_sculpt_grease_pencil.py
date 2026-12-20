# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Grease Pencil Sculpt Mode's tools in Touch, one test per tool, made from Blender's tool
system and keymaps (`tool_tests.py`; the list: `tool_lists/sculpt_grease_pencil.json`).

The scene: the 2D Animation template (Blender's own) with a closed square and a line drawn by the
Pencil in Draw Mode, as Draw Mode's tool tests draw them, cut into more points with striped colors
and weights (`SCENE`; set up, not under test), then Sculpt Mode.
A tap lands on the square's left side; a drag is a bent path that starts inside the square,
crosses its right side and comes back, so a brush works the strokes and a lasso encloses one."""

import time

import tool_tests
import test_gpencil_strokes as g
import test_tools_gpencil_draw as draw

# What a Sculpt Mode tool can change: the strokes (their points' places, radii, strengths and
# colors), what is selected, the vertex groups, the 3D cursor.
FINGERPRINT = r'''
import bpy
_o = bpy.context.object
_strokes, _selected = [], 0
_pos = _rad = _str = _col = _col2 = 0.0
for _layer in _o.data.layers:
    _frame = _layer.current_frame()
    if _frame is None:
        continue
    _d = _frame.drawing
    for _st in _d.strokes:
        _strokes.append([len(_st.points), _st.material_index])
        for _p in _st.points:
            _pos += abs(_p.position[0]) + 2.0 * abs(_p.position[1]) + 3.0 * abs(_p.position[2])
            _rad += _p.radius
            _str += _p.opacity
            _col += sum(_p.vertex_color)
            _col2 += sum(c * c for c in _p.vertex_color)
    _sel = _d.attributes.get(".selection")
    if _sel is not None:
        _selected += sum(1 for v in _sel.data if v.value)
result = {"strokes": _strokes, "selected": _selected,
          "points": [round(_pos, 3), round(_rad, 4), round(_str, 4)], "colors": [round(_col, 4), round(_col2, 4)],
          "groups": [g.name for g in _o.vertex_groups],
          "cursor": [round(v, 4) for v in bpy.context.scene.cursor.location]}
'''

MODE_SET = ("import bpy\nbpy.ops.object.mode_set(mode=%r)\n"
            "result = bpy.context.mode\n")

# Set up, not under test. The Pencil draws the square's sides with points at the corners only, and
# a brush works points: the strokes are cut into points closer than a brush's radius (50 px), so a
# drag across a side meets several at once (Blur, Average and Smear mix neighbors).
# The strokes go to the clipboard (Clone pastes it), and the points get striped colors and
# weights, so Blur, Average, Smear and Replace have something to work, and the strokes are made
# thicker: Smear takes its colors from a grid of 10 px cells that a point fills only within its own
# drawn radius (`vertex_smear.cc`, `init_color_grid`), and the Pencil's strokes are about 6 px.
SCENE = r'''
import bpy
_o = bpy.context.object
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.grease_pencil.select_all(action='SELECT')
bpy.ops.grease_pencil.stroke_subdivide(number_cuts=24)
bpy.ops.grease_pencil.copy()
bpy.ops.grease_pencil.select_all(action='DESELECT')
bpy.ops.object.mode_set(mode='OBJECT')
if "Group" not in _o.vertex_groups:
    _o.vertex_groups.new(name="Group")
_o.vertex_groups.active = _o.vertex_groups["Group"]
_n = 0
for _layer in _o.data.layers:
    _frame = _layer.current_frame()
    if _frame is None:
        continue
    _d = _frame.drawing
    _count = sum(len(_st.points) for _st in _d.strokes)
    _i = 0
    for _st in _d.strokes:
        for _p in _st.points:
            _p.vertex_color = (1.0, 0.1, 0.1, 1.0) if _i % 2 else (0.1, 0.1, 1.0, 1.0)
            _p.radius = 0.06
            _i += 1
    if _count:
        _d.set_vertex_weights("Group", list(range(_count)), [float(_k % 2) for _k in range(_count)])
    _n += _count
result = _n
'''

# Set up, not under test: Blender 5.3 has no Python getter for a drawing's weights, so a Geometry
# Nodes modifier copies the "Group" weights into a point attribute the fingerprint can read.
WEIGHT_READER = r'''
import bpy
_o = bpy.context.object
_ng = bpy.data.node_groups.new("sharit_weights", "GeometryNodeTree")
_ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
_ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
_gi = _ng.nodes.new("NodeGroupInput")
_go = _ng.nodes.new("NodeGroupOutput")
_st = _ng.nodes.new("GeometryNodeStoreNamedAttribute")
_st.data_type = 'FLOAT'
_st.domain = 'POINT'
_st.inputs["Name"].default_value = "sharit_w"
_na = _ng.nodes.new("GeometryNodeInputNamedAttribute")
_na.data_type = 'FLOAT'
_na.inputs["Name"].default_value = "Group"
_ng.links.new(_gi.outputs[0], _st.inputs["Geometry"])
_ng.links.new(_na.outputs["Attribute"], _st.inputs["Value"])
_ng.links.new(_st.outputs[0], _go.inputs[0])
_m = _o.modifiers.new("sharit_weights", 'NODES')
_m.node_group = _ng
result = _m.name
'''

# The evaluated weights (through WEIGHT_READER), for a fingerprint.
WEIGHTS = r'''
_ev = _o.evaluated_get(bpy.context.evaluated_depsgraph_get())
_w = _w2 = 0.0
for _layer in _ev.data.layers:
    _frame = _layer.current_frame()
    _a = _frame.drawing.attributes.get("sharit_w") if _frame is not None else None
    if _a is not None:
        _w += sum(_v.value for _v in _a.data)
        _w2 += sum(_v.value * _v.value for _v in _a.data)
# The sum of squares too: blurring stripes keeps their sum.
result["weights"] = [round(_w, 4), round(_w2, 4)]
'''


def open_in(b, mode):
    """Draw Mode's square and line, `SCENE`, then `mode`."""
    draw._open(b)
    n = b.py(SCENE)
    assert n > 100, "the strokes have %r points after the cut" % (n,)
    got = b.py(MODE_SET % mode)
    assert got == mode, "the mode is %r" % (got,)
    time.sleep(1.0)
    b.views()


def _open(b):
    open_in(b, "SCULPT_GREASE_PENCIL")


MODE = tool_tests.Mode(
    key="sculpt_grease_pencil", context_mode="SCULPT_GREASE_PENCIL", open=_open, close=g._close,
    brush_keymaps=('Grease Pencil Sculpt Mode',), fingerprint=FINGERPRINT,
    tap=draw.MODE.tap, drag=draw.MODE.drag,
    # The default brush (Smooth) leaves a straight run of points where it is, so its drag starts
    # by the square's lower right corner and goes round it.
    start={"builtin.brush": lambda b: (0.46, 0.58)},
    # An undo step alone does not prove a brush worked (the master's rule 3).
    changes={"builtin.brush": ("points",), "builtin_brush.clone": ("strokes",)})

tool_tests.make(MODE, globals())
