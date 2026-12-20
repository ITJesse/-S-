# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""`gp_storagebuf_wait` (gp-present, 12-10; off by default): on unified memory (every iPad, the
Mac bench) a storage buffer read after `async_flush_to_host` waits only for the GPU work that
wrote it, not for everything in flight (`GPU_finish`, `MTLStorageBuf::read`).
`notes/gp-present-path-1209.md` 6 (a): EEVEE's `ShadowModule::init` reads a statistics buffer
four frames old every viewport frame and stalled the main thread on the frame before.

The probe (`_sharit_frame.latency()`) counts the reads by how they waited ("storage reads full N
narrow N"). With the switch off every read waits for everything; on, EEVEE's reads are narrow and
the settled picture is the same to the pixel. Set with `_sharit_frame.gp_switch`."""

import os
import re
import time

NOTE = os.path.expanduser("~/Developer/sharit_parallel/notes/gp-present-1210.txt")
FACTORY = "bpy.ops.wm.read_homefile(app_template='')\n"
SHADING = ("for _a in bpy.context.window.screen.areas:\n"
           "    if _a.type == 'VIEW_3D':\n"
           "        _a.spaces.active.shading.type = %r\n")


def _switch(b, on):
    """`gp_storagebuf_wait` on, off, or back to its default (None)."""
    b.py("import _sharit_frame\n_sharit_frame.gp_switch(%r, %r)\n" % ('gp_storagebuf_wait', on))


def _reads(b, frames=30, switch=None):
    """Redraws (the cube moved back and forth) with the probe on: (full, narrow). `switch`:
    `gp_storagebuf_wait` set right after the probe starts (so the probe sees its first commit)."""
    b.py("import _sharit_frame\n_sharit_frame.latency(True)\n" +
         ("" if switch is None else
          "_sharit_frame.gp_switch(%r, %r)\n" % ('gp_storagebuf_wait', switch)))
    try:
        for k in range(frames):
            # The cube moved back and forth: EEVEE starts its samples again and renders the
            # shadows (which flush the statistics), as each sample of a stroke does. A redraw of
            # a still view whose samples are done renders nothing and flushes nothing.
            b.py("bpy.data.objects['Cube'].location.x = %r\n" % (0.01 * (k % 2)))
            time.sleep(0.03)
        time.sleep(0.5)
    finally:
        text = b.py("import _sharit_frame\nresult = _sharit_frame.latency(False)\n")
    with open(NOTE, "a") as f:
        f.write("%s after build 6, Material Preview, cube, %d redraws, gp_storagebuf_wait %s: %s\n"
                % (time.strftime("%m-%d %H:%M"), frames,
                   b.py("import _sharit_frame\nresult = _sharit_frame.gp_switch(%r)\n"
                        % "gp_storagebuf_wait"), text))
    global _last_text
    _last_text = text
    m = re.search(r"storage reads full ([0-9]+) narrow ([0-9]+)", text)
    assert m, "the probe has no storage reads: %r" % text
    return int(m.group(1)), int(m.group(2))


def _material_preview(b):
    b.py(FACTORY, window=False, timeout=60.0)
    time.sleep(1.0)
    b.py(SHADING % "MATERIAL")
    # Few samples, so a still view is settled (and pictures comparable) within a second.
    b.py("bpy.context.scene.eevee.taa_samples = 4\n")
    time.sleep(3.0)  # EEVEE's shaders.


def test_storagebuf_reads_wait_for_everything_with_the_switch_off(b):
    # (On by default since 12-10: set off explicitly, and back to its default after.)
    _switch(b, False)
    _material_preview(b)
    try:
        full, narrow = _reads(b)
    finally:
        _switch(b, None)
        b.py(FACTORY, window=False, timeout=60.0)
    assert full > 0, "EEVEE made no storage buffer read in Material Preview"
    assert narrow == 0, "narrow reads with the switch off: %d" % narrow


def test_storagebuf_reads_are_narrow_with_the_switch_on(b):
    _material_preview(b)
    try:
        _switch(b, True)
        full, narrow = _reads(b)
    finally:
        _switch(b, None)
        b.py(FACTORY, window=False, timeout=60.0)
    assert narrow > 0, "no narrow read with the switch on (full %d)" % full
    assert full <= narrow // 10, "full reads %d against narrow %d with the switch on" % (full, narrow)


RENDER = ("import bpy, hashlib, array, os, _sharit_frame\n"
          "sc = bpy.context.scene\n"
          # The bench's start file has neither camera nor light: one of each, the same every time
          # (a light, so EEVEE renders shadows and its statistics are flushed and read).
          "if sc.camera is None:\n"
          "    cam = bpy.data.objects.new('gp_sb_cam', bpy.data.cameras.new('gp_sb_cam'))\n"
          "    sc.collection.objects.link(cam)\n"
          "    cam.location = (7.0, -7.0, 5.0)\n"
          "    cam.rotation_euler = (1.1, 0.0, 0.785)\n"
          "    sc.camera = cam\n"
          "if not any(o.type == 'LIGHT' for o in sc.objects):\n"
          "    sun = bpy.data.objects.new('gp_sb_sun', bpy.data.lights.new('gp_sb_sun', 'SUN'))\n"
          "    sc.collection.objects.link(sun)\n"
          "    sun.rotation_euler = (0.6, 0.2, 0.3)\n"
          "sc.render.resolution_x, sc.render.resolution_y = 320, 240\n"
          "sc.render.resolution_percentage = 100\n"
          "sc.eevee.taa_render_samples = 4\n"
          "sc.render.image_settings.file_format = 'PNG'\n"
          "sc.render.filepath = os.path.join(bpy.app.tempdir, 'gp_storagebuf_%s.png')\n"
          "_sharit_frame.latency(True)\n"
          "bpy.ops.render.render(write_still=True)\n"
          "_text = _sharit_frame.latency(False)\n"
          "im = bpy.data.images.load(sc.render.filepath)\n"
          "a = array.array('f', [0.0]) * len(im.pixels)\n"
          "im.pixels.foreach_get(a)\n"
          "result = [hashlib.md5(a.tobytes()).hexdigest(), _text]\n"
          "bpy.data.images.remove(im)\n")


def _render(b, on, name):
    """EEVEE's final render of the default cube with the switch as given (its shadow loop flushes
    the statistics and reads them at once): the picture's hash and the probe's text."""
    _switch(b, on)
    digest, text = b.py(RENDER % name, timeout=120.0)
    with open(NOTE, "a") as f:
        f.write("%s after build 6, EEVEE render, gp_storagebuf_wait %s: %s %s\n"
                % (time.strftime("%m-%d %H:%M"), on, digest, text))
    return digest, text


def test_storagebuf_settled_picture_is_the_same(b):
    # 12-10 10:24 and 11:00: the settled Material Preview is not the same picture twice with the
    # switch off (303 rows differ between two redraws), so the viewport cannot judge. EEVEE's
    # final render is the same twice: off, on, off; the two offs must agree first.
    b.py(FACTORY, window=False, timeout=60.0)
    try:
        off = _render(b, False, "off")
        on = _render(b, True, "on")
        again = _render(b, False, "off_again")
    finally:
        _switch(b, None)
        b.py(FACTORY, window=False, timeout=60.0)
    assert off[0] == again[0], "EEVEE's render is not the same twice with the switch off"
    m = re.search(r"storage reads full ([0-9]+) narrow ([0-9]+)", on[1])
    assert m and int(m.group(2)) > 0, "no narrow read in the render with the switch on: %r" % on[1]
    assert on[0] == off[0], "EEVEE's render differs with the switch on"


_last_text = ""


def _waited(b):
    """The last #_reads' main-thread time in those waits, ms: (full, narrow)."""
    m = re.search(r"waited ms full ([0-9.]+) narrow ([0-9.]+)", _last_text)
    assert m, "the probe has no wait times: %r" % _last_text
    return float(m.group(1)), float(m.group(2))


def test_storagebuf_ab_is_measured(b):
    """Measure only: the same redraws three times off and on, in turn (the note has each)."""
    _material_preview(b)
    rows = []
    try:
        for k in range(3):
            for on in (False, True):
                _switch(b, on)
                rows.append((on,) + _reads(b, frames=60) + _waited(b))
    finally:
        _switch(b, None)
        b.py(FACTORY, window=False, timeout=60.0)
    with open(NOTE, "a") as f:
        f.write("%s after build 6, storagebuf A/B (on, full, narrow, waited ms full, narrow): %r\n"
                % (time.strftime("%m-%d %H:%M"), rows))
    assert all(r[2] == 0 for r in rows if not r[0]), rows


def _numbering(text):
    m = re.search(r"commit numbering starts ([0-9]+) clean ([0-9]+)", text)
    assert m, "the probe has no commit numbering: %r" % text
    return int(m.group(1)), int(m.group(2))


def test_storagebuf_each_switch_on_waits_fully_first(b):
    """On, off, on: the commits made while off are not numbered, so after EVERY turn on the
    numbering starts again and the first read waits for everything (clean) before any read
    narrows.
    (12-12: the switch is on by default since 12-10, so a first "on" changed nothing and no
    numbering started in the probe's window: starts 0, every read narrow. The test turns it off
    first; the commits of the scene's load and its first redraws then stop the numbering.)"""
    _switch(b, False)
    _material_preview(b)
    seen = []
    try:
        for on in (True, False, True):
            full, narrow = _reads(b, frames=20, switch=on)
            seen.append((on, full, narrow) + _numbering(_last_text))
    finally:
        _switch(b, None)
        b.py(FACTORY, window=False, timeout=60.0)
    with open(NOTE, "a") as f:
        f.write("%s after build 6, storagebuf on/off/on (on, full, narrow, numbering starts, clean): %r\n"
                % (time.strftime("%m-%d %H:%M"), seen))
    for on, full, narrow, starts, cleans in seen:
        if on:
            assert starts == 1 and cleans == 1, "the numbering did not start again clean: %r" % seen
            assert full >= 1 and narrow > 0, seen
        else:
            assert narrow == 0 and starts == 0, "a narrow read with the switch off: %r" % seen
