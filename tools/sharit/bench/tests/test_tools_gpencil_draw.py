# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Grease Pencil Draw Mode's tools in Touch, one test per tool, made from Blender's tool
system and keymaps (`tool_tests.py`; the list: `tool_lists/paint_grease_pencil.json`).

The scene: the 2D Animation template (Blender's own) in Draw Mode, with a closed square and a
line drawn by the Pencil with the Brush tool (set up, not under test), so that every tool has
something under its gesture: a tap lands on the square's left side, a drag is a bent path that
starts inside the square, crosses its right side and comes back (a lasso encloses that side; an
eraser, a trim or a carver cuts it; a brush or a primitive draws over it)."""

import time

import tool_tests
import test_gpencil_strokes as g

SQUARE = ((0.30, 0.35), (0.50, 0.35), (0.50, 0.62), (0.30, 0.62), (0.30, 0.35))
LINE = ((0.60, 0.30), (0.75, 0.40))

# What a Draw Mode tool can change: the strokes (their point counts, fills and materials), what
# is selected, the layers' keyframes, the 3D cursor, the brush's colour and the active material.
FINGERPRINT = r'''
import bpy
_o = bpy.context.object
_strokes, _selected, _frames = [], 0, []
for _layer in _o.data.layers:
    _frames.append(len(_layer.frames))
    _frame = _layer.current_frame()
    if _frame is None:
        continue
    _d = _frame.drawing
    for _st in _d.strokes:
        _strokes.append([len(_st.points), _st.material_index, bool(_st.cyclic),
                         [round(v, 3) for v in _st.fill_color] if hasattr(_st, "fill_color") else None])
    _sel = _d.attributes.get(".selection")
    if _sel is not None:
        _selected += sum(1 for v in _sel.data if v.value)
_p = bpy.context.scene.tool_settings.gpencil_paint
_b = _p.brush
result = {"strokes": _strokes, "selected": _selected, "frames": _frames,
          "cursor": [round(v, 4) for v in bpy.context.scene.cursor.location],
          "brush_color": [round(v, 3) for v in _b.color] if _b else None,
          "material": _o.active_material_index}
'''


def _open(b):
    g._open(b)
    # (Set up, not under test.) Something to work on, drawn as a person draws it.
    b.pencil_path([b.view3d_point(*p) for p in SQUARE], ms=900, pressure=0.7, settle=0.3)
    b.pencil_path([b.view3d_point(*p) for p in LINE], ms=400, pressure=0.7, settle=0.3)
    time.sleep(0.4)
    assert len(b.py(g.STROKES)) == 2, "the set-up's two strokes are %r" % (b.py(g.STROKES),)


# Interpolate (the manual, `grease_pencil/modes/draw/tools.rst`): "Automatically create a breakdown
# keyframe between two normal keyframes": it needs a keyframe with strokes on each side of the
# current frame. The set-up's drawing is the first keyframe; a second one is made ten frames on
# (by script), the same two strokes are drawn there a little to the right, and the current frame
# is put between the two.
KEY_AT = ("import bpy\n_s = bpy.context.scene\n_first = _s.frame_current\n"
          "bpy.context.object.data.layers.active.frames.new(_first + 10)\n"
          "_s.frame_set(_first + 10)\nresult = _first\n")
FRAME = "import bpy\nbpy.context.scene.frame_set(%d)\nresult = bpy.context.scene.frame_current\n"
COUNTS = ("import bpy\n_l = bpy.context.object.data.layers.active\n"
          "result = [[f.frame_number, len(f.drawing.strokes)] for f in _l.frames]\n")


def _two_keyframes(b):
    first = b.py(KEY_AT)
    time.sleep(0.5)
    b.pencil_path([b.view3d_point(x + 0.08, y) for x, y in SQUARE], ms=900, pressure=0.7, settle=0.3)
    b.pencil_path([b.view3d_point(x + 0.08, y) for x, y in LINE], ms=400, pressure=0.7, settle=0.3)
    time.sleep(0.4)
    b.py(FRAME % (first + 5))
    time.sleep(0.5)
    counts = b.py(COUNTS)
    assert [c[1] for c in counts] == [2, 2], \
        "the set-up's two keyframes hold %r strokes (frame, count), not two each" % (counts,)


MODE = tool_tests.Mode(
    key="paint_grease_pencil", context_mode="PAINT_GREASE_PENCIL", open=_open, close=g._close,
    brush_keymaps=("Grease Pencil Brush Stroke", "Grease Pencil Fill Tool"), fingerprint=FINGERPRINT,
    # (The tap lands on the square's left side: Tweak selects what is under it.)
    tap=(0.30, 0.48), drag=((0.42, 0.44), (0.62, 0.48), (0.44, 0.56)),
    prepare={"builtin.interpolate": _two_keyframes})

tool_tests.make(MODE, globals())
