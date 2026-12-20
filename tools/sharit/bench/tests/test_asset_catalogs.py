# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The Asset Browser's catalogs in Touch (-=S=-, editors, 12-14: "Fix them first", A3; the user,
12-12: no Blender-looking sidebar in Touch).

Blender's Asset Browser (manual: Editors > Asset Browser, "Source List" and "Asset Catalogs"): the
tool region's tree lists the library's catalogs under "All"; a click on one shows only that
catalog's assets (`params.catalog_id`, the active catalog's UUID). Touch shows that tree as a
native list ("Catalogs"), Blender's own region closed under it. Asset Details (the `TOOL_PROPS`
region) is left out of Touch for 1.05: closed, and no button for it in the bar."""

import test_drawer_headers_anim as anim

SPACE = anim.SPACE
CATALOG = SPACE % "ASSETS" + "result = str(_s.params.catalog_id)"
NONE = "00000000-0000-0000-0000-000000000000"


def _file_regions_drawn(b):
    return sorted(r.get("region") for r in b.blender_drawn()
                  if r.get("area") == "FILE_BROWSER" and r.get("region") != "WINDOW")


def _rows(b, table):
    """The list's rows, top to bottom (not its section title, "Catalog")."""
    rows = [v for v in b.find(cls="UILabel", inside=table)
            if v.text and v.text != "Catalog" and v.reachable]
    return sorted(rows, key=lambda v: v.frame[1])


def test_the_asset_browsers_catalogs_are_a_native_list_and_a_tap_filters(b):
    anim._layout_with(b, "Asset Browser", "ASSETS")
    b.py(SPACE % "ASSETS" + "_s.params.asset_library_reference = 'ALL'")
    table = b.wait_for(text="Catalogs", cls="UITableView", timeout=8.0)
    b.wait_until(lambda: len(_rows(b, b.one(text="Catalogs", cls="UITableView"))) >= 3, timeout=8.0,
                 what="the catalogs of All libraries in the list")
    assert _file_regions_drawn(b) == [], "Blender draws %r of the Asset Browser" % _file_regions_drawn(b)
    names = [v.text for v in _rows(b, table)]
    assert names[0] == "All", names
    assert b.py(CATALOG) == NONE, b.py(CATALOG)
    def tap(name):
        b.tap(next(v for v in _rows(b, b.one(text="Catalogs", cls="UITableView")) if v.text == name))

    first, second = [n for n in names if n not in ("All", "Unassigned")][:2]
    tap(first)
    b.wait_until(lambda: b.py(CATALOG) != NONE, timeout=5.0,
                 what="the tap on %r choosing that catalog" % first)
    one = b.py(CATALOG)
    tap(second)
    b.wait_until(lambda: b.py(CATALOG) not in (NONE, one), timeout=5.0,
                 what="the tap on %r choosing that catalog" % second)
    # "All" shows every catalog again; Blender keeps the last catalog's id with it and has no
    # property for which of the three is shown, so the list is read as it stands: taps go on
    # choosing after it.
    tap("All")
    tap(first)
    b.wait_until(lambda: b.py(CATALOG) == one, timeout=5.0,
                 what="the tap on %r choosing it again after All" % first)


def test_asset_details_is_left_out_of_touch(b):
    anim._layout_with(b, "Asset Browser", "ASSETS")
    b.py(SPACE % "ASSETS" + "_s.show_region_tool_props = True")
    b.wait_for(text="Catalogs", cls="UITableView", timeout=8.0)
    assert _file_regions_drawn(b) == [], "Blender draws %r of the Asset Browser" % _file_regions_drawn(b)
    assert not b.find(text="Asset Details", cls="SKToggleButton"), "the bar offers Asset Details"
