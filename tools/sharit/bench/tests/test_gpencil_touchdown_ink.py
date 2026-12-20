# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Ink at touch-down (-=S=- Grease Pencil rebuild, gp-input, 12-10; switch `gp_touchdown_ink`).

Where the Apple Pencil's press paints (the input table's `pencil_down_view3d_paint`: a 3D view's
main region in a paint or sculpt mode, nothing running, no menu open), Blender's left button goes
down when the Pencil touches the glass, and its samples follow as they come, as a desktop tablet's
pen presses at contact. Before, the press waited for UIKit's drag (about 10 points of travel):
nothing was drawn until then, and a slow, careful start drew nothing for a long while.

Blender's keymap says what the press does there (`scripts/presets/keyconfig/keymap_data/
blender_default.py`: `grease_pencil.brush_stroke` on LEFTMOUSE PRESS, 4185; `sculpt.brush_stroke`,
`paint.*` likewise), and the manual's Draw tool (`grease_pencil/modes/draw/tools/draw.rst`) draws
from where the tip lands. The events are the drag's: the press where the tip landed, every sample
in order, the release where it lifted. So the drawing is the same with the switch on and off
(every attribute of the stroke but its timing), only sooner.

Everything else stays as it was (the tap and drag rows): a tap on a native control, the
navigation gizmo, a pie, another mode."""

import time

import test_gpencil_strokes as g

SWITCH = "gp_touchdown_ink"

# Every event Blender's window gets, with when Blender handled it (perf_counter, seconds).
RECORD = r'''
import bpy, time
_ns = bpy.app.driver_namespace
_ns['sharit_tevents'] = []
_ns['sharit_tevents_on'] = True
if not hasattr(bpy.types, 'SHARIT_OT_bench_events_timed'):
    class SHARIT_OT_bench_events_timed(bpy.types.Operator):
        bl_idname = 'sharit.bench_events_timed'
        bl_label = 'Bench: write events down with their time'
        _skip = {'TIMER', 'TIMER0', 'TIMER1', 'TIMER2', 'TIMER_JOBS', 'TIMER_AUTOSAVE',
                 'TIMER_REPORT', 'TIMER_REGION', 'NONE', 'WINDOW_DEACTIVATE'}
        def invoke(self, context, event):
            context.window_manager.modal_handler_add(self)
            return {'RUNNING_MODAL'}
        def modal(self, context, event):
            ns = bpy.app.driver_namespace
            if not ns.get('sharit_tevents_on'):
                return {'FINISHED'}
            if event.type not in self._skip:
                ns['sharit_tevents'].append([event.type, event.value, event.mouse_x, event.mouse_y,
                                             bool(event.is_tablet), round(event.pressure, 4),
                                             time.perf_counter()])
            return {'PASS_THROUGH'}
    bpy.utils.register_class(SHARIT_OT_bench_events_timed)
if not any(o.bl_idname == 'SHARIT_OT_bench_events_timed' for o in bpy.context.window.modal_operators):
    bpy.ops.sharit.bench_events_timed('INVOKE_DEFAULT')
'''

# Every attribute of the drawing's last stroke (its points and the stroke itself), but its timing.
LAST_STROKE = r'''
_o = bpy.context.object
_d = None
for _layer in _o.data.layers:
    _f = _layer.current_frame()
    if _f is not None and len(_f.drawing.strokes):
        _d = _f.drawing
_res = None
if _d is not None:
    _st = _d.strokes[len(_d.strokes) - 1]
    _np = len(_st.points)
    _res = {'.points': _np}
    for _a in _d.attributes:
        if _a.name in {'delta_time', 'init_time'}:
            continue
        _n = len(_a.data)
        if _a.domain == 'POINT':
            _idx = range(_n - _np, _n)
        elif _a.domain == 'CURVE':
            _idx = [_n - 1]
        else:
            continue
        _vals = []
        for _i in _idx:
            _e = _a.data[_i]
            for _k in ('vector', 'color', 'value'):
                if hasattr(_e, _k):
                    _v = getattr(_e, _k)
                    try:
                        _v = [float(x) for x in _v]
                    except TypeError:
                        _v = _v if isinstance(_v, (bool, int, str)) else float(_v)
                    _vals.append(_v)
                    break
        _res[_a.name] = _vals
result = _res
'''

RUNNING = ("result = [o.bl_idname for w in bpy.context.window_manager.windows "
           "for o in w.modal_operators]\n")


def switch(b, on):
    """`gp_touchdown_ink` on, off, or (None) back to its default (on)."""
    b.py("import _sharit_frame\n_sharit_frame.gp_switch(%r, %r)\n" % (SWITCH, on), window=False)


def counters(b):
    """The contact path's counts since the last call (`GHOST_PencilIOS.h`)."""
    return b.py("import _sharit_frame\nresult = _sharit_frame.gp_counters('%s.', True)\n" % SWITCH,
                window=False) or {}


def record(b):
    b.py(RECORD)


def events(b, settle=0.5):
    time.sleep(settle)
    return b.py("result = bpy.app.driver_namespace.get('sharit_tevents', [])", window=False)


def stop_recording(b):
    b.py("bpy.app.driver_namespace['sharit_tevents_on'] = False", window=False)


def presses(evs, kind="PRESS"):
    return [e for e in evs if e[0] == "LEFTMOUSE" and e[1] == kind]


def creep(p, creep_ms=640, creep_pt=8.0, run_pt=160.0, run_ms=320, pressure=0.7):
    """A careful start: the Pencil creeps `creep_pt` points (under UIKit's ten) for `creep_ms`,
    then draws on. Returns the touch script and its length in ms."""
    x, y = p
    out = [(0, 1, "b", x, y, pressure)]
    n = creep_ms // 16
    for i in range(1, n + 1):
        out.append((i * 16, 1, "m", x + creep_pt * i / n, y + 0.3 * creep_pt * i / n, pressure))
    m = run_ms // 16
    x1, y1 = x + creep_pt, y + 0.3 * creep_pt
    for j in range(1, m + 1):
        out.append((creep_ms + j * 16, 1, "m", x1 + run_pt * j / m, y1 + 0.25 * run_pt * j / m,
                    pressure))
    end = creep_ms + run_ms + 60
    out.append((end, 1, "e", x1 + run_pt, y1 + 0.25 * run_pt, 0.0))
    return out, end


def press_to_release(b, samples):
    """Draws `samples` while recording: the time from Blender's press to the touch's end (s), and
    the events. (The stroke's own modal handler, added after the recorder's, takes every event
    after the press: the recorder hears the press only, so the hold is timed to the moment the
    touch script ended, `perf_counter` in Blender right after it.)"""
    record(b)
    b.touch(samples)
    ended = b.py("import time\nresult = time.perf_counter()", window=False)
    evs = events(b)
    stop_recording(b)
    down = presses(evs)
    assert len(down) == 1, [e[:2] for e in evs]
    return ended - down[0][6], evs


def _end(b):
    switch(b, None)


# ---------------------------------------------------------------------------- the press comes at once

def test_the_press_comes_when_the_pencil_touches_down(b):
    """A careful start (8 points in 0.64 s, under UIKit's drag): with the switch on Blender's
    press comes at touch-down, so it is held for about the whole touch; off, it waited for the
    drag. And the samples of the careful start went before UIKit knew the drag."""
    def body(b):
        try:
            gaps = {}
            for on in (False, True):
                switch(b, on)
                counters(b)
                p = b.view3d_point(0.3, 0.35 if on else 0.55)
                samples, total = creep(p)
                gaps[on], evs = press_to_release(b, samples)
                n = counters(b)
                if on:
                    assert n.get(SWITCH + ".press") == 1, n
                    # The canvas view itself took the touch (the editors' touch.view check).
                    assert not n.get(SWITCH + ".other_view"), n
                    assert n.get(SWITCH + ".moves", 0) >= 20, n
                    assert n.get(SWITCH + ".release") == 1, n
                else:
                    assert not n.get(SWITCH + ".press"), n
                # The press is where the tip landed (window pixels, y up).
                x, y = g._px(b, p)
                d = presses(evs)[0]
                assert abs(d[2] - x) <= 4 and abs(d[3] - y) <= 4 and d[4], (d, x, y)
            print("press held: on %.0f ms, off %.0f ms, touch %d ms" %
                  (gaps[True] * 1000, gaps[False] * 1000, total))
            assert gaps[True] >= 0.8 * total / 1000.0, gaps
            assert gaps[True] - gaps[False] >= 0.4, gaps
        finally:
            _end(b)
    g._run(b, body)


def test_a_slow_start_draws_the_same_stroke_with_the_switch_on_and_off(b):
    """The same careful-start stroke with the switch off, then on, over the same place: every
    attribute of the stroke (points, positions, radius, opacity, colours, material...) equal, all
    but its timing."""
    def body(b):
        try:
            dumps = {}
            for on in (False, True):
                switch(b, on)
                samples, _ = creep(b.view3d_point(0.3, 0.45))
                b.touch(samples)
                time.sleep(0.8)
                dumps[on] = b.py(LAST_STROKE)
                assert dumps[on] and dumps[on][".points"] >= 3, dumps[on]
            assert set(dumps[True]) == set(dumps[False]), (sorted(dumps[True]), sorted(dumps[False]))
            diff = [k for k in dumps[True] if dumps[True][k] != dumps[False][k]]
            assert not diff, "attributes that differ: %r (on %r, off %r)" % (
                diff, {k: dumps[True][k][:3] for k in diff}, {k: dumps[False][k][:3] for k in diff})
        finally:
            _end(b)
    g._run(b, body)


def test_a_quick_stroke_draws_the_same_stroke_with_the_switch_on_and_off(b):
    def body(b):
        try:
            dumps = {}
            for on in (False, True):
                switch(b, on)
                b.pencil_path([b.view3d_point(0.3, 0.6), b.view3d_point(0.5, 0.65),
                               b.view3d_point(0.65, 0.55)], ms=400, pressure=0.7)
                time.sleep(0.8)
                dumps[on] = b.py(LAST_STROKE)
            diff = [k for k in dumps[True] if dumps[True].get(k) != dumps[False].get(k)]
            assert not diff and set(dumps[True]) == set(dumps[False]), diff
        finally:
            _end(b)
    g._run(b, body)


# ---------------------------------------------------------------------------- taps and dots

def test_a_pencil_tap_on_the_canvas_draws_the_same_dot(b):
    """A tap that draws a dot (`draw.rst`: a click is a dot): the same dot, on and off."""
    def body(b):
        try:
            dumps = {}
            for on in (False, True):
                switch(b, on)
                before = b.py(g.STROKES)
                b.pencil_tap(b.view3d_point(0.4, 0.4), pressure=0.6)
                time.sleep(0.8)
                assert len(b.py(g.STROKES)) == len(before) + 1, (on, b.py(g.STROKES))
                dumps[on] = b.py(LAST_STROKE)
            diff = [k for k in dumps[True] if dumps[True].get(k) != dumps[False].get(k)]
            assert not diff and set(dumps[True]) == set(dumps[False]), (
                diff, {k: (dumps[True].get(k), dumps[False].get(k)) for k in diff})
        finally:
            _end(b)
    g._run(b, body)


def test_a_pencil_held_still_then_lifted_draws_a_dot_and_lets_go(b):
    """Pressed at contact, held 0.8 s without moving, lifted: a dot where it was, and the stroke
    is over (no brush stroke left running)."""
    def body(b):
        try:
            switch(b, True)
            before = b.py(g.STROKES)
            p = b.view3d_point(0.45, 0.45)
            b.touch([(0, 1, "b", p[0], p[1], 0.6), (800, 1, "e", p[0], p[1], 0.0)])
            dot = [(p[0] - 6, p[1] - 6), (p[0] + 6, p[1] + 6)]
            strokes = g._check(b, before, [dot], "a held dot")
            assert len(strokes) == 1, strokes
            assert not [o for o in b.py(RUNNING) if "brush_stroke" in o.lower()], b.py(RUNNING)
        finally:
            _end(b)
    g._run(b, body)


def test_a_pencil_tap_on_a_native_control_is_the_controls(b):
    """Undo by the Pencil on the native Undo button, after a stroke: the stroke goes, as before;
    nothing is pressed at contact there."""
    def body(b):
        try:
            switch(b, True)
            p0, p1 = b.view3d_point(0.35, 0.4), b.view3d_point(0.6, 0.45)
            b.pencil_path([p0, p1], ms=400, pressure=0.7)
            time.sleep(0.5)
            assert len(b.py(g.STROKES)) == 1, b.py(g.STROKES)
            counters(b)
            b.pencil_tap(b.one(text="Undo", cls="SKButton").center)
            b.wait_until(lambda: b.py(g.STROKES) == [], what="the stroke undone")
            assert not counters(b).get(SWITCH + ".press"), "pressed at contact on a native control"
        finally:
            _end(b)
    g._run(b, body)


def test_a_pencil_down_on_a_native_bar_starts_no_stroke(b):
    """A Pencil that comes down on a native bar's glass (between Undo and Redo, on no button) and
    drags into the canvas starts no stroke under the bar, and no press is sent at contact. (The
    glass keeps the touch: the window never hears it. A view that passes its touches up to the
    window is the next test's.)"""
    def body(b):
        try:
            switch(b, True)
            undo = b.one(text="Undo", cls="SKButton").frame
            redo = b.one(text="Redo", cls="SKButton").frame
            glasses = [v.frame for v in b.find(cls="SKGlassView")
                       if v.frame[0] <= undo[0] and v.frame[1] <= undo[1] and
                       v.frame[1] + v.frame[3] >= redo[1] + redo[3] and v.frame[2] < 80]
            assert glasses, "no glass around Undo and Redo"
            glass = min(glasses, key=lambda f: f[3])
            x = glass[0] + glass[2] * 0.5
            gap_top, gap_bottom = undo[1] + undo[3], redo[1]
            y = (gap_top + gap_bottom) * 0.5 if gap_bottom - gap_top >= 2.0 else glass[1] + 1.5
            counters(b)
            b.pencil_path([(x, y), b.view3d_point(0.5, 0.5)], ms=500, pressure=0.7)
            time.sleep(0.5)
            n = counters(b)
            assert not n.get(SWITCH + ".press"), ("pressed at contact on the bar", n)
            assert b.py(g.STROKES) == [], ("a stroke under the bar", b.py(g.STROKES))
            print("on the glass: %r" % (n,))
        finally:
            _end(b)
    g._run(b, body)


# A plain view over the canvas that passes its touches up to the window (a UIView with no touch
# handling of its own), put there by the bench; removed with `_OVERLAY_GONE`.
_OVERLAY = r"""
import builtins
_objc.object_getClassName.restype = ctypes.c_char_p
_objc.object_getClassName.argtypes = [ctypes.c_void_p]
def _ghost_window():
    _set = _msg(_msg(_app, b'connectedScenes'), b'allObjects')
    for i in range(_msg(_set, b'count', restype=ctypes.c_ulong)):
        _ws = _msg(_msg(_set, b'objectAtIndex:', i, argtypes=(ctypes.c_ulong,)), b'windows')
        for j in range(_msg(_ws, b'count', restype=ctypes.c_ulong)):
            _w = _msg(_ws, b'objectAtIndex:', j, argtypes=(ctypes.c_ulong,))
            if _objc.object_getClassName(_w) == b'GHOSTUIWindow':
                return _w
    return None
_w = _ghost_window()
_local = _msg(_w, b'convertRect:fromWindow:', _Rect(%r, %r, %r, %r), None, restype=_Rect,
              argtypes=(_Rect, ctypes.c_void_p))
_v = _msg(_msg(_objc.objc_getClass(b'UIView'), b'alloc'), b'initWithFrame:', _local,
          argtypes=(_Rect,))
_msg(_w, b'addSubview:', _v, argtypes=(ctypes.c_void_p,))
builtins._sharit_overlay = _v
result = 1
"""
_OVERLAY_GONE = r"""
import builtins
_v = getattr(builtins, '_sharit_overlay', None)
if _v:
    _msg(_v, b'removeFromSuperview')
    _msg(_v, b'release')
    builtins._sharit_overlay = None
result = 1
"""


def test_a_pencil_down_on_another_view_takes_the_old_path(b):
    """The editors' touch.view check (12-11): a Pencil that comes down on another of the window's
    views (here a plain view over the canvas that passes its touches up to the window, as an
    overlay may) is not the canvas view's own touch: no press is sent at contact
    (`.other_view` counts it), and what it does is what it did before, with the switch off:
    the same drawing."""
    def body(b):
        try:
            p0, p1 = b.view3d_point(0.3, 0.4), b.view3d_point(0.6, 0.5)
            x0, y0 = min(p0[0], p1[0]) - 30.0, min(p0[1], p1[1]) - 30.0
            w, h = abs(p1[0] - p0[0]) + 60.0, abs(p1[1] - p0[1]) + 60.0
            drawn = {}
            for on in (False, True):
                g._close(b)
                g._open(b)
                switch(b, on)
                b.py(b._OBJC + _OVERLAY % (x0, y0, w, h), window=False)
                counters(b)
                b.pencil_path([p0, p1], ms=500, pressure=0.7)
                time.sleep(0.5)
                n = counters(b)
                b.py(b._OBJC + _OVERLAY_GONE, window=False)
                if on:
                    assert not n.get(SWITCH + ".press"), ("pressed at contact on the view", n)
                    assert n.get(SWITCH + ".other_view", 0) >= 1, ("not counted", n)
                drawn[on] = b.py(g.STROKES)
            assert drawn[False] == drawn[True], drawn
        finally:
            b.py(b._OBJC + _OVERLAY_GONE, window=False)
            _end(b)
    g._run(b, body)


def test_a_pencil_tap_on_the_navigation_gizmo_is_a_click_as_before(b):
    """The navigation gizmo in Draw Mode (the table's view3d_navigate, not a paint place): the
    Pencil's tap there is the tap row's click, not a press at contact (`view3d.toggle_persp`)."""
    import test_gizmo_finger as gizmo

    def body(b):
        try:
            switch(b, True)
            handles = gizmo._handles(b)
            # (The template looks through its camera: the gizmo shows the camera's button.)
            op = next((o for o in ("VIEW3D_OT_view_persportho", "VIEW3D_OT_view_camera")
                       if o in handles), None)
            assert op, "no button on the navigation gizmo: %r" % (sorted(handles),)
            p = gizmo._beside(handles[op])
            counters(b)
            record(b)
            b.pencil_tap(p)
            evs = events(b)
            stop_recording(b)
            b.pencil_tap(p)  # (Back.)
            time.sleep(0.5)
            assert not counters(b).get(SWITCH + ".press"), "pressed at contact on the gizmo"
            assert len(presses(evs)) == 1 and len(presses(evs, "RELEASE")) == 1, [e[:2] for e in evs]
            assert b.py(g.STROKES) == [], "the gizmo's tap drew: %r" % (b.py(g.STROKES),)
        finally:
            _end(b)
    g._run(b, body)


# ---------------------------------------------------------------------------- other places

def test_in_object_mode_the_pencil_waits_for_its_drag_as_before(b):
    """Object Mode (a click selects): no press at contact; a careful start's press comes with the
    drag, as before (the tap and drag rows)."""
    try:
        switch(b, True)
        counters(b)
        c = b.view3d_point(0.5, 0.5)
        samples, total = creep((c[0] + 200.0, c[1] + 150.0))
        # (The drag's box select takes the release: the press is timed against the touch's end.)
        record(b)
        b.touch(samples)
        now = b.py("import time\nresult = time.perf_counter()", window=False)
        evs = events(b, settle=0.0)
        stop_recording(b)
        down = presses(evs)
        assert len(down) == 1, [e[:2] for e in evs][:6]
        assert not counters(b).get(SWITCH + ".press"), "pressed at contact in Object Mode"
        assert now - down[0][6] < 0.8 * total / 1000.0, (now - down[0][6], total)
    finally:
        _end(b)


def test_with_the_pie_open_the_pencil_presses_nothing_at_contact(b):
    """The squeeze opens Draw Mode's pie; the Pencil touching the canvas meanwhile is the pie's
    (it closes it), never a press or a stroke, as before."""
    def body(b):
        try:
            for on in (False, True):
                switch(b, on)
                counters(b)
                b.pencil_squeeze(b.view3d_point(0.5, 0.5))
                time.sleep(0.6)
                if not [v for v in b.views() if "Pie" in v.cls]:
                    raise AssertionError("the squeeze opened no pie")
                b.pencil_tap(b.view3d_point(0.85, 0.85))
                time.sleep(0.6)
                assert not counters(b).get(SWITCH + ".press"), on
                assert b.py(g.STROKES) == [], (on, b.py(g.STROKES))
                if [v for v in b.views() if "Pie" in v.cls]:
                    b.tap(b.view3d_point(0.9, 0.9))
                    time.sleep(0.5)
        finally:
            _end(b)
    g._run(b, body)


def test_a_cancelled_pressed_touch_lets_go_and_the_next_stroke_is_its_own(b):
    """The system takes the Pencil's touch during a careful start (before UIKit knew the drag):
    Blender's button is let go (no stroke left running) and the next stroke is its own."""
    def body(b):
        try:
            switch(b, True)
            before = b.py(g.STROKES)
            p = b.view3d_point(0.4, 0.4)
            samples, _ = creep(p)
            samples = [s for s in samples if s[0] <= 300] + [(316, 1, "c", samples[0][3] + 4.0,
                                                               samples[0][4] + 1.2, 0.0)]
            b.touch(samples)
            time.sleep(0.5)
            assert not [o for o in b.py(RUNNING) if "brush_stroke" in o.lower()], b.py(RUNNING)
            g._check(b, before, [[p, (p[0] + 8, p[1] + 3)]], "a cancelled careful start", at_least=0)
            before = b.py(g.STROKES)
            q0, q1 = b.view3d_point(0.45, 0.6), b.view3d_point(0.6, 0.62)
            b.pencil_path([q0, q1], ms=400, pressure=0.7)
            g._check(b, before, [[q0, q1]], "the stroke after it")
        finally:
            _end(b)
    g._run(b, body)


def test_hatching_with_the_switch_on_keeps_every_stroke_apart(b):
    """Six quick strokes with short lifts (each pressed at contact): six strokes, none taking
    another's place."""
    def body(b):
        try:
            switch(b, True)
            counters(b)
            before = b.py(g.STROKES)
            paths, samples = [], []
            for k in range(6):
                p0 = b.view3d_point(0.35 + 0.05 * k, 0.35)
                p1 = b.view3d_point(0.37 + 0.05 * k, 0.6)
                paths.append([p0, p1])
                samples += g._line(p0, p1, k * 200, k * 200 + 110, 1, pressure=0.7)
            b.touch(samples)
            strokes = g._check(b, before, paths, "six quick strokes", at_least=6)
            assert len(strokes) == 6, strokes
            n = counters(b)
            assert n.get(SWITCH + ".press") == 6 and n.get(SWITCH + ".release") == 6, n
        finally:
            _end(b)
    g._run(b, body)


OUTSIDE = r'''
import bpy
out = None
for area in bpy.context.window.screen.areas:
    if area.type != 'VIEW_3D':
        for region in area.regions:
            if region.type == 'WINDOW' and region.width > 40 and region.height > 40:
                out = (region.x + region.width * 0.5, region.y + region.height * 0.5, area.type)
                break
    if out:
        break
if out is None:
    area = max((a for a in bpy.context.window.screen.areas if a.type == 'VIEW_3D'),
               key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == 'HEADER')
    out = (region.x + region.width * 0.6, region.y + region.height * 0.5, 'VIEW_3D header')
result = out
'''


def _hand_during_the_press(b, hand):
    """The Pencil draws (pressed at contact) while one finger lands at `hand`, moves a little and
    lifts: one press, one release where the Pencil lifted, one stroke along the Pencil's path."""
    switch(b, True)
    counters(b)
    before = b.py(g.STROKES)
    p0, p1 = b.view3d_point(0.3, 0.4), b.view3d_point(0.6, 0.45)
    samples = g._line(p0, p1, 0, 900, 1, pressure=0.7)
    samples += [(300, 2, "b", hand[0], hand[1]), (450, 2, "m", hand[0] + 3, hand[1] + 2),
                (600, 2, "e", hand[0] + 3, hand[1] + 2)]
    b.touch(sorted(samples, key=lambda s: s[0]))
    n = counters(b)
    assert n.get(SWITCH + ".press") == 1 and n.get(SWITCH + ".release") == 1, n
    strokes = g._check(b, before, [[p0, p1]], "a hand landing during the press")
    assert len(strokes) == 1, strokes
    # The stroke goes on to where the Pencil lifted (the press was not ended under the hand).
    x, _ = g._px(b, p1)
    assert strokes[0][3] >= x - 8, (strokes, x)


def test_a_finger_landing_on_the_canvas_during_the_press_does_not_end_it(b):
    """(The editors worker's check.) A finger landing on the canvas while the Pencil is pressed
    at contact: the window's end of a finger's left drag (`sk_endFingerLeftDrag`, a second
    finger) is for a finger's drag only, and never takes the Pencil's press."""
    def body(b):
        try:
            _hand_during_the_press(b, b.view3d_point(0.75, 0.75))
        finally:
            _end(b)
    g._run(b, body)


def test_a_palm_landing_outside_the_canvas_during_the_press_does_not_end_it(b):
    """(The editors worker's check.) The same with the palm landing in another editor (or the
    3D view's header): the press lasts to the Pencil's lift."""
    def body(b):
        try:
            x, y, where = b.py(OUTSIDE)
            hand = b.region_point(x, y)
            print("the palm lands in: %s" % where)
            _hand_during_the_press(b, hand)
        finally:
            _end(b)
    g._run(b, body)


def test_the_press_has_the_pressure_the_pencil_touched_down_with(b):
    """A stroke that touches down light (0.3) and presses on (to 0.9): the press at contact
    carries 0.3, the touch-down's own (the first sample of its delivery), and its first moves
    follow from there. (A Pencil that says no force at touch-down holds the press until its
    first sample with one; the bench's made-up Pencil always has a force: that path is the
    iPad's, `gp_touchdown_ink.held` counts it, `.began_force` notes the touch-down forces.)"""
    def body(b):
        try:
            switch(b, True)
            counters(b)
            p0, p1 = b.view3d_point(0.3, 0.4), b.view3d_point(0.6, 0.45)
            samples = []
            n = 40
            for i in range(n + 1):
                f = i / n
                samples.append((i * 16, 1, "b" if i == 0 else "m",
                                p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f,
                                0.3 + 0.6 * min(1.0, f * 4)))
            samples.append((n * 16 + 30, 1, "e", p1[0], p1[1], 0.0))
            _, evs = press_to_release(b, samples)
            press = presses(evs)[0]
            assert press[4] and abs(press[5] - 0.3) < 0.03, press
            c = counters(b)
            assert c.get(SWITCH + ".press") == 1 and not c.get(SWITCH + ".held"), c
            forces = c.get(SWITCH + ".began_force", "")
            assert forces and abs(float(forces.split()[-1]) - 0.3) < 0.03, c
        finally:
            _end(b)
    g._run(b, body)


# ---------------------------------------------------------------------------- the gp master's list (12-10)

def _both(b, make, settle=0.8):
    """`make(b, on)` with the switch off, then on, each from an empty drawing: the strokes it left
    (`STROKES`: points and the box, window pixels) and the last stroke's every attribute."""
    out = {}
    for on in (False, True):
        g._close(b)
        g._open(b)
        switch(b, on)
        make(b, on)
        time.sleep(settle)
        out[on] = (b.py(g.STROKES), b.py(LAST_STROKE))
    return out


def test_a_short_tap_drag_gives_what_blender_gives_a_tablet(b):
    """A Pencil tap with a few points of jitter (`test_gpencil_strokes._dab`: 3 points, too little
    for UIKit's drag). Off: UIKit's tap, Blender's click (press and release at the lift's place):
    a dot. On: Blender's press at contact and the jitter's moves, as a desktop tablet sends them:
    `grease_pencil.brush_stroke` keeps every move (no drag threshold for a stroke), so the mark is
    the jitter's few points, inside the jitter's box. Both are printed for the note."""
    def body(b):
        try:
            p = b.view3d_point(0.45, 0.45)
            res = _both(b, lambda b, on: b.touch(g._dab(p, 0)))
            print("short tap-drag: off %r / on %r" % (res[False][0], res[True][0]))
            box = [(p[0] - 8, p[1] - 8), (p[0] + 8, p[1] + 8)]
            for on in (False, True):
                strokes = res[on][0]
                assert len(strokes) == 1, (on, strokes)
                bx = g._box(b, box)
                n, x0, y0, x1, y1 = strokes[0]
                assert x0 >= bx[0] and y0 >= bx[1] and x1 <= bx[2] and y1 <= bx[3], (on, strokes, bx)
        finally:
            _end(b)
    g._run(b, body)


def test_a_squeeze_and_a_double_tap_while_the_pencil_is_down_are_as_before(b):
    """The Pencil's barrel (decision 41) while its tip is down drawing, switch off and on: the same
    drawing and the same pie state afterwards."""
    import threading

    def make(b, which):
        p0, p1 = b.view3d_point(0.3, 0.4), b.view3d_point(0.65, 0.45)

        def barrel():
            time.sleep(0.35)
            if which == "squeeze":
                b.pencil_squeeze(b.view3d_point(0.5, 0.5))
            else:
                b.pencil_double_tap()
        t = threading.Thread(target=barrel)
        t.start()
        b.touch(g._line(p0, p1, 0, 900, 1, pressure=0.7))
        t.join()
        time.sleep(0.5)
        pie_up = bool([v for v in b.views() if "Pie" in v.cls])
        if pie_up:
            b.tap(b.view3d_point(0.9, 0.9))
            time.sleep(0.5)
        return pie_up

    def body(b):
        try:
            for which in ("squeeze", "double tap"):
                pies = {}

                def run(b, on, which=which):
                    pies[on] = make(b, which)
                res = _both(b, run)
                assert res[True][1] == res[False][1], (which, res)
                assert pies.get(True) == pies.get(False), (which, pies)
        finally:
            _end(b)
    g._run(b, body)


def test_two_fingers_starting_while_the_pencil_is_down_are_as_before(b):
    """Two fingers land and drag while the Pencil draws (`test_gpencil_strokes`' case), switch off
    and on: the same view afterwards and the same strokes."""
    def make(b):
        p0, p1 = b.view3d_point(0.35, 0.4), b.view3d_point(0.6, 0.45)
        a0, a1 = b.view3d_point(0.4, 0.65), b.view3d_point(0.45, 0.75)
        c0, c1 = b.view3d_point(0.5, 0.65), b.view3d_point(0.55, 0.75)
        samples = g._line(p0, p1, 0, 900, 1, pressure=0.7)
        samples += g._line(a0, a1, 350, 700, 2) + g._line(c0, c1, 350, 700, 3)
        b.touch(sorted(samples, key=lambda s: s[0]))

    def body(b):
        try:
            views = {}
            out = {}
            for on in (False, True):
                g._close(b)
                g._open(b)
                switch(b, on)
                make(b)
                time.sleep(0.8)
                views[on] = b.py(g.VIEW)
                out[on] = (b.py(g.STROKES), b.py(LAST_STROKE))
            assert views[True] == views[False], views
            assert out[True] == out[False], out
        finally:
            _end(b)
    g._run(b, body)


def test_a_running_tool_takes_the_pencil_as_before(b):
    """Sculpt Mode (a paint place) while Scale runs (Touch's bar serves it, `ED_sharit_running_
    tool.hh`; the table's tool rows): the Pencil's touch is the tool's (moves, no press), never a
    press at contact."""
    import test_running_tools as tools
    try:
        b.py("bpy.ops.object.mode_set(mode='SCULPT')")
        b.wait_until(lambda: b.py("result = bpy.context.mode") == "SCULPT", what="Sculpt Mode")
        b.py(g.AREA + "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
                      "    bpy.ops.transform.resize('INVOKE_DEFAULT')\n")
        b.wait_until(lambda: b.py(tools.MODAL), what="Scale running")
        for on in (False, True):
            switch(b, on)
            counters(b)
            record(b)
            c = b.view3d_point(0.5, 0.5)
            samples, _ = creep((c[0] + 200.0, c[1] + 150.0))
            b.touch(samples)
            evs = events(b)
            stop_recording(b)
            assert not counters(b).get(SWITCH + ".press"), (on, "pressed at contact under a tool")
            assert not presses(evs), (on, [e[:2] for e in evs][:8])
            assert b.py(tools.MODAL), (on, "the touch ended the tool")
    finally:
        _end(b)


def test_a_blender_menu_open_takes_the_pencil_as_before(b):
    """Desktop style (Blender's own menus): with a menu of Blender's open over Draw Mode's canvas,
    the Pencil touching the canvas is the menu's (it closes it), switch off and on alike: no press
    at contact, no stroke."""
    def body(b):
        try:
            for on in (False, True):
                switch(b, on)
                counters(b)
                b.py(g.AREA + "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
                              "    bpy.ops.wm.call_menu(name='VIEW3D_MT_view')\n")
                time.sleep(0.6)
                b.pencil_tap(b.view3d_point(0.85, 0.8))
                time.sleep(0.6)
                assert not counters(b).get(SWITCH + ".press"), (on, "pressed at contact over a menu")
                assert b.py(g.STROKES) == [], (on, b.py(g.STROKES))
        finally:
            _end(b)
    g._run(b, body)


test_a_blender_menu_open_takes_the_pencil_as_before.style = "CLASSIC"


def _tool(b, idname):
    b.py(g.AREA + "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
                  "    bpy.ops.wm.tool_set_by_id(name=%r)\n" % idname)


def test_a_fill_tap_fills_the_same_region(b):
    """(The editors worker's check: every Draw Mode tool gets the press at contact.) A closed
    square drawn, then the Fill tool (`grease_pencil.fill` on LEFTMOUSE PRESS) tapped inside it:
    the drawing afterwards is the same with the switch off and on, and the fill added a stroke."""
    def make(b, on):
        a, c = b.view3d_point(0.35, 0.35), b.view3d_point(0.6, 0.65)
        corners = [a, (c[0], a[1]), c, (a[0], c[1]), (a[0], a[1] + 2.0)]
        b.pencil_path(corners, ms=900, pressure=0.8)
        time.sleep(0.4)
        _tool(b, "builtin_brush.Fill")
        b.pencil_tap(b.view3d_point(0.48, 0.5))
        time.sleep(1.0)
        _tool(b, "builtin.brush")

    def body(b):
        try:
            out = _both(b, make, settle=1.0)
            print("fill: off %r / on %r" % (out[False][0], out[True][0]))
            assert len(out[True][0]) >= 2, out[True][0]
            assert out[True] == out[False], out
        finally:
            _end(b)
    g._run(b, body)


def test_a_line_drag_starts_where_the_pencil_touched_down(b):
    """The Line tool (`grease_pencil.primitive_line` on LEFTMOUSE PRESS), a careful start: the
    line starts at the contact point, the same line with the switch off and on."""
    def make(b, on):
        _tool(b, "builtin.line")
        samples, _ = creep(b.view3d_point(0.3, 0.4))
        b.touch(samples)
        time.sleep(0.6)
        _tool(b, "builtin.brush")

    def body(b):
        try:
            p = b.view3d_point(0.3, 0.4)
            out = _both(b, make)
            print("line: off %r / on %r" % (out[False][0], out[True][0]))
            assert out[True] == out[False], out
            assert len(out[True][0]) == 1, out[True][0]
            x, y = g._px(b, p)
            box = out[True][0][0]
            # The line runs right and down the screen: it starts at the box's left, top corner
            # (window pixels, y up: the box is [points, x0, y0, x1, y1]).
            assert abs(box[1] - x) <= 4 and abs(box[4] - y) <= 4, (box, x, y)
        finally:
            _end(b)
    g._run(b, body)


def test_with_the_switch_off_the_events_are_as_before(b):
    """Off, nothing of the contact path runs (no count) and the Pencil's events are the drag's and
    the tap's: the careful start's press comes with UIKit's drag; a tap is one click. The streams
    are printed for a comparison with a build without the patch (`record_streams` below)."""
    def body(b):
        try:
            switch(b, False)
            counters(b)
            for what, samples in record_streams(b):
                record(b)
                b.touch(samples)
                evs = events(b)
                stop_recording(b)
                print("off %s: %r" % (what, [e[:6] for e in evs]))
            assert not counters(b).get(SWITCH + ".press"), "the contact path ran with the switch off"
        finally:
            _end(b)
    g._run(b, body)


def record_streams(b):
    """The touch scripts whose events are compared with a build without the patch."""
    c, _ = creep(b.view3d_point(0.3, 0.4))
    p = b.view3d_point(0.5, 0.5)
    return [("careful start", c), ("tap", [(0, 1, "b", p[0], p[1], 0.5), (70, 1, "e", p[0], p[1], 0.0)]),
            ("tap with jitter", g._dab(b.view3d_point(0.6, 0.6), 0)),
            ("quick stroke", g._line(b.view3d_point(0.3, 0.6), b.view3d_point(0.6, 0.65), 0, 300, 1,
                                     pressure=0.7))]
