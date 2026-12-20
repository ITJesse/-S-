# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Blender's own count of controls in a panel or menu, for the audit probe (-=S=-, editors, 12-16).

A native popover can open with fewer controls than Blender's panel has (12-16: the Asset Browser's
Filter popover opened native with one control of nine), and "native, rows > 0" does not say so.
`COUNT` is Python run inside Blender, in the editor's own context: it runs the panel's or menu's
own `draw` against a layout that draws nothing and counts the calls that make a control.

What counts as one control: `prop`, `operator`, `menu`, `popover`, `prop_menu_enum`,
`operator_menu_enum`, `prop_search`, `prop_tabs_enum`, `prop_with_popover`, `prop_with_menu`,
`operator_menu_hold`, `menu_contents`, and every `template_*` except `template_header`; `props_enum`
and `operator_enum` count their enum's items. Not counted: `label`, `separator`,
`separator_spacer`, `prop_decorator` (the animation dot), and the layouts themselves (`row`,
`column`, `box`, `split`, `grid_flow`, `panel`, ...). A panel's child panels (`bl_parent_id`) whose
poll passes are counted with it, as a popover shows them, and so is the body of every part that
starts closed (`layout.panel(..., default_closed=True)`, a child panel closed by default): the
count is what a person can reach in Blender, not what Blender's block holds when it opens. (So it
does not share the blind side of a count read from Blender's block, where a closed part has no
rows; 12-16.) A draw written in C has no Python
`draw` and is not counted (`None`, with why).

A native row and a Blender call are not always one to one (an expanded enum is one call and
several buttons; a native row may fold two props), so the probe calls a row "short" only when the
native controls are fewer than Blender's count: a difference the other way says nothing."""

COUNT = r'''
import bpy, types

_LEAF = {"prop", "operator", "menu", "popover", "prop_menu_enum", "operator_menu_enum",
         "prop_search", "prop_tabs_enum", "prop_with_popover", "prop_with_menu",
         "operator_menu_hold", "menu_contents"}
_SKIP = {"label", "separator", "separator_spacer", "prop_decorator", "template_header",
         "context_pointer_set", "context_string_set", "operator_context"}


class _Props:
    def __setattr__(self, name, value):
        pass

    def __getattr__(self, name):
        # (The node add menus ask `hasattr(props, "use_transform")` and then read a class
        # attribute only some of them have: the stand-in has no such property.)
        if name == "use_transform":
            raise AttributeError(name)
        return _Props()

    def __call__(self, *a, **k):
        return _Props()

    def __setitem__(self, key, value):
        pass

    def __getitem__(self, key):
        return _Props()

    def add(self, *a, **k):
        return _Props()

    def _same(self, *a, **k):
        return _Props()

    __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = _same
    __rtruediv__ = __floordiv__ = __rfloordiv__ = __mod__ = __neg__ = _same


class _Layout:
    def __init__(self, count):
        object.__setattr__(self, "_count", count)

    def __setattr__(self, name, value):
        pass

    def __bool__(self):
        return True

    def __iter__(self):
        return iter((self, self))

    def __getattr__(self, name):
        count = self._count
        if name in _SKIP:
            return lambda *a, **k: None
        if name in _LEAF or name.startswith("template_"):
            def leaf(*a, **k):
                count[0] += 1
                return _Props()
            return leaf
        if name in ("props_enum", "operator_enum"):
            def many(data, prop=None, *a, **k):
                try:
                    if name == "props_enum":
                        count[0] += len(data.bl_rna.properties[prop].enum_items)
                    else:
                        op = getattr(getattr(bpy.ops, data.split(".")[0]), data.split(".")[1])
                        count[0] += len(op.get_rna_type().properties[prop].enum_items)
                except Exception:
                    count[0] += 1
            return many
        if name in ("panel", "panel_prop"):
            return lambda *a, **k: (self, self)
        if name in ("enabled", "active", "alert", "use_property_split", "use_property_decorate",
                    "direction", "alignment", "scale_x", "scale_y", "ui_units_x", "ui_units_y",
                    "emboss", "active_default", "activate_init"):
            return 0
        return lambda *a, **k: self


class _Self:
    def __init__(self, cls, layout):
        object.__setattr__(self, "_cls", cls)
        object.__setattr__(self, "layout", layout)

    def __setattr__(self, name, value):
        object.__setattr__(self, name, value)

    def __getattr__(self, name):
        raw = None
        for k in self._cls.__mro__:
            if name in k.__dict__:
                raw = k.__dict__[name]
                break
        if isinstance(raw, types.FunctionType):
            return types.MethodType(raw, self)
        if name == "bl_idname" and not isinstance(raw, str):
            # (A menu registered without one goes by its class name.)
            return self._cls.__name__
        return getattr(self._cls, name)


def _draw_count(cls, context, count):
    fn = None
    for k in cls.__mro__:
        if "draw" in k.__dict__:
            fn = k.__dict__["draw"]
            break
    if not isinstance(fn, types.FunctionType):
        raise TypeError("drawn in C")
    fn(_Self(cls, _Layout(count)), context)


def blender_rows(name, context):
    cls = getattr(bpy.types, name, None)
    if cls is None:
        return None, "no such type"
    count = [0]
    try:
        _draw_count(cls, context, count)
        if issubclass(cls, bpy.types.Panel):
            done, todo = {name}, [name]
            while todo:
                parent = todo.pop()
                for n in dir(bpy.types):
                    c = getattr(bpy.types, n, None)
                    if (n not in done and isinstance(c, type) and issubclass(c, bpy.types.Panel)
                            and getattr(c, "bl_parent_id", "") == parent):
                        done.add(n)
                        poll = getattr(c, "poll", None)
                        if poll is None or poll(context):
                            _draw_count(c, context, count)
                            todo.append(n)
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, str(e)[:80])
    return count[0], None
'''
