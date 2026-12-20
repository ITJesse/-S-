# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Grease Pencil Weight Paint's tools in Touch, one test per tool, made from Blender's tool
system and keymaps (`tool_tests.py`; the list: `tool_lists/weight_grease_pencil.json`).

The scene: the 2D Animation template (Blender's own) with a closed square and a line drawn by the
Pencil in Draw Mode, as Draw Mode's tool tests draw them, cut into more points with striped colors
and weights (`test_tools_sculpt_grease_pencil.SCENE`; set up, not under test), then Weight Paint.
A tap lands on the square's left side; a drag is a bent path that starts inside the square,
crosses its right side and comes back, so a brush works the strokes and a lasso encloses one."""

import tool_tests
import test_gpencil_strokes as g
import test_tools_gpencil_draw as draw
import test_tools_sculpt_grease_pencil as sgp

# What a Weight Paint tool can change: the strokes (their points' places, radii, strengths and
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
''' + sgp.WEIGHTS

def _open(b):
    sgp.open_in(b, "WEIGHT_GREASE_PENCIL")
    assert b.py(sgp.WEIGHT_READER) == "sharit_weights"


MODE = tool_tests.Mode(
    key="weight_grease_pencil", context_mode="WEIGHT_GREASE_PENCIL", open=_open, close=g._close,
    brush_keymaps=('Grease Pencil Weight Paint',), fingerprint=FINGERPRINT,
    tap=draw.MODE.tap, drag=draw.MODE.drag,
    # An undo step alone does not prove a brush worked (the master's rule 3).
    changes={t: ("weights",) for t in ("builtin.brush", "builtin_brush.blur", "builtin_brush.average",
                                        "builtin_brush.smear")})

tool_tests.make(MODE, globals())
