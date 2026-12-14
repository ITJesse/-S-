# 1. What is different from Blender

Everything -=S=- (said "S") changes compared with stock desktop Blender 5.3, from the first straight port (2026-11-14) to today: the Metal and Apple silicon work, the native Liquid Glass interface, input, editors, files and what is not on the iPad yet. Each item says which beta brought it; **1.05** marks what is done for the next beta and not released yet.

**How to read the release tags**

| Tag | Meaning |
|---|---|
| **beta 1** | The first public sideload release (2026-12-05) and everything before it |
| **1.01** | Beta 1.01, the first TestFlight build (2026-12-07) |
| **1.02** | Beta 1.02, TestFlight build 4 (2026-12-08): add-ons |
| **1.03** | Beta 1.03, TestFlight build 5 (2026-12-09) |
| **1.04** | Beta 1.04, build 6 (2026-12-11): the current public release |
| **1.05** | Beta 1.05, the next release: done and in testing, not released yet. Its source is published with the release |
| **in progress** | Being built, not done yet |
| **inherited** | From Blender's own experimental iOS branch (2025), which -=S=- is built on |

A "?" after a tag means the tag was worked out from commit dates and is not stated in the release
notes.

## Platform and build

1. **Blender 5.3 running natively on the iPad.** Blender's code, data and features run as an iPadOS app. It is built on Blender's own experimental iOS branch (made with Apple), moved from Blender 5.1.2 to 5.3.0. *(beta 1)*
2. **Same `.blend` files both ways.** The file format and data are Blender's own, so a file saved on the iPad opens in Blender on a computer and the other way round. -=S=-'s interface leaves the file's own layout alone. *(beta 1)*
3. **Ways to install.** A sideloadable `.ipa` for AltStore, SideStore or Sideloadly (iPads with M1 or newer, and A14, A15 and A16 iPads, on iPadOS 17 or later), building from source, or TestFlight (M1 or newer, or the iPad mini with A17 Pro). **TestFlight is down for now:** sideload or build from source until it is back. Since 1.04 the `.ipa` installs with AltStore and SideStore again. *(sideload: beta 1; TestFlight: 1.01; AltStore and SideStore fix: 1.04)*
4. **Distributed outside the App Store on purpose.** Sideloading and TestFlight let add-ons stay whole, which App Store rules would limit. *(beta 1)*
5. **Source and build guide in public.** The source, an install guide, a build guide and the prebuilt iOS libraries (`lib-ios_arm64.tar.xz`) come with each release. *(beta 1)*
6. **Its own name and mark.** Blender's name and logo, which are Blender Foundation trademarks, are replaced by the S mark in the app menu, About, the window title and the splash. About carries the GPL notices and says -=S=- is not affiliated with the Blender Foundation. "Donate to Blender" is removed. *(beta 1)*
7. **The name is the S mark; as text it is `-=S=-`.** The Home Screen shows -=S=- and VoiceOver says "S". *(1.01)*
8. **The new S mark.** The app icon, the splash and the app menu show the rounded S in solid yellow (#FFB02B). The app icon is a Liquid Glass icon with a dark background. *(1.03)*
9. **The app menu (the S menu).** Holds only -=S=-'s own items: About and Splash Screen (each opens what it names), and "-=S=- Website". *(1.01)*
10. **Bug reports go to -=S=-'s GitHub issues,** not Blender's tracker. Help, About and the splash link to -=S=-'s pages. *(beta 1)*
11. **Recovery when iPadOS closes the app.** Leaving the app with unsaved changes writes a recovery copy; the next launch asks "Recover Unsaved Work?" (Recover, Not Now, Delete Copy), and File > Recover opens it again. *(beta 1)*
12. **Preferences saved when you leave the app.** iPadOS never quits an app the desktop way, so preferences are saved as the app goes to the background. *(beta 1)*
13. **Hang and crash logs you can send.** `hang_backtrace.log` and `hang_threads.log` appear in Files > On My iPad > -=S=- when the app hangs, for bug reports. *(1.03)*
14. **Buy Me Coffee.** A last section in Preferences links to the maker's support page; an Apple Pay tip sheet is built in but switched off in the shipped app. *(1.01)*
15. **No development back doors in the shipped app.** Test-bench code, development switches and the "run any dropped script" folder are compiled out of the iPad app. *(1.01)*
16. **Inherited iPad basics.** ProMotion (120 Hz), HDR/EDR display output, an auto-hiding Home indicator, iPadOS edge-swipe gestures and iPad Simulator builds come from Blender's iOS branch. *(inherited)*

## Metal, GPU and Apple silicon performance

17. **Metal only.** Drawing, the viewport, sculpting and Cycles all run on the iPad's GPU through Metal; Blender's OpenGL and Vulkan backends are not in the app. *(beta 1)*
18. **Cycles on the iPad GPU.** Cycles renders with its Metal kernels. *(beta 1)*
19. **Cycles kernels warm up in the background.** The first Cycles render after an install used to wait about 3 minutes for kernel compiling; -=S=- now compiles them quietly a few seconds after launch. *(beta 1)*
20. **GPU sculpting kernels compiled ahead.** After an install or update, the first symmetry switch, hover or dab no longer freezes for seconds: the sculpting kernels compile in the background a second after the first frame, and Blender's CPU path does the work until they are ready. *(1.04)*
21. **No pause at the first subdivide.** OpenSubdiv's Metal evaluator, the brush cursor's and the sculpt frame's shaders compile in the background after the first frame. *(1.05)*
22. **Sculpt brushes run on the GPU.** Brushes and filters on dense meshes and on multiresolution run as Metal compute kernels, with Blender's CPU results kept as the reference and the CPU path as the fallback. *(beta 1)*
23. **Dense-mesh tools on the GPU.** Pose, Sharpen, Enhance Details, Draw Face Sets, Vector Displacement, Smooth Mask, the mesh filters, Expand and the voxel remesher. *(1.01)*
24. **More multires brushes on the GPU:** Erase Multires Displacement and Elastic Snake Hook. *(1.05)*
25. **One copy of the data.** The arrays being sculpted are shared between CPU and GPU in place (Apple silicon's unified memory), so the viewport draws them with no upload. *(beta 1)*
26. **Multiresolution works on 8x8 tiles.** Brushes, raycasts, normals, bounds and GPU uploads touch only the tiles a dab reaches; on level-10 models raycast cost fell from 42% to 1% of stroke time and Clay's 2 s freezes went away. *(beta 1)*
27. **Multires level changes on all cores and the GPU.** Entering Sculpt Mode and changing level on a level-10 model went from 638 ms to 91 ms; saving from 612 to 80 ms. *(beta 1)*
28. **120 fps orbit on level-10 multires.** The view counts touch gestures as navigating (no anti-aliasing restart per frame), draws dense multires one level coarser while moving and where quads are smaller than a pixel, and uses shared-vertex flat shading. *(beta 1)*
29. **Coarser sooner while moving.** While the view moves, a dense sculpt draws its coarser level (about a seventh of the triangles) from 1.8 px, and settles back to full detail. *(1.05)*
30. **Faster dense-mesh drawing.** Dense sculpt meshes draw in merged runs with exact back-face culling. *(beta 1)*
31. **Wasted full-screen passes skipped.** The wireframe depth copy and the selection-outline passes are skipped when they have nothing to draw. *(beta 1)*
32. **No torn frames on dense meshes** while Grab, Move and other brushes rewrite many parts of the mesh at once. *(1.01)*
33. **Built for Apple's chips.** Compiled with link-time and profile-guided optimisation for Apple silicon; native ARM square root; Blender's worker threads run at interactive priority so iPadOS keeps them on the performance cores. *(beta 1)*
34. **Fast launch.** Python's built-in scripts ship precompiled; launch to first frame is about 0.4 s. *(beta 1)*
35. **Battery-friendly idle.** The app drops to 30 Hz after a second of quiet, and since 1.01 stops drawing altogether when nothing is happening; any input wakes it at once. *(beta 1; full stop at idle: 1.01)*
36. **Thermal response.** When the iPad gets hot the frame rate drops from 120 to 60 fps, and to 30 fps when critical; drawing quality is unchanged. *(beta 1)*
37. **Memory warnings handled.** On an iPadOS memory warning spare GPU buffers and image textures are freed; a second warning within 30 s trims undo to the last 10 steps. *(beta 1)*
38. **More Pencil samples.** About 220 Pencil samples a second (coalesced touches), up from about 90; about 22 ms from Pencil to screen in steady strokes. *(beta 1)*
39. **Grease Pencil drawing keeps up.** A stroke no longer rebuilds the whole object, so drawing does not fall behind as a canvas fills (3,000 strokes: 217 ms down to 52 ms Pencil-to-screen). *(1.03)*
40. **Grease Pencil in Material Preview and Rendered** draws about 4 times faster while a file shows only strokes on a plain world (3,000 strokes). *(1.04)*
41. **Grease Pencil on heavy files.** The overlay draws in fewer passes, and a growing stroke updates its bounds without measuring every point again. *(1.05)*
42. **A Pencil stroke in Grease Pencil starts exactly where the tip touched down.** *(1.05)*
43. **Faster Grease Pencil ink, still switched off.** Live ink, a predicted tip up to the Pencil, a kept canvas and sooner presenting are in the source, all **off by default**; they are not features yet. *(1.05)*

## The interface styles

44. **Three interface styles.** Touch (default), Desktop, and a sculpting style in beta, switched in Preferences > Interface; each keeps its own preferences file. *(beta 1)*
45. **Touch is the default, and every launch starts in Touch.** *(Touch default: beta 1; every launch: 1.01)*
46. **Startup Interface.** Preferences > Interface > Startup Interface starts -=S=- in Touch or in Desktop, kept across launches and updates; the very first launch is Touch. A likely fix for a crash when switching to Desktop right after launch. *(1.04)*
47. **Desktop style.** Blender's own interface as on a computer, kept as a fallback, with touch fixes: larger hit areas, finger-friendly editor edges, no tooltips under a finger, and icons that lift under a hovering Pencil. *(beta 1)*
48. **Desktop's ≡ Menus button** for File, Edit, Render, Window and Help. *(1.01)*
49. **The sculpting style (beta).** A pared-down interface just for sculpting: every file opens in the Sculpting workspace and Sculpt Mode, with three glass toggles at the right for the Objects, Divide and Brush panels, and a Preferences gear at the top bar's far right. *(beta 1; Sculpting-only and gear: 1.01)*
50. **Layouts stay intact.** Touch shows a workspace its own way, but a file's own layout is kept for Desktop and for Blender on a computer. *(beta 1)*

## Native interface and Liquid Glass (Touch)

### The frame
51. **One main editor, a drawer and a dock.** The main editor fills the screen; a second editor sits in a drawer (up to two thirds of the screen, with Fill Screen); the Outliner and Properties open from a glass dock at the right. *(beta 1)*
52. **Workspaces arranged as Blender arranges them.** UV Editing and Texture Paint show their second editor beside the 3D view, Animation's below, and so on. *(beta 1)*
53. **Any editor in the drawer.** A control in the drawer's header switches between the workspace's editors, and Show in the Drawer puts any other Blender editor there. *(1.01)*
54. **No free splitting.** Touch does not split areas; a file saved with splits opens with its largest area as the main editor. *(beta 1)*
55. **No status bar.** What Blender's status bar says appears in capsules only while there is something to say. *(beta 1)*
56. **The top row.** The S menu; New, Open, Save, Import, Export; File, Edit, Render, Window and Help; the workspace button and file name; Scene, Render, Help and Preferences. *(beta 1)*
57. **Workspace button centered.** The workspace button is centered in the top row and the file name has its own room beside it. *(1.04)*
58. **Floating glass header groups.** The 3D view's header (mode, menus, orientation, pivot, snapping, proportional editing, visibility, gizmos, overlays, X-ray, shading) floats as glass groups over the view. *(beta 1)*
59. **One corner shape for all glass groups.** Every bar group takes the tool column's rounded-section corner instead of a capsule. *(1.04)*
60. **The view's text drawn natively.** The view's name, grid unit, mini axis and render border are drawn in -=S=-'s own frame. *(1.01)*
61. **The 3D view's side regions always overlap** the view in Touch, so an add-on's sidebar never opens under the dock. *(1.02)*

### Controls
62. **Native panels.** Properties, the Outliner, modifiers, menus, popovers, search, the color picker and the number pad are native iPadOS controls; Blender keeps the logic, undo and Adjust Last Operation. *(beta 1)*
63. **Apple's Settings rows.** A switch's name sits on the left with the switch on the right; long labels wrap or move above their control instead of being cut off. *(beta 1; wrapping: 1.02)*
64. **Full-size touch targets.** List footers and the brushes shelf use 44 pt touch areas; a header's text field is as tall as its neighbors and answers a full touch. *(1.02; header field: 1.04)*
65. **Native menus in Liquid Glass.** The hovered row is lit, submenus open beside it, and a submenu's arrow points the way it opens. *(beta 1; arrow: 1.03)*
66. **Pull-down menus open and keep your pick,** for example Grease Pencil's Stroke Placement and the Math node's operation (they showed nothing before). *(1.04)*
67. **Native Image Editor tools.** The Image Editor's tools (UV, Mask and Paint, with Brushes) are in the native tool column, in the main view and in the drawer, and its tool settings open natively; Blender's toolbar, tool header and brush shelf no longer show there. *(1.05)*
68. **Paint's Brush Settings and Brush Asset panels are native,** falloff curve included. *(1.05)*
69. **The sidebar's Active Tool panel is native in every editor.** *(1.05)*
70. **Fields show frames as plain numbers,** with a unit only where Blender shows one. *(1.05)*
71. **The data-block picker shows the Eyedropper only where Blender's eyedropper works.** *(1.05)*
72. **The number pad sits above the running tool's bar** again. *(1.05)*
73. **No crash on panels with parts that open and close** (some add-ons' panels) when -=S=- reads them natively. *(1.05)*
74. **Native pie menus.** *(beta 1)*
75. **Pies remember** the page last used in each pie. *(1.01)*
76. **Native search.** Operator, menu, enum and data-block searches are native lists; picture pickers are native grids. *(beta 1)*
77. **Native settings sheets** for an operator's dialog, with Cancel and the operator's own confirm name. *(beta 1)*
78. **Native confirmations and info sheets** (About as a text sheet with links). *(beta 1)*
79. **A native welcome sheet** in place of Blender's splash. *(beta 1)*
80. **A bar for every running tool.** While Move, Bevel, Loop Cut and others run, a bar shows the tool's options with Confirm and Cancel; a tap in the view never ends a tool by accident, and exact values can be typed on the number pad. *(beta 1)*
81. **Modifier cards.** Every mesh modifier can be added, set, applied and removed by touch; Delete sits at the end of a card's Options menu. *(beta 1)*
82. **The tool column folds into one Tools button** (a toolbox icon) and unfolds on a tap; it starts folded; the tool in use is lit. *(1.01)*
83. **The tool column glows where you scroll** instead of showing a scroll bar. *(1.03)*
84. **The tool column runs to the screen's bottom** when Undo and Redo are hidden. *(1.04)*
85. **Undo and Redo buttons** under the tool column, which move smoothly above a rising drawer. *(1.01)*
86. **Undo and Redo can be hidden** (Gizmos popover, under Puck); two- and three-finger taps still undo and redo. *(1.03)*
87. **Undo and Redo hidden by default** on a first start, turned on in the Gizmos popover. *(1.04)*
88. **The puck shows by default as its small dot** at the lower left (in 1.04 it started hidden); the Gizmos popover's Puck switch shows and hides it. *(1.05)*
89. **Header buttons: tap to toggle, hold for options.** Snap, Proportional Editing, Gizmos and Overlays. *(1.01)*
90. **Lists, not panels, in the header.** Transform Orientation and Pivot Point show a list with Blender's names and icons; Proportional Editing shows its falloff curves as a list. *(1.01)*
91. **Selectability & Visibility popover** with one row per object type: icon, name, a pointer for selectable and an eye for visible. *(1.03)*
92. **One look for what is lit.** The Tools button, the tool in use, a chosen tab, segment or list row, and the Radius and Strength bars use one quiet blue glass with yellow icon or text. *(1.03)*
93. **Dark glass over a light canvas.** The 2D Animation workspace keeps the dark glass over its light canvas, with its tools lit as in modeling. *(1.03)*
94. **Apple's More glyph** (the ellipsis) on every menu behind a button: Menus, editor menus, Mode Options, modifier and constraint menus, file tools. *(1.04)*
95. **Save's icon is a floppy disk** again, drawn in the style of the system symbols. *(1.04)*
96. **SF Symbols icons** in native controls, from a table that maps Blender's icons to Apple's symbols. *(beta 1)*
97. **Messages never block you.** Reports and errors show in a capsule that fades by itself and never takes a touch meant for your work. *(1.01)*
98. **A long report wraps** and is never cut off. *(1.04)*
99. **Adjust Last Operation capsule** stands beside Undo and Redo above an open drawer, not over them. *(1.02)*
100. **The 3D view's sidebar as a native glass panel** with Blender's tabs (Item, Tool, View, and add-on tabs after them); Transform's Dimensions and Median are set with Blender's own limits and one undo step. *(1.04)*
101. **Add-on sidebar tabs behind a More button** in that sidebar, listing add-on categories in Blender's order. *(1.04)*
102. **A clean start.** New files open without the navigation gizmo, the view's text, the 3D cursor or object origins; each can be turned on. *(1.01)*
103. **An empty Quick Menu** says "No Quick Favorites Yet" in a glass menu. *(1.01)*
104. **Menu Search** lives in the Edit menu (the Search button left the right column). *(1.01)*
105. **Native Preferences.** Preferences open as a native sheet; every section is native (File Paths, Themes, Lights, Navigation and the rest in 1.01; Asset Libraries, Add-ons and Get Extensions in 1.02). Preferences can open straight at a section. *(1.01 / 1.02 / 1.03)*
106. **Keymap section hidden in Touch.** Blender's own Preferences in the Desktop style still have it. *(beta 1 onward)*
107. **Extra windows as panels.** Preferences and other windows Blender opens show as a centered panel with Done inside the one iPad window. *(beta 1)*
108. **Pinch to scale** text and icons per editor type in native panels. *(beta 1)*

### The puck
109. **The puck.** A small floating control holding Shift, Ctrl and Alt for touch, plus the Quick Menu key (tap for Quick Favorites, hold for the mode pie). *(beta 1)*
110. **Laid out like a D-pad:** Shift top, Ctrl right, Alt bottom, Quick Menu left. *(1.01)*
111. **On-screen stick and L1/L2** above the expanded puck, working like a controller's; they light up as a real controller is pressed, which helps tutorials. *(1.01)*
112. **A tap on the puck's stick** is a stick click: it opens the mode's pie or confirms a running tool. *(1.04)*
113. **Starts as a small dot, can be dragged anywhere, can be hidden** with a Puck switch in the Gizmos popover. *(1.01)*
114. **A hardware keyboard no longer hides the puck.** *(1.05)*
115. **The axis puck.** While a move, rotate or scale runs, the on-screen stick becomes an axis puck: up is Z, right is Y, down is X, as Blender's X, Y and Z keys. Its left button frames the selection without moving it, and a tap on its center confirms. *(1.04)*

## Input

### Touch and the Pencil
116. **Fingers navigate, the Pencil works.** One finger orbits, two fingers pan and pinch; the Pencil selects, draws, sculpts and runs tools. Since 1.04 this is **Pencil mode**; before 1.04 it was the only way. *(beta 1)*
117. **Touch mode and Pencil mode.** The "Work With" preference (Preferences > Input > Touch): in Touch mode (Fingers) one finger does Blender's left-button work (select, box select, drag handles, run tools, sculpt, paint, draw) and two fingers navigate; in Pencil mode the Pencil does that and fingers only navigate. *(1.04)*
118. **Touch mode is the default**, and fingers work in Object and Edit Mode (box and lasso select, the Move tool, gizmo handles from 22 pt away). *(1.04)*
119. **The mode button in the top row:** a pointing hand in Touch mode, the Apple Pencil in Pencil mode. A tap with the Pencil switches to Pencil mode (a finger's tap says how); any tap switches back. *(1.04)*
120. **Navigation stays under your fingers.** A two-finger pan and pinch follow the fingers exactly, and a finger presses the navigation gizmo's buttons. *(1.04)*
121. **Taps for common actions.** A finger tap selects; two-finger tap is Undo, three-finger tap Redo; a double tap on empty canvas frames everything; a long press opens the context menu. *(beta 1; multi-finger taps inherited)*
122. **Two fingers navigate during a transform;** Fly and Walk ignore them. *(beta 1)*
123. **Pencil squeeze and double tap.** With a selection tool, a squeeze opens the pie and a double tap brings back the previous tool. Both follow your Apple Pencil setting in iPadOS. *(beta 1)*
124. **Squeeze to commit.** While a modeling or transform tool runs (Knife, Loop Cut, Bevel, a move...), a squeeze confirms it and returns to your last selection tool; in the Knife the first squeeze ends the line, the next makes the cut. *(1.01)*
125. **Pressure, tilt and hover.** The Pencil's pressure and tilt reach Blender, and hover moves the cursor and brush ring. *(beta 1)*
126. **Context menus on menu rows.** Hover the Pencil over a row and squeeze, or rest a finger 0.6 s, for options such as Add to Quick Favorites. *(1.01)*
127. **Palm rejection for drawing.** The Pencil has its own touch handling; a resting palm no longer blocks, joins or marks a stroke. Once a Pencil is used, fingers navigate. *(1.03)*
128. **Extrude by dragging.** With an Extrude tool and Tweak, a drag on a face selects and extrudes it in one move. *(1.01)*
129. **The color wheel follows your finger.** A drag that starts on a color wheel or value bar changes the color and no longer scrolls the panel. *(1.03)*
130. **Haptics on the Pencil Pro and trackpad** (the iPad itself has no haptic motor). *(beta 1)*

### Keyboard, mouse and trackpad
131. **Hardware keyboard shortcuts.** Keys reach Blender in both styles: every editor's shortcuts, the number pad, key repeat, Command as on a Mac. In Touch a shortcut opens the native control a tap would (Shift-A the native Add menu, Z the shading pie, F3 search). Text fields, menus and sheets keep the keys while open. *(1.03)*
132. **Mouse and trackpad clicks.** A click is a tap and a drag a one-finger drag. Right and middle buttons and the scroll wheel come after 1.05. *(1.03)*

### Game controllers
133. **Built-in controller navigation.** The left stick orbits around the selection like a game camera; settings (speeds, dead zone, invert) in Preferences > Navigation > Gamepad. *(beta 1)*
134. **Switch 2 Joy-Con through -=S=-'s own Bluetooth driver** (iPadOS does not see them as controllers). *(beta 1)*
135. **Any controller iPadOS supports:** Xbox, PlayStation (DualShock 4, DualSense), Switch Pro and MFi. Not yet tested on every model. *(1.01)*
136. **The D-pad as modifier keys:** Shift (up), Ctrl (right), Alt (down), Quick Menu (left: tap for Quick Favorites, hold for the pie). *(1.01)*
137. **Shoulder buttons by mode.** L1/L2 pick vertex, edge or face in Edit Mode and set brush Size, Falloff and Strength in Sculpt Mode. L3 commits a modeling tool; the controller can drive pies. *(1.01)*
138. **Either hand.** The right side mirrors the left. *(1.01)*
139. **Battery at a glance.** A controller icon in the top bar names the controller and shows its battery; also in Preferences > Navigation > Gamepad. *(1.01)*

## Editors

140. **The native Outliner.** Blender builds the tree; -=S=- draws a native list with touch selection, drag and drop and search. *(beta 1)*
141. **Editors by touch on a native canvas.** The Image and UV editors, Timeline, Dope Sheet, Graph Editor, Drivers, NLA, node editors, Sequencer and Movie Clip editor take touch input; their content is Blender's own drawing in the native frame. *(beta 1)*
142. **Native channel lists** in the animation editors, with VoiceOver on canvas content. *(beta 1)*
143. **Channel search** with Invert in the Dope Sheet, Graph Editor and NLA. *(1.03)*
144. **Long press on a channel or Grease Pencil layer** selects it and opens its menu; the rename field is full touch size. *(1.03)*
145. **Markers by touch** in the frame strip. *(beta 1)*
146. **Node editors by touch.** A tap on a node is Blender's click; a finger drag on empty space pans, on a node moves it; the node tool strip chooses tools. *(beta 1)*
147. **A tap on a control inside a node opens just that control:** a pull-down its menu, a number the number pad, a checkbox flips, each one undo step. A tap on a label still opens the node's settings. *(1.05)*
148. **Geometry Nodes.** An Add sheet, a node tool strip, values set on a node by touch, and link-drag search placed by the finger. *(beta 1)*
149. **The Sequencer's timeline, preview and channels** by touch. *(beta 1)*
150. **Native headers in the drawer.** Dope Sheet modes, Graph, Drivers, NLA, Text Editor, Python Console and Info (1.02); File Browser, Asset Browser and Spreadsheet (1.03). *(1.02 / 1.03)*
151. **Native bars** for the Dope Sheet, Spreadsheet, File Browser and Text Editor. *(1.04)*
152. **The Dope Sheet's sidebar opens natively** from the drawer bar (Action, Slot, Custom Properties, Grease Pencil layers, Shape Key); the Graph Editor's and NLA's sidebars stay closed in the drawer, and the drawer's Sidebar popover fits its panels. *(1.05)*
153. **Long channel names end in an ellipsis;** VoiceOver and Rename use the whole name. Show Sliders puts Blender's sliders on the Dope Sheet's and Graph Editor's channel rows. *(1.05)*
154. **Movie Clip Editor in the drawer** keeps its tools and sidebar out of sight, with a Sidebar button; Sequencer and node editors hide the regions their native canvas replaces; the Text Editor's footer becomes a line after the file name. *(1.03)*
155. **Native asset shelf** for brush picks in Sculpt and the paint modes. *(beta 1)*
156. **Camera background image panel** opens expanded. *(beta 1)*
157. **2D views lock rotation.** In 2D Animation and Storyboarding, one finger and the Pencil pan and zoom only; the navigation gizmo rotates; its camera button returns to the camera's view. *(1.04)*

## Sculpting and painting

158. **The fast sculpt view (the -=S=- sculpt renderer).** In Sculpt Mode the viewport draws with a one-pass clay matcap built for speed, with the mask and face sets in the same pass; your lighting comes back when you leave the mode. *(beta 1)*
159. **Coarser while moving.** Dense meshes draw more coarsely while the view moves and return to full detail when you stop. *(beta 1)*
160. **Wireframes on dense meshes** (triangles and n-gons too) are drawn by the fast view. *(1.01)*
161. **Sculpt controls in the header.** Radius, Strength and Hardness are native fields. *(beta 1)*
162. **Symmetry and Subdivision buttons** head the right column in Sculpt Mode: Symmetry (lit while a mirror is on) opens the full symmetry options; Subdivision opens Multiresolution (level, Subdivide, Rebuild, Delete Higher/Lower). *(1.01)*
163. **Tap Symmetry to switch the mirror,** hold for its options. *(1.04)*
164. **The Divide panel (sculpting style).** Multiresolution levels as a picture-only card. *(beta 1)*
165. **The Objects panel (sculpting style).** Each object's own render as a thumbnail, folders, drag to reorder, and file or join objects. *(beta 1)*
166. **The Brush panel (sculpting style)** is Blender's Tool tab in glass. *(beta 1)*
167. **The sculpt pie** with every built-in brush in palettes (Sculpt, Move, Select, Edit, Cloth, Paint), and size and strength meters. *(beta 1)*
168. **Grease Pencil Draw Mode pie.** Opened by squeeze, a stick click or the on-screen stick; palettes Draw, Fill, Shapes and Edit; double tap switches pen and eraser. *(1.04)*
169. **Grease Pencil's pie in every paint mode:** Sculpt Mode, Weight Paint, Vertex Paint and Edit Mode have their own pies. *(1.05)*
170. **Sculpt Mode's fields stand still** from the moment they appear. *(1.05)*
171. **No crash entering Grease Pencil's Sculpt Mode** in the sculpting style. *(1.05)*
172. **Native brush picker** with catalogs and search. *(beta 1)*
173. **The first Subdivide undoes in one step,** and the level slider reads Blender's level. *(beta 1)*
174. **Grease Pencil color section fixed.** The brush's Color section no longer overlaps itself and palette swatches are whole. *(1.03)*
175. **Undo crash fixed** when an undone object's mode does not use a carried-over sculpt session. *(1.01)*

## Files and sharing

176. **The iPad's Files app.** Open, Save and the welcome screen use native iPadOS sheets and reach any place Files can, with access to outside folders remembered. *(beta 1; outside folders from the welcome sheet: 1.01)*
177. **The Save sheet.** Name, place (Choose Folder) and the operator's own options; replacing asks first; a typed extension is kept. *(beta 1; extension kept: 1.01)*
178. **Link and Append** with a native list of the file's contents by kind, with search and checkmarks. *(beta 1)*
179. **Recent files survive an app update.** *(1.01)*
180. **Open in place.** A `.blend` opened from another app is edited and saved back where it is. *(1.01)*
181. **Import options in a native sheet;** an option set there reaches the importer again next time. *(1.01; kept options: 1.02)*
182. **Import opens the picker straight away** and picks the importer from the file's ending; a Type row lists every importer, add-ons' included. *(1.04)*
183. **Any file can be picked.** Pickers no longer grey out files from third-party providers (Google Drive and the like); the ending is checked after, with Choose Another. *(1.04)*
184. **A picker closes when a file loads under it** (from Files or an add-on). *(1.04)*
185. **The file picker in every interface style,** Desktop and the sculpting style included. Until then the Desktop style shows Blender's own File Browser, which can only see the app's own folder; open files from other folders in the Touch style. *(in progress, planned for 1.05)*
186. **USD import and export on Pixar's OpenUSD,** checked kind by kind: meshes, materials, cameras, lights, curves, armatures and animation, instances. *(1.01)*
187. **USD from other apps.** Open a `.usd` or `.usdz` from Files, or drag one in, and it is imported. *(1.01)*
188. **Share as USDZ** in the Export menu, for AR Quick Look and other apps. *(1.01)*
189. **OpenUSD built for the iPad by the project,** and an Instances option on USD import (Objects, Points or Automatic). *(1.02)*
190. **Large USD files import quickly** (2 million triangles, 1,000 materials or 10,000 instances, each in well under a second on an iPad). *(1.05)*
191. **Large sets of identical copies import as points by default,** much lighter; Make USD Instances Real turns them back into objects. *(1.05)*
192. **USD keeps an occlusion texture** on import and export, and an import sets the frame range only from a file that has one. *(1.05)*
193. **USD fixed in the TestFlight build** (it closed the app in 1.01's packaged build). *(1.02)*
194. **glTF with Draco and meshopt compression** imports and exports. *(1.02)*

## Add-ons and extensions

195. **numpy is included** and works (math, linear algebra, random, FFT, `foreach_get/set`). *(beta 1; fixed in TestFlight: 1.02)*
196. **Python's compiled modules load in the TestFlight build,** fixing "Error importing numpy" and the FBX and glTF importers. *(1.02)*
197. **Extensions install inside the app.** iPadOS allows no subprocesses, so Install from Disk, enable, update and remove run in-process; a failed command no longer locks a repository. *(1.02)*
198. **Get Extensions** from extensions.blender.org, listing only what can run on an iPad; a full listing no longer runs the app out of memory; it keeps its scroll place. *(1.02; scroll place: 1.03)*
199. **Add-on panels reachable in Touch.** A Properties tab with add-on panels ends with an Add-ons section. *(1.02)*
200. **Add-on sidebar categories live in their editor's sidebar.** The Properties dock's tab rail shows only Properties' own tabs; an add-on's sidebar categories are in the editor's sidebar, under the 3D sidebar's More menu. (From 1.02 to 1.04 they were buttons in the dock.) *(1.05)*
201. **Add-on panels as native controls** where -=S=- can read them whole: Properties panels, sidebar tabs, popovers, operator popups and settings dialogs. *(1.03)*
202. **Add-on sidebar panels follow their mode** (a panel made for Edit Mode shows only there). *(1.04)*
203. **Install from Files or by drop.** A `.zip` or `.py` opened with -=S=- from Files, or dropped on it, installs after a question. *(1.03)*
204. **An add-on installed on a fresh install turns on at once** (before, it needed a restart). *(1.05)*
205. **The Add-ons page shows an add-on as on only when it has loaded,** so a failed enable no longer looks on. *(1.05)*
206. **A failing add-on button says why in one plain sentence** in Touch (for example, that it tried to start another program, which iPadOS doesn't allow); the Info editor keeps the whole report. *(1.05)*
207. **Tested example:** Fast64 2.6.1. *(1.02)*

## Audio

208. **Sound on the iPad** through Core Audio. *(1.01)*
209. **Playback with the timeline,** scrubbing, and a strip's volume, pan and mute. *(1.01)*
210. **Render Audio, speakers and waveforms** work. *(1.01)*
211. **Plays well with the system.** Opening -=S=- does not stop your music; playback pauses for a call or Siri and when headphones disconnect, and stops when you leave the app. *(1.01)*
212. **Sound preferences for the iPad.** Preferences > System > Sound offers CoreAudio and None and shows the iPad's output (device, sample rate, buffer, channels); a saved OpenAL setting switches to CoreAudio by itself. *(1.05)*

## Accessibility

213. **VoiceOver names on native controls,** and VoiceOver on the animation editors' canvas content. *(beta 1)*
214. **Controls say their own names** to VoiceOver, not a label made from their icon. *(1.05)*
215. **VoiceOver custom actions** for a menu row's right-click options, Symmetry's options and the puck stick's "Open Pie". *(1.01; Symmetry and stick: 1.04)*
216. **Reduce Motion and Reduce Transparency** are respected. *(beta 1)*
217. **"Work With" in Preferences > Input > Touch** switches Touch mode and Pencil mode for VoiceOver, Switch Control and a keyboard, which can't press the mode button with a Pencil. *(1.04)*

## Not available, or works differently, on the iPad

218. **OSL shaders in Cycles** (iPadOS does not allow the code generation they need). Cycles works without them.
219. **Hydra render delegates.**
220. **VR (OpenXR).**
221. **3D mice (NDOF):** no iPadOS driver exists.
222. **Complex text shaping** (for example right-to-left text).
223. **OpenImageDenoise** denoising in Cycles is not in the packaged app.
224. **Online asset libraries.**
225. **Add-ons with compiled code** for Windows, macOS or Linux, or that start another program.
226. **Mouse right and middle buttons and scroll wheel** (they come after 1.05).
227. **Portrait orientation:** Touch is laid out for landscape. (Blender's iOS branch had portrait.)
228. **Multiple iPadOS windows:** Blender's extra windows are not separate iPadOS windows yet.
229. **The Keymap section of Preferences** in Touch.
230. **Some Blender-drawn screens remain in Touch:** a few menus and dialogs, tooltips, unreadable add-on panels and some drawer sidebars.
231. **Meshes first:** curves, armatures and other object types have not had their touch pass yet; Grease Pencil had a first pass in 1.03.
232. **EEVEE** runs, but is not yet tuned for the iPad GPU.

## Roadmap (not done)

Native replacements for the remaining Blender-drawn screens; a native playback and keying bar for
the animation editors (the Dope Sheet footer); full mouse and trackpad, then a native Keymap
section; multiple windows; portrait; 3D mouse; more controllers tested; Sound preferences; faster
dense meshes and more multires brushes on the GPU; -=S=-'s own multiresolution, where every level
follows what you sculpt on the others; EEVEE tuned for the iPad GPU; Hydra; complex text shaping;
video encoding through Apple's encoders.
