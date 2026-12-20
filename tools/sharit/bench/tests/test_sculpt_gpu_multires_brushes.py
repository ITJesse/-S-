# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Multires brushes moved to the GPU (sculpt, 12-12, the master's order from the brush census
`notes/sculpt-brush-gpu-census-1212.txt`), one brush per patch.

As `test_sculpt_gpu_dense.py` judges the dense brushes: each case runs on a copy of the same
multires mesh from the same start, three times:
- Blender's own CPU path everywhere (`gpu_sculpt_off_`), twice (its threaded code is not always the
  same twice; the second run bounds what the GPU can be held to);
- the GPU allowed, the brush's own GPU path switched off (its `_off_` switch): the CPU path of the
  brush as the app ran it before ("before");
- everything allowed ("after").
The mesh after the brush's strokes must agree with Blender's within 1e-4 (or twice Blender's own
two runs' difference), the GPU must have done the brush's dabs ("after" has GPU dabs of the brush,
"before" none), and the brush's ms a dab before and after are written with the Mac's load beside
them to `notes/sculpt-gpu-multires-brushes-1212.txt`.

The mesh: the cube with Multires at level 8 (393,216 faces), a Draw stroke first (the displacement
a brush like Erase Multires Displacement works on), then the brush's strokes, timed alone (the stage
timer's totals are written between them)."""

import os
import time

import test_sculpt_gpu_dense as dense

TOL = 1e-4
NOTE = os.path.expanduser("~/Developer/sharit_parallel/notes/sculpt-gpu-multires-brushes-1212.txt")

SETUP = dense._SETUP + r'''
def multires_mesh():
    if bpy.data.objects.get("GpuMultires") is None:
        with ctx.temp_override(**ov):
            if ctx.object is not None and ctx.object.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            for o in list(ctx.scene.objects):
                o.hide_set(True)
            bpy.ops.mesh.primitive_cube_add(size=2.0)
            o = ctx.view_layer.objects.active
            o.name = "GpuMultires"
            m = o.modifiers.new("Multires", 'MULTIRES')
            for _ in range(8):
                bpy.ops.object.multires_subdivide(modifier=m.name, mode='CATMULL_CLARK')
    o = bpy.data.objects["GpuMultires"]
    o.data.use_mirror_x = o.data.use_mirror_y = o.data.use_mirror_z = False
    return o

MR_CASES = {
    "erase multires displacement": ("Erase Multires Displacement", 0.6),
    "elastic snake hook": ("Elastic Snake Hook", 0.6),
}

def mr_start(case):
    """A copy of the multires mesh in Sculpt Mode with a Draw stroke on it (the displacement)."""
    base = multires_mesh()
    c = copy_of(base); mode('SCULPT')
    builtins._mr_obj = c
    builtins._mr_paths = paths(c, n=2, dabs=10, spread=0.35)
    brush("Draw", 0.6); stroke(builtins._mr_paths)
    return 1

def mr_brush(case):
    name, radius = MR_CASES[case]
    brush(name, radius); stroke(builtins._mr_paths)
    return 1

def mr_end():
    c = builtins._mr_obj
    mode('OBJECT')
    out = state(c)
    me = c.data; bpy.data.objects.remove(c); bpy.data.meshes.remove(me)
    return out
'''

SWITCH = {"erase multires displacement": "gpu_erase_displacement_grids_off_",
          "elastic snake hook": "gpu_snake_hook_elastic_grids_off_"}


def _log_line(b):
    log = os.path.join(b.docs, "sculpt_timing.log")
    try:
        return open(log).read().strip().splitlines()[-1]
    except Exception:
        return ""


def _counts(line):
    out = {}
    for tok in line.split():
        k, _, v = tok.partition("=")
        try:
            out[k] = float(v)
        except ValueError:
            pass
    return out


def _run(b, case, label):
    """One run: the Draw stroke, then the brush's strokes timed alone. Returns the brush's timer
    counts and the load (1 min) beside them; the mesh's state is kept in the app under `label`."""
    b.py(SETUP + "bpy.app.debug_value = 7311\nresult = mr_start(%r)" % case, timeout=180.0)
    b.py("bpy.app.debug_value = 7312\nresult = 1")
    time.sleep(0.6)
    load = os.getloadavg()[0]
    b.py(SETUP + "result = mr_brush(%r)" % case, timeout=180.0)
    b.py("bpy.app.debug_value = 7312\nresult = 1")
    time.sleep(0.6)
    counts = _counts(_log_line(b))
    b.py(SETUP + "builtins._mr_%s = mr_end()\nbpy.app.debug_value = 0\nresult = 1" % label,
         timeout=180.0)
    counts["load"] = round(load, 1)
    return counts


def _check(b, case):
    sw = SWITCH[case]
    try:
        dense._switch(b, "gpu_sculpt_off_", True)
        dense._switches_read()
        cpu = _run(b, case, "cpu")
        cpu2 = _run(b, case, "cpu2")
        dense._switch(b, "gpu_sculpt_off_", False)
        dense._switch(b, sw, True)
        dense._switches_read()
        before = _run(b, case, "before")
        dense._switch(b, sw, False)
        dense._switches_read()
        after = _run(b, case, "after")
    finally:
        dense._switch(b, "gpu_sculpt_off_", False)
        dense._switch(b, sw, False)
    r = b.py(SETUP + r'''
cpu, cpu2, before, after = (builtins._mr_cpu, builtins._mr_cpu2, builtins._mr_before,
                            builtins._mr_after)
result = dict(pos=float(np.abs(cpu[0] - after[0]).max()),
              pos_before=float(np.abs(cpu[0] - before[0]).max()),
              pos_cpu=float(np.abs(cpu[0] - cpu2[0]).max()),
              moved=int((np.abs(cpu[0] - after[0]) > 0).any(axis=1).sum()))
''')
    per_dab = {k: (v.get("brush_ms", 0.0) / v["dabs"] if v.get("dabs") else None, v.get("load"))
               for k, v in (("cpu", cpu), ("before", before), ("after", after))}
    line = ("%s %s: positions vs Blender's CPU %.2e (before %.2e, Blender's own two runs %.2e); "
            "brush dabs %s, GPU dabs before %s, after %s; ms a dab (load): Blender CPU %s, before %s, "
            "after %s" % (time.strftime("%m-%d %H:%M"), case, r["pos"], r["pos_before"], r["pos_cpu"],
                          after.get("dabs"), before.get("gpu_dabs"), after.get("gpu_dabs"),
                          per_dab["cpu"], per_dab["before"], per_dab["after"]))
    with open(NOTE, "a") as f:
        f.write(line + "\n")
    print(line)
    assert after.get("dabs", 0) > 0, "the brush made no dab: " + line
    assert r["pos"] <= max(TOL, 2.0 * r["pos_cpu"]), line
    assert not before.get("gpu_dabs"), "with its switch off the brush still took GPU dabs: " + line
    assert after.get("gpu_dabs", 0) > 0, "the brush's dabs stayed on the CPU: " + line


def test_erase_multires_displacement_on_the_gpu(b):
    """Erase Multires Displacement (`brushes/multires_displacement_eraser.cc`, kernel
    `grids_erase_displacement`): Draw's displacement erased toward the limit surface as Blender's
    CPU does it."""
    _check(b, "erase multires displacement")


def test_elastic_snake_hook_on_the_gpu(b):
    """Elastic Snake Hook (`brushes/snake_hook.cc`, the elastic deform type; kernel
    `grids_snake_hook` with `elastic_type` 2): every vertex of the reached nodes moved by the grab
    delta's triscale Kelvinlet, as Blender's CPU does it."""
    _check(b, "elastic snake hook")
