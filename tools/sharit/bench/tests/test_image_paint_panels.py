# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (interface, 12-12) The Image Editor's Paint mode brush panels, natively and whole: its
sidebar's Tool category read by the area sidebar set (`sharit_area_sidebar:Tool`, the drawer bar's
popover; here the bench's request opens the same popover)."""

import time

import test_drawer_regions as dr
from test_area_sidebar import IMAGE_AREA, _open

PAINT_BRUSH = "_br = bpy.context.tool_settings.image_paint.brush\n"


def _image_paint(b):
    """The drawer's Image Editor in Paint mode (`SpaceImageEditor.ui_mode`), the object in Object
    Mode: its Tool category is Blender's Brush Asset (`IMAGE_PT_paint_select`), Brush Settings
    (`IMAGE_PT_paint_settings`) and their sub-panels (`space_image.py`)."""
    b.reset()
    dr._drawer(b, "UV")
    b.py(IMAGE_AREA + "_a.spaces.active.ui_mode = 'PAINT'\n_a.tag_redraw()\nresult = 1")
    time.sleep(0.8)
    assert b.py(PAINT_BRUSH + "result = bool(_br and _br.library)"), "no Essentials brush"
    return _open(b, "Tool")


def test_paints_brush_panels_are_read_whole(b):
    """-=S=- (interface, 12-12) Paint's brush panels natively, nothing "Not shown here yet":
    - the brush is an Essentials asset, linked but editable (`ID_IS_EDITABLE`): its Spacing
      (`Brush.spacing`, the Stroke part) is a field, and typing it sets the brush's;
    - the Color part's Randomize Color settings are in a part that opens and closes
      (`layout.panel("color_jitter_panel", default_closed=True)`, `draw_color_jitter_panel`):
      its Saturation is read (Texture Paint's own color settings,
      `tool_settings.image_paint.unified_paint_settings`, or the brush's);
    - Brush Asset's shelf popover (`template_asset_shelf_popover("IMAGE_AST_brush_paint")`) is the
      native shelf's button with the brush's name."""
    side = _image_paint(b)
    name = b.py(PAINT_BRUSH + "result = _br.name")
    b.wait_for(text=name, inside=side, shown=False)
    unread = b.find(text="Not shown here yet", inside=side, shown=False)
    assert not unread, unread
    b.wait_for(text="Saturation", cls="SKNumberField", inside=side, shown=False)
    # (The popover scrolls: its sections are taller than its room. As a person scrolls to it.)
    spacing = b.scroll_to(b.first(cls="SKScrollView", inside=side), text="Spacing",
                          cls="SKNumberField", inside=side)
    target = 23 if b.py(PAINT_BRUSH + "result = _br.spacing") != 23 else 31
    b.type_number(spacing, str(target))
    b.wait_until(lambda: b.py(PAINT_BRUSH + "result = _br.spacing") == target, timeout=5.0,
                 what="the brush's spacing %d" % target)
