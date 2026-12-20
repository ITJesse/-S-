# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""A Pencil stroke recorded and replayed (the gp scoreboard's iPad method, 12-10):
`_sharit_frame.gp_record(True/False)` keeps the Pencil's UIKit samples (time, place, force,
angles; coalesced and predicted) and the GHOST events they made; `gp_replay(events)` pushes those
events into GHOST's queue again at their own timing. Everything after UIKit then runs as it did:
in the 2D Animation template's Draw Mode the replayed stroke is the recorded one, point for point
(every attribute bit for bit but the two Blender fills from the clock)."""

import time

import gp_steps as gp
import test_gpencil_strokes as g

RECORD = "import _sharit_frame\nresult = _sharit_frame.gp_record(%s)\n"
REPLAY = "import _sharit_frame\nresult = _sharit_frame.gp_replay(%r)\n"
REPLAYING = "import _sharit_frame\nresult = _sharit_frame.gp_replay()\n"

# The newest stroke of the active layer's drawing, each of its attributes' values.
NEWEST = r'''
_d = bpy.context.object.data.layers.active.current_frame().drawing
_n = len(_d.strokes)
_s = _d.strokes[_n - 1]
_first = _s.points[0].index if hasattr(_s.points[0], "index") else None
_out = {"strokes": _n, "points": len(_s.points)}
_start = sum(len(_x.points) for _x in list(_d.strokes)[:_n - 1])
for _a in _d.attributes:
    if _a.domain != 'POINT' or _a.data_type not in ("FLOAT", "FLOAT_VECTOR", "FLOAT_COLOR", "INT", "BOOLEAN"):
        continue
    _prop = {"FLOAT": "value", "INT": "value", "BOOLEAN": "value", "FLOAT_VECTOR": "vector",
             "FLOAT_COLOR": "color"}[_a.data_type]
    _vals = []
    for _i in range(_start, _start + len(_s.points)):
        _v = getattr(_a.data[_i], _prop)
        _vals.append(list(_v) if hasattr(_v, "__len__") else _v)
    _out[_a.name] = _vals
result = _out
'''


def test_a_recorded_pencil_stroke_replays_point_for_point(b):
    g._open(b)
    try:
        path = [b.view3d_point(0.3, 0.4), b.view3d_point(0.5, 0.55), b.view3d_point(0.7, 0.45)]
        b.py(RECORD % True)
        try:
            gp.replay(b, gp.pencil_samples(path, 800, pressure=0.6, step=8), settle=0.8)
        finally:
            rec = b.py(RECORD % False)
        recorded = b.py(NEWEST)
        kinds = "".join(t[0] for t in rec["touches"])
        assert kinds.startswith("b") and kinds.rstrip("p").endswith("e"), kinds[:40] + "..." + kinds[-40:]
        assert kinds.count("c") >= 20, "too few coalesced samples: %d" % kinds.count("c")
        events = rec["events"]
        assert [e[0] for e in events].count("d") == 1 and events[-1][0] == "u", [e[0] for e in events]
        assert sum(1 for e in events if e[0] == "m") >= 20, len(events)
        assert all(e[5] > 0.0 for e in events if e[0] == "m"), "a move without pressure"

        assert b.py(REPLAY % (events,)) is True
        b.wait_until(lambda: b.py(REPLAYING) is False, timeout=20.0, what="the replay's end")
        time.sleep(0.8)
        replayed = b.py(NEWEST)
        assert replayed["strokes"] == recorded["strokes"] + 1, (recorded["strokes"], replayed["strokes"])
        differ = [name for name in recorded if name not in gp.CLOCK_ATTRIBUTES + ("strokes",)
                  and recorded[name] != replayed.get(name)]
        assert not differ, "the replayed stroke differs in %r (points %d vs %d)" % (
            differ, recorded["points"], replayed["points"])
        # Nothing was recorded while not recording; stopping an ended replay is harmless.
        assert b.py(REPLAY % ([],)) is False
    finally:
        g._close(b)
