# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- The Color Attributes header popover in Touch is native (sculpt, 12-15; the ledger's
Blender-drawn popover `VIEW3D_PT_slots_color_attributes`).

The manual (`sculpt_paint/vertex_paint/introduction.rst`, and the mesh's Color Attributes panel,
`modeling/meshes/properties/object_data.rst`): the popover in Vertex Paint's header lists the
mesh's color attributes; a click on one makes it the active color attribute, the one painted on.

In Vertex Paint Mode a tap on the mode row's Color Attributes button opens a native popover with
a row per color attribute and nothing Blender-drawn; a tap on another row makes that attribute
the active color; the Properties' own list (Data > Color Attributes) is a different description
and is not touched.
"""

import time

import test_gpencil_header_popovers as p
import test_paint_header_popovers as q

COLORS = ("import bpy\n_m = bpy.context.object.data\n"
          "result = {'names': [a.name for a in _m.color_attributes],\n"
          "          'active': _m.color_attributes.active_color.name if _m.color_attributes.active_color else None,\n"
          "          'mode': bpy.context.object.mode}\n")
MAKE = ("_m = ob.data\nfor _a in list(_m.color_attributes):\n    _m.color_attributes.remove(_a)\n"
        "for _n in ('Skin', 'Dirt', 'Glow'):\n    _m.color_attributes.new(_n, 'FLOAT_COLOR', 'POINT')\n"
        "_m.color_attributes.active_color_index = 0\n")


def test_color_attributes_popover_is_native_and_picks_the_active_color(b):
    def body(b):
        before = b.py(COLORS)
        assert before == {"names": ["Skin", "Dirt", "Glow"], "active": "Skin", "mode": "VERTEX_PAINT"}, before
        q._tap_mode_button(b, "Color Attributes")
        popover = p._native_popover(b, "Color Attributes")
        rows = b.find(cls="SKListRowCell", inside=popover)
        texts = [v.text or "" for v in rows]
        for name in before["names"]:
            assert any(name in t for t in texts), \
                "the Color Attributes popover has no row for %r (rows: %r)" % (name, texts)
        b.tap([v for v in rows if "Glow" in (v.text or "")][0])
        time.sleep(0.6)
        after = b.py(COLORS)
        assert after["active"] == "Glow" and after["names"] == before["names"], \
            "a tap on Glow's row: %r -> %r" % (before, after)
        assert not p._drawn_popups(b), "Blender draws a popup too: %r" % (p._drawn_popups(b),)
        assert b.find(cls="SKPopoverContainer"), "the row tap closed the popover"
    q._mesh(b, "VERTEX_PAINT", MAKE, body)
