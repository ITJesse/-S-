# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-11) A paint mode's fields in the first row stand still from the moment
they show. Before, after each switch to Sculpt Mode, Radius and Strength showed at one place and
jumped 66 pt left 0.1 to 0.15 s later: the row was centered before Hardness (a field of Sculpt
Mode's own, `sharit_touch_layout.mm`) showed, and Hardness widened the group after its place was
set (sculpt's 12-10 reading: a tap on Radius just after the switch landed on Strength)."""

import time

import test_sculpt as sc

FIELDS = ("Radius", "Strength", "Hardness")


def _places(b):
    out = {}
    for v in b.views():
        if v.get("c") == "SKNumberField" and v.get("l") in FIELDS and v.get("vis", [0, 0, 0, 0])[2]:
            out[v["l"]] = tuple(round(x) for x in v["f"])
    return out


def _watched(b, seconds=1.2):
    """Each place the fields showed at, in order, from the first they showed (sampled as fast as
    the app answers)."""
    seen = []
    end = time.time() + seconds
    while time.time() < end:
        now = _places(b)
        if now and (not seen or seen[-1] != now):
            seen.append(now)
    return seen


def test_sculpt_modes_fields_stand_still_from_the_moment_they_show(b):
    """Object Mode, then Sculpt Mode from Touch's Mode list, three times: Radius, Strength and
    Hardness each show at one place only."""
    for _ in range(3):
        sc._mode(b, "Object Mode")
        b.tap(b.one(text="Mode", cls="SKButton"))
        b.tap(b.wait_for(text="Sculpt Mode", cls="SKOverlayRowCell"), settle=0.0)
        seen = _watched(b)
        assert seen, "no Radius, Strength or Hardness after the switch"
        assert len(seen) == 1, "the fields moved after they showed: %r" % seen
        assert set(seen[0]) == set(FIELDS), seen[0]
    sc._mode(b, "Object Mode")
