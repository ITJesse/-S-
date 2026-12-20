# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (usd, 12-16, GitHub issue 39) The wait while a big .blend opens.

Blender's manual (File > Open, File > Open Recent): the file is read when it is chosen. The read
runs on the main thread with the wait cursor as its only sign, and an iPad without a pointer has
none. The card of `test_import_wait.py`, with "Opening “name.blend”", is put up where every read
of a .blend begins (Blender's `WM_file_read`), so the top row's Open, a recent file and a file
handed over by another app all have it; it shows 0.6 s after it began, so a small file never
flashes it. Saving has no wait: 200 MB saved in 0.7 s on the bench.

While the file is read the app answers nothing: what these tests read is the wait's own record
(`workwait:read`) before and after. The card on the screen is filmed from outside the app for the
importers (the same card and code).

By touch: the top row's Open and its picker; the welcome sheet's recent file. The big file is
made and saved by script."""

import os
import time

import test_import_wait as iw
import test_one_import as one
import test_usd as usd

picker = usd.picker

# Five grids of two million points each: a .blend of some hundred megabytes, a second or more to read.
BIG = ("bpy.ops.mesh.primitive_grid_add(x_subdivisions=1500, y_subdivisions=1440)\n"
       "for _i in range(4):\n"
       "    bpy.ops.object.duplicate()\n"
       "result = len(bpy.data.objects)")
NEW = "bpy.ops.wm.read_homefile(app_template='')\nresult = 0"
HISTORY = ("import os\n"
           "_h = os.path.join(bpy.utils.user_resource('CONFIG'), 'recent-files.txt')\n"
           "result = [_h, open(_h).read() if os.path.exists(_h) else None]")
RESTORE = ("import os\n"
           "_h, _saved = %r\n"
           "if _saved is None:\n"
           "    os.remove(_h) if os.path.exists(_h) else None\n"
           "else:\n"
           "    open(_h, 'w').write(_saved)\n"
           "bpy.ops.wm.read_history()\n"
           "result = 0")


def _saved(b, name, big):
    """A .blend in the bench's folder, saved by script, and a new file open after it; its path on
    the Mac."""
    folder = os.path.join(usd._mac_dir(b), one.FOLDER)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    b.py(one.EMPTY)
    if big:
        assert b.py(BIG, timeout=300.0) == 5
    else:
        b.py("bpy.ops.mesh.primitive_cube_add()\nresult = 0")
    b.py("bpy.ops.wm.save_as_mainfile(filepath=%r)\nresult = 0" % path, timeout=300.0)
    b.py(NEW, timeout=120.0)
    assert b.py("result = bpy.data.filepath") == ""
    return path


def _open_picks(b, name):
    usd._selector_closed(b)
    b.tap(usd._top_button(b, "Open"))
    selector = picker.wait_selector(b, "open file")
    assert "WM_OT_open_mainfile" in selector, selector
    was = iw._read(b)
    picker.files(b, "pick:usd_bench/%s/%s" % (one.FOLDER, name), timeout=300.0)
    return was


def _opened(b, name):
    b.wait_until(lambda: b.py("result = bpy.path.basename(bpy.data.filepath)", window=False,
                              timeout=300.0) == name, timeout=300.0, what="%s opened" % name)
    iw._gone(b)


def _shown(was, now, name):
    assert now[1] == was[1] + 1, "no wait began: %r" % (now,)
    assert now[3] == "Opening “%s”" % name, now
    assert now[4] >= 0.6 and now[2] == was[2] + 1, (
        "the file took %.2f s to open and the wait did not show: %r" % (now[4], now))
    assert not now[5], now


def test_a_big_file_opened_from_the_top_row_shows_the_wait(b):
    b.reset()
    history = b.py(HISTORY)
    try:
        _saved(b, "big_open.blend", big=True)
        was = _open_picks(b, "big_open.blend")
        _opened(b, "big_open.blend")
        assert b.py("result = len(bpy.data.objects)") == 5
        _shown(was, iw._read(b), "big_open.blend")
    finally:
        iw._forget(b, "big_open.blend")
        b.py(RESTORE % (history,))
        b.reset()


def test_a_small_file_never_shows_the_wait(b):
    b.reset()
    history = b.py(HISTORY)
    try:
        _saved(b, "small_open.blend", big=False)
        was = _open_picks(b, "small_open.blend")
        _opened(b, "small_open.blend")
        now = iw._read(b)
        assert now[1] == was[1] + 1 and now[3] == "Opening “small_open.blend”", now
        assert now[4] < 0.6 and now[2] == was[2], "a small file's wait showed: %r" % (now,)
    finally:
        iw._forget(b, "small_open.blend")
        b.py(RESTORE % (history,))
        b.reset()


def test_a_big_recent_file_shows_the_wait(b):
    """The welcome sheet's recent file, tapped: Blender's Open Recent call (the file's path, no
    selector)."""
    b.reset()
    history = b.py(HISTORY)
    try:
        path = _saved(b, "big_recent.blend", big=True)
        # (A save by script is not recorded as recent: the history is written as Blender writes
        # it, the path as the app sees it, and read again with Blender's own `wm.read_history`.)
        b.py("import os\n"
             "_p = os.path.join(os.environ['HOME'].rstrip('/'), 'Documents', %r)\n"
             "assert os.path.exists(_p), _p\n"
             "open(%r, 'w').write(_p + '\\n' + (%r or ''))\n"
             "bpy.ops.wm.read_history()\nresult = 0"
             % (os.path.relpath(path, b.docs), history[0], history[1]))
        b.py("bpy.ops.wm.splash('INVOKE_DEFAULT')\n")
        b.wait_for(ident="SHARiTWelcomeMark", timeout=8.0)
        time.sleep(0.6)  # (The sheet's arrival.)
        b.wait_for(text="big_recent", cls="UILabel", timeout=6.0)
        b.wait_at_rest()
        # (The row is a table's cell: a touch at its name lands on the cell, not on the label.)
        name = b.one(text="big_recent", cls="UILabel")
        assert name.shown_fully, name
        was = iw._read(b)
        b.tap(name.center, settle=0.0)
        _opened(b, "big_recent.blend")
        _shown(was, iw._read(b), "big_recent.blend")
    finally:
        iw._forget(b, "big_recent.blend")
        b.py(RESTORE % (history,))
        b.reset()
