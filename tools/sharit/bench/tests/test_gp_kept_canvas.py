# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The Grease Pencil engine's kept frame-buffer while a stroke grows (12-11, switch
`gp_kept_canvas`, `draw/engines/gpencil/sharit_gp_kept_canvas.hh`): everything but the growing
stroke is drawn once and kept, and each frame starts from a copy of it and draws the stroke.

Nothing a person sees may differ, to the pixel (tolerance 0): with the Pencil held, the screen
with the switch on, off (Blender's path, the same stroke at the same samples) and on again; then
after the lift. The cases are those where the stroke's place or look depends on what is around
it (strokes under it, layers under and over it, a mask, a blend mode, a fill, an onion skin,
multi-frame editing, a second object, Draw on Back): the ones it cannot keep are refused and
counted (`gp_kept_canvas.refused.<why>`). And what may change while the Pencil is down: a
material's colour, a layer hidden, a layer's opacity, the view, the object moved, onion skins:
each draws Blender's way and keeps that instead (a new capture), and the picture is Blender's."""

import os
import time

import test_gpencil_stroke_split as sp

COUNTS = ("import _sharit_frame\n_c = _sharit_frame.gp_counters('gp_kept_canvas.', True)\n"
          "result = {k[len('gp_kept_canvas.'):]: v for k, v in _c.items()}\n")
# (Read without clearing.)
PEEK = COUNTS.replace("True", "False")
BUILDS = "import _sharit_frame\nresult = list(_sharit_frame.gpencil_stroke_split())\n"
SWITCH = "import _sharit_frame\n_sharit_frame.gp_switch('gp_kept_canvas', %s)\nresult = None\n"


def _other_switches(b, back=False):
    """`SHARIT_GP_SWITCHES` ("gp_live_stroke=1"): other switches for the run, so that the same
    cases prove the kept frame-buffer with the live stroke on and off. `back`: to their defaults."""
    for item in filter(None, (s.strip() for s in os.environ.get("SHARIT_GP_SWITCHES", "").split(","))):
        name, _, value = item.partition("=")
        if name != "gp_kept_canvas":
            on = "None" if back else repr(value.strip() not in ("0", "off", "false", "False"))
            b.py("import _sharit_frame\n_sharit_frame.gp_switch(%r, %s)\nresult = None\n" % (name, on))


def _pictures(b, tag, what, reset=True):
    """With the switch on, off and on: the same picture (tolerance 0). Returns the counters of
    the first frames (switch on; since the caller's own reset when `reset` is False) and the
    picture."""
    if reset:
        b.py(COUNTS)
    pics = []
    counts = None
    for i, on in enumerate(("True", "False", "True")):
        b.py(SWITCH % on)
        sp._frames(b)
        if i == 0:
            counts = b.py(COUNTS)
        pics.append(b.picture("%s_%d_%s" % (tag, i, "kept" if on == "True" else "blender")))
    kept, blender, again = pics
    diff = sp._differ(b, kept, blender, tol=0)
    assert diff == 0, "%s: the kept frame-buffer's picture differs from Blender's in %d pixels: %s" % (
        what, diff, b.last_picture)
    assert sp._differ(b, again, blender, tol=0) == 0, "%s: again on, it differs" % what
    return counts, kept


def _case(b, tag, what, setup=None, expect=None, changes=(), hold_ms=18000):
    """A stroke over the scene of `setup`, held: pictures on/off/on; `expect(counts)` on the
    counters of the held frames; each of `changes` ((what, script)) made while held, then the
    pictures again; then the lift and its pictures."""
    sp.g._open(b)
    try:
        b.py(SWITCH % "True")
        _other_switches(b)
        b.py(sp.UNDER)
        if setup:
            setup(b)
        b.py("bpy.ops.ed.undo_push(message='Drawn by the test')\n")
        sp._frames(b)
        empty = b.picture(tag + "_before")
        seen = {}

        def body():
            counts, seen["down"] = _pictures(b, tag + "_down", what + ", the Pencil held")
            if expect:
                expect(counts)
            # Every change is tried and reported, not only the first that fails. What is waited
            # for is the thing itself, since the counters were cleared before the change: a frame
            # drawn Blender's way and kept anew (`captured`), or refused, or the whole object's
            # buffers built again with nothing drawn from the kept frame-buffer (the change ended
            # the stroke's split, so there is no stroke pass and nothing kept: Blender's path).
            # (12-11: a check at a fixed moment missed the capture, twice.)
            wrong = []
            last = seen["down"]
            for i, (change, script, *tagged) in enumerate(changes):
                whole = b.py(BUILDS)[0]
                b.py(COUNTS)
                # (A change of the view alone tags nothing: then the key is all that sees it.)
                tag_it = "" if tagged and not tagged[0] else "_gp.update_tag()\n"
                b.py(sp.HELPERS + script + tag_it + sp.REDRAW)
                got = {}

                def blenders_way():
                    b.py(sp.REDRAW)
                    got["counts"] = b.py(PEEK)
                    got["whole"] = b.py(BUILDS)[0] - whole
                    c = got["counts"]
                    return (c.get("captured", 0) > 0 or c.get("refused", 0) > 0 or
                            (got["whole"] > 0 and c.get("replayed", 0) == 0))
                try:
                    try:
                        b.wait_until(blenders_way, 5.0, "a frame drawn Blender's way")
                    except AssertionError:
                        # No capture, refusal or whole build in 5 s of redraws. With the split
                        # there (an untagged change) that is a miss. Without it (an earlier
                        # change ended it) there is no stroke pass: Blender's path, which counts
                        # nothing; what must hold is that nothing came from the kept frame-buffer.
                        if tag_it == "" or got["counts"].get("replayed", 0) > 0:
                            raise
                    finally:
                        print("gp_kept_canvas after %s: %r, whole builds +%s" % (
                            change, got.get("counts"), got.get("whole")))
                    if tag_it == "":
                        c = got["counts"]
                        assert c.get("captured", 0) > 0 or c.get("refused", 0) > 0, (
                            "the key did not see it: no capture and no refusal")
                    _, now = _pictures(b, "%s_change%02d" % (tag, i),
                                       "%s, held, after %s" % (what, change))
                    # (The change is in the picture: one that shows nothing proves nothing.)
                    shows = sp._differ(b, now, last, tol=0)
                    last = now
                    assert shows > 5000, "the change shows in %d pixels only" % shows
                except AssertionError as e:
                    wrong.append("after %s: %s (%r, whole builds +%s)" % (
                        change, e, got.get("counts"), got.get("whole")))
            assert not wrong, "%s: %d of %d changes wrong: %s" % (
                what, len(wrong), len(changes), "; ".join(wrong))

        sp._stroke_held(b, body, hold_ms)
        drawn = sp._differ(b, seen["down"], empty)
        # (More than the brush's ring alone, which is some 300 pixels: 12-11, a build that drew no
        # stroke at all passed with 200.)
        assert drawn > 5000, "%s: the growing stroke is not in the held picture (%d pixels)" % (
            what, drawn)
        _pictures(b, tag + "_lifted", what + ", lifted")
    finally:
        b.py(SWITCH % "None")
        _other_switches(b, back=True)
        b.py(sp.ON_BACK % False)
        sp.g._close(b)


def _kept(counts):
    print("gp_kept_canvas held counters: %r" % (counts,))
    assert counts.get("replayed", 0) > 0, "nothing was drawn from the kept frame-buffer: %r" % (
        counts,)
    assert counts.get("refused", 0) == 0, "refused: %r" % (counts,)


def _refused(why):
    def expect(counts):
        assert counts.get("refused." + why, 0) > 0, "not refused as %r: %r" % (why, counts)
        assert counts.get("replayed", 0) == 0, "drawn from the kept frame-buffer: %r" % (counts,)
    return expect


TOP_LAYER = "_gp.layers.active = _gp.layers['Above']\n"


def test_a_stroke_over_other_strokes_is_drawn_from_the_kept_frame_buffer(b):
    _case(b, "kept_over", "a stroke over other strokes", expect=_kept)


def test_a_stroke_on_the_top_layer_over_two_others(b):
    def setup(b):
        b.py(sp.LAYERS)
        b.py(sp.HELPERS + TOP_LAYER)
    _case(b, "kept_top", "a stroke on the top layer of three", setup, expect=_kept)


ONION_SHOWN = ("for _area in bpy.context.screen.areas:\n    if _area.type == 'VIEW_3D':\n"
               "        _area.spaces.active.overlay.use_gpencil_onion_skin = %s\n")


def test_what_changes_while_the_pencil_is_down_is_drawn_blenders_way(b):
    def setup(b):
        b.py(sp.LAYERS)
        # A second key with its onion skin, not shown until the last change.
        b.py(sp.ONION)
        b.py(ONION_SHOWN % False)
        b.py(sp.HELPERS + TOP_LAYER)
    # The view and the onion skins first, while the stroke's split is surely there (the held
    # frames before them were drawn from the kept frame-buffer): they tag nothing, so only the key
    # sees them, and a capture (or a refusal) is required. The others tag the object: Blender
    # builds the whole object's buffers again and the split is gone until the next sample (after
    # the tint for good), so no frame has a stroke pass and nothing is kept or counted: for them
    # the proof is that nothing is drawn from the kept frame-buffer without a capture before it.
    changes = (
        ("the view zoomed", sp.g.AREA + "if _rv.view_perspective == 'CAMERA':\n"
         "    _rv.view_camera_zoom += 15.0\nelse:\n    _rv.view_distance *= 0.8\n", False),
        ("onion skins on", ONION_SHOWN % True, False),
        ("a material's colour", "[m for m in _o.data.materials if m][0].grease_pencil.color = (0.9, 0.2, 0.1, 1.0)\n"),
        ("a layer under it hidden", "_gp.layers['Below'].hide = True\n"),
        ("the layer shown again", "_gp.layers['Below'].hide = False\n"),
        ("a lower layer's opacity", "_gp.layers['Below'].opacity = 0.5\n"),
        ("the opacity back", "_gp.layers['Below'].opacity = 1.0\n"),
        ("the object moved", "_o.location.x += 0.1\n"),
        ("a lower layer's tint", "_gp.layers['Below'].tint_factor = 0.5\n_gp.layers['Below'].tint_color = (0.2, 0.8, 0.2)\n"),
    )
    _case(b, "kept_changes", "changes while held", setup, expect=_kept, changes=changes,
          hold_ms=110000)


def test_a_stroke_on_a_middle_layer_is_refused(b):
    _case(b, "kept_middle", "a stroke on the middle one of three layers",
          lambda b: b.py(sp.LAYERS), expect=_refused("above"))


def test_a_stroke_on_a_masked_layer_is_refused(b):
    def setup(b):
        b.py(sp.MASK)
        b.py(sp.HELPERS + "_gp.layers.move_top(_gp.layers.active)\n")
    _case(b, "kept_mask", "a stroke on a masked layer", setup, expect=_refused("mask"))


def test_a_stroke_on_a_multiply_layer_is_refused(b):
    _case(b, "kept_blend", "a stroke on a layer that multiplies",
          lambda b: b.py(sp.BLEND), expect=_refused("layer_blend"))


def test_a_stroke_with_a_fill(b):
    _case(b, "kept_fill", "a stroke with a line and a fill",
          lambda b: b.py(sp.FILL_BRUSH % "BOTH"), expect=_kept)


def test_a_stroke_beside_an_onion_skin(b):
    _case(b, "kept_onion", "a stroke with an onion skin in sight", lambda b: b.py(sp.ONION))


def test_a_stroke_in_multiframe_editing_is_refused(b):
    _case(b, "kept_multiframe", "a stroke in multiframe editing",
          lambda b: b.py(sp.MULTIFRAME), expect=_refused("multiframe"))


def test_a_stroke_beside_a_second_object_is_refused(b):
    _case(b, "kept_object", "a stroke with a second object in sight",
          lambda b: b.py(sp.SECOND_OBJECT), expect=_refused("objects"))


def test_a_stroke_drawn_on_back_is_refused(b):
    _case(b, "kept_back", "a stroke drawn on back", lambda b: b.py(sp.ON_BACK % True),
          expect=_refused("on_back"))


def test_the_kept_frame_buffer_is_freed_after_the_lift(b):
    sp.g._open(b)
    try:
        b.py(SWITCH % "True")
        b.py(sp.UNDER)
        b.py(COUNTS)
        held = {}
        sp._stroke_held(b, lambda: held.update(b.py(COUNTS)), 3000)
        assert held.get("captured", 0) > 0, "nothing was kept while the Pencil was down: %r" % (held,)
        b.py(COUNTS)
        sp._frames(b)
        time.sleep(0.5)
        counts = b.py(COUNTS)
        assert counts.get("captured", 0) == 0 and counts.get("replayed", 0) == 0, counts
    finally:
        b.py(SWITCH % "None")
        sp.g._close(b)
