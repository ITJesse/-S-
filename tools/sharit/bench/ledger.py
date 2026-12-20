# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- The ledger: what of Touch is native, and what is left (stage 3 of the 12-14 plan).

Bench only. It writes nothing by hand: every row comes from a measurement of the running app.

  python3 ledger.py --audit rows.jsonl [more.jsonl ...] [--sidebars rows.jsonl [more.jsonl ...]]
                    [--layout layout_run.json]
                    [--only-tests names.txt] --out <folder>

Sources:
  --audit     the audit probe's rows (`tests/test_audit_probe.py` run with `SHARIT_AUDIT_OUT`):
              every editor's menus, header popovers, operator popups, tooltips.
  --sidebars  one JSON line per sidebar panel: editor, category, panel, label, state
              ("whole", "not whole", "empty"), missing (the kinds the reader lacks).
  --by-touch  one JSON line per menu or popover measured by a person's route: what, by_touch
              ("native", "blender-drawn", "empty" or "no route"), proof (the taps); it wins over the
              audit probe's row for the same thing
  --layout    the layout check's findings of the last runs (the bench's `layout_run.json`):
              regions of Blender's own that showed in Touch, per test. `--only-tests` keeps the
              tests of one run (a file of names: that run's `pass` and `open` lines), since that file
              gathers every run.

A row: area (the editor), kind (menu, popover, popup, tooltip, region, panel), what, state and
proof. States: "native"; "content" (an editor's own canvas, allowed by rule); "blender-drawn";
"left out" (not shown in Touch until its kind is native); "not measured" (it did not open in the
probe's context); "nothing shown". The number to bring to zero is `open`: the rows that are
blender-drawn, left out or not measured.

Output: `ledger.json` (every row) and `ledger.md` (counts per area, then every open row)."""

import argparse
import collections
import json
import os

OPEN = ("blender-drawn", "opens empty", "left out", "not measured")
# The layout check names a region by its area type; the probe names an editor as a person does.
AREAS = {"SEQUENCE_EDITOR": "Sequencer", "DOPESHEET_EDITOR": "Dope Sheet", "FILE_BROWSER": "File Browser",
         "TEXT_EDITOR": "Text", "CONSOLE": "Console", "SPREADSHEET": "Spreadsheet", "INFO": "Info",
         "NODE_EDITOR": "Node editors", "IMAGE_EDITOR": "Image", "GRAPH_EDITOR": "Graph",
         "NLA_EDITOR": "NLA", "CLIP_EDITOR": "Clip", "OUTLINER": "Outliner", "VIEW_3D": "3D Object",
         "PROPERTIES": "Properties", "PREFERENCES": "Preferences", "popup": "Popups"}


def audit_rows(path):
    rows = []
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        kind = r.get("kind") or "?"
        if r.get("error"):
            state = "not measured"
        elif r.get("blender_drawn"):
            state = "blender-drawn"
        elif r.get("native") or any(s.startswith(("SK", "SH")) for s in r.get("sheets") or []):
            state = "native"
        elif any(s in ("UIWindow", "_UIAlertControllerView") or "Alert" in s
                 for s in r.get("sheets") or []):
            state = "native"
        else:
            state = "nothing shown"
        short = "menu" if kind.startswith("menu") else "popover" if "popover" in kind else \
            "tooltip" if "tooltip" in kind else "popup"
        # (A menu or popover that showed nothing did not open in the probe's context: its poll
        # failed. An operator popup that shows nothing runs at once, and a tooltip may not come.)
        if state == "nothing shown" and short in ("menu", "popover"):
            state = "not measured"
        rows.append({"area": r.get("editor") or "?", "kind": short, "what": r.get("what") or "?",
                     "state": state, "proof": "audit_probe (%s)" % kind,
                     "detail": (r.get("error") or "; ".join(r.get("trace") or []))[:200]})
    return rows


def sidebar_rows(path):
    states = {"whole": "native", "not whole": "left out", "empty": "nothing shown"}
    rows = []
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        missing = r.get("missing") or []
        rows.append({"area": r.get("editor") or "?", "kind": "panel",
                     "what": "%s > %s" % (r.get("category") or "?", r.get("label") or r.get("panel") or "?"),
                     "state": states.get(r.get("state"), r.get("state") or "?"),
                     "proof": "sidebar probe",
                     "detail": (missing if isinstance(missing, str) else ", ".join(map(str, missing)))[:200]})
    return rows


def layout_rows(path, only):
    found = collections.defaultdict(set)
    for test, findings in json.load(open(path)).items():
        if only is not None and test not in only:
            continue
        for kind, what in findings:
            if kind in ("blender-drawn", "content"):
                found[(kind, what)].add(test)
    rows = []
    for (kind, what), tests in sorted(found.items()):
        area = what.split("/")[0] if "/" in what else what.split(":")[0]
        area = AREAS.get(area, area)
        rows.append({"area": area, "kind": "region", "what": what, "state": kind,
                     "proof": "layout check, %d test(s)" % len(tests), "detail": sorted(tests)[0]})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", nargs="+", default=[])
    ap.add_argument("--sidebars", nargs="+", default=[])
    ap.add_argument("--by-touch", nargs="+", default=[])
    ap.add_argument("--layout")
    ap.add_argument("--only-tests")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []
    # (Several files: a later file's row for the same menu or popover replaces an earlier row
    # that was not measured, so a probe run with more contexts fills the first one's gaps.)
    seen = {}
    for path in a.audit:
        for r in audit_rows(path):
            key = (r["kind"], r["what"])
            old = seen.get(key)
            if old is not None and old["state"] == "not measured" and r["state"] != "not measured":
                rows[rows.index(old)] = r
                seen[key] = r
            elif old is not None and r["state"] == "not measured":
                continue
            else:
                rows.append(r)
                seen.setdefault(key, r)
    # (The same for sidebar panels, by editor and panel: a later file's measured row replaces an
    # earlier one that was not measured.)
    seen = {}
    for path in a.sidebars:
        if not os.path.exists(path):
            continue
        for r in sidebar_rows(path):
            key = (r["area"], r["what"])
            old = seen.get(key)
            if old is not None and old["state"] == "not measured" and r["state"] != "not measured":
                rows[rows.index(old)] = r
                seen[key] = r
            elif old is not None and old["state"] == "not measured":
                continue
            else:
                rows.append(r)
                seen.setdefault(key, r)
    # (A row measured by touch wins over the audit probe's row for the same menu or popover: the
    # probe opens a panel by `wm.call_panel`, a route no person takes, so it can report
    # Blender-drawn where every touch route is native. "no route" = nothing a person can tap
    # opens it; that is not open work.)
    for path in a.by_touch:
        if not os.path.exists(path):
            continue
        for line in open(path):
            line = line.strip()
            if not line:
                continue
            t = json.loads(line)
            # ("empty" = a native popover or menu opens with nothing in it: a fault of its own.)
            state = {"native": "native", "blender-drawn": "blender-drawn",
                     "no route": "no route", "empty": "opens empty"}.get(t.get("by_touch"))
            if state is None:
                continue
            hit = [r for r in rows if r["what"] == t.get("what") and r["proof"].startswith("audit_probe")]
            if not hit:
                kind = t.get("kind") or "?"
                hit = [{"area": t.get("editor") or "?", "what": t.get("what") or "?",
                        "kind": "menu" if kind.startswith("menu") else "popover"}]
                rows += hit
            for r in hit:
                r["state"] = state
                r["proof"] = "by touch"
                r["detail"] = str(t.get("proof") or "")[:200]
    if a.layout:
        only = None
        if a.only_tests:
            only = set(l.split()[0] for l in open(a.only_tests) if l.strip())
        rows += layout_rows(a.layout, only)
    os.makedirs(a.out, exist_ok=True)
    json.dump(rows, open(os.path.join(a.out, "ledger.json"), "w"), indent=1, ensure_ascii=False)
    per = collections.defaultdict(collections.Counter)
    for r in rows:
        per[r["area"]][r["state"]] += 1
    total = collections.Counter(r["state"] for r in rows)
    n_open = sum(total[s] for s in OPEN)
    out = ["# -=S=- ledger", "", "Rows: %d. **Open: %d** (%s)." % (
        len(rows), n_open, ", ".join("%s %d" % (s, total[s]) for s in OPEN)), "",
        "| Area | native | content | blender-drawn | left out | not measured | nothing shown |",
        "|---|---|---|---|---|---|---|"]
    cols = ("native", "content", "blender-drawn", "left out", "not measured", "nothing shown")
    for area in sorted(per):
        out.append("| %s | %s |" % (area, " | ".join(str(per[area][c] or "") for c in cols)))
    out += ["", "## Open rows", "", "| Area | Kind | What | State | Proof | Detail |", "|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (OPEN.index(r["state"]) if r["state"] in OPEN else 9, r["area"], r["what"])):
        if r["state"] in OPEN:
            out.append("| %s | %s | %s | %s | %s | %s |" % (
                r["area"], r["kind"], r["what"], r["state"], r["proof"], r["detail"].replace("|", "/")))
    open(os.path.join(a.out, "ledger.md"), "w").write("\n".join(out) + "\n")
    print("ledger: %d rows, %d open (%s) -> %s" % (
        len(rows), n_open, ", ".join("%s %d" % (s, total[s]) for s in OPEN), a.out))


if __name__ == "__main__":
    main()
