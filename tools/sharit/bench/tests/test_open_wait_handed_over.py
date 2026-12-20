# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (usd, 12-16, GitHub issue 39) The Open wait for a .blend another app hands over.

A .blend tapped in the Files app, sent with "Open in", or dragged from Files and dropped on the
app (Split View, Slide Over) all end in one place: `GHOST_SystemIOS::handleOpenDocumentRequest`
(the drop through `GHOST_DropIOS.mm`), then Blender's `GHOST_kEventOpenMainFile` and its Open
with the file's path. That read is the one `test_open_wait.py`'s card is put up for.

The bench can't drag from another app. It hands the file over as Launch Services does (`open -b`,
as `test_usd.py`'s hand-over tests do): the same request, so everything after the drop's own
delegate is what is measured here. The drop's delegate itself (the system lending the file, its
copy) is the device's to prove."""

import os

import test_import_wait as iw
import test_open_wait as ow
import test_usd as usd


def _handed(b, name, big):
    """`name` saved by the app, put outside its container, a new file open; its path."""
    inside = ow._saved(b, name, big)
    path = usd._outside(name)
    os.rename(inside, path)
    return path


def _open(b, path):
    was = iw._read(b)
    usd._hand_over(path)
    real = os.path.realpath(path)
    b.wait_until(lambda: os.path.realpath(b.py("result = bpy.data.filepath", window=False,
                                               timeout=300.0) or "/") == real,
                 timeout=300.0, what="the handed-over .blend open")
    iw._gone(b)
    return was


def test_a_big_file_handed_over_shows_the_wait(b):
    b.reset()
    history = b.py(ow.HISTORY)
    path = None
    try:
        path = _handed(b, "big_handed.blend", big=True)
        was = _open(b, path)
        assert b.py("result = len(bpy.data.objects)") == 5
        ow._shown(was, iw._read(b), "big_handed.blend")
    finally:
        if path and os.path.exists(path):
            os.remove(path)
        b.py(ow.RESTORE % (history,))
        b.reset()


def test_a_small_file_handed_over_never_shows_the_wait(b):
    b.reset()
    history = b.py(ow.HISTORY)
    path = None
    try:
        path = _handed(b, "small_handed.blend", big=False)
        was = _open(b, path)
        now = iw._read(b)
        assert now[1] == was[1] + 1 and now[3] == "Opening “small_handed.blend”", now
        assert now[4] < 0.6 and now[2] == was[2], "a small file's wait showed: %r" % (now,)
    finally:
        if path and os.path.exists(path):
            os.remove(path)
        b.py(ow.RESTORE % (history,))
        b.reset()
