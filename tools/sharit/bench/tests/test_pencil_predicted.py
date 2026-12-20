# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The Apple Pencil's predicted samples and hover, handed to -=S=-'s own drawing (gp-input,
12-10; `intern/ghost/intern/GHOST_PencilIOS.h`: `GHOST_iosPencilPredicted`,
`GHOST_iosPencilHovering`; the gp workers' shared interface).

UIKit gives each Pencil delivery a guess of where the Pencil goes next
(`UIEvent.predictedTouchesForTouch:`). The window keeps the newest delivery's guesses in
Blender's window pixels (y up, as the cursor events), oldest first, and drops them when the
Pencil lifts. Kept while either reader's switch is on: `gp_predicted_tip` or `gp_live_ink` (one
source of predictions for both; both default OFF): with both off, nothing is kept and the reader
gets none. The bench's made-up touches carry no guesses, so the
bench has a stand-in (`GHOST_iosPencilPredictedBench`: the delivery's last motion carried on),
which runs the same way into the same store. Read here from a script through ctypes, as the
predicted tip reads it from C. Nothing of it is ever stored in a drawing."""

import time

import test_gpencil_strokes as g

SWITCH = "gp_predicted_tip"
LIVE_INK = "gp_live_ink"

# A timer reading the predictions every 4 ms while a stroke is drawn: [n, [x, y, pressure, t]...].
READER = r'''
import bpy, ctypes
_lib = ctypes.CDLL(None)
_fn = getattr(_lib, %r)
_fn.restype = ctypes.c_int
_ns = bpy.app.driver_namespace
_ns['sharit_pred'] = []
_ns['sharit_pred_on'] = True
_XY = (ctypes.c_float * 2) * 16
def _sharit_pred_read():
    ns = bpy.app.driver_namespace
    if not ns.get('sharit_pred_on'):
        return None
    xy = _XY()
    pr = (ctypes.c_float * 16)()
    tm = (ctypes.c_double * 16)()
    n = _fn(xy, pr, tm, 16)
    ns['sharit_pred'].append([n] + [[xy[i][0], xy[i][1], pr[i], tm[i]] for i in range(n)])
    return 0.004
bpy.app.timers.register(_sharit_pred_read, first_interval=0.0, persistent=True)
'''
GHOST_READ = "GHOST_iosPencilPredicted"
WM_READ = "WM_sharit_pencil_predicted"


def switch(b, on, name=SWITCH):
    b.py("import _sharit_frame\n_sharit_frame.gp_switch(%r, %r)\n" % (name, on), window=False)


def bench_stand_in(b, n, step=1.0 / 120.0):
    b.py("import ctypes\n_lib = ctypes.CDLL(None)\n"
         "_lib.GHOST_iosPencilPredictedBench.argtypes = [ctypes.c_int, ctypes.c_double]\n"
         "_lib.GHOST_iosPencilPredictedBench(%d, %r)\n" % (n, step), window=False)


def _stroke_right(b, y=0.45, reader=GHOST_READ):
    """A stroke to the right, read all along; the reads (the last ones after the lift)."""
    p0, p1 = b.view3d_point(0.3, y), b.view3d_point(0.7, y)
    b.py(READER % reader, window=False)
    b.touch(g._line(p0, p1, 0, 800, 1, pressure=0.7))
    time.sleep(0.3)
    b.py("bpy.app.driver_namespace['sharit_pred_on'] = False", window=False)
    time.sleep(0.05)
    reads = b.py("result = bpy.app.driver_namespace.get('sharit_pred', [])", window=False)
    return p0, p1, reads


def _end(b):
    bench_stand_in(b, 0)
    switch(b, None)
    switch(b, None, LIVE_INK)


def test_the_symbols_are_there_for_a_script(b):
    """The four functions a script reads through are in the app (kept by the linker)."""
    got = b.py("import ctypes\n_lib = ctypes.CDLL(None)\n"
               "result = [hasattr(_lib, n) for n in ('GHOST_iosPencilPredicted', "
               "'GHOST_iosPencilHovering', 'GHOST_iosPencilPredictedBench', "
               "'WM_sharit_pencil_predicted')]\n", window=False)
    assert got == [True, True, True, True], got


test_the_symbols_are_there_for_a_script.keep_state = True


def test_with_the_switch_off_there_are_none(b):
    """The default (both readers off): even with the bench's stand-in on, no guesses are kept or
    read."""
    def body(b):
        try:
            switch(b, None)
            switch(b, None, LIVE_INK)
            bench_stand_in(b, 3)
            _, _, reads = _stroke_right(b)
            assert reads and all(r[0] == 0 for r in reads), reads[:5]
        finally:
            _end(b)
    g._run(b, body)


def test_without_guesses_there_are_none(b):
    """Switch on, the bench's touches as they are (no guesses, as UIKit's made-up touches): none
    are handed on, during the stroke or after it."""
    def body(b):
        try:
            switch(b, True)
            bench_stand_in(b, 0)
            _, _, reads = _stroke_right(b)
            assert reads and all(r[0] == 0 for r in reads), reads[:5]
        finally:
            _end(b)
    g._run(b, body)


def test_the_guesses_lie_ahead_of_the_pencil_and_go_at_the_lift(b):
    """Switch on, the stand-in at 3 guesses 1/120 s apart: during a stroke to the right the
    guesses are 3, oldest first, each at or right of the one before and of the Pencil's start, in
    the window's pixels, at the stroke's pressure, later in time one after another; after the
    lift there are none."""
    def body(b):
        try:
            switch(b, True)
            bench_stand_in(b, 3)
            p0, p1, reads = _stroke_right(b)
            during = [r for r in reads if r[0] > 0]
            assert len(during) >= 5, "too few guesses handed on: %r" % (reads[:5],)
            x0, y0 = g._px(b, p0)
            x1, _ = g._px(b, p1)
            for r in during:
                assert r[0] == 3, r
                xs = [s[0] for s in r[1:]]
                assert xs == sorted(xs), r
                assert x0 - 2 <= xs[0] and xs[-1] <= x1 + 0.25 * (x1 - x0), (r, x0, x1)
                assert all(abs(s[1] - y0) <= 4 for s in r[1:]), (r, y0)
                assert all(abs(s[2] - 0.7) < 0.02 for s in r[1:]), r
                ts = [s[3] for s in r[1:]]
                assert ts == sorted(ts) and ts[0] < ts[-1], r
            # The stand-in goes on at the stroke's own speed (one sample's step over one
            # sample's time, the editors' note 12-11): about (x1 - x0) / 0.8 s per second.
            speed = (x1 - x0) / 0.8
            steps = sorted((r[3][0] - r[1][0]) / (r[3][3] - r[1][3]) for r in during
                           if r[3][3] > r[1][3])
            mid = steps[len(steps) // 2]
            assert 0.5 * speed <= mid <= 1.5 * speed, (mid, speed, steps)
            assert reads[-1][0] == 0, "guesses kept after the lift: %r" % (reads[-1],)
        finally:
            _end(b)
    g._run(b, body)


def test_the_live_ink_alone_keeps_them(b):
    """`gp_predicted_tip` off and `gp_live_ink` on: the guesses are kept and read the same (the
    live ink reads them from this one source), and go at the lift."""
    def body(b):
        try:
            switch(b, False)
            switch(b, True, LIVE_INK)
            bench_stand_in(b, 3)
            _, _, reads = _stroke_right(b)
            during = [r for r in reads if r[0] > 0]
            assert len(during) >= 5, "too few guesses handed on: %r" % (reads[:5],)
            assert all(r[0] == 3 for r in during), during[:5]
            assert reads[-1][0] == 0, "guesses kept after the lift: %r" % (reads[-1],)
        finally:
            _end(b)
    g._run(b, body)


def test_blenders_reader_gives_the_events_pressure(b):
    """At the joint: Blender's reader (`WM_sharit_pencil_predicted`) maps the guesses' pressure as
    Blender maps every event's (Preferences > Input > Tablet: threshold, softness;
    `wm_pressure_curve`), so with a softness set, a guess at the Pencil's force has the very
    pressure of the stroke's press at that force, and GHOST's own reader keeps the raw force."""
    import test_gpencil_touchdown_ink as ink

    def body(b):
        try:
            b.py("_i = bpy.context.preferences.inputs\n"
                 "_i.pressure_softness = 0.5\n_i.pressure_threshold_max = 1.0\n", window=False)
            switch(b, True)
            bench_stand_in(b, 3)
            ink.record(b)
            _, _, reads = _stroke_right(b, reader=WM_READ)
            evs = ink.events(b)
            ink.stop_recording(b)
            press = ink.presses(evs)
            assert press and press[0][4], evs[:6]
            during = [r for r in reads if r[0] > 0]
            assert during, reads[:5]
            want = press[0][5]
            assert abs(want - 0.7) > 0.02, ("the softness did not change the pressure", want)
            assert all(abs(s[2] - want) < 0.01 for r in during for s in r[1:]), (want, during[:3])
            _, _, raw = _stroke_right(b, reader=GHOST_READ)
            raw = [r for r in raw if r[0] > 0]
            assert raw and all(abs(s[2] - 0.7) < 0.02 for r in raw for s in r[1:]), raw[:3]
        finally:
            b.py("_i = bpy.context.preferences.inputs\n"
                 "_i.pressure_softness = 0.0\n_i.pressure_threshold_max = 1.0\n", window=False)
            _end(b)
    g._run(b, body)


def test_the_guesses_are_never_drawn(b):
    """The same stroke with the switch off, then on with the stand-in's guesses: the strokes are
    equal, every attribute but the timing (the guesses go to no stroke)."""
    import test_gpencil_touchdown_ink as ink

    def body(b):
        try:
            dumps = {}
            for on in (False, True):
                g._close(b)
                g._open(b)
                switch(b, on)
                bench_stand_in(b, 3 if on else 0)
                _stroke_right(b)
                time.sleep(0.5)
                dumps[on] = (b.py(g.STROKES), b.py(ink.LAST_STROKE))
            assert dumps[False] == dumps[True], dumps
        finally:
            _end(b)
    g._run(b, body)


def test_no_hover_is_known_on_the_bench(b):
    """The bench has no hovering Pencil (its touches have no height): `GHOST_iosPencilHovering`
    says none, also right after a stroke. (The hover itself is the iPad's: the hand test.)"""
    def body(b):
        p0, p1 = b.view3d_point(0.3, 0.5), b.view3d_point(0.5, 0.55)
        b.pencil_path([p0, p1], ms=300, pressure=0.7)
        got = b.py("import ctypes\n_lib = ctypes.CDLL(None)\n"
                   "_lib.GHOST_iosPencilHovering.restype = ctypes.c_bool\n"
                   "_xy = (ctypes.c_float * 2)()\n"
                   "result = bool(_lib.GHOST_iosPencilHovering(_xy))\n", window=False)
        assert got is False, got
    g._run(b, body)
