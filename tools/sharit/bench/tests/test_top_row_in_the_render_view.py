# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The top row while a render shows (interface, 12-15; follows
`test_top_row_menus_any_main_editor.py` and editors' `test_render_view.py`).

After Render > Render Image the render shows in the main editor (an Image Editor). Blender's top
bar is the window's, so its Render menu opens there too and Render Image renders again (the
manual's Render > Render Image). Touch ran the top row's calls "in the main 3D view" and did
nothing while the render showed.

By touch: Render > Render Image, then again from the render's view; Help opens there; Back
returns."""

import test_render_view as rv
import test_top_row_menus_any_main_editor as tr


def test_render_image_renders_again_from_the_render_view(b):
    b.reset()
    b.py(tr.SMALL)
    try:
        rv._render(b, "Render Image")
        rv._shown_natively(b)
        first = b.py(tr.RENDERS)
        assert first == 1, "the first Render Image counted %r renders" % (first,)
        # The top row's Render, with the render as the main editor.
        rv._render(b, "Render Image")
        assert b.py(tr.RENDERS) == 2, "Render Image from the render's view rendered nothing"
        rv._shown_natively(b)
        # Help opens there as well.
        row = tr._menu(b, "Help", "Report a Bug")
        assert row.reachable
        for _ in range(3):
            if not b.find(cls=tr.ROW):
                break
            b.tap((700, 900), settle=0.5)
        assert not b.find(cls=tr.ROW), "the Help menu stays open"
        # Back returns to the workspace as it was.
        b.tap(rv._header(b, "Back"), settle=1.0)
        b.wait_until(lambda: "VIEW_3D" in b.py(rv.WINDOWS, window=False)[0][1], timeout=5.0,
                     what="Back returning to the 3D view")
    finally:
        b.py(tr.DONE)
