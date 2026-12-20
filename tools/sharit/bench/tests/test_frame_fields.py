# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-11) A frame is shown and typed as a number of frames, as Blender shows it.

A property of the subtype TIME (`PROP_TIME`: a frame) has the time unit, and Blender shows it
without a unit and reads typed text as a plain number (`button_is_unit`, `interface.cc`: "for now
disable time unit conversion"). The native field showed it in seconds: the Action's Manual Frame
Range read "0 s" (editors' Dope Sheet sidebar, 12-11), and the particle settings' Frame Start
"1 s". Here the particle settings' Emission panel (`PARTICLE_PT_emission`,
`properties_particle.py`: Frame Start, End and Lifetime are `PROP_TIME`)."""

PART = "bpy.context.object.particle_systems[0].settings"


def _particles_tab(b):
    b.py("bpy.context.view_layer.objects.active = bpy.data.objects['Cube']\n"
         "bpy.ops.object.mode_set(mode='OBJECT')\n"
         "bpy.context.object.modifiers.new('Particles', 'PARTICLE_SYSTEM')\n"
         "bpy.ops.ed.undo_push(message='particles')\nresult = 1")
    b.tap(b.one(text="Properties", cls="SKToggleButton"))
    b.wait_for(cls="SKTabRail")
    tab = b.find(text="Particles", cls="SKTabButton")
    if not tab or not tab[0].reachable:
        b.scroll_to(b.first(cls="UIScrollView", inside=b.one(cls="SKTabRail")), text="Particles",
                    cls="SKTabButton")
    b.tap(b.one(text="Particles", cls="SKTabButton"))


def _frame_field(b, label):
    """The native field `label`, scrolled into reach in the dock as a finger scrolls."""
    b.wait_for(text=label, cls="SKNumberField", shown=False, timeout=6.0)
    field = b.find(text=label, cls="SKNumberField", shown=False)[0]
    if not field.reachable:
        holder = [v for v in b.find(cls="SKScrollView") if v.frame[0] <= field.center[0] <=
                  v.frame[0] + v.frame[2]]
        field = b.scroll_to(max(holder, key=lambda v: v.frame[3]), text=label, cls="SKNumberField")
    return field


def test_frame_start_shows_frames_and_takes_a_typed_frame(b):
    b.reset()
    _particles_tab(b)
    field = _frame_field(b, "Frame Start")
    shown = field.get("v") or ""
    assert shown and "s" not in shown, "Frame Start shows %r: a unit on a frame" % shown
    assert abs(float(shown) - b.py("result = %s.frame_start" % PART)) < 1e-3, shown
    b.type_number(field, "12")
    b.wait_until(lambda: abs(b.py("result = %s.frame_start" % PART) - 12.0) < 1e-4, timeout=5.0,
                 what="Frame Start 12 (frames), it is %r" % b.py("result = %s.frame_start" % PART))
