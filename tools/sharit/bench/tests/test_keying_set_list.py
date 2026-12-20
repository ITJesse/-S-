# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The Timeline's Keyframing popover, Active Keying Set (GitHub issue 13: "the Keying Sets list is
empty"). The manual (`animation/keyframes/keying_sets.rst`; `editors/timeline.rst`, Keying popover,
Active Keying Set): "a set of keyframe channels in one"; Blender's own sets (Location, Rotation,
Scale ...) are there to choose from. Blender's popover picks from `scene.keying_sets_all`.

Judged as a person does: the field tapped, the list shows the sets Blender has, and one picked is
the scene's active keying set.
"""

import time

import test_timeline as tl

ALL = "result = [k.bl_label for k in bpy.context.scene.keying_sets_all]"
ACTIVE = ("_k = bpy.context.scene.keying_sets_all.active\n"
          "result = _k.bl_label if _k else None")


def test_the_active_keying_set_list_has_blenders_sets_and_one_picked_is_active(b):
    tl._timeline(b)
    have = b.py(ALL)
    assert "Location" in have and "Scale" in have, have
    assert b.py(ACTIVE) is None, b.py(ACTIVE)
    b.tap(b.one(text="Keyframing", cls="SKButton", inside=b.one(ident="drawer.bar")))
    field = b.wait_for(text="Active Keying Set", cls="SKSearchField")
    b.tap(field)
    b.wait_for(cls="SKSearchList")
    time.sleep(0.6)
    b._views = None
    shown = {v.text for v in b.views() if v.text in have}
    assert len(shown) >= 5 and "Location" in shown, (
        "the list shows %d of Blender's %d keying sets: %r"
        % (len(shown), len(have), sorted(shown)))
    b.tap(next(v for v in b.views() if v.text == "Location" and v.cls != "SKSearchList"))
    b.wait_until(lambda: b.py(ACTIVE) == "Location",
                 what="Location the active keying set (it is %r)" % (b.py(ACTIVE),))
