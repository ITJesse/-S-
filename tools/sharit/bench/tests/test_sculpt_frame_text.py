"""The 3D view's text in -=S=-'s frame, in the -=S=- style (`text_in_frame_1122.patch`, rebased
12-05): the view's name and object info, the grid unit, the minimal view axis and the render
border are drawn inside the frame by Blender's own `DRW_draw_region_info`, so the frame keeps the
view where before it handed it to Blender's path. (Touch shows the text natively instead:
`test_sculpt_touch_frame.py`.)

Judged by what drew the frame (`_sharit_frame.finish()`) and by the app's own picture of its window
(`b.picture`): the pixels a piece of text changes when it is turned on must be the pixels it
changes on Blender's path (the control, `sharit_frame_text_off_` "on", which hands the view back
to Blender's path as before). The mesh may be shaded differently by the two paths. The text's own
pixels are compared, never the whole picture."""

import os
import time

import sculpt_steps as s

AREA = ("_w = bpy.context.window\n"
        "_a = max((a for a in _w.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)\n"
        "_sp = _a.spaces.active\n"
        "_r = [r for r in _a.regions if r.type == 'WINDOW'][0]\n")

PREFS = ("_p = bpy.context.preferences.view\n"
         "result = [_p.show_view_name, _p.show_object_info, _p.mini_axis_type, _p.show_navigate_ui,\n"
         "          bpy.context.tool_settings.sculpt.show_brush]\n")

VIEW = (AREA + "result = [_sp.show_gizmo, _sp.show_gizmo_navigate, _sp.overlay.show_overlays,\n"
               "          _sp.overlay.show_text, _sp.region_3d.view_perspective]\n")

# The view each piece starts from: overlays and their text shown, the view's navigate gizmo flag
# on (the minimal axis needs it) but the navigate buttons off (their own preference; the frame
# hands them to Blender's path, `_navigate_buttons`), and no other text. (The -=S=- style hides the
# overlay text and the navigate gizmo by default: nothing to draw then, on either path.)
BASE = (AREA + "_sp.show_gizmo = True\n"
               "_sp.show_gizmo_navigate = True\n"
               "_sp.overlay.show_overlays = True\n"
               "_sp.overlay.show_text = True\n"
               "_sp.region_3d.view_perspective = 'PERSP'\n"
               "_sp.use_render_border = False\n"
               "bpy.context.preferences.view.show_view_name = False\n"
               "bpy.context.preferences.view.show_object_info = False\n"
               "bpy.context.preferences.view.mini_axis_type = 'NONE'\n"
               "bpy.context.preferences.view.show_navigate_ui = False\n"
               # The brush cursor follows the pointer, which may move between two pictures.
               "bpy.context.tool_settings.sculpt.show_brush = False\n")

# (name, seen, setup, on, off, near): `setup` runs before the off picture, in both paths; `on` and
# `off` then change only that piece's text. `seen` False: in the -=S=- style the text sits under
# the native top bar on both paths (the region's top left), so only the path is judged. `near`
# (for a seen piece): where the piece is drawn, from the 3D view's region (left, top, right,
# bottom, in points from the window's top left) to a box in the same terms; only the cells there
# are compared. -=S=- (sculpt, 12-11) The glass capsules over the view lens what lies under them,
# so their rims can change between two pictures taken seconds apart under load (run 59: the axis
# 56 cells on both paths, and 76 more on the top bar's and the side capsule's rims in Blender's
# pair only): not the piece, and not what this test judges.
PIECES = (
    ("name and object info", False, "",
     "bpy.context.preferences.view.show_view_name = True\n"
     "bpy.context.preferences.view.show_object_info = True\n",
     "bpy.context.preferences.view.show_view_name = False\n"
     "bpy.context.preferences.view.show_object_info = False\n", None),
    # The grid unit is the only text left in a front orthographic view with the floor: the text
    # overlay on or off.
    ("grid unit", False,
     AREA + "with bpy.context.temp_override(window=_w, area=_a, region=_r):\n"
            "    bpy.ops.view3d.view_axis(type='FRONT')\n"
            "_sp.region_3d.view_perspective = 'ORTHO'\n"
            "_sp.overlay.show_floor = True\n",
     AREA + "_sp.overlay.show_text = True\n",
     AREA + "_sp.overlay.show_text = False\n", None),
    ("minimal view axis", True, "",
     "bpy.context.preferences.view.mini_axis_type = 'MINIMAL'\n",
     "bpy.context.preferences.view.mini_axis_type = 'NONE'\n",
     # (Blender's `draw_view_axis`: the region's top right corner.)
     lambda l, t, r, b: (r - 130.0, t, r, t + 130.0)),
    ("render border", True,
     AREA + "_sp.render_border_min_x, _sp.render_border_min_y = 0.3, 0.3\n"
            "_sp.render_border_max_x, _sp.render_border_max_y = 0.7, 0.7\n",
     AREA + "_sp.use_render_border = True\n",
     AREA + "_sp.use_render_border = False\n",
     # (The border's own rectangle, 0.3 to 0.7 of the region both ways, and a margin.)
     lambda l, t, r, b: (l + 0.3 * (r - l) - 15.0, t + 0.3 * (b - t) - 15.0,
                         l + 0.7 * (r - l) + 15.0, t + 0.7 * (b - t) + 15.0)),
)


def _region(b):
    """The 3D view's main region and the window's width: ((left, top, right, bottom), width), in
    points from the window's top left (Blender's own pixels, y up, scaled to the app's window)."""
    fx0, fy0, fx1, fy1 = b.py(AREA + "result = [_r.x / _w.width, 1.0 - (_r.y + _r.height) / _w.height,\n"
                                     "          (_r.x + _r.width) / _w.width, 1.0 - _r.y / _w.height]\n")
    b._views = None
    win = [v for v in b.views() if v.cls == "GHOSTUIWindow" and v.frame[2] > 1000]
    w, h = (win[0].frame[2], win[0].frame[3]) if win else (1376.0, 1032.0)
    return (fx0 * w, fy0 * h, fx1 * w, fy1 * h), w


def _near(cells, box, scale, step=3):
    """The cells (of `_changed`, `step` pixels) inside `box` (points)."""
    x0, y0, x1, y1 = box
    return {c for c in cells if x0 <= c[0] * step / scale <= x1 and y0 <= c[1] * step / scale <= y1}


def _switch(b, on):
    """The control: `sharit_frame_text_off_` "on" refuses the text as before (Blender's path)."""
    name = "sharit_frame_text_off_%d" % int(time.time() * 1000)
    b._write(os.path.join(b.docs, name), "on" if on else "off")
    time.sleep(2.6)  # The switches are read again within about 2.5 s.


def _frame(b):
    """The app's own next frame after only the view is tagged: (path, fallback)."""
    last = None
    for _ in range(8):
        b.py(AREA + "_a.tag_redraw()\n")
        time.sleep(0.3)
        f = b.py("import _sharit_frame\nresult = _sharit_frame.finish()\n")
        now = (f.get("path"), f.get("fallback"))
        if now == last:
            return now
        last = now
    return last


def _changed(p, q, step=3, tol=48):
    """The cells (of step x step pixels) where two pictures differ by more than `tol` in a
    channel."""
    w, h = min(p[0], q[0]), min(p[1], q[1])
    out = set()
    for y in range(0, h, step):
        for x in range(0, w, step):
            a, c = b_rgb(p, x, y), b_rgb(q, x, y)
            if max(abs(a[i] - c[i]) for i in range(3)) > tol:
                out.add((x // step, y // step))
    return out


def b_rgb(picture, x, y):
    w, h, rows, bpp, bpc = picture
    row = rows[y]
    return (row[x * bpp], row[x * bpp + bpc], row[x * bpp + 2 * bpc])


def _piece(b, name, setup, on, off, near=None):
    """(the frame's path with the piece on, the cells the piece changes in the frame, the cells it
    changes on Blender's path; with `near`, only the cells where the piece is drawn)."""
    out = {}
    for control in (False, True):
        _switch(b, control)
        b.py(BASE + setup + off)
        time.sleep(1.0)  # (`view_axis` turns the view smoothly.)
        _frame(b)
        bare = b.picture("text_%s_%s_off" % (name.replace(" ", "_"), "blender" if control else "frame"))
        b.py(on)
        path = _frame(b)
        shown = b.picture("text_%s_%s_on" % (name.replace(" ", "_"), "blender" if control else "frame"))
        b.py(off)
        cells = _changed(bare, shown)
        if near is not None:
            region, width = _region(b)
            cells = _near(cells, near(*region), bare[0] / float(width))
        out[control] = (path, cells)
    _switch(b, False)
    return out[False][0], out[False][1], out[True][1], out[True][0]


def test_the_sharit_styles_view_text_is_drawn_in_its_frame(b):
    """Each piece of the view's text on in turn, in Sculpt Mode: -=S=-'s frame keeps the view
    (no hand-back for the text), and, where the text shows in this style, the pixels the piece
    changes are the ones Blender's own path changes (8 in 10 of them at least, both ways). Then the
    navigate buttons: the frame gives them to Blender's path."""
    s.ball(b, level=4)
    s.sculpt_mode(b)
    prefs = b.py(PREFS)
    view = b.py(VIEW)
    faults = []
    try:
        for name, seen, setup, on, off, near in PIECES:
            path, frame_cells, blender_cells, blender_path = _piece(b, name, setup, on, off, near)
            if path[0] != "sharit":
                faults.append("%s: the frame handed the view back (%r)" % (name, path))
            if blender_path[0] == "sharit":
                faults.append("%s: the control didn't give Blender's path (%r)" % (name, blender_path))
            if not seen:
                continue
            if len(blender_cells) < 20:
                faults.append("%s: Blender's path drew almost nothing (%d cells)" % (name, len(blender_cells)))
                continue
            both = len(frame_cells & blender_cells)
            if both < 0.8 * len(blender_cells) or both < 0.8 * len(frame_cells):
                faults.append("%s: the frame changed %d cells, Blender's path %d, %d in common" % (
                    name, len(frame_cells), len(blender_cells), both))
        # The navigate buttons turned on while the frame keeps the view: Blender's path draws them
        # (the frame doesn't; it used to keep the view with them never shown).
        b.py(BASE + "bpy.context.preferences.view.show_navigate_ui = True\n")
        path = _frame(b)
        if path[0] == "sharit":
            faults.append("navigate buttons: the frame kept the view without them (%r)" % (path,))
    finally:
        b.py("_p = bpy.context.preferences.view\n"
             "_p.show_view_name, _p.show_object_info, _p.mini_axis_type, _p.show_navigate_ui = "
             "%r, %r, %r, %r\n"
             "bpy.context.tool_settings.sculpt.show_brush = %r\n" % tuple(prefs))
        b.py(AREA + "_sp.show_gizmo, _sp.show_gizmo_navigate = %r, %r\n"
                    "_sp.overlay.show_overlays, _sp.overlay.show_text = %r, %r\n"
                    "_sp.region_3d.view_perspective = %r\n"
                    "_sp.use_render_border = False\n" % tuple(view))
        _switch(b, False)
    assert not faults, faults


test_the_sharit_styles_view_text_is_drawn_in_its_frame.style = s.SHARIT
