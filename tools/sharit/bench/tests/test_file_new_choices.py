# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""File > New's other two answers by touch: Save and Cancel (GitHub issue 7 names them; its
Don't Save is in `test_file_new.py`).

Blender's manual (Files > Blend Files > Open & Save, "New"): with unsaved changes Blender asks
first. Blender's own code (`wm_block_file_close_save`, wm_files.cc): Save on a file that has been
saved before writes it and then goes on to the new file; Save on a file never saved invokes Save,
which asks where, and does not go on (the new file is not made); Cancel leaves everything as it is."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_core as core  # noqa: E402
import test_file_new as fn  # noqa: E402
import test_modifier_reach as picker  # noqa: E402

NAMES = "result = sorted(o.name for o in bpy.data.objects)"


def _a_change(b):
    """An unsaved change, as an edit by hand makes: a second cube, the file marked changed."""
    b.py("bpy.ops.mesh.primitive_cube_add(location=(3, 0, 0))\n"
         "bpy.ops.ed.undo_push(message='bench')\nresult = 0")
    b.wait_until(lambda: b.py("result = bpy.data.is_dirty"), timeout=5.0, what="unsaved changes")


def _asked(b):
    b.wait_until(lambda: "Save" in core._header_step(b, "dialog:read"), timeout=6.0,
                 what="the question about unsaved changes")


def test_file_new_save_writes_the_file_then_gives_a_new_one(b):
    b.reset()
    fresh = b.py(NAMES)
    path = b.py("import os\nresult = os.path.expanduser('~/Documents/bench_new_save.blend')")
    b.py("import os\nif os.path.exists(%r): os.remove(%r)\n"
         "bpy.ops.wm.save_as_mainfile(filepath=%r)\nresult = 0" % (path, path, path))
    try:
        _a_change(b)
        changed = b.py(NAMES)
        assert len(changed) == len(fresh) + 1
        fn._file_new(b, "General")
        _asked(b)
        fn._press(b, "Save")
        try:
            b.wait_until(lambda: b.py("result = bpy.data.filepath", window=False) == "",
                         timeout=20.0, what="the new General file")
        except Exception:
            raise AssertionError("after File > New > General > Save: path %r, objects %r; "
                                 "dialog: %s" % (b.py("result = bpy.data.filepath", window=False),
                                                 b.py(NAMES, window=False),
                                                 core._header_step(b, "dialog:read")))
        assert b.py(NAMES, window=False) == fresh
        # The file on disk holds the change.
        on_disk = b.py("with bpy.data.libraries.load(%r) as (src, dst):\n"
                       "    names = list(src.objects)\n"
                       "result = sorted(names)" % path, window=False)
        assert on_disk == changed, "saved %r, the change was %r" % (on_disk, changed)
    finally:
        b.py("import os\nif os.path.exists(%r): os.remove(%r)\nresult = 0" % (path, path),
             window=False)
        b.reset()


def test_file_new_cancel_leaves_the_file_as_it_is(b):
    b.reset()
    _a_change(b)
    changed = b.py(NAMES)
    fn._file_new(b, "General")
    _asked(b)
    fn._press(b, "Cancel")
    b.wait_until(lambda: "Save" not in core._header_step(b, "dialog:read"), timeout=6.0,
                 what="the question gone after Cancel")
    assert b.py(NAMES, window=False) == changed
    assert b.py("result = bpy.data.is_dirty", window=False)
    b.reset()


def test_file_new_save_on_a_file_never_saved_asks_where(b):
    """Blender invokes Save (`WM_OT_save_mainfile`), which asks where; on the iPad the Save sheet. Blender does not go
    on to the new file afterwards, so after the sheet's Cancel the changed file is still there."""
    b.reset()
    _a_change(b)
    changed = b.py(NAMES)
    fn._file_new(b, "General")
    _asked(b)
    fn._press(b, "Save")
    answer = picker.wait_selector(b, "save", timeout=8.0)
    try:
        assert " for WM_OT_save_mainfile;" in answer, answer
    finally:
        picker.files(b, "cancel")
    b.wait_until(lambda: picker.files(b, "read").startswith("none"), timeout=6.0,
                 what="the Save sheet gone after Cancel")
    assert b.py(NAMES, window=False) == changed
    assert b.py("result = [bpy.data.filepath, bpy.data.is_dirty]", window=False) == ["", True]
    b.reset()
