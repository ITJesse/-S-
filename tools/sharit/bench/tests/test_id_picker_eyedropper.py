# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-12) A data-block picker has the eyedropper only where Blender's works.

Blender's data-block eyedropper (`UI_OT_eyedropper_id`, `datadropper_poll` in
`eyedropper_datablock.cc`) picks an object, or an object's data, under the cursor: its poll passes
only for `ID_OB` and the `OB_DATA_SUPPORT_ID` types (mesh, curve, light, camera ...). The native
picker put an Eyedropper button beside every data-block picker: for Particle Settings it did
nothing, and its 44 pt cut the picker's "ParticleSettings" (run 70's layout finding). Parent (an
object) keeps it: test_property_rows' eyedropper tests."""

import test_frame_fields as ff

SETTINGS = 'prop:bpy.data.objects["Cube"].particle_systems["Particles"].settings'


def test_the_particle_settings_picker_has_no_eyedropper_and_shows_its_name_whole(b):
    b.reset()
    ff._particles_tab(b)
    picker = b.wait_for(ident=SETTINGS, cls="SKSearchField", timeout=6.0)
    droppers = [v for v in b.find(text="Eyedropper", cls="SKButton")
                if abs(v.center[1] - picker.center[1]) < 12]
    assert not droppers, "an Eyedropper beside Particle Settings: Blender's can't pick them"
    # (Blender's New stays: `template_ID(psys, "settings", new="particle.new")`.)
    assert b.find(ident="op:particle.new", cls="SKButton"), "the picker's New button is gone"
    name = [v for v in b.find(cls="UILabel") if v.get("t") == "ParticleSettings" and
            v.get("p") == picker.get("i")]
    assert name, "the picker's name label"
    assert not name[0].get("cut"), "the picker's name is cut: %r" % name[0].get("f")
