# 5. Keyboard, mouse and trackpad

## A hardware keyboard

Connect any keyboard (Magic Keyboard, Smart Keyboard, a Bluetooth or USB keyboard) and **Blender's own shortcuts work**, in the Touch and Desktop styles and in every editor. -=S=- passes every key to Blender's keymap unchanged; it adds and removes no shortcuts of its own. *(beta 1.03)*

| What | How it works in -=S=- |
|---|---|
| **Command** | Works as on a Mac: every Ctrl shortcut also works with Command (Cmd-Z, Cmd-Shift-Z, Cmd-S, Cmd-C...). Ctrl works too. Blender makes no Command version of Ctrl-H, Ctrl-M, Ctrl-Space, Ctrl-W, Ctrl-\`, Ctrl-period and Ctrl-Tab |
| **Option** | Is Alt |
| **Number pad** | Works (0 to 9, period, Enter, + − * /). No number pad? Turn on **Emulate Numpad** in Preferences > Input > Keyboard (the number row then works as a number pad, and 1, 2, 3 no longer switch select modes in Edit Mode) |
| **F-keys** | F1 to F23 |
| **Key repeat** | Held keys repeat after 0.5 s, every 0.08 s (iPadOS's own repeat settings can't be read) |
| **Which editor gets the key** | The one under your last touch, Pencil hover or pointer |
| **Native controls** | In Touch, a shortcut opens the native control a tap would: Shift-A the native Add menu, Z the shading pie, F3 the native search. Esc closes it |
| **Text fields, menus, sheets** | While one is open, it keeps the keys |
| **Number fields** | With a keyboard attached, a tap opens a text field instead of the number pad |
| **The puck** | <mark>Stays on screen with a keyboard attached since beta 1.05 (in 1.04 a keyboard hid it)</mark> |
| **Keyboard layouts** | Letters follow your layout (a German Z is Z); digits by position |
| **Shift or Ctrl with a Pencil squeeze** | <mark>Hold the keyboard's Shift and squeeze the Apple Pencil Pro for Blender's middle button, or Ctrl for its right button (see [chapter 4](04-pencil-and-controller.md)) (1.05)</mark> |
| **Changing shortcuts** | Preferences > Keymap is hidden in Touch. Switch to the Desktop style to edit keys there |

> **No Esc key?** The Magic Keyboard for iPad has none. In iPadOS Settings > General > Keyboard > Hardware Keyboard > Modifier Keys, map Caps Lock (or Globe) to Escape. Also: the bar's Cancel button and a two-finger tap cancel a running tool.

### Shortcuts iPadOS keeps for itself

iPadOS takes these before any app sees them. Use the Blender alternative.

| Keys | iPadOS does | In -=S=- use |
|---|---|---|
| Cmd-Tab | App switcher | **Ctrl-Tab** for the mode pie |
| Cmd-Space | Spotlight | **Ctrl-Space** to maximize an area (or a four-finger tap) |
| Ctrl-Space, Globe | Next input language (only with several keyboards installed) | A four-finger tap for Focus Mode |
| Cmd-H | Home Screen | **Ctrl-H** to hide |
| Cmd-Shift-3, Cmd-Shift-4 | Screenshot | |
| Globe + A, C, N, Q, H, arrows | Dock, Control Center, notifications, Quick Note, Home, window tiling | |

### The most-used shortcuts

All of these are Blender's own and work unchanged. Where Ctrl is shown, Command works too (except the keys listed above).

#### Everywhere

| Keys | Does |
|---|---|
| <kbd>Ctrl Z</kbd> / <kbd>Shift Ctrl Z</kbd> | Undo / redo |
| <kbd>Ctrl S</kbd>, <kbd>Ctrl O</kbd>, <kbd>Ctrl N</kbd> | Save, open, new (native sheets in Touch) |
| <kbd>F3</kbd> | Menu search |
| <kbd>F2</kbd> | <mark>Rename the active item (a native sheet in Touch, 1.05)</mark> |
| <kbd>F9</kbd> | Adjust Last Operation |
| <kbd>Ctrl Space</kbd> | Maximize the area |
| <kbd>Space</kbd> | Play / stop |
| <kbd>N</kbd> / <kbd>T</kbd> | Sidebar / toolbar |
| <kbd>Q</kbd> | Quick Favorites |
| <kbd>Tab</kbd> / <kbd>Ctrl Tab</kbd> | Edit Mode / the mode pie |

#### 3D view

| Keys | Does |
|---|---|
| <kbd>Numpad 1</kbd> <kbd>3</kbd> <kbd>7</kbd> | Front, right, top view (with Ctrl: back, left, bottom) |
| <kbd>Numpad 0</kbd> | Camera view |
| <kbd>Numpad 5</kbd> | Perspective / orthographic |
| <kbd>Numpad 2</kbd> <kbd>4</kbd> <kbd>6</kbd> <kbd>8</kbd> | Orbit in steps (with Ctrl: pan) |
| <kbd>Numpad +</kbd> / <kbd>Numpad −</kbd> | Zoom in / out |
| <kbd>Numpad .</kbd> | View selected |
| <kbd>Numpad /</kbd> | Local view |
| <kbd>Home</kbd> | View all |
| <kbd>Shift C</kbd> | Reset the 3D cursor and view all |
| <kbd>Z</kbd> / <kbd>Alt Z</kbd> | Shading pie / X-ray |
| <kbd>\`</kbd> | View pie |
| <kbd>.</kbd> / <kbd>,</kbd> / <kbd>Shift S</kbd> | Pivot, orientation and snap pies |

#### Object Mode

| Keys | Does |
|---|---|
| <kbd>G</kbd> <kbd>R</kbd> <kbd>S</kbd>, then <kbd>X</kbd> <kbd>Y</kbd> <kbd>Z</kbd>, a number, <kbd>Return</kbd> | Move, rotate, scale, along an axis, by an exact amount |
| <kbd>Shift A</kbd> | Add menu |
| <kbd>X</kbd> / <kbd>Delete</kbd> | Delete |
| <kbd>Shift D</kbd> / <kbd>Alt D</kbd> | Duplicate / linked duplicate |
| <kbd>Ctrl A</kbd> | Apply |
| <kbd>Ctrl P</kbd> / <kbd>Alt P</kbd> | Parent / clear parent |
| <kbd>Ctrl J</kbd> | Join |
| <kbd>M</kbd> | Move to collection |
| <kbd>H</kbd> / <kbd>Alt H</kbd> / <kbd>Shift H</kbd> | Hide / show / hide the rest |
| <kbd>A</kbd> / <kbd>Alt A</kbd> / <kbd>Ctrl I</kbd> | Select all / none / invert |
| <kbd>I</kbd> / <kbd>Alt I</kbd> | Insert / delete keyframe |

#### Edit Mode (mesh)

| Keys | Does |
|---|---|
| <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> | Vertex, edge, face select |
| <kbd>E</kbd> | Extrude |
| <kbd>I</kbd> | Inset |
| <kbd>Ctrl B</kbd> | Bevel |
| <kbd>Ctrl R</kbd> | Loop cut |
| <kbd>K</kbd> | Knife |
| <kbd>M</kbd> | Merge |
| <kbd>P</kbd> | Separate |
| <kbd>V</kbd> | Rip |
| <kbd>F</kbd> / <kbd>J</kbd> | Fill / connect vertices |
| <kbd>L</kbd> / <kbd>Ctrl L</kbd> | Select linked (under the cursor / all) |
| <kbd>Alt</kbd> + tap | Loop select |
| <kbd>G</kbd> <kbd>G</kbd> | Edge or vertex slide |
| <kbd>Shift N</kbd> / <kbd>Alt S</kbd> | Recalculate normals / shrink-fatten |

#### Sculpt Mode

| Keys | Does |
|---|---|
| <kbd>F</kbd> / <kbd>Shift F</kbd> | Brush size / strength (radial control) |
| <kbd>[</kbd> / <kbd>]</kbd> | Brush smaller / larger |
| <kbd>V</kbd> <kbd>S</kbd> <kbd>P</kbd> <kbd>I</kbd> <kbd>G</kbd> <kbd>C</kbd> <kbd>K</kbd> <kbd>M</kbd> | Draw, Smooth, Pinch, Inflate, Grab, Clay Strips, Snake Hook, Mask brushes |
| <kbd>Ctrl</kbd> / <kbd>Shift</kbd> / <kbd>Alt</kbd> + stroke | Invert / smooth / mask |
| <kbd>A</kbd> / <kbd>Alt A</kbd> / <kbd>Alt W</kbd> | Mask, auto-masking and face set pies |
| <kbd>B</kbd> | Box mask |
| <kbd>Alt M</kbd> / <kbd>Ctrl I</kbd> | Clear / invert the mask |
| <kbd>H</kbd> / <kbd>Shift H</kbd> / <kbd>Alt H</kbd> | Face set visibility |
| <kbd>R</kbd> / <kbd>Ctrl R</kbd> | Voxel size / voxel remesh |
| <kbd>Alt 1</kbd> / <kbd>Alt 2</kbd> | Multiresolution level down / up |

#### Grease Pencil Draw Mode

| Keys | Does |
|---|---|
| <kbd>[</kbd> / <kbd>]</kbd> | Brush size |
| <kbd>Ctrl</kbd> / <kbd>Shift</kbd> + stroke | Erase / smooth |
| <kbd>X</kbd> / <kbd>Shift X</kbd> | Swap colors / sample a color |
| <kbd>U</kbd> / <kbd>Y</kbd> | Material / layer menus |
| <kbd>I</kbd> / <kbd>Shift I</kbd> / <kbd>Alt I</kbd> | Insert keyframe / blank frame / delete frame |
| <kbd>B</kbd> | Box erase |
| <kbd>Ctrl E</kbd> / <kbd>Shift Ctrl E</kbd> | Interpolate / interpolate sequence |

#### Pose Mode

| Keys | Does |
|---|---|
| <kbd>G</kbd> <kbd>R</kbd> <kbd>S</kbd> | Move, rotate, scale bones |
| <kbd>Alt G</kbd> <kbd>Alt R</kbd> <kbd>Alt S</kbd> | Clear location, rotation, scale |
| <kbd>Ctrl C</kbd> / <kbd>Ctrl V</kbd> / <kbd>Shift Ctrl V</kbd> | Copy / paste / paste flipped pose |
| <kbd>M</kbd> | Bone collections |

#### Node editors

| Keys | Does |
|---|---|
| <kbd>Shift A</kbd> | Add a node (a long press on empty canvas opens the Add sheet too) |
| <kbd>Ctrl G</kbd> / <kbd>Tab</kbd> / <kbd>Ctrl Alt G</kbd> | Make group / enter or leave / ungroup |
| <kbd>J</kbd> / <kbd>Ctrl J</kbd> | Make links / join in a frame |
| <kbd>M</kbd> | Mute |
| <kbd>H</kbd> / <kbd>Ctrl H</kbd> | Collapse / hide unused sockets |
| <kbd>Ctrl X</kbd> | Dissolve, keeping links |
| <kbd>Shift S</kbd> | Swap node |
| <kbd>Home</kbd> | View all |

#### Timeline, Dope Sheet and Graph Editor

| Keys | Does |
|---|---|
| <kbd>Space</kbd> | Play / stop |
| <kbd>←</kbd> / <kbd>→</kbd> | Previous / next frame |
| <kbd>Shift ←</kbd> / <kbd>Shift →</kbd> | First / last frame |
| <kbd>↑</kbd> / <kbd>↓</kbd> | Next / previous keyframe |
| <kbd>I</kbd> | Insert keyframe |
| <kbd>M</kbd> | Add a marker |
| <kbd>T</kbd> / <kbd>V</kbd> | Interpolation / handle type (Graph Editor) |
| <kbd>G</kbd> <kbd>S</kbd> <kbd>Ctrl C</kbd> <kbd>Ctrl V</kbd> | Move, scale, copy, paste keys |

## Mouse and trackpad

**Today a mouse or trackpad click works as a finger tap**, and a click-drag as a one-finger drag. *(beta 1.03)*

| Pointer | What it does now |
|---|---|
| Move | Blender's cursor follows; buttons light up; native controls show iPadOS's pointer effects |
| **Left click** | A finger tap: select, press, open |
| Left click-drag, 3D view, **Touch mode** | The active tool's drag: box select, move, a sculpt stroke (no pressure) |
| Left click-drag, 3D view, **Pencil mode or Desktop** | Orbits |
| Left click-drag on panels, lists and 2D editors | The control under the pointer takes it (a slider, a number field), else it pans or scrolls |
| Click and hold (about 0.45 s) | The context menu |
| **Right click** (secondary click, two-finger trackpad click) | **Not passed on yet** (after 1.05): it arrives as a left click. Ctrl-click is Ctrl plus a left click (Blender's meaning, such as shortest-path select) |
| **Middle click** | **Not passed on**: iPadOS gives apps no middle button in this mode |
| **Scroll wheel**, two-finger trackpad scroll | **Not passed on yet** to Blender's own editors; native panels, lists and menus scroll |
| Trackpad pinch | Should zoom, as a two-finger pinch does (not yet confirmed on a device) |
| Trackpad rotate | Nothing |

> Full mouse support comes after beta 1.05: right and middle buttons, the scroll wheel and two-finger scrolling, then a native Keymap section in Preferences.

### Instead of right click, middle click and the wheel

| You want | Do this now |
|---|---|
| **Right click** (context menu) | Click and hold about half a second. Or, with the Pencil, hover over a menu row and squeeze. In Desktop, double tap the Pencil's side |
| **Right click** with the Apple Pencil Pro | <mark>Hold Ctrl (keyboard, puck or controller) and squeeze: Blender's right button where the tip hovers, in every style (1.05)</mark> |
| **Middle click or middle-drag** with the Apple Pencil Pro | <mark>Hold Shift and squeeze; keep squeezing and move the hovering tip for a middle drag (orbit, pan). A quick squeeze is a middle click (1.05)</mark> |
| **Middle-drag to orbit** | Pencil mode or Desktop: a plain click-drag orbits. Touch mode: the puck's stick or a controller's stick, the navigation gizmo (Gizmos popover), or the number pad's 2, 4, 6, 8 and the view pie (<kbd>\`</kbd>) |
| **Shift + middle-drag to pan** | Two fingers on the glass, or <kbd>Ctrl</kbd> + number pad 2, 4, 6, 8 |
| **Wheel to zoom** | Pinch on the glass or the trackpad, number pad <kbd>+</kbd> / <kbd>−</kbd>; <kbd>Home</kbd> or number pad <kbd>.</kbd> to frame; a controller's Options/Minus frames |
| **Right click to cancel a tool** | <kbd>Esc</kbd>, the bar's Cancel, or a two-finger tap |
| **Left click to confirm a tool** | <kbd>Return</kbd>, the bar's Confirm, a squeeze, or L3 / a tap on the puck's stick |
| **Scroll a Blender-drawn list** | Click-drag it, or drag with a finger |

**Emulate 3 Button Mouse** (Preferences > Input > Mouse) is available. In Touch mode it should make Option-drag orbit, Shift-Option-drag pan and Ctrl-Option-drag zoom, like a middle button. It is untested on the iPad, and it stops Alt-click loop select from working.
