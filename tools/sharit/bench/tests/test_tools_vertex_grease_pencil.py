# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Grease Pencil Vertex Paint's tools in Touch, one test per tool, made from Blender's tool
system and keymaps (`tool_tests.py`; the list: `tool_lists/vertex_grease_pencil.json`).

The scene: the 2D Animation template (Blender's own) with a closed square and a line drawn by the
Pencil in Draw Mode, as Draw Mode's tool tests draw them, cut into more points with striped colors
and weights (`test_tools_sculpt_grease_pencil.SCENE`; set up, not under test), then Vertex Paint.
A tap lands on the square's left side; a drag is a bent path that starts inside the square,
crosses its right side and comes back, so a brush works the strokes and a lasso encloses one."""

import os

import tool_tests
import test_gpencil_strokes as g
import test_tools_gpencil_draw as draw
import test_tools_sculpt_grease_pencil as sgp

# What a Vertex Paint tool can change: the strokes (their points' places, radii, strengths and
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

def _open(b):
    sgp.open_in(b, "VERTEX_GREASE_PENCIL")


MODE = tool_tests.Mode(
    key="vertex_grease_pencil", context_mode="VERTEX_GREASE_PENCIL", open=_open, close=g._close,
    brush_keymaps=('Grease Pencil Vertex Paint',), fingerprint=FINGERPRINT,
    tap=draw.MODE.tap, drag=draw.MODE.drag,
    # Smear works only the points near where the drag starts (`vertex_smear.cc`: its falloff is
    # measured from the stroke's start and is 0 past half the brush's radius), so its drag starts
    # on the square's right side.
    start={"builtin_brush.smear": lambda b: (0.50, 0.44)},
    # An undo step alone does not prove a brush worked (the master's rule 3).
    changes={t: ("colors",) for t in ("builtin.brush", "builtin_brush.blur", "builtin_brush.average", "builtin_brush.smear", "builtin_brush.replace")})

tool_tests.make(MODE, globals())


# Not yet proven by touch (the master, 12-18), on the after-Build-9 list with a mouse comparison.
# Smear's drag runs `grease_pencil.vertex_brush_stroke` (undo step "Grease Pencil Paint Vertex") on
# the same scene where Paint, Replace, Average and Blur change the colors, and Weight Paint's Smear
# changes the weights, yet no color changes. The drag starts on the stroke and the strokes are
# thick enough for Smear's color grid (see `SCENE` and `start`). A reading of `vertex_smear.cc`:
# its falloff, `1 - distance(start, point) / radius * 2`, is 0 past half the radius from where the
# drag began, which looks like a precedence slip (`/ (radius * 2)`). Not proven: the cause may be
# that line or the Touch stroke's samples; a mouse on the Mac will tell.
NOT_YET = "not yet proven by touch: vertex_smear.cc's falloff, or the Touch stroke; after Build 9"


def test_tools_vertex_grease_pencil_builtin_brush_smear(b):
    """Smear (builtin_brush.smear): NOT YET PROVEN BY TOUCH: a drag changes no colors; this test
    fails, asking to be put back, the day it does."""
    data = MODE.listed()
    tool = next(t for t in data["tools"] if t["id"] == "builtin_brush.smear")
    b.reset("TOUCH")
    MODE.open(b)
    try:
        try:
            line = tool_tests.run_tool(b, MODE, tool, data)
        except AssertionError as e:
            if "did not change ['colors']" not in str(e):
                raise
            line = "Smear: EXPECTED FAIL (%s): %s" % (NOT_YET, str(e).split(": ", 1)[-1])
        else:
            raise AssertionError("Smear now changes the colors (%s): remove the expected fail"
                                 % line)
    finally:
        MODE.close(b)
    record = os.environ.get("SHARIT_TOOLS_OUT")
    if record:
        with open(record, "a") as f:
            f.write(line + "\n")
