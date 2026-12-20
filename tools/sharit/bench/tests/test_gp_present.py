"""The Grease Pencil stroke's way from the Pencil to the glass (gp-present, 12-10).

1. Where the Pencil's deliveries land against Blender's turns of the loop
   (`_sharit_frame.latency()`'s "delivery after turn", "delivery->turn", "frame->turn" and the
   kinds of frame that ran those turns), and the present split in two (handed over -> the GPU done
   with the frame, the GPU done -> on screen). Measure only; the numbers go to
   `notes/gp-present-1211.txt`.
2. `gp_prompt_pencil` (Grease Pencil Draw Mode only): F7's prompt frames take every Pencil
   delivery, one turn per display frame, so a delivery does not wait for the display's next frame.
3. `gp_two_drawables` (Grease Pencil Draw Mode only): two drawables in flight, not three.
Each changes nothing that is drawn (the settled picture is the same to the pixel) and is measured
A/B, three pairs in turn, on the same stroke. Set with
`_sharit_frame.gp_switch(name, True / False / None)`.

The bench's Pencil is made up (`sharit_dev_bench.mm`: a 120 Hz timer hands each sample to
`-[UIApplication sendEvent:]`), so its deliveries come at any phase of the 60 Hz display; on the
iPad UIKit delivers touches at the start of each display update. The iPad's own numbers come from
the probe script."""

import os
import re
import time

import test_gpencil_draw_cost as cost
import test_gpencil_strokes as g

NOTE = os.path.expanduser("~/Developer/sharit_parallel/notes/gp-present-1211.txt")


def _switch(b, on, name="gp_prompt_pencil"):
    """A switch on, off, or back to its default (None)."""
    b.py("import _sharit_frame\n_sharit_frame.gp_switch(%r, %r)\n" % (name, on))


def _measure(b, path, ms=3000):
    b.py("import _sharit_frame\n_sharit_frame.latency(True)\n")
    try:
        b.pencil_path(path, ms=ms, pressure=0.7)
        time.sleep(0.5)
    finally:
        text = b.py("import _sharit_frame\nresult = _sharit_frame.latency(False)\n")
    return text


def _p50(text, name):
    m = re.search(re.escape(name) + r" p50 ([0-9.]+)", text)
    return float(m.group(1)) if m else None


def _int(text, name):
    m = re.search(re.escape(name) + r" ([0-9]+)", text)
    return int(m.group(1)) if m else None


def _note(what, text):
    with open(NOTE, "a") as f:
        f.write("%s present-ab (main+8), %s: %s\n" % (time.strftime("%m-%d %H:%M"), what, text))


def _path(b, k=0):
    y = 0.02 * k
    return [b.view3d_point(0.3, 0.35 + y), b.view3d_point(0.65, 0.4 + y),
            b.view3d_point(0.35, 0.6 + y), b.view3d_point(0.65, 0.65 + y)]


def _settled_rgb(b, name):
    """The window's picture once nothing changes any more, as rows of bytes: two pictures a
    second apart that are equal (12-10 10:22: the picture with the link on differed from the one
    off in every second row, across the whole window, by up to 2 levels; two runs before it were
    equal. Here each side must first equal itself, so a difference left is the link's)."""
    time.sleep(1.5)
    last = None
    for k in range(6):
        w, h, rows, bpp, bpc = b.picture("%s_%d" % (name, k))
        now = (w, h, [bytes(r) for r in rows])
        if now == last:
            return now
        last = now
        time.sleep(1.0)
    raise AssertionError("the window never settled for %s (6 pictures)" % name)


def test_gp_present_delivery_against_turn_is_measured(b):
    _switch(b, False)
    _switch(b, False, "gp_two_drawables")
    g._open(b)
    try:
        text = _measure(b, _path(b))
    finally:
        _switch(b, None)
        _switch(b, None, "gp_two_drawables")
        g._close(b)
    _note("Grease Pencil, empty canvas, the view's own frames", text)
    assert _p50(text, "delivery->turn") is not None, "no delivery was taken by a turn: %r" % text
    assert _p50(text, "delivery after turn") is not None, text
    assert _p50(text, "handed over->gpu done") is not None, text


def _settled_same(b, name):
    """After a stroke, the settled window picture with the switch on equals the one off."""
    g._open(b)
    try:
        _switch(b, False, name)
        b.pencil_path(_path(b), ms=1200, pressure=0.7)
        off = _settled_rgb(b, name + "_off")
        _switch(b, True, name)
        b.py("for _a in bpy.context.window.screen.areas: _a.tag_redraw()\n")
        on = _settled_rgb(b, name + "_on")
    finally:
        _switch(b, None, name)
        g._close(b)
    assert off[:2] == on[:2], "picture sizes differ: %r %r" % (off[:2], on[:2])
    diff = sum(1 for r0, r1 in zip(off[2], on[2]) if r0 != r1)
    assert diff == 0, "%d rows of the settled picture differ with %s on" % (diff, name)


def _ab(b, name, fill=0):
    """Measure only: the same stroke three times off and three times on, in turn (empty canvas,
    or over `fill` strokes of 100 points, `test_gpencil_draw_cost`'s wavy lines); every reading
    goes to the note. Returns the rows."""
    g._open(b)
    rows = []
    scene = "over %d strokes" % fill if fill else "empty canvas"
    try:
        if fill:
            b.py(cost.FILL % (fill, 100), timeout=60.0)
            time.sleep(2.0)
        for k in range(3):
            for on in (False, True):
                _switch(b, on, name)
                text = _measure(b, _path(b, 2 * k + (1 if on else 0)))
                _note("A/B %d, %s, %s %s" % (k + 1, scene, name,
                                                             "on" if on else "off"), text)
                rows.append((on, _p50(text, "pencil->screen"), _p95(text, "pencil->screen"),
                             _p50(text, "delivery->step"), _p50(text, "step->screen"),
                             _int(text, "dropped"), _p95(text, "present interval"),
                             _int(text, "turns display"), _int(text, "prompt")))
    finally:
        _switch(b, None, name)
        g._close(b)
    _note("A/B summary %s, %s (on, pencil->screen p50, p95, delivery->step, "
          "step->screen, dropped, present interval p95, turns display, prompt)" % (scene, name),
          repr(rows))
    assert all(r[1] is not None for r in rows), rows
    return rows


def _p95(text, name):
    m = re.search(re.escape(name) + r" p50 [0-9.]+ p95 ([0-9.]+)", text)
    return float(m.group(1)) if m else None


def test_gp_prompt_pencil_takes_the_deliveries(b):
    """On: prompt frames run the turns while the Pencil draws, one per display frame (no more
    turns than display frames), and both strokes are in the drawing."""
    g._open(b)
    try:
        _switch(b, True)
        on = _measure(b, _path(b, 0))
        _switch(b, False)
        off = _measure(b, _path(b, 3))
        strokes = b.py(g.STROKES)
    finally:
        _switch(b, None)
        g._close(b)
    _note("prompt frames, gp_prompt_pencil on", on)
    _note("prompt frames, gp_prompt_pencil off", off)
    assert len(strokes) == 2, "two strokes drawn, %d in the drawing: %r" % (len(strokes), strokes)
    prompt_on, display_on = _int(on, "prompt"), _int(on, "turns display")
    assert prompt_on > display_on, "prompt frames did not take the deliveries: %r" % on
    # (12-11: delivery->step on against off is a timing number; it is the A/B's, measured at low
    # load through quiet.sh, not asserted here: under the Mac's build load it went either way.)


def test_gp_prompt_pencil_settled_picture_is_the_same(b):
    _settled_same(b, "gp_prompt_pencil")


def test_gp_prompt_pencil_ab_is_measured(b):
    _ab(b, "gp_prompt_pencil")


def test_gp_two_drawables_settled_picture_is_the_same(b):
    _settled_same(b, "gp_two_drawables")


def test_gp_two_drawables_ab_is_measured(b):
    _ab(b, "gp_two_drawables")


def test_gp_prompt_pencil_ab_over_3000_strokes_is_measured(b):
    _ab(b, "gp_prompt_pencil", fill=3000)


def test_gp_two_drawables_ab_over_3000_strokes_is_measured(b):
    _ab(b, "gp_two_drawables", fill=3000)


PROBE = os.path.expanduser("~/Developer/sharit_parallel/notes/gp-present-ipad-probe-1211.py")


def test_gp_present_ipad_probe_fill_and_switches(b):
    """The iPad probe's own pieces (`notes/gp-present-ipad-probe-1211.py`) run in the app: its
    3,000-stroke fill adds 3,000 strokes to the template's drawing from the view layer's active
    object (as from a timer), and each switch it sets reads back, then returns to its default. The probe's
    timers are not started here."""
    if not os.path.exists(PROBE):
        return
    with open(PROBE) as f:
        source = f.read()
    g._open(b)
    try:
        before = b.py(g.STROKES)
        out = b.py(
            "import bpy, _sharit_frame\n"
            "_reg = bpy.app.timers.register\n"
            "bpy.app.timers.register = lambda *a, **k: None\n"
            "try:\n"
            "    _ns = {'__file__': 'probe_test.py'}\n"
            "    exec(compile(%r, 'probe', 'exec'), _ns)\n"
            "finally:\n"
            "    bpy.app.timers.register = _reg\n"
            "_n = _ns['_fill']()\n"
            "_read = []\n"
            "for _name in _ns['SWITCHES']:\n"
            "    _sharit_frame.gp_switch(_name, True)\n"
            "    _read.append(_sharit_frame.gp_switch(_name))\n"
            "_ns['_restore']()\n"
            "_read += [_sharit_frame.gp_switch(_name) for _name in _ns['SWITCHES']]\n"
            "result = [_n, _read, len(_ns['SEGMENTS'])]\n" % source, timeout=60.0)
    finally:
        _switch(b, None)
        _switch(b, None, "gp_two_drawables")
        g._close(b)
    n, read, segments = out
    assert n == len(before) + 3000, (before, out)
    # Set: True; back to the default with gp_switch(name, None): None (not set, the default off).
    assert read == [True, True, None, None], out
    assert segments == 8, out
