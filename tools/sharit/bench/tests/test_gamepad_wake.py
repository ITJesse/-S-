"""The bench's made-up controller wakes the app's main loop (-=S=- editors, 12-15).

The main loop stops after a second with nothing to do (the idle stop) and then runs one
heartbeat turn a second. A connected controller keeps it turning (`WM_ios_loop_busy`, "gamepad"),
and the controller's buttons are read once per turn. The made-up controller's request used to
wake nothing: connected while the loop was stopped, a short press that began and ended before
the next heartbeat was never seen (the Quick Menu did not open right after `b.blender_drawn()`
or `b.blender_ui()`, whose answers come from a heartbeat turn, so the next one is a full second
away).
"""

import os
import time

import test_menu_context as mc


def _missing_wakes(b):
    path = os.path.join(b.docs, "perf.log")
    if not os.path.exists(path):
        return 0
    with open(path) as f:
        return sum(1 for line in f if "the heartbeat found work (gamepad)" in line)


def _tap_left(b):
    """The controller connected and its left button tapped at once (0.12 s: the Quick Menu)."""
    b.gamepad()
    b.gamepad(buttons=("left",), hold=0.12)
    b.wait_until(lambda: [v for v in b.views() if v.cls in b.POPUP_CLASSES], timeout=3.0,
                 what="the Quick Menu open")


def _after(b, question):
    b.reset()
    try:
        question()
        _tap_left(b)
    finally:
        mc._close_menus(b)
        b.gamepad_off()


def test_quick_tap_right_after_the_ledger_question(b):
    _after(b, b.blender_drawn)


def test_quick_tap_right_after_blenders_interface_question(b):
    _after(b, b.blender_ui)


def test_connecting_wakes_the_loop_itself(b):
    """The loop left to stop (2.5 s idle), then the controller: the heartbeat is not what finds
    it (the app's own perf.log says when it is)."""
    b.reset()
    try:
        time.sleep(2.5)
        before = _missing_wakes(b)
        _tap_left(b)
        time.sleep(1.2)  # (a heartbeat's length: a late line would be written by now)
        assert _missing_wakes(b) == before, (
            "the heartbeat found the controller: the bench's request woke nothing")
    finally:
        mc._close_menus(b)
        b.gamepad_off()
