# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The Asset Browser's bar in Touch (-=S=-, editors, 12-15; the user's rule of 12-14: what is not
native is not shown in Touch for 1.05, Desktop keeps it).

Blender's Asset Browser header (manual: Editors > Asset Browser, "Header"): Import Settings, the
display settings, the search field and the filter popover. Touch's bar shows Import Settings and
Display Settings as native popovers; the filter popover (`ASSETBROWSER_PT_filter`, which asset
types are listed) cannot be shown natively yet (its settings are not on a data-block path the
reader takes), so Touch leaves its button out and nothing of Blender's opens from the bar."""

import time

import test_drawer_headers_anim as anim

SPACE = anim.SPACE


def _bar(b):
    """The drawer bar's buttons by name (the bar's row: below the 3D view, above the list)."""
    title = b.one(text="Asset Browser", cls="SKButton")
    y = title.frame[1]
    return {v.text: v for v in b.find(cls="SKButton")
            if v.text and v.reachable and abs(v.frame[1] - y) < 12}


def _blender_popups(b):
    return [r for r in b.blender_drawn() if r.get("region") == "TEMPORARY"]


def _catalogs_drawn(b):
    """Blender's own catalog tree (the Asset Browser's `TOOLS` region) showing: Touch's native
    Catalog list stands over it, and a Blender popup over the editor used to bring it out."""
    return [r for r in b.blender_drawn()
            if r.get("area") == "FILE_BROWSER" and r.get("region") == "TOOLS"]


def _open(b):
    anim._layout_with(b, "Asset Browser", "ASSETS")
    b.py(SPACE % "ASSETS" + "_s.params.asset_library_reference = 'ALL'")
    b.wait_until(lambda: "Import Settings" in _bar(b), timeout=8.0,
                 what="the bar with Import Settings (All libraries)")


def _popover_rows(b, name):
    """Taps the bar's button `name`; returns the texts of the native popover's own controls and
    labels (what was not on screen before), with the popover still open."""
    before = {(v.cls, v.text, tuple(v.frame)) for v in b.views()}
    b.tap(_bar(b)[name])
    pop = b.wait_for(cls="SKPopoverContainer", timeout=5.0)
    time.sleep(0.6)
    return [v.text for v in b.find(inside=pop)
            if v.text and v.reachable and (v.cls, v.text, tuple(v.frame)) not in before]


def test_the_asset_browsers_bar_has_no_filter_button_in_touch(b):
    _open(b)
    names = _bar(b)
    assert "Import Settings" in names and "Display Settings" in names, sorted(names)
    assert "Filter" not in names, "the bar still has Filter (Blender's popover): %r" % sorted(names)


def test_import_settings_and_display_settings_open_native_popovers_with_rows(b):
    _open(b)
    for name in ("Import Settings", "Display Settings"):
        rows = _popover_rows(b, name)
        assert rows, "%s opened a native popover with nothing in it" % name
        assert not _blender_popups(b), "%s: Blender draws %r" % (name, _blender_popups(b))
        assert not _catalogs_drawn(b), "with %s open Blender draws its catalog tree" % name
        b.tap((688, 400), settle=0.6)
        b.wait_gone(cls="SKPopoverContainer")
        assert not _catalogs_drawn(b), "after %s Blender draws its catalog tree: %r" % (
            name, _catalogs_drawn(b))
        # -=S=- (editors, 12-16) Nor a tooltip of Blender's a second later: to open the popover
        # the pointer was put 40 pt below the control, on the asset grid, and stayed there;
        # Blender's tooltip for the asset under it came up 0.65 s after the close, for seconds.
        time.sleep(1.0)
        assert not _blender_popups(b), "a second after %s closed Blender draws %r" % (
            name, _blender_popups(b))
