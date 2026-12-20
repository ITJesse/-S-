# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Two fingers pinch the Dope Sheet's canvas to zoom its frames (editors, 12-12; the Grease Pencil
keyframing audit `notes/editors-gp-keyframing-audit-1209.md`, item 6: at the 2D Animation
template's zoom, keys sit about 3 pt apart, so a finger needs to zoom in to tell neighbours
apart).

Blender zooms a Dope Sheet's view as View2D does (`view_zoom`, the trackpad's pinch
`view2d.zoom` in the "View2D" keymap, `blender_default.py`): horizontally, its frames only, about
the fingers. Spread apart: fewer frames in view; pinched together: more. Read from Blender: the
frames the main region shows (`View2D.region_to_view` at its two edges)."""

import test_canvas_touches_anim as anim
import test_input_table as rows

UI = "DOPESHEET"


def _frames(b):
    """The frames in view: (first, last)."""
    x0, _, x1, _ = b.py(anim.VIEW % UI)
    return x0, x1


def test_a_pinch_zooms_the_dope_sheets_frames(b):
    anim._editor(b, UI, "action.view_all")
    center = rows._region_center(b, "DOPESHEET_EDITOR", native=True)
    first, last = _frames(b)
    width = last - first
    b.pinch(center, 80.0, 260.0, ms=500)
    b.wait_until(lambda: (lambda f: f[1] - f[0])(_frames(b)) < width * 0.8, timeout=4.0,
                 what="fewer frames in view after spreading (%r, from %r)" % (_frames(b),
                                                                              (first, last)))
    zoomed = _frames(b)
    b.pinch(center, 260.0, 80.0, ms=500)
    b.wait_until(lambda: (lambda f: f[1] - f[0])(_frames(b)) > (zoomed[1] - zoomed[0]) * 1.2,
                 timeout=4.0, what="more frames in view after pinching (%r, from %r)" % (
                     _frames(b), zoomed))
