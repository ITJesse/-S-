# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""A file that is not on the iPad yet (iCloud Drive or another place in Files, not downloaded) is
brought here before Blender reads it, and the wait is shown (GitHub issue 39: the app looked
frozen). The read goes through a file coordinator off the main thread; when it has not ended after
a moment, a native alert names the file and offers Cancel, in every interface style. Cancel leaves
the open file as it is. A file that is here already shows no wait at all. This holds for a file
picked in the system's picker and for one opened by its path (Recent Files, Revert, a script).

The bench has no file in a cloud: `hold:on` holds every such read as a download holds it, and
`outside:<path>` counts a file under Documents as one outside the app, as a provider's file is."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_modifier_reach as picker  # noqa: E402  (the file selector's development request)

FOLDER = "wait_bench"
NAME = "held.blend"
REL = FOLDER + "/" + NAME

# A file whose scene holds an object named "Held", then a new file with unsaved work in it: an
# object named "Mine".
SETUP = ("import os\n"
         "os.makedirs(os.path.dirname(%(path)r), exist_ok=True)\n"
         "bpy.ops.mesh.primitive_cube_add()\n"
         "bpy.context.object.name = 'Held'\n"
         "bpy.ops.wm.save_as_mainfile(filepath=%(path)r, copy=True)\n"
         "bpy.data.objects.remove(bpy.data.objects['Held'])\n"
         "bpy.ops.mesh.primitive_cube_add()\n"
         "bpy.context.object.name = 'Mine'\n"
         "result = None")
NAMES = "result = [sorted(o.name for o in bpy.data.objects), bpy.data.filepath]"
OPEN = "bpy.ops.wm.open_mainfile(filepath=%r)\nresult = None"


def _path(b):
    return os.path.join(b.docs, FOLDER, NAME)


def _setup(b, style=None):
    b.reset(style) if style else b.reset()
    b.py(SETUP % {"path": _path(b)}, timeout=30.0)
    assert picker.files(b, "outside:" + REL) == "counts as outside"


def _waits(b):
    answer = picker.files(b, "read")
    return int(answer.split(" waits shown")[0].split("; ")[-1])


def _waiting(b):
    return "waiting for '%s'" % NAME in picker.files(b, "read")


def _names(b):
    return b.py(NAMES)[0]


def _let_go(b):
    picker.files(b, "hold:off")
    picker.files(b, "forget:" + REL)


def _held_open_then_cancel(b, style=None):
    _setup(b, style)
    try:
        assert picker.files(b, "hold:on") == "holding"
        b.py(OPEN % _path(b), timeout=30.0)
        b.wait_until(lambda: _waiting(b), timeout=6.0, what="the wait naming the file")
        names = _names(b)
        assert "Mine" in names and "Held" not in names, "the file was read under the wait: %r" % names
        assert picker.files(b, "wait:cancel") == "cancelled"
        b.wait_until(lambda: not _waiting(b), timeout=4.0, what="the wait gone after Cancel")
        picker.files(b, "hold:off")
        time.sleep(1.5)
        names, filepath = b.py(NAMES)
        assert "Mine" in names and "Held" not in names and filepath == "", (
            "Cancel did not leave the open file as it was: %r %r" % (names, filepath))
    finally:
        _let_go(b)


def test_a_file_opened_by_path_that_is_not_here_shows_the_wait_and_cancel_keeps_the_work(b):
    _held_open_then_cancel(b)


def test_desktop_style_shows_the_same_wait(b):
    try:
        _held_open_then_cancel(b, "CLASSIC")
    finally:
        b.reset()


def test_a_file_opened_by_path_opens_when_it_has_come(b):
    _setup(b)
    try:
        picker.files(b, "hold:on")
        b.py(OPEN % _path(b), timeout=30.0)
        b.wait_until(lambda: _waiting(b), timeout=6.0, what="the wait naming the file")
        picker.files(b, "hold:off")
        b.wait_until(lambda: "Held" in _names(b), timeout=10.0, what="the file open after the wait")
        assert not _waiting(b), "the wait stayed up over the opened file"
        assert os.path.samefile(b.py(NAMES)[1], _path(b))
    finally:
        _let_go(b)
        b.reset()


def test_a_file_that_is_here_opens_with_no_wait(b):
    _setup(b)
    try:
        before = _waits(b)
        b.py(OPEN % _path(b), timeout=30.0)
        b.wait_until(lambda: "Held" in _names(b), timeout=10.0, what="the file open")
        time.sleep(1.0)
        assert _waits(b) == before, "a wait was shown for a file that is here"
    finally:
        _let_go(b)
        b.reset()


def test_a_picked_file_that_is_not_here_shows_the_wait_and_cancel_ends_the_selector(b):
    _setup(b)
    b.py("bpy.ops.wm.save_as_mainfile(filepath=%r)\nresult = None"
         % os.path.join(b.docs, FOLDER, "mine.blend"), timeout=30.0)
    try:
        b.py("bpy.ops.wm.open_mainfile('INVOKE_DEFAULT')\nresult = None")
        picker.wait_selector(b, "open file")
        picker.files(b, "hold:on")
        assert picker.files(b, "pickread:" + REL) == "picked 1"
        b.wait_until(lambda: _waiting(b), timeout=6.0, what="the wait naming the picked file")
        assert picker.files(b, "wait:cancel") == "cancelled"
        b.wait_until(lambda: picker.files(b, "read").startswith("none"), timeout=6.0,
                     what="the selector gone after the wait's Cancel")
        picker.files(b, "hold:off")
        time.sleep(1.0)
        assert "Mine" in _names(b) and "Held" not in _names(b)
        # And let through: the same pick opens the file.
        b.py("bpy.ops.wm.open_mainfile('INVOKE_DEFAULT')\nresult = None")
        picker.wait_selector(b, "open file")
        picker.files(b, "hold:on")
        assert picker.files(b, "pickread:" + REL) == "picked 1"
        b.wait_until(lambda: _waiting(b), timeout=6.0, what="the wait naming the picked file")
        picker.files(b, "hold:off")
        b.wait_until(lambda: "Held" in _names(b), timeout=10.0, what="the picked file open")
        assert not _waiting(b)
    finally:
        _let_go(b)
        b.reset()


# A file with a text that registers itself to run when the file is opened (Text > Register): its
# script leaves a mark in the app, so "did the file's Python run" can be asked afterwards.
SCRIPTED = ("import os\n"
            "os.makedirs(os.path.dirname(%(path)r), exist_ok=True)\n"
            "_t = bpy.data.texts.new('mark.py')\n"
            "_t.write('import bpy\\nbpy.app.driver_namespace[\"wait_bench_ran\"] = True\\n')\n"
            "_t.use_module = True\n"
            "bpy.ops.wm.save_as_mainfile(filepath=%(path)r, copy=True)\n"
            "bpy.data.texts.remove(_t)\n"
            "bpy.app.driver_namespace.pop('wait_bench_ran', None)\n"
            "result = None")
RAN = ("result = [bpy.app.driver_namespace.get('wait_bench_ran', False),\n"
       "          'mark.py' in bpy.data.texts, bpy.app.autoexec_fail]")
OPEN_SCRIPTS = "bpy.ops.wm.open_mainfile(filepath=%r, use_scripts=%s)\nresult = None"


def _open_through_the_wait(b, path, use_scripts):
    picker.files(b, "hold:on")
    before = _waits(b)
    b.py(OPEN_SCRIPTS % (path, use_scripts), timeout=30.0)
    b.wait_until(lambda: _waits(b) > before and "waiting for" in picker.files(b, "read"),
                 timeout=6.0, what="the wait for the scripted file")
    picker.files(b, "hold:off")
    b.wait_until(lambda: b.py(RAN)[1], timeout=10.0, what="the scripted file open")
    time.sleep(1.0)
    return b.py(RAN)


def test_a_file_opened_untrusted_through_the_wait_does_not_run_its_scripts(b):
    b.reset()
    rel = FOLDER + "/scripted.blend"
    path = os.path.join(b.docs, FOLDER, "scripted.blend")
    try:
        b.py(SCRIPTED % {"path": path}, timeout=30.0)
        assert picker.files(b, "outside:" + rel) == "counts as outside"
        ran, _open, blocked = _open_through_the_wait(b, path, False)
        assert not ran, "the file's script ran though it was opened with scripts off"
        assert blocked, "Blender does not say the file's scripts were held back"
        # And the other way round: asked for with scripts on, they run (the mark proves the
        # test's script can run at all).
        b.reset()
        b.py("bpy.app.driver_namespace.pop('wait_bench_ran', None)\nresult = None")
        ran, _open, _blocked = _open_through_the_wait(b, path, True)
        assert ran, "the file's script did not run though it was opened with scripts on"
    finally:
        picker.files(b, "hold:off")
        picker.files(b, "forget:" + rel)
        b.py("bpy.app.driver_namespace.pop('wait_bench_ran', None)\nresult = None")
        b.reset()
