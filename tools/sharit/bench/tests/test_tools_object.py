# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Object Mode's tools in Touch, one test per tool, made from Blender's tool system and
keymaps (`tool_tests.py`; the list: `tool_lists/object.json`).

The scene: the default cube, made larger so it fills the middle of the view, nothing selected (by
script: set up, not under test). A tap lands on the cube; a drag is a bent path across its front,
so a box or a lasso encloses part of it, an add tool has room to draw its shape, and a measure has
a line to make.

The select tools start from nothing selected, so a tap or a box on the cube changes the selection;
their tests require that change (`changes`). The transform tools (Move, Rotate, Scale, Transform)
are gizmo tools: their drag runs only when it starts on the gizmo, which Blender draws at the
selection's origin. Their set-up selects the cube, and the drag starts at its origin, the middle
of the gizmo (Move's and Transform's view-plane move, Rotate's trackball, Scale's uniform scale)."""

import time

import tool_tests
import test_audit_probe as probe

MAKE = "ob.scale = (2.4, 2.4, 2.4)\n"
DESELECT = "bpy.ops.object.select_all(action='DESELECT')\n"

# What an Object Mode tool can change: the objects (how many, each one's place, rotation and
# scale), which are selected and which is active, the 3D cursor, and the annotations (Annotate's
# strokes, Measure's ruler, kept as an annotation layer).
FINGERPRINT = r'''
import bpy
_c = bpy.context
def _strokes():
    _g = _c.scene.annotation
    if _g is None:
        return None
    return [[_l.info, sum(len(_f.strokes) for _f in _l.frames)] for _l in _g.layers]
result = {"objects": sorted([_o.name, [round(v, 4) for v in list(_o.location) + list(_o.rotation_euler)
                                       + list(_o.scale)]] for _o in _c.scene.objects),
          "selection": sorted(_o.name for _o in _c.selected_objects),
          "active": _c.view_layer.objects.active.name if _c.view_layer.objects.active else None,
          "cursor": [round(v, 4) for v in list(_c.scene.cursor.location) + list(_c.scene.cursor.rotation_euler)],
          "annotations": _strokes()}
'''

# The transform tools' start: the cube selected and active (set up, not under test), and its
# origin on the screen as fractions of the 3D view.
ORIGIN = tool_tests.AREA + r'''
from bpy_extras.view3d_utils import location_3d_to_region_2d
_o = bpy.data.objects['Cube']
_o.select_set(True)
bpy.context.view_layer.objects.active = _o
_p = location_3d_to_region_2d(_r, _a.spaces.active.region_3d, _o.matrix_world.translation)
_a.tag_redraw()
result = [_p.x / _r.width, 1.0 - _p.y / _r.height]
'''


# (Select Circle's start: where the origin is, nothing selected.)
WHERE_ORIGIN = ORIGIN.replace("_o.select_set(True)\nbpy.context.view_layer.objects.active = _o\n", "")


def _where_origin(b):
    x, y = b.py(WHERE_ORIGIN)
    assert b.py("import bpy\nresult = len(bpy.context.selected_objects)\n") == 0
    return x, y


def _origin(b):
    x, y = b.py(ORIGIN)
    assert 0.2 < x < 0.8 and 0.2 < y < 0.8, "the cube's origin is at %r, not in the view" % ((x, y),)
    time.sleep(0.5)
    return x, y


# The Scale Cage's gizmo (`VIEW3D_GGT_xform_cage`) takes hold at its edges and corners, not its
# middle. After the pick, Blender's own gizmo pick (`_sharit_frame.gizmo_part_at`) is asked at the
# places a handle can be: the cube's box corners, edge middles and face middles as the view shows
# them. The drag starts at the first one where the cage takes hold. (A scan of the area around the
# cube asks thousands of points, one GPU select each, and outlasts the bench's 10 s watchdog.)
CAGE = r'''
import bpy, itertools, _sharit_frame
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
_o = bpy.data.objects['Cube']
_a = next(a for a in bpy.context.screen.areas if a.type == 'VIEW_3D')
_r = next(r for r in _a.regions if r.type == 'WINDOW')
_box = [Vector(c) for c in _o.bound_box]
_lo = Vector([min(c[i] for c in _box) for i in range(3)])
_hi = Vector([max(c[i] for c in _box) for i in range(3)])
_places = []
for _t in itertools.product((0.0, 0.5, 1.0), repeat=3):
    if _t == (0.5, 0.5, 0.5):
        continue
    _l = _o.matrix_world @ Vector([_lo[i] + (_hi[i] - _lo[i]) * _t[i] for i in range(3)])
    _p = location_3d_to_region_2d(_r, _a.spaces[0].region_3d, _l)
    if _p is not None:
        _places.append((_r.x + _p.x, _r.y + _p.y, list(_t).count(0.5)))
result = None
for _x, _y, _k in sorted(_places, key=lambda p: p[2]):
    _g = _sharit_frame.gizmo_part_at(int(_x), int(_y))
    if _g and _g[0] == "VIEW3D_GGT_xform_cage":
        result = [(_x - _r.x) / _r.width, 1.0 - (_y - _r.y) / _r.height]
        break
'''


def _cage(b):
    b.py(ORIGIN)
    time.sleep(0.5)
    b.views()
    at = b.py(CAGE, timeout=60.0)
    assert at, "no corner or edge of the cube takes hold of the Scale Cage's gizmo (VIEW3D_GGT_xform_cage)"
    return tuple(at)


# Breakdowner, Push and Relax in Object Mode slide the selected objects' transforms between their
# keyframes (`pose_slide_poll`, `pose_slide.cc`: Object Mode is allowed). The cube is keyed at two
# places ten frames apart, and the current frame is put between them (by script: set up, not under
# test), with the cube selected and moved off the in-between pose so the slide has something to do.
KEYS = r'''
import bpy
_s = bpy.context.scene
_o = bpy.data.objects['Cube']
_o.select_set(True)
bpy.context.view_layer.objects.active = _o
_f = _s.frame_current
_o.location = (-0.6, 0.0, 0.0)
_o.keyframe_insert("location", frame=_f)
_o.location = (0.6, 0.0, 0.4)
_o.keyframe_insert("location", frame=_f + 10)
_s.frame_set(_f + 5)
_o.location = (0.3, 0.0, -0.3)
result = [bool(_o.animation_data and _o.animation_data.action), _s.frame_current - _f]
'''


def _keys(b):
    got = b.py(KEYS)
    assert got == [True, 5], "the set-up's keys and frame are %r" % (got,)
    time.sleep(0.5)


def _open(b):
    b.py(probe.SETUP_3D % {"make": probe._indent(MAKE), "mode": "", "after": probe._indent(DESELECT)})
    time.sleep(1.0)
    b.views()


def _close(b):
    b.key("ESC")
    b.py(probe.SETUP_3D % {"make": probe._indent("pass\n"), "mode": "", "after": probe._indent("pass\n")})


GIZMO_TOOLS = ("builtin.move", "builtin.rotate", "builtin.scale", "builtin.transform")
POSE_SLIDE = ("builtin.breakdowner", "builtin.push", "builtin.relax")
SELECTS = ("builtin.select", "builtin.select_box", "builtin.select_circle", "builtin.select_lasso")

MODE = tool_tests.Mode(
    key="object", context_mode="OBJECT", open=_open, close=_close,
    brush_keymaps=(), fingerprint=FINGERPRINT,
    tap=(0.50, 0.50), drag=((0.46, 0.46), (0.56, 0.50), (0.47, 0.55)),
    prepare={t: _keys for t in POSE_SLIDE},
    # Select Circle in Object Mode takes an object by its origin: its drag starts on the origin.
    start=dict({t: _origin for t in GIZMO_TOOLS},
               **{"builtin.scale_cage": _cage, "builtin.select_circle": _where_origin}),
    changes=dict({t: ("selection",) for t in SELECTS}, **{t: ("objects",) for t in GIZMO_TOOLS + ("builtin.scale_cage",) + POSE_SLIDE}))

tool_tests.make(MODE, globals())
