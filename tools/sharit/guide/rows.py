"""-=S=- guide: every row of the icon map.

The tool column, top row and mode row come from icon_rows.json (the 12-09 icon key, kept up to
date by hand). The pies are read from the app's own source each time, so they never go stale:
their default palettes (`pie_*_default_config`, `pie_layout_palettes`) and the picture rule
(`pie_symbol`: an entry's own symbol, else the longest keyword of the table found in its name,
else a brush or a circle), all in intern/ghost/intern/GHOST_NativeUIIOS.mm.
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, '../../../intern/ghost/intern/GHOST_NativeUIIOS.mm'))

# The pies the guide shows: (title, the function that makes its palettes).
PIES = [
    ('Sculpt pie', 'pie_layout_palettes'),
    ('Modeling pie', 'pie_model_default_config'),
    ('Grease Pencil Draw pie', 'pie_gpencil_draw_default_config'),
    ('Grease Pencil Sculpt pie', 'pie_gpencil_sculpt_default_config'),
    ('Grease Pencil Weight Paint pie', 'pie_gpencil_weight_default_config'),
    ('Grease Pencil Vertex Paint pie', 'pie_gpencil_vertex_default_config'),
    ('Grease Pencil Edit pie', 'pie_gpencil_edit_default_config'),
]


def _function_body(src, name):
    m = re.search(r'\n[^\n]*\b' + re.escape(name) + r'\([^)]*\)\s*\n\{', src)
    if not m:
        raise SystemExit(f'rows.py: {name} not found in {SRC}')
    i = m.end() - 1
    depth = 0
    for j in range(i, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    raise SystemExit(f'rows.py: {name} has no end')


def _strip_comments(s):
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    return re.sub(r'//[^\n]*', '', s)


def _split_top(s):
    """Splits s (the inside of an @[ ... ] list) at its top-level commas."""
    parts, depth, cur, in_str = [], 0, [], False
    for k, ch in enumerate(s):
        if ch == '"' and (k == 0 or s[k - 1] != '\\'):
            in_str = not in_str
        if not in_str:
            if ch in '([{':
                depth += 1
            elif ch in ')]}':
                depth -= 1
            elif ch == ',' and depth == 0:
                parts.append(''.join(cur)); cur = []
                continue
        cur.append(ch)
    if ''.join(cur).strip():
        parts.append(''.join(cur))
    return [p.strip() for p in parts if p.strip()]


def _inside(s, start):
    """The text between the bracket at s[start] and its partner."""
    depth = 0
    for j in range(start, len(s)):
        if s[j] in '([':
            depth += 1
        elif s[j] in ')]':
            depth -= 1
            if depth == 0:
                return s[start + 1:j]
    raise SystemExit('rows.py: unbalanced brackets')


def _entries(slot):
    """The entries of one slot: [(name, own symbol or None, kind)]."""
    m = re.match(r'pie_brush_slot\(\s*@\[', slot)
    if m:
        names = re.findall(r'@"([^"]*)"', _inside(slot, slot.index('[')))
        return [(n.strip(), None, 'brush') for n in names]
    inner = _inside(slot, slot.index('['))
    out = []
    for e in _split_top(inner):
        k = re.match(r'(pie_\w+)\(', e).group(1)
        strs = re.findall(r'@"([^"]*)"', e)
        if k == 'pie_brush':
            out.append((strs[0], None, 'brush'))
        elif k == 'pie_tool':
            out.append((strs[0], None, 'tool'))
        elif k == 'pie_op':
            out.append((strs[0], None, 'op'))
        elif k == 'pie_gp_brush':
            out.append((strs[0], strs[1], 'brush'))
        elif k == 'pie_gp_tool':
            out.append((strs[0], strs[2], 'tool'))
        else:
            raise SystemExit(f'rows.py: unknown pie entry {k}')
    return out


def _palettes(body):
    body = _strip_comments(body)
    out = []
    for m in re.finditer(r'pie_palette\(@"([^"]+)",\s*@\[', body):
        slots = _split_top(_inside(body, m.end() - 1))
        out.append((m.group(1), [_entries(s) for s in slots]))
    return out


def _symbol_table(src):
    body = _strip_comments(_function_body(src, 'pie_symbol'))
    table = body[:body.index('];')]
    return re.findall(r'@\[\s*@"([^"]+)",\s*@"([^"]+)"\s*\]', table)


def _pie_symbol(table, name, own, kind):
    if own:
        return own
    low = name.lower()
    best = None
    for word, sym in table:
        if word in low and (best is None or len(word) > len(best[0])):
            best = (word, sym)
    if best:
        return best[1]
    return 'paintbrush.pointed' if kind == 'brush' else 'circle'


def pie_rows():
    src = open(SRC).read()
    table = _symbol_table(src)
    rows = []
    for title, fn in PIES:
        for palette, slots in _palettes(_function_body(src, fn)):
            for slot in slots:
                for i, (name, own, kind) in enumerate(slot):
                    sym = _pie_symbol(table, name, own, kind)
                    image = (f'SVG sharit_{sym[4:]}.svg' if sym.startswith('app:')
                             else f'SF Symbol {sym}')
                    rows.append(dict(sheet='pies', group=f'{title}: {palette} palette',
                                     tool=name + (' (alternate)' if i else ''), image=image,
                                     src='intern/ghost/intern/GHOST_NativeUIIOS.mm ' + fn))
    return rows


def all_rows():
    rows = [r for r in json.load(open(os.path.join(HERE, 'icon_rows.json')))
            if ' pie: ' not in r['group']]
    return rows + pie_rows()


if __name__ == '__main__':
    rs = pie_rows()
    print(len(rs), 'pie rows')
    for r in rs[:6]:
        print(r['group'], '|', r['tool'], '|', r['image'])
