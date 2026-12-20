# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- Texture Paint's tools in Touch (3D view), one test per tool, made from Blender's tool
system and keymaps (`tool_tests.py`; the list: `tool_lists/texture_paint.json`).

The scene: the default cube (its own UVs), subdivided and made larger so it fills the middle of the
view, with a material whose Image Texture node holds a new 512 × 512 image of dark gray stripes (by
script: set up, not under test, so Texture Paint has a slot and the brush's default white shows),
in Texture Paint. A tap lands on the cube; a drag is a bent path across its front."""

import time

import tool_tests
import test_audit_probe as probe

MAKE = ("import bmesh\n_bm = bmesh.new()\n_bm.from_mesh(ob.data)\n"
        "bmesh.ops.subdivide_edges(_bm, edges=_bm.edges[:], cuts=15, use_grid_fill=True)\n"
        "_bm.to_mesh(ob.data)\n_bm.free()\nob.scale = (2.4, 2.4, 2.4)\n"
        "_old = bpy.data.images.get('sharit_tool_paint')\n"
        "if _old:\n    bpy.data.images.remove(_old)\n"
        "_img = bpy.data.images.new('sharit_tool_paint', 512, 512)\n"
        "_img.generated_color = (0.2, 0.2, 0.2, 1.0)\n"
        "_mat = bpy.data.materials.get('sharit_tool_paint') or bpy.data.materials.new('sharit_tool_paint')\n"
        "_mat.use_nodes = True\n"
        "_nt = _mat.node_tree\n"
        "_tex = next((n for n in _nt.nodes if n.type == 'TEX_IMAGE'), None) or _nt.nodes.new('ShaderNodeTexImage')\n"
        "_tex.image = _img\n"
        "_bsdf = next(n for n in _nt.nodes if n.type == 'BSDF_PRINCIPLED')\n"
        "_nt.links.new(_tex.outputs['Color'], _bsdf.inputs['Base Color'])\n"
        "_nt.nodes.active = _tex\n"
        "ob.data.materials.clear()\nob.data.materials.append(_mat)\n")

# Dark stripes of gray, so a white stroke changes the image and Soften, Smear and Clone have
# differences to blur, drag or copy.
AFTER = ("bpy.context.scene.tool_settings.image_paint.mode = 'MATERIAL'\n"
         "import numpy as _np\n"
         "_x = _np.arange(512, dtype=_np.float32)\n"
         "_g = 0.1 + 0.3 * ((_x // 16) % 2)\n"
         "_a = _np.ones((512, 512, 4), dtype=_np.float32)\n"
         "_a[:, :, 0] = _g[None, :]\n_a[:, :, 1] = _g[:, None]\n_a[:, :, 2] = 0.2\n"
         "_img.pixels.foreach_set(_a.ravel())\n_img.update()\ndel _a\n")

# The Mask brush paints on the Stencil Mask image, and Blender's paint has nothing to paint on
# without one (`paint_image_proj.cc`: "Make sure we have a stencil to paint on!", the missing
# data IMAGEPAINT_MISSING_STENCIL). Its set-up turns the Stencil Mask on with a new black image (by
# script: set up, not under test; a person sets it in the Masking popover).
STENCIL = ("import bpy\n_ip = bpy.context.scene.tool_settings.image_paint\n"
           "_s = bpy.data.images.get('sharit_tool_stencil')\n"
           "if _s:\n    bpy.data.images.remove(_s)\n"
           "_s = bpy.data.images.new('sharit_tool_stencil', 512, 512)\n"
           "_s.generated_color = (0.0, 0.0, 0.0, 1.0)\n"
           "_ip.use_stencil_layer = True\n_ip.stencil_image = _s\n"
           "result = [_ip.use_stencil_layer, _ip.stencil_image.name if _ip.stencil_image else None]\n")


def _stencil(b):
    got = b.py(STENCIL)
    assert got == [True, "sharit_tool_stencil"], "the set-up's Stencil Mask is %r" % (got,)


# What a Texture Paint tool can change: the image's pixels, the selection masks, the object,
# the 3D cursor.
FINGERPRINT = r'''
import bpy
import numpy as _np
_o = bpy.context.object
_m = _o.data
def _sum(name):
    _img = bpy.data.images.get(name)
    if _img is None:
        return None
    _a = _np.empty(len(_img.pixels), dtype=_np.float32)
    _img.pixels.foreach_get(_a)
    return round(float(_a.sum()), 1)
result = {"pixels": _sum('sharit_tool_paint'), "stencil": _sum('sharit_tool_stencil'),
          "masks": [_m.use_paint_mask, sum(1 for p in _m.polygons if p.select)],
          "counts": [len(_m.vertices), len(_m.polygons)],
          "object": [round(v, 4) for v in list(_o.location) + list(_o.rotation_euler) + list(_o.scale)],
          "cursor": [round(v, 4) for v in bpy.context.scene.cursor.location]}
'''


def _open(b):
    b.py(probe.SETUP_3D % {"make": probe._indent(MAKE), "mode": "TEXTURE_PAINT",
                           "after": probe._indent(AFTER)})
    time.sleep(1.0)
    b.views()


def _close(b):
    b.key("ESC")
    b.py(probe.SETUP_3D % {"make": probe._indent(
        "ob.data.materials.clear()\n"
        "bpy.context.scene.tool_settings.image_paint.use_stencil_layer = False\n"), "mode": "",
                           "after": probe._indent("pass\n")})


MODE = tool_tests.Mode(
    key="texture_paint", context_mode="PAINT_TEXTURE", open=_open, close=_close,
    brush_keymaps=("Image Paint",), fingerprint=FINGERPRINT,
    tap=(0.50, 0.50), drag=((0.46, 0.46), (0.56, 0.50), (0.47, 0.55)),
    prepare={"builtin_brush.mask": _stencil},
    # An undo step alone does not prove a brush worked: these must change the image (the Mask
    # brush, its stencil).
    changes=dict({t: ("pixels",) for t in ("builtin.brush", "builtin_brush.soften",
                                           "builtin_brush.smear", "builtin_brush.clone",
                                           "builtin_brush.fill")},
                 **{"builtin_brush.mask": ("stencil",)}))

tool_tests.make(MODE, globals())
