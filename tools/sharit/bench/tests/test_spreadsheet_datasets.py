# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (editors, 12-14: "Fix them first") The Spreadsheet's data sets are a native list.

Blender's Spreadsheet has a data-set region at its left (its `TOOLS` region: a tree of the
object's geometry components and their domains, each with its element count; the manual's
"Spreadsheet": "Data Set Region"). A click on a row shows that data set in the cells; a row with
children collapses by its disclosure. In Touch that tree is the iPad's own list
(`sharit_spreadsheet_canvas.mm`, the data-set drawer), read from Blender's tree and acting on it.

The bar's "Data Sets" shows and hides it, in the drawer and full screen.

By real touches, read from Blender (the space's component and domain, the bar's line of rows) and
from the list's views."""

import time

import test_editors_native_chrome as chrome
import workspace_steps as steps

SPACE = """
area = next(a for a in bpy.context.screen.areas if a.type == 'SPREADSHEET' and a.width > 64)
s = area.spaces.active
"""
SET = SPACE + "result = [s.geometry_component_type, s.attribute_domain]"


def _list(b, timeout=8.0):
    return b.wait_for(text="Data Sets", cls="UITableView", timeout=timeout)


def _rows(b):
    """The list's rows top to bottom: (its label's view, its texts)."""
    table = b.one(text="Data Sets", cls="UITableView")
    cells = sorted(b.find(cls="UITableViewCell", inside=table), key=lambda v: v.frame[1])
    out = []
    for cell in cells:
        labels = [v for v in b.find(cls="UILabel", inside=cell, refresh=False) if v.text]
        if labels:
            out.append((cell, [v.text for v in sorted(labels, key=lambda v: v.frame[0])]))
    return out


def _row(b, name):
    found = [cell for cell, texts in _rows(b) if texts[0] == name]
    assert found, "no data set %r in %r" % (name, [t for _, t in _rows(b)])
    return found[0]


def _tools_drawn(b):
    return [r for r in b.blender_drawn()
            if r.get("area") == "SPREADSHEET" and r.get("region") == "TOOLS"]


def _shown(b):
    return bool(b.find(text="Data Sets", cls="UITableView"))


def _closed_first(b):
    """The region closed by Blender's own switch (a new Spreadsheet has it open), so the bar's
    button is what opens it."""
    b.py(SPACE + "s.show_region_toolbar = False")
    b.wait_until(lambda: not _shown(b), timeout=6.0, what="the data sets closed")
    assert not chrome._region_shown(b, "SPREADSHEET", "TOOLS")


def _pick_and_collapse(b, rows_line):
    """The list's own work: a tap on a data set shows it in the cells, the disclosure collapses
    and expands its tree, and the touches go to the list (its rows are what a touch there hits)."""
    _list(b)
    b.wait_until(lambda: len(_rows(b)) >= 4, timeout=8.0, what="the data sets in the list")
    assert not _tools_drawn(b), "Blender draws the data sets: %r" % (_tools_drawn(b),)
    names = [t[0] for _, t in _rows(b)]
    assert names[:5] == ["(Geometry)", "Mesh", "Vertex", "Edge", "Face"], names
    counts = {t[0]: t[1] for _, t in _rows(b) if len(t) > 1}
    assert (counts["Vertex"], counts["Edge"], counts["Face"]) == ("8", "12", "6"), counts
    for name, domain in (("Edge", "EDGE"), ("Face", "FACE"), ("Vertex", "POINT")):
        row = _row(b, name)
        assert row.reachable, "%r is not what a touch there reaches: %r" % (name, row)
        b.tap(row)
        b.wait_until(lambda: b.py(SET) == ["MESH", domain], timeout=5.0,
                     what="the tap on %r showing the mesh's %s (%r)" % (name, domain, b.py(SET)))
        if rows_line:
            want = "Rows: %s" % counts[name]
            b.wait_until(lambda: (b.one(ident=chrome.DETAIL).get("t") or "").startswith(want),
                         timeout=5.0, what="the cells of %r: %r in the bar" % (name, want))

    def disclosure(label):
        table = b.one(text="Data Sets", cls="UITableView")
        found = [v for v in b.find(cls="UIButton", inside=table) if v.get("l") == label]
        assert found, "no %r disclosure in the list" % label
        return sorted(found, key=lambda v: v.frame[1])[0]

    b.tap(disclosure("Collapse"))
    b.wait_until(lambda: "Vertex" not in [t[0] for _, t in _rows(b)], timeout=5.0,
                 what="the mesh's domains folded away")
    b.tap(disclosure("Expand"))
    b.wait_until(lambda: "Vertex" in [t[0] for _, t in _rows(b)], timeout=5.0,
                 what="the mesh's domains back")


def test_the_drawers_spreadsheet_opens_its_data_sets_from_its_bar(b):
    """In the drawer: the bar's "Data Sets" opens the native list (Blender's switch for the
    region, View > Toolbar), a data set tapped shows in the cells (the bar's line of rows), the
    disclosure folds the mesh's domains, and "Data Sets" closes it again."""
    chrome._in_drawer(b, "Geometry Nodes", "Spreadsheet")
    _closed_first(b)
    b.tap(chrome._bar_button(b, "Data Sets"))
    _pick_and_collapse(b, rows_line=True)
    b.tap(chrome._bar_button(b, "Data Sets"))
    b.wait_until(lambda: not _shown(b), timeout=6.0, what="the data sets closed by the bar")
    assert not chrome._region_shown(b, "SPREADSHEET", "TOOLS")
    assert not _tools_drawn(b)


def test_the_full_screen_spreadsheet_opens_its_data_sets_from_its_bar(b):
    """Full screen: the same from the editor's bar, and the Editors list no longer offers
    "Blender's Toolbar" for it (nothing is lost with it: the list is the data sets)."""
    steps.switch_workspace(b, "Geometry Nodes")
    steps.full_screen(b, "Spreadsheet")
    try:
        _closed_first(b)
        own = [r.text for r in steps.editors_list(b).get("Blender's Own", [])]
        steps.close_list(b)
        assert "Blender's Toolbar" not in own, own
        b.tap(b.wait_for(text="Data Sets", cls="SKToggleButton", timeout=6.0))
        _pick_and_collapse(b, rows_line=False)
        b.tap(b.one(text="Data Sets", cls="SKToggleButton"))
        b.wait_until(lambda: not _shown(b), timeout=6.0, what="the data sets closed by the bar")
    finally:
        steps.full_screen_back(b)
