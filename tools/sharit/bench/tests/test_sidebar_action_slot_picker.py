# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-15) An Action's Slot in the native sidebar.

Blender draws an Action and its Slot together (`anim.draw_action_and_slot_selector_for_id`,
`bl_ui/anim.py`: `template_action`, then `template_search(adt, "action_slot", adt,
"action_suitable_slots")`; the manual's Animation > Actions > "Slots"). The Slot's search menu
was a control the reader could not read, so every panel with an Action and a Slot was left out
of the native sidebar. Now the Slot is a picker row whose choices are the Action's suitable
slots.

By touch: Node Editor > Group > Animation with an Action of two slots; the Slot's field tapped,
the other slot picked from the native list, read back from Blender."""

import time

import test_area_sidebar as tas
import test_drawer_regions as dr
import test_sidebar_pickers_without_a_path as pk

SETUP = ("m = bpy.context.object.modifiers.new('GN', 'NODES')\n"
         "t = bpy.data.node_groups.new('G', 'GeometryNodeTree')\n"
         "t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')\n"
         "m.node_group = t\n"
         "act = bpy.data.actions.new('Bench Act')\n"
         "first = act.slots.new(id_type='NODETREE', name='First')\n"
         "act.slots.new(id_type='NODETREE', name='Second')\n"
         "adt = t.animation_data_create()\nadt.action = act\nadt.action_slot = first\n"
         "result = [s.name_display for s in adt.action_suitable_slots]")
SLOT = ("_s = bpy.data.node_groups['G'].animation_data.action_slot\n"
        "result = _s.name_display if _s else None\n")


def test_a_slot_picked_in_the_native_list_reaches_blender(b):
    b.reset()
    assert b.py(SETUP) == ["First", "Second"]
    dr._drawer(b, "GeometryNodeTree")
    time.sleep(0.8)
    side = tas._open(b, "Group")
    pk._opened(b, side, "Animation")
    assert b.py(SLOT) == "First"
    # The Slot's field shows the slot's name; a tap opens its choices.
    fields = [v for v in b.find(inside=side, shown=False) if v.text == "First"]
    assert fields, "the Animation panel shows no Slot field with 'First': %r" % (
        [(v.cls, v.text) for v in b.find(inside=side, shown=False) if v.text][-40:],)
    scroller = (b.find(cls="SKScrollView", inside=side) or [side])[0]
    field = b.scroll_to(scroller, text="First", inside=side)
    b.tap(field)
    b.wait_for(cls="SKSearchList", timeout=4.0)
    time.sleep(0.2)
    rows = [r for r in b.find(cls="SKOverlayRowCell") if r.reachable]
    assert sorted(r.text for r in rows if r.text in ("First", "Second")) == ["First", "Second"], \
        "the Slot's list does not offer the Action's slots: %r" % ([r.text for r in rows],)
    b.tap([r for r in rows if r.text == "Second"][0])
    b.wait_until(lambda: b.py(SLOT) == "Second", timeout=5.0,
                 what="the slot 'Second' picked (it is %r)" % (b.py(SLOT),))
