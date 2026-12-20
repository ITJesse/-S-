# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (usd, 12-15, GitHub issue 39) The wait while an importer or exporter runs.

Blender's manual (File > Import / Export): the importer runs when the file is confirmed. It runs
on the main thread, with the wait cursor as its only sign, and an iPad without a pointer has
none: for a big file the app looked frozen. Now a small native card, a spinner and "Importing
“name”", is put up before the importer starts and taken down when it has ended. It shows 0.6 s
after it began, so a small file never flashes it. No Cancel and no percentage: an importer can't
be stopped and reports no progress.

While the importer runs the app answers nothing, the bench included: what these tests read is the
wait's own record before and after (`workwait:read`: how many began, how many lasted long enough
to show, the last one's line and time). That the card is really on the screen meanwhile, its
spinner turning, is filmed from outside the app (`usd_u6/import_wait/`, the patch's note).

By touch: the top row's Import and Export, the sheets' Import and Save. The mesh is made and the
big file written by script."""

import os
import re
import time

import test_one_import as one
import test_reports as reports
import test_usd as usd

picker = usd.picker

# A grid of a million points as a GLB: some seconds in Blender's glTF importer.
BIG = ("bpy.ops.mesh.primitive_grid_add(x_subdivisions=1000, y_subdivisions=1000)\n"
       "result = len(bpy.context.object.data.vertices)")


def _read(b):
    """[phase, begun, shown, last line, seconds it lasted, failed]."""
    text = picker.files(b, "workwait:read")
    m = re.match(r"work wait: (\w+); begun (\d+); shown (\d+); last '(.*)' lasted ([\d.]+) s(, failed)?$",
                 text)
    assert m, text
    return [m.group(1), int(m.group(2)), int(m.group(3)), m.group(4), float(m.group(5)),
            bool(m.group(6))]


def _gone(b):
    b.wait_until(lambda: _read(b)[0] == "none", timeout=6.0, what="the wait taken down")
    assert not b.find(ident="SHARiTWorkWait", shown=False), "the wait's card stays"


def _big_glb(b, name):
    """A big .glb in the bench's folder, written by script; its path as `pick:` takes it."""
    folder = os.path.join(usd._mac_dir(b), one.FOLDER)
    os.makedirs(folder, exist_ok=True)
    b.py(one.EMPTY)
    assert b.py(BIG, timeout=60.0) == 1002001
    b.py("bpy.ops.export_scene.gltf(filepath=%r)\nresult = 0" % os.path.join(folder, name),
         timeout=300.0)
    b.py(one.EMPTY)
    return "usd_bench/%s/%s" % (one.FOLDER, name)


def _forget(b, *names):
    for name in names:
        try:
            os.remove(os.path.join(usd._mac_dir(b), one.FOLDER, name))
        except OSError:
            pass


def test_a_big_import_shows_the_wait_until_the_scene_is_there(b):
    b.reset()
    try:
        path = _big_glb(b, "big_wait.glb")
        was = _read(b)
        one._import_picks(b, path)
        b.tap(usd._sheet_button(b, "Import"), settle=0.0)
        b.wait_until(lambda: b.py("result = len(bpy.data.objects)", window=False, timeout=300.0),
                     timeout=300.0, what="the big file imported")
        _gone(b)
        now = _read(b)
        assert now[1] == was[1] + 1, "no wait began: %r" % (now,)
        assert now[3] == "Importing “big_wait.glb”", now
        assert now[4] >= 0.6 and now[2] == was[2] + 1, (
            "the import took %.2f s and the wait did not show: %r" % (now[4], now))
        assert not now[5], now
    finally:
        _forget(b, "big_wait.glb")
        b.reset()


def test_a_small_import_never_shows_the_wait(b):
    b.reset()
    try:
        b.py(one.EMPTY)
        path = one._place(b, "small_wait.obj", content=one.CUBE_OBJ)
        was = _read(b)
        one._import_picks(b, path)
        b.tap(usd._sheet_button(b, "Import"))
        b.wait_until(lambda: b.py("result = len(bpy.data.objects)", window=False), timeout=20.0,
                     what="the cube imported")
        _gone(b)
        now = _read(b)
        assert now[1] == was[1] + 1 and now[3] == "Importing “small_wait.obj”", now
        assert now[4] < 0.6 and now[2] == was[2], "a small file's wait showed: %r" % (now,)
    finally:
        _forget(b, "small_wait.obj")
        b.reset()


def test_a_big_export_shows_the_wait_too(b):
    b.reset()
    out = os.path.join(usd._mac_dir(b), "big_wait_out.glb")
    if os.path.exists(out):
        os.remove(out)
    try:
        usd._selector_closed(b)
        b.py(one.EMPTY)
        b.py("bpy.ops.mesh.primitive_grid_add(x_subdivisions=1400, y_subdivisions=1400)\n"
             "result = 0", timeout=120.0)
        was = _read(b)
        rows = usd._menu_rows(b, "Export")
        gltf = [r for r in rows if r.text and r.text.startswith("glTF 2.0")]
        assert gltf, [r.text for r in rows]
        b.tap(gltf[0])
        picker.wait_selector(b, "save")
        assert picker.files(b, "name:big_wait_out.glb") == "name set"
        assert picker.files(b, "folder:usd_bench") == "folder set"
        b.tap(usd._sheet_button(b, "Save"), settle=0.0)
        b.wait_until(lambda: os.path.exists(out) and os.path.getsize(out) > 0 and
                     _read(b)[0] == "none", timeout=300.0, what="the .glb written")
        _gone(b)
        now = _read(b)
        assert now[1] == was[1] + 1 and now[3] == "Exporting “big_wait_out.glb”", now
        assert now[4] >= 0.6 and now[2] == was[2] + 1, (
            "the export took %.2f s and the wait did not show: %r" % (now[4], now))
    finally:
        if os.path.exists(out):
            os.remove(out)
        b.reset()


def test_a_broken_file_takes_the_wait_down_and_reports(b):
    b.reset()
    try:
        b.py(one.EMPTY)
        path = one._place(b, "broken_wait.glb", content="this is no glTF file\n" * 50)
        was = _read(b)
        one._import_picks(b, path)
        b.tap(usd._sheet_button(b, "Import"))
        b.wait_until(lambda: _read(b)[1] == was[1] + 1 and _read(b)[0] == "none", timeout=30.0,
                     what="the wait begun and gone")
        _gone(b)
        assert b.py("result = len(bpy.data.objects)", window=False) == 0
        said = reports._session_reports(b)
        assert "kind 2" in said or "kind 3" in said or "rror" in said, (
            "the importer's error is not reported: %s" % said)
        assert _read(b)[5], "the wait did not see the failure: %r" % (_read(b),)
    finally:
        _forget(b, "broken_wait.glb")
        b.reset()


def test_a_tap_made_during_the_import_changes_no_selection(b):
    """The app takes no touch while it imports; one made meanwhile arrives after. It must not
    select or deselect: here a tap on the one object of the scene, selected or not before."""
    b.reset()
    try:
        path = _big_glb(b, "tap_wait.glb")
        b.py("bpy.ops.mesh.primitive_cube_add(size=4)\n"
             "bpy.context.object.name = 'Mine'\n"
             "bpy.ops.object.select_all(action='DESELECT')\nresult = 0")
        point = b.view3d_point(0.5, 0.5)
        one._import_picks(b, path)
        b.tap(usd._sheet_button(b, "Import"), settle=0.0)
        time.sleep(0.4)
        # (The bench's touch is asked for while the app is busy: it is made when the app turns
        # again, as a held touch is.)
        try:
            b.tap(point, settle=0.0)
        except Exception:  # noqa (the app answers the bench nothing meanwhile)
            pass
        b.wait_until(lambda: b.py("result = len(bpy.data.objects)", window=False, timeout=300.0)
                     > 1, timeout=300.0, what="the big file imported")
        _gone(b)
        time.sleep(0.5)
        assert b.py("result = bpy.data.objects['Mine'].select_get()", window=False) is False, (
            "the tap made during the import selected the cube")
    finally:
        _forget(b, "tap_wait.glb")
        b.reset()
