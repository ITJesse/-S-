# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""USD at production scale, step 2 (SHARiT_USD_PLAN.md, U6): real scenes made by others.

Pixar's Kitchen Set (references, payloads, a scene-instanced variant) and three of Apple's AR
Quick Look models (a skinned, animated chameleon with material variants; a textured robot; a
photogrammetry scan with large textures), imported with the importer's defaults.

The samples are not ours to ship: they stay outside the repository and are never copied into it.
The folder holding the downloads is named by the environment variable `SHARIT_USD_SAMPLES`
(`Kitchen_set.zip`, `chameleon_anim_mtl_variant.usdz`, `robot.usdz`,
`pancakes_photogrammetry.usdz`). Without it, or for a file that is missing, these tests are not
defined at all, so other machines run the rest of the bench unchanged. Each test copies its sample
into the app's Documents for the import and removes the copy afterwards.

What each import must bring in comes from the file itself, read with Pixar's API in the same app
before the import (`_STAGE`): its meshes, their faces, its materials, its textures, its time range.
"""

import os
import shutil
import zipfile

import bench  # noqa: F401  (the bench's fixtures)

import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_usd_scale import MEMORY  # noqa: E402  (the process's memory as iPadOS counts it)

_FOLDER = os.environ.get("SHARIT_USD_SAMPLES", "")


def _have(name):
    return bool(_FOLDER) and os.path.isfile(os.path.join(_FOLDER, name))


def _copy_in(b, name):
    """The sample in the app's Documents (a zip is unpacked there); returns the folder used."""
    dest = os.path.join(b.docs, "usd_samples")
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    src = os.path.join(_FOLDER, name)
    if name.endswith(".zip"):
        with zipfile.ZipFile(src) as z:
            for member in z.namelist():
                # Only plain relative paths (checked when downloaded; checked again here).
                assert not member.startswith("/") and ".." not in member.split("/"), member
            z.extractall(dest)
    else:
        shutil.copy(src, dest)
    return dest


def _remove(b):
    shutil.rmtree(os.path.join(b.docs, "usd_samples"), ignore_errors=True)


# The file's own account, with every payload loaded and instances expanded (what an import of all
# of it must bring in): meshes, faces, materials, the textures shaders read, the time range.
_STAGE = (
    "import os, bpy\n"
    "from pxr import Usd, UsdGeom, UsdShade, Sdf\n"
    "_path = os.path.expanduser('~/Documents/usd_samples/' + {rel!r})\n"
    "_st = Usd.Stage.Open(_path, Usd.Stage.LoadAll)\n"
    "_meshes = [p for p in Usd.PrimRange(_st.GetPseudoRoot(),\n"
    "           Usd.TraverseInstanceProxies(Usd.PrimDefaultPredicate)) if p.IsA(UsdGeom.Mesh)\n"
    "           and UsdGeom.Imageable(p).ComputeVisibility() != 'invisible']\n"
    "_faces = sum(len(UsdGeom.Mesh(p).GetFaceVertexCountsAttr().Get() or []) for p in _meshes)\n"
    "_bound = set()\n"
    "for _p in _meshes:\n"
    "    _m = UsdShade.MaterialBindingAPI(_p).ComputeBoundMaterial()[0]\n"
    "    if _m:\n"
    "        _bound.add(_m.GetPrim().GetPath())\n"
    "    for _sub in UsdGeom.Subset.GetAllGeomSubsets(UsdGeom.Imageable(_p)):\n"
    "        _m = UsdShade.MaterialBindingAPI(_sub.GetPrim()).ComputeBoundMaterial()[0]\n"
    "        if _m:\n"
    "            _bound.add(_m.GetPrim().GetPath())\n"
    "_tex = set()\n"
    "for _mp in _bound:\n"
    "    for _p in Usd.PrimRange(_st.GetPrimAtPath(_mp)):\n"
    "        _s = UsdShade.Shader(_p)\n"
    "        if _s and _s.GetIdAttr().Get() == 'UsdUVTexture':\n"
    "            _f = _s.GetInput('file')\n"
    "            _v = _f.Get() if _f else None\n"
    "            if _v and _v.path:\n"
    "                _tex.add(os.path.basename(_v.path))\n"
    "_ao = set()\n"
    "for _mp in _bound:\n"
    "    for _p in Usd.PrimRange(_st.GetPrimAtPath(_mp)):\n"
    "        _a = _p.GetAttribute('inputs:occlusion')\n"
    "        for _c in (_a.GetConnections() if _a else []):\n"
    "            _tp = _st.GetPrimAtPath(_c.GetPrimPath())\n"
    "            if _tp.GetAttribute('info:id').Get() != 'UsdUVTexture':\n"
    "                continue  # (a MaterialX network's own image: not the preview surface's)\n"
    "            _f = _tp.GetAttribute('inputs:file')\n"
    "            _v = _f.Get() if _f else None\n"
    "            if _v and _v.path:\n"
    "                _ao.add(os.path.basename(_v.path))\n"
    "from pxr import UsdSkel\n"
    "_file = {{'meshes': len(_meshes), 'faces': _faces, 'materials': len(_bound),\n"
    "         'textures': sorted(_tex), 'occlusion': sorted(_ao),\n"
    "         'skeletons': sum(1 for p in _st.Traverse() if p.IsA(UsdSkel.Skeleton)),\n"
    "         'animations': sum(1 for p in _st.Traverse() if p.IsA(UsdSkel.Animation)),\n"
    "         'time': [int(_st.GetStartTimeCode()), int(_st.GetEndTimeCode())]\n"
    "                 if _st.HasAuthoredTimeCodeRange() else None}}\n"
    "del _st\n"
)

# A fresh empty file, the import with the importer's defaults, and what came in: meshes as they
# are drawn (instances included, through the evaluated scene), materials, the images' files.
_IMPORT = (
    "import time\n"
    "for _o in list(bpy.data.objects):\n"
    "    bpy.data.objects.remove(_o)\n"
    "for _c in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.actions,\n"
    "           bpy.data.collections):\n"
    "    for _x in list(_c):\n"
    "        _c.remove(_x)\n"
    "bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 250\n"
    "_mem = _memory()['footprint']\n"
    "_t = time.perf_counter()\n"
    "_r = bpy.ops.wm.usd_import(filepath=_path)\n"
    "_secs = time.perf_counter() - _t\n"
    "_grew = round((_memory()['footprint'] - _mem) / 2**20, 1)\n"
    "_dg = bpy.context.evaluated_depsgraph_get()\n"
    "_drawn = [i.object.original for i in _dg.object_instances if i.object.type == 'MESH']\n"
    "_sc = bpy.context.scene\n"
    "_got = {'op': sorted(_r), 'meshes': len(_drawn),\n"
    "        'faces': sum(len(o.data.polygons) for o in _drawn),\n"
    "        'materials': len(bpy.data.materials),\n"
    "        'textures': sorted(os.path.basename(i.filepath.replace('\\\\', '/'))\n"
    "                          for i in bpy.data.images if i.has_data or i.size[0] > 0),\n"
    "        'armatures': sum(1 for o in bpy.data.objects if o.type == 'ARMATURE'),\n"
    "        'actions': len(bpy.data.actions),\n"
    "        'time': [_sc.frame_start, _sc.frame_end]}\n"
    "result = [_file, _got, [round(_secs, 2), _grew]]\n"
)


def _sample(b, name, rel):
    """The file's own account, what its import brought in, and the import's seconds and memory
    growth (recorded in `results/usd_samples.json`, not judged: numbers come from quiet runs,
    `quiet.sh`)."""
    _copy_in(b, name)
    try:
        want, got, seconds = b.py(MEMORY + _STAGE.format(rel=rel) + _IMPORT, timeout=300)
    finally:
        _remove(b)
    _record(rel, want, got, seconds)
    return want, got


def _record(rel, want, got, seconds):
    import json
    path = os.path.join(bench.RESULTS_DIR, "usd_samples.json")
    data = {}
    if os.path.exists(path):
        with open(path) as f:
            data = json.load(f)
    data[os.path.basename(rel)] = {"file": want, "imported": got, "seconds": seconds[0],
                                   "footprint_grew_mb": seconds[1]}
    with open(path, "w") as f:
        json.dump(data, f, indent=1, sort_keys=True)


def _check(want, got):
    """Every visible mesh and face, every bound material, every texture those materials read
    (occlusion too, kept as a "USD Occlusion" node), a skeleton as an armature with its
    animation, and the file's time range, or the scene's own range kept when the file has none."""
    assert got["op"] == ["FINISHED"], got["op"]
    assert (got["meshes"], got["faces"]) == (want["meshes"], want["faces"]), (want, got)
    assert got["materials"] == want["materials"], (want["materials"], got["materials"])
    assert got["textures"] == want["textures"], (want["textures"], got["textures"])
    assert got["armatures"] == want["skeletons"], (want["skeletons"], got["armatures"])
    assert got["actions"] >= (1 if want["animations"] else 0), (want["animations"], got["actions"])
    assert got["time"] == (want["time"] or [1, 250]), (want["time"], got["time"])


_SAMPLES = [
    # (test name, file in the folder, scene in it)
    ("kitchen_set", "Kitchen_set.zip", "Kitchen_set/Kitchen_set.usd"),
    ("kitchen_set_instanced", "Kitchen_set.zip", "Kitchen_set/Kitchen_set_instanced.usd"),
    ("chameleon", "chameleon_anim_mtl_variant.usdz", "chameleon_anim_mtl_variant.usdz"),
    ("robot", "robot.usdz", "robot.usdz"),
    ("pancakes", "pancakes_photogrammetry.usdz", "pancakes_photogrammetry.usdz"),
]


def _make_test(name, rel):
    def test(b):
        want, got = _sample(b, name, rel)
        _check(want, got)
    test.__doc__ = "%s imported with the importer's defaults: all of it, as the file says." % rel
    return test


for _test, _name, _rel in _SAMPLES:
    if _have(_name):
        globals()["test_usd_sample_" + _test] = _make_test(_name, _rel)


def _occlusion_test(b):
    """The occlusion textures the samples' materials read (UsdPreviewSurface `occlusion`) come in
    too, as "USD Occlusion" nodes (they were dropped until 12-11; three of the four Apple-made
    samples have one)."""
    missing = {}
    for _t, name, rel in _SAMPLES:
        if not _have(name):
            continue
        want, got = _sample(b, name, rel)
        lost = sorted(set(want["occlusion"]) - set(got["textures"]))
        if lost:
            missing[rel] = lost
    assert not missing, missing


if any(_have(n) for _t, n, _r in _SAMPLES):
    test_usd_sample_occlusion_textures = _occlusion_test
