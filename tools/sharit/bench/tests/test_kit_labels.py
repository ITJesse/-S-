# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""A kit control says its own name. A button with an icon and a title is named by its title (or by
the label set on it), never by a label UIKit makes from what is inside it. Before, with
accessibility switched on on the Mac, the workspace button read "WORKSPACE, Layout" and the
Properties' button "ADD, Add Modifier" (the icon's name first): VoiceOver would say that, and
every test that finds such a button by its text lost it (run 62, 12-11). With accessibility off
these pass with or without the fix (`SKControl.m`, `accessibilityLabel`)."""

import re

ICON_FIRST = re.compile(r"^[A-Z][A-Z0-9_]+, ")


def test_the_workspace_button_is_named_by_its_workspace(b):
    button = b.one(ident="workspace")
    name = b.py("result = bpy.context.window.workspace.name")
    said = button.get("l") or button.get("t")
    assert said == name, "the workspace button says %r, the workspace is %r" % (said, name)


def test_no_kit_control_is_named_by_its_icon(b):
    wrong = [(v.get("c"), v.get("id"), v.get("l")) for v in b.views()
             if (v.get("c") or "").startswith("SK") and ICON_FIRST.match(v.get("l") or "")]
    assert not wrong, "named by an icon first: %r" % wrong[:8]
