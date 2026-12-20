# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""A channel row's name too long for the drawer's list (the master, 12-11: tail truncation as iOS
does). Each row gives its toggles 44 pt (pin, the modifiers' switch, mute, lock), so a group's
name such as "Object Transforms" (the group Blender makes for location keys, `keyframe_insert`)
ends in an ellipsis in the drawer's channel list, as a long name does in any iOS list. The name is
not lost: the row says it whole to VoiceOver (its accessibility label), and a double tap's rename
field (Blender's `anim.channels_rename`, over the row to the list's edge) shows it whole. The
layout check's "cut" leaves out such a row's name only while the row says it whole
(`layout_check._said_whole`)."""

import time

import layout_check
import test_dopesheet_sidebar_drawer as ds
import test_drawer_headers as headers
import workspace_steps as steps

NAME = "Object Transforms"
ROW = "SHAnimChannelRowView"
FIELD = "anim channels rename"


def test_a_long_channel_name_ends_in_an_ellipsis_and_is_said_and_renamed_whole(b):
    b.py(ds.KEYS)
    steps.switch_workspace(b, "Animation")
    headers._pick_for_drawer(b, "Dope Sheet")
    b.py(ds.SPACE + "_s.ui_mode = 'ACTION'\n_a.tag_redraw()\nresult = 1\n")
    label = b.wait_for(text=NAME, cls="UILabel", timeout=5.0)
    time.sleep(0.8)
    label = b.one(text=NAME, cls="UILabel")
    assert label.get("cut") and label.get("tail"), "the name is not shortened: %r" % dict(label)
    rows = [r for r in b.find(cls=ROW) if r.get("l") == NAME]
    assert rows, "no channel row says %r whole: %r" % (NAME, [r.get("l") for r in b.find(cls=ROW)])
    cut = [f for f in layout_check.findings(b.views()) if f[0] == "cut" and NAME in f[1]]
    assert not cut, cut
    x, y, w, h = label.frame
    b.double_tap((x + min(w, 60.0) * 0.5, y + h * 0.5))
    field = b.wait_for(ident=FIELD, timeout=5.0)
    assert field.text == NAME, "the field holds %r" % field.text
    assert not field.get("cut"), "the rename field cuts the name: %r" % dict(field)
    # A tap on another row ends the rename unchanged.
    x, y, w, h = b.one(text="Summary", cls="SKLabel").frame
    b.tap((x + min(w, 60.0) * 0.5, y + h * 0.5))
    b.wait_gone(ident=FIELD)
    assert b.py("result = [g.name for g in bpy.data.objects['Cube'].animation_data.action"
                ".layers[0].strips[0].channelbag(bpy.data.objects['Cube'].animation_data"
                ".action_slot).groups]") == [NAME]
