# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- A text field that came and went leaves the popovers their full height (sculpt, 12-16).

Found 12-15: after the Grease Pencil Layers popover's Add sheet (a native sheet with a name
field), every native popover was 44 points shorter until the app was started again: Snapping's
list no longer reached the window's bottom and scrolled above an empty strip. The overlay's host
(`SKOverlayHostView`, `SKPopover.m`) keeps the keyboard's frame to keep popovers clear of it; with
a hardware keyboard the "keyboard" is the text entry's bar at the bottom, and its frame was kept
after the field was gone.

Each test: Snapping's popover measured, a text field shown and closed as a person does, Snapping's
popover measured again: the same box; and the frame the host keeps is read at each step (in the
failure's text).
"""

import time

import test_gpencil_header_popovers as p
import test_gpencil_strokes as g
import test_header_hold as h
import test_rename_native as r
import test_search as ts

# Every overlay host's kept keyboard frame: None when it keeps none, else [x, y, w, h].
KEPT = ("def _walk(v, out):\n"
        "    _n = _objc.object_getClassName(v).decode()\n"
        "    if _n == 'SKOverlayHostView':\n"
        "        _f = _msg(v, b'keyboardScreenFrame', restype=_Rect)\n"
        "        out.append(None if _f.x == float('inf') or _f.y == float('inf') else [_f.x, _f.y, _f.w, _f.h])\n"
        "    _subs = _msg(v, b'subviews')\n"
        "    for i in range(_msg(_subs, b'count', restype=ctypes.c_ulong)):\n"
        "        _walk(_msg(_subs, b'objectAtIndex:', i, argtypes=(ctypes.c_ulong,)), out)\n"
        "_objc.object_getClassName.restype = ctypes.c_char_p\n"
        "_objc.object_getClassName.argtypes = [ctypes.c_void_p]\n"
        "_out = []\n"
        "_wins = _msg(_scene, b'windows')\n"
        "for i in range(_msg(_wins, b'count', restype=ctypes.c_ulong)):\n"
        "    _walk(_msg(_wins, b'objectAtIndex:', i, argtypes=(ctypes.c_ulong,)), _out)\n"
        "result = _out\n")


DEV = ("_objc.object_getClassName.restype = ctypes.c_char_p\n"
       "_objc.object_getClassName.argtypes = [ctypes.c_void_p]\n"
       "_out = []\n"
       "_wins = _msg(_scene, b'windows')\n"
       "for i in range(_msg(_wins, b'count', restype=ctypes.c_ulong)):\n"
       "    _w = _msg(_wins, b'objectAtIndex:', i, argtypes=(ctypes.c_ulong,))\n"
       "    _g = _msg(_msg(_w, b'keyboardLayoutGuide'), b'layoutFrame', restype=_Rect)\n"
       "    _fr = _msg(_w, b'firstResponder')\n"
       "    _out.append([_objc.object_getClassName(_w).decode(), [_g.x, _g.y, _g.w, _g.h],\n"
       "                 _objc.object_getClassName(_fr).decode() if _fr else None])\n"
       "result = _out\n")


def _kept(b):
    import os
    kept = b.py(b._OBJC + KEPT)
    if os.environ.get("SHARIT_KB_TRACE"):
        with open(os.environ["SHARIT_KB_TRACE"], "a") as f:
            f.write("%r | %r\n" % (kept, b.py(b._OBJC + DEV)))
    return kept


def _snapping_box(b):
    h.open_options(b, "Snapping")
    b.wait_for(text="Snap Target", timeout=6.0)
    time.sleep(0.8)
    box = b.first(cls="SKPopoverContainer").frame
    h._close(b)
    return box


def _same(before, after, trace):
    assert after == before, ("Snapping's popover was %r and is %r after the text field; "
                             "the host's kept keyboard frame: %s" % (before, after, trace))


def _after_the_add_sheet(b, how):
    """Snapping measured, the Layers popover's Add sheet opened and closed `how`, measured again."""
    b.reset()
    before = _snapping_box(b)
    trace = ["at the start %r" % (_kept(b),)]
    g._open(b)
    try:
        p._tap_layers_button(b)
        title, add, close = p._add_sheet(b, p._native_popover(b, "Layers"))
        trace.append("the Add sheet up %r" % (_kept(b),))
        assert any(_kept(b)), "the Add sheet's field brought no keyboard frame: nothing is tested"
        b.tap({"close": close, "outside": (title.center[0], title.frame[1] - 220), "add": add}[how])
        time.sleep(1.0)
        assert p._sheet_gone(b), "the sheet is still up"
        trace.append("after it closed %r" % (_kept(b),))
    finally:
        if b.find(cls="SKPopoverContainer"):
            b.tap(b.view3d_point(0.15, 0.9))
        b.key("ESC")
        g._close(b)
    b.reset()
    trace.append("in a new file %r" % (_kept(b),))
    _same(before, _snapping_box(b), "; ".join(trace))


def test_the_add_sheets_close_button_leaves_popovers_their_height(b):
    _after_the_add_sheet(b, "close")


def test_a_tap_outside_the_add_sheet_leaves_popovers_their_height(b):
    _after_the_add_sheet(b, "outside")


def test_the_add_sheets_add_leaves_popovers_their_height(b):
    _after_the_add_sheet(b, "add")


# A keyboard's frame as UIKit announces it, posted by hand: the bench has a hardware keyboard and
# cannot show the on-screen one.
POST = ("_nc = _msg(_objc.objc_getClass(b'NSNotificationCenter'), b'defaultCenter')\n"
        "_s = lambda t: _msg(_objc.objc_getClass(b'NSString'), b'stringWithUTF8String:', t, argtypes=(ctypes.c_char_p,))\n"
        "_v = _msg(_objc.objc_getClass(b'NSValue'), b'valueWithCGRect:', _Rect(%r, %r, %r, %r), argtypes=(_Rect,))\n"
        "_d = _msg(_objc.objc_getClass(b'NSDictionary'), b'dictionaryWithObject:forKey:', _v,\n"
        "          _s(b'UIKeyboardFrameEndUserInfoKey'), argtypes=(ctypes.c_void_p, ctypes.c_void_p))\n"
        "_msg(_nc, b'postNotificationName:object:userInfo:', _s(%r), None, _d,\n"
        "     argtypes=(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p))\n"
        "result = 1\n")


def test_a_popover_keeps_clear_of_a_keyboard_that_is_up(b):
    """While a field is edited (the Add sheet's) and the keyboard says it is up, the open popover
    stays above it, the frame is still kept a moment later, and a hide gives the room back."""
    b.reset()
    g._open(b)
    try:
        p._tap_layers_button(b)
        popover = p._native_popover(b, "Layers")
        p._add_sheet(b, popover)
        free = b.first(cls="SKPopoverContainer").frame
        sx, sy, sw, sh = b.screen
        top = free[1] - sy + 200.0  # (In the app's own screen points.)
        b.py(b._OBJC + POST % (0.0, top, sw, sh - top, b"UIKeyboardWillChangeFrameNotification"))
        time.sleep(1.0)
        kept = _kept(b)
        box = b.first(cls="SKPopoverContainer").frame
        assert any(k and abs(k[1] - top) < 1.0 for k in kept), \
            "the keyboard's frame was dropped while the field is edited: %r" % (kept,)
        assert box[1] - sy + box[3] <= top + 1.0, \
            "the popover %r reaches under a keyboard whose top is at %.0f" % (box, top)
        b.py(b._OBJC + POST % (0.0, sh, sw, 0.0, b"UIKeyboardWillHideNotification"))
        time.sleep(1.0)
        assert b.first(cls="SKPopoverContainer").frame[3] > box[3], \
            "the popover did not get its room back after the keyboard hid"
    finally:
        b.key("ESC")
        time.sleep(0.5)
        if b.find(cls="SKPopoverContainer"):
            b.tap(b.view3d_point(0.15, 0.9))
        b.key("ESC")
        g._close(b)
        b.reset()


def test_a_rename_leaves_popovers_their_height(b):
    b.reset()
    before = _snapping_box(b)
    trace = ["at the start %r" % (_kept(b),)]
    try:
        r._f2_over_the_view(b)
        b.wait_for(ident=r.FIELD, timeout=6.0)
        trace.append("the rename up %r" % (_kept(b),))
        b.key("A", cmd=True)
        ts.keys(b, "Rock{RETURN}")
        b.wait_gone(ident=r.FIELD, timeout=6.0)
        time.sleep(0.8)
        trace.append("after Return %r" % (_kept(b),))
        _same(before, _snapping_box(b), "; ".join(trace))
        # And closed by Cancel.
        r._f2_over_the_view(b)
        b.wait_for(ident=r.FIELD, timeout=6.0)
        b.tap(b.wait_for(text="Cancel", cls="UILabel", timeout=4.0), settle=0.8)
        b.wait_gone(ident=r.FIELD, timeout=6.0)
        time.sleep(0.8)
        trace.append("after Cancel %r" % (_kept(b),))
        _same(before, _snapping_box(b), "; ".join(trace))
    finally:
        b.reset()
