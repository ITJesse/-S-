# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-15; for the ledger) Every way Touch can end up in one of Blender's temporary
windows or a second Blender window, and what shows there.

On the iPad a second Blender window is a floating panel over the main one (`GHOST_WindowIOS.mm`,
"Panel windows"): its title bar and Done are native, what is inside is Blender's unless a native
view covers it. The layout ledger (`blender_drawn`) reads the main window only, so these were never
measured. The list is Blender's own calls that open a window (`WM_window_open`,
`WM_window_open_temp`, `ED_screen_temp_space_open`) and the operators that reach them.

Bench only, and only when asked: with `SHARIT_AUDIT_OUT` set to a file it appends one JSON line
per operator, in the audit probe's row format; `blender_drawn` holds each second window's screen,
its areas and their regions that have a size. Without it the test returns at once."""

import time

import test_audit_probe as probe

WINDOWS = """
import bpy
result = [[w.screen.name, [[a.type, [r.type for r in a.regions if r.width > 1 and r.height > 1]]
                           for a in w.screen.areas if a.width > 1]]
          for w in bpy.context.window_manager.windows]
"""
MAIN = """
import bpy
w = bpy.context.window_manager.windows[0]
a = max(w.screen.areas, key=lambda a: a.width * a.height)
r = next(r for r in a.regions if r.type == 'WINDOW')
with bpy.context.temp_override(window=w, area=a, region=r):
%s
result = 1
"""
SCENE = ("bpy.ops.object.camera_add(location=(0, -8, 0), rotation=(1.5708, 0, 0))\n"
         "_s = bpy.context.scene\n_s.camera = bpy.context.object\n"
         "_s.render.resolution_x = 64\n_s.render.resolution_y = 64\n"
         "_s.render.resolution_percentage = 100\n_s.frame_start = 1\n_s.frame_end = 2\nresult = 0")

# (what a person does, the operator's call as its menu row makes it)
WAYS = [
    ("Render > Render Image", "bpy.ops.render.render('INVOKE_DEFAULT')"),
    ("Render > Render Animation", "bpy.ops.render.render('INVOKE_DEFAULT', animation=True)"),
    ("Render > View Render", "bpy.ops.render.view_show('INVOKE_DEFAULT')"),
    ("Render > View Animation", "bpy.ops.render.play_rendered_anim('INVOKE_DEFAULT')"),
    ("Window > New Window", "bpy.ops.wm.window_new('INVOKE_DEFAULT')"),
    ("Window > New Main Window", "bpy.ops.wm.window_new_main('INVOKE_DEFAULT')"),
    ("View > Area > Duplicate Area into New Window", "bpy.ops.screen.area_dupli('INVOKE_DEFAULT')"),
    ("Edit > Preferences", "bpy.ops.screen.userpref_show('INVOKE_DEFAULT')"),
    ("a setting's menu > Open Drivers Editor", "bpy.ops.screen.drivers_editor_show('INVOKE_DEFAULT')"),
    ("a report in the status bar (Info log)", "bpy.ops.screen.info_log_show('INVOKE_DEFAULT')"),
    ("File > Clean Up > Manage Unused Data", "bpy.ops.outliner.orphans_manage('INVOKE_DEFAULT')"),
    ("a setting's menu > Edit Source", "bpy.ops.ui.editsource('INVOKE_DEFAULT')"),
    ("File > Open (Blender's file browser window)", "bpy.ops.wm.open_mainfile('INVOKE_DEFAULT')"),
    ("Image > Open (Blender's file browser window)", "bpy.ops.image.open('INVOKE_DEFAULT')"),
]


def test_audit_temporary_windows(b):
    if not probe.OUT:
        return
    for what, call in WAYS:
        b.reset()
        b.py(SCENE)
        before = {v.cls for v in b.views()}
        error = None
        try:
            b.py(MAIN % "\n".join("    " + line for line in call.splitlines()), window=False,
                 timeout=20.0)
        except Exception as e:  # noqa: BLE001 (a probe: any failure is a row)
            error = str(e).splitlines()[-1][:200] if str(e) else type(e).__name__
        time.sleep(4.0)
        views = b.views()
        windows = b.py(WINDOWS, window=False)
        second = [{"window": name, "areas": areas} for name, areas in windows[1:]]
        main = windows[0] if windows else None
        done = bool(b.find(ident="SHARiTPanelDone", shown=False))
        titles = sorted({v.text for v in views if v.cls in ("UILabel",) and v.text and
                         v.text.startswith("Blender")})
        probe._write({"editor": "3D Viewport (Layout)", "what": what, "kind": "window",
                      "native": sorted({v.cls for v in views if v.cls in b.POPUP_CLASSES}),
                      "sheets": sorted({v.cls for v in views} - before - {None})[:12],
                      "blender_drawn": second,
                      "trace": ["main screen %r: %r" % (main[0], [a[0] for a in main[1]])
                                if main else "no window",
                                "panel with Done: %s" % done, "titles: %r" % titles,
                                "main window's ledger: %r" % sorted(
                                    {"%s/%s" % (r.get("area"), r.get("region"))
                                     for r in b.blender_drawn()})],
                      "error": error})
    b.reset()
