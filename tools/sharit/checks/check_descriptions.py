#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SHARiT Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
A built-in description whose section can never show (interface, 12-15).

A native panel, popover or header is described in JSON (`R"JSON(...)JSON"` in
`source/blender/editors/sharit`). Two mistakes there make a section show nothing, with no error:
the popover opens empty.

  1. A section's "data" is a path from a ROOT name the host knows (`root_pointer`,
     `sharit_panel_bind.cc`): "space.node_tree", never a bare "node_tree". With an unknown root
     the section has no data and is hidden. This check FAILS on it (exit 1).
  2. A section's "when" is read against the section's data. A bare name that is a property of
     the editor's space ("view_type") is false there when the data is something else (the
     scene's tool settings): it must be "space.view_type". Whether the data has a property of
     that name cannot be decided without Blender, so these are LISTED to look at, not failed.

  check_descriptions.py          the failures of kind 1; exit 1 when there are any
  check_descriptions.py --list   also the places of kind 2, by file
"""

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
SOURCES = ROOT / "source" / "blender" / "editors" / "sharit"
RNA_SPACE = ROOT / "source" / "blender" / "makesrna" / "intern" / "rna_space.cc"

# `root_pointer` and `split_root` (`sharit_panel_bind.cc`).
ROOTS = {
    "object", "scene", "view_layer", "space", "pose_bone", "workspace", "preferences",
    "pose_object", "active_action", "active_node", "active_fcurve", "active_keyframe", "window",
    "window_manager", "main_space", "bone", "edit_bone", "armature", "collection", "texture",
    "texture_slot", "texture_user", "node", "tree", "cloth_modifier", "soft_body_modifier",
    "collision_modifier", "fluid_modifier", "dynamic_paint_modifier", "nodes_modifier",
}
PREFIXES = ("py:", "id:", "idlib:", "tool_op:", "tool_gizmo:")
WORDS = {"and", "or", "not", "in", "True", "False", "None", "is"}
# Names so common on other data that listing them says nothing.
COMMON = {"type", "mode", "name", "show_region_ui", "use_pin", "pin", "image", "clip", "text"}


def data_root_known(path):
    if path.startswith(PREFIXES):
        return True
    head = re.split(r"[.\[]", path, maxsplit=1)[0]
    return head in ROOTS


def bare_names(condition):
    """The names of a condition that stand alone (no root before them)."""
    text = re.sub(r"'[^']*'|\"[^\"]*\"", " ", condition)
    return {m.group(1) for m in re.finditer(r"(?<![\w.])([A-Za-z_]\w*)", text)
            if m.group(1) not in WORDS}


def space_properties():
    try:
        source = RNA_SPACE.read_text(errors="replace")
    except OSError:
        return set()
    return set(re.findall(r'RNA_def_property\(srna, "(\w+)"', source))


def sections_of(node, against):
    """Every section of a parsed description, with the data it is read against: its own "data",
    else its parent's, else the set's root."""
    if isinstance(node, dict):
        if "sections" in node and "root" in node:
            against = node["root"]
        for key in ("sections", "children"):
            for child in node.get(key, []) if isinstance(node.get(key), list) else []:
                if isinstance(child, dict):
                    data = child.get("data") or against
                    yield child, data
                    yield from sections_of(child, data)
    elif isinstance(node, list):
        for child in node:
            yield from sections_of(child, against)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    space_names = space_properties() - COMMON
    failures, looks, unparsed, sets, count = [], [], [], 0, 0
    for path in sorted(SOURCES.rglob("*")):
        if path.suffix not in (".cc", ".mm"):
            continue
        source = path.read_text(errors="replace")
        for match in re.finditer(r'R"JSON\((.*?)\)JSON"', source, re.S):
            line = source.count("\n", 0, match.start()) + 1
            where = "%s:%d" % (path.relative_to(ROOT), line)
            try:
                parsed = json.loads(match.group(1))
            except ValueError as error:
                # (Several sections joined by commas, spliced into a list elsewhere.)
                try:
                    parsed = {"sections": json.loads("[" + match.group(1) + "]")}
                except ValueError:
                    unparsed.append("%s: not read as JSON (%s)" % (where, error))
                    continue
            sets += 1
            for section, against in sections_of(parsed, "object"):
                count += 1
                name = section.get("id") or section.get("title") or "?"
                data = section.get("data", "")
                if data and not data_root_known(data):
                    failures.append('%s: section %s: "data": "%s" starts with no root name'
                                    % (where, name, data))
                if against in ("space", "main_space"):
                    continue
                when = section.get("when", "")
                found = sorted(bare_names(when) & space_names) if isinstance(when, str) else []
                if found:
                    looks.append('%s: section %s (data "%s"): "when" names %s bare: "%s"'
                                 % (where, name, against, ", ".join(found), when))
    print("built-in descriptions: %d sets, %d sections" % (sets, count))
    if args.list:
        for line in unparsed:
            print("  (" + line + ")")
        print("to look at (a space's property named bare where the data is not the space): %d"
              % len(looks))
        for line in looks:
            print("  " + line)
    if failures:
        print("FAIL: %d section(s) whose data can never be found:" % len(failures))
        for line in failures:
            print("  " + line)
        return 1
    print("ok: every section's data starts with a root the host knows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
