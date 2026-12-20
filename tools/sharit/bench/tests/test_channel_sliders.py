# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""View > Show Sliders in an animation editor's channel list (editors, 12-11; the Grease Pencil
keyframing audit `notes/editors-gp-keyframing-audit-1209.md`, item 5). With it on, Blender's
rows add their sliders: a Grease Pencil layer's onion-skin switch, its masks switch and its
opacity (`draw_grease_pencil_layer_widgets`), an F-Curve's value (`ANIM_channel_draw_widgets`,
the slider that keys the curve, `achannel_setting_slider_cb`). The native rows show the same,
from Blender's own buttons. A tap on a switch runs Blender's button (one undo step); a tap on a
value opens the number pad, and Done runs Blender's slider with the value. Before 12-11 the
native rows had no sliders at all. Off, the rows are as before. (The 2D Animation template saves
its Dope Sheet with Show Sliders ON, so its layer rows show them from the start; the audit's
"off by default" was the general file's.)

The 2D Animation template's Dope Sheet in Grease Pencil mode (in the drawer: "Lines", "Fills");
the Graph Editor's curves of a keyed cube."""

import time

import test_channel_long_press as lp
from test_node_control_alone import _pad

CHANNEL = lp.CHANNEL
SLIDERS = ("for _a in bpy.context.window.screen.areas:\n"
           "    if _a.type in {'DOPESHEET_EDITOR', 'GRAPH_EDITOR'}:\n"
           "        _a.spaces.active.show_sliders = %s\n"
           "result = 1\n")
FILLS = ("_l = [l for l in bpy.context.object.data.layers if l.name == 'Fills'][0]\n"
         "result = [_l.use_onion_skinning, _l.use_masks, round(_l.opacity, 3)]")
# (Development: the channel column's last tap, as its dev state says it.)
TRACE = ("import _sharit_frame\n"
         "_a = [a for a in bpy.context.window.screen.areas if a.type == 'DOPESHEET_EDITOR'][0]\n"
         "_r = [r for r in _a.regions if r.type == 'CHANNELS'][0]\n"
         "result = [l for l in _sharit_frame.canvas_text(_r.as_pointer()).splitlines() if 'anim tap' in l]")
UNDO = ("with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):\n"
        "    bpy.ops.ed.undo()\n")


def _row(b, name):
    """The channel row whose name is `name` (the row holding that label)."""
    label = b.one(text=name, cls="SKLabel")
    cx, cy = label.center
    rows = [r for r in b.find(cls=CHANNEL)
            if r.frame[0] <= cx <= r.frame[0] + r.frame[2] and r.frame[1] <= cy <= r.frame[1] + r.frame[3]]
    assert rows, "no row for %s" % name
    return rows[0]


def _in_row(b, row, **kw):
    return b.find(inside=row, **kw)


def test_show_sliders_adds_a_layers_onion_mask_and_opacity_to_its_row(b):
    """In the 2D Animation template (Show Sliders on): Fills' row has its sliders; off: none. On
    again: Onion Skinning and Use Masks switches and
    the Opacity value in it, at Blender's values. A tap on Onion Skinning turns it off (one undo
    puts it back); a tap on Opacity, 0.4 and Done: the layer's opacity is 0.4."""
    try:
        lp._template(b)
        b.wait_until(lambda: _in_row(b, _row(b, "Fills"), text="Opacity"),
                     what="Fills' Opacity in its row (the template's Show Sliders)")
        b.py(SLIDERS % "False")
        b.wait_until(lambda: not _in_row(b, _row(b, "Fills"), text="Opacity"),
                     what="no slider with Show Sliders off")
        b.py(SLIDERS % "True")
        b.wait_until(lambda: _in_row(b, _row(b, "Fills"), text="Opacity"),
                     what="Fills' Opacity in its row")
        before = b.py(FILLS)
        row = _row(b, "Fills")
        # (12-15) The template's list is 300 pt wide: too narrow for the name beside all three, so
        # the two switches give way (they are in the Properties editor's layer list) and the name
        # keeps its least width; the Opacity value stays. (A list wide enough shows the switches
        # too; the bench has no way to make the list wider, so that width is not tested here.)
        name = b.one(text="Fills", cls="SKLabel")
        assert name.frame[2] >= 59.5, "the name shows %.1f pt wide" % name.frame[2]
        if row.frame[2] < 53.0 + 60.0 + 64.0 + 2 * 34.0 + 3 * 34.0:
            assert not _in_row(b, row, text="Onion Skinning"), "the switch shows in a narrow row"
            assert not _in_row(b, row, text="Use Masks"), "the switch shows in a narrow row"
        else:
            onion = _in_row(b, row, text="Onion Skinning")
            masks = _in_row(b, row, text="Use Masks")
            assert onion and masks, "the row's switches: onion %r, masks %r" % (onion, masks)
            assert (onion[0].get("v") == "1") == before[0], (onion[0].get("v"), before)
            b.tap(onion[0].center)
            b.wait_until(lambda: b.py(FILLS)[0] != before[0], what="Fills' onion skinning flipped")
            assert b.py(FILLS)[1:] == before[1:], b.py(FILLS)
            b.py(UNDO)
            b.wait_until(lambda: b.py(FILLS) == before, what="one undo putting it back")
        b.tap(_in_row(b, _row(b, "Fills"), text="Opacity")[0].center)
        b.wait_until(lambda: _pad(b, "read").startswith("pad up"), what="the number pad")
        assert _pad(b, "type:0.4") == "typed"
        assert _pad(b, "done") == "applied"
        try:
            b.wait_until(lambda: b.py(FILLS)[2] == 0.4, what="Fills' opacity 0.4")
        except AssertionError:
            raise AssertionError("opacity %r; trace %r" % (b.py(FILLS), b.py(TRACE)))
        b.py(SLIDERS % "False")
        b.wait_until(lambda: not _in_row(b, _row(b, "Fills"), text="Opacity"),
                     what="the sliders gone with Show Sliders off")
    finally:
        b.py(SLIDERS % "False")
        lp._close_template(b)
