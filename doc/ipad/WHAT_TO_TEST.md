# What to test in beta 1.05

Beta 1.05 (build 9, 2026-12-20). In the Touch style, nothing that Blender draws itself (its
windows, menus, panels or tooltips) should show anywhere. Every test below is for a feature that is
new since beta 1.04, or one that testers reported broken. Each says what to do and what you should
see.

## Before you start

- Use the Touch style (the default). Desktop is the fallback and keeps everything, including what
  Touch leaves out.
- Start each area from a new file (File > New > General) unless the test says otherwise.
- The tests are written for the 13-inch iPad in landscape. Where width matters, the test names the
  11-inch and portrait.
- Have a few photos, one video and a large .blend (over 100 MB) on the iPad or in iCloud Drive.
- An Apple Pencil Pro (for squeeze) and a game controller are needed only for their own tests.

## How to report

For each test, note pass or fail. For a failure, note what you did, what you saw, the iPad model
and orientation, and a screenshot or screen recording. Open a
[GitHub issue](https://github.com/arshlevon/-S-/issues) or post it in the -=S=- Discord (the link
is in the app's Help menu and in the [README](../../README.md)).

## Tests by area

50 tests in five areas.

### Headers and layout

| # | Test | Steps | Expected |
| --- | --- | --- | --- |
| 1 | Sequencer header at narrow widths | Open the Video Editing workspace. On the 11-inch, turn to portrait. | The header's groups never overlap. The Scene button shrinks to its icon first, the "Sequencer" button keeps its name, and the row scrolls sideways if it still does not fit. |
| 2 | Timeline header at narrow widths | In the Animation workspace, open the Timeline. Turn to portrait. | The playback, frame and key groups never overlap; they fold to icons, then the row scrolls. |
| 3 | Sequencer timecodes | In Video Editing, add a strip. Pinch to zoom the strips all the way in and out. | The timecodes along the top stay readable and never run into each other. |
| 4 | Outliner sideways scroll | Make an object with a long name, nested a few levels deep. Drag sideways in the Outliner. | The Outliner scrolls sideways. |
| 5 | Grease Pencil layer names | In 2D Animation, open the Layers popover. Rename a layer to a long name. | At least the first part of the name shows; the row's switches shrink before the name does. |
| 6 | Top row with another main editor | Make the Shader Editor the main editor (full screen). Tap Save, Undo, Redo and each top-row menu. | Each one works as it does over the 3D View. |
| 7 | No Blender windows | Try Window > New Window, render an image, and open Preferences. | Nothing opens in a separate Blender window. The render shows in the main editor with a native Image header and a Back button. |

### Drawer, sidebars and native panels

| # | Test | Steps | Expected |
| --- | --- | --- | --- |
| 8 | Node editors' sidebar | Open the Shader Editor in the drawer. Open its sidebar. | The sidebar is native (Liquid Glass rows), not Blender's own. |
| 9 | Animation sidebars from the drawer | Open the Graph Editor, then Drivers, then the NLA in the drawer. Open each sidebar from the drawer bar. | Each sidebar opens natively. Blender's own sidebar never appears. |
| 10 | Sidebars full screen | Make the Graph Editor full screen. Open the Editors list. Repeat for Drivers, the NLA and the Dope Sheet. | Each Sidebar entry opens a native sidebar, or there is no Sidebar entry. Toolbar and Asset Shelf are never offered. |
| 11 | Drivers in the drawer | Pick Drivers as the drawer's editor. | Drivers opens in the drawer. |
| 12 | Spreadsheet data sets | In Geometry Nodes, open the Spreadsheet. Tap Data Sets in its bar. | The data sets show as a native list; picking one changes the table. |
| 13 | Asset Browser | Open the Asset Browser. Look at its catalogs and its Filter. | Catalogs are a native list. Filter shows all eight asset types. No online banner is drawn. |
| 14 | Action Slot | Animate an object, then open the Dope Sheet's or Graph Editor's sidebar. | The Action Slot is a native picker, listing slots by their display names. |
| 15 | Keying Sets | In the Properties dock, open Scene > Keying Sets. Add two keying sets. | The list shows whole and both can be picked. |
| 16 | Fallback tool | In Edit Mesh, open the Tool tab. Pick a different fallback tool. | The Tool tab shows that tool's settings at once. |
| 17 | Popovers with closed parts | Open the 3D View's Overlays and Viewport Shading popovers. | Every part shows as a native section, in Blender's order, with the right label on each control. |
| 18 | Newly native popovers | Open each: Grease Pencil Layers, Materials and Color Attribute; Vertex Groups; a primitive's thickness curve; Cavity Mask; Color Attributes. | Each is native, with rows in it. |
| 19 | Popovers that opened empty | In Geometry Nodes, open the node tool's Types, Modes and Options. In Video Editing, open Snapping. | Each shows its rows. None opens as an empty strip. |
| 20 | Popover height after a text sheet | Open a popover with a name field. Tap the field, then close the sheet without its button. Open the popover again. | It opens at its full height. |
| 21 | Curve points and handles | Open a curve in a panel, such as a brush's Falloff with Custom. Drag a point, then a handle, with a finger. | Both move under the finger. |
| 22 | Native context menus | Long-press in the 3D View for its menu. Pick an item. | The pick runs, and no Blender menu is left open behind it. |
| 23 | Native Rename | Rename a timeline marker, a node's label and the active object. Undo after each. | Each is a native sheet. Each rename is one undo step. |
| 24 | Stroke Actions | In Grease Pencil Edit Mode, open the pie. | It has Subdivide, Simplify, Join, Close, Set Caps and Outline, and each works on the picked strokes. |
| 25 | Properties dock tabs | Turn on an add-on that has a sidebar tab, then open the Properties dock. | The dock's tab rail shows Properties' own tabs only. The add-on's tab is in its editor's sidebar. |

### Touch, Apple Pencil, puck and controllers

| # | Test | Steps | Expected |
| --- | --- | --- | --- |
| 26 | Puck dot keeps clear | Open the UV Editing workspace. Look at the puck's dot, then tap Annotate in the tool column. | The dot sits clear of the tool column and every native control. Annotate can be tapped. When the space frees up, the dot goes back to its own spot. |
| 27 | Drag starts under the tip | In Edit Mesh, pick Move. Press the Pencil on a gizmo arrow, hold, then drag. Repeat with a finger. | The vertex moves by the drag and does not jump to where you pressed. The handle stays under the tip. |
| 28 | Ink under the Pencil | Draw a few strokes in 2D Animation, slowly and quickly. | The live ink and the finished stroke land under the Pencil tip. |
| 29 | Trackball orbit by finger | Set Preferences > Navigation > Orbit Method to Trackball. Orbit with one finger. | The view turns freely, like Blender's Trackball, not Turntable. |
| 30 | Trackball with a stick | With Trackball set, orbit with a controller's stick and with the on-screen stick. | Both turn the view freely like Trackball. When you let go, the view is still. |
| 31 | Controller wakes the app | Leave -=S=- idle for a minute. Connect a game controller. | The app wakes and the controller works at once. |
| 32 | Pencil squeeze with a keyboard | With a keyboard attached, hold Shift and squeeze an Apple Pencil Pro over the 3D View. Then hold Ctrl and squeeze. | Shift + squeeze acts as Blender's middle button, Ctrl + squeeze as its right button. |
| 33 | No Blender tooltips | Hover the Pencil over buttons and the canvas. Open and close a header popover. | No Blender tooltip appears, and Blender's pointer goes back where it was. |
| 34 | Sequencer tools | In Video Editing, look at the tool column. Pick each tool. | The tools are native columns, and Blender's own Sequencer toolbar is closed. The tool you pick stays picked. |

### Files, Photos and renders

| # | Test | Steps | Expected |
| --- | --- | --- | --- |
| 35 | File > New by finger | Change the scene, then File > New > General. Try Don't Save, then Cancel, then Save. Also open File > New > 2D Animation. | Don't Save gives a new file, Cancel keeps the old one, Save saves and then opens the new one. The 2D Animation template loads. |
| 36 | The iPad's file picker | Open and save a file in Touch. Switch the Startup interface to Desktop and do it again. | Both styles use the iPad's own file picker. |
| 37 | Opening a large file | Open a .blend over 100 MB. Then drag a .blend into the app from Files or share one to it. | An Opening wait card shows until the file is open, both ways. |
| 38 | A file still downloading | Open a .blend from iCloud Drive that is not yet on the iPad. Tap Cancel on one try; let another finish. | A wait with Cancel shows instead of a frozen app. Cancel stops it; otherwise the file opens. |
| 39 | Images from Photos | Add an image from Photos: a HEIC photo, one taken in portrait, then the same photo twice. | The HEIC opens, the portrait photo comes in upright, and the same photo twice makes one file. |
| 40 | Long import or export | Import or export a large FBX or USD file. | A wait card shows from the start to the end. |
| 41 | Video from Photos | In Video Editing, Add > Movie, and pick Photos. Pick a long clip; Cancel during the copy once, then let it finish. | Cancel leaves nothing behind. When it finishes, the clip becomes a strip that plays. |
| 42 | Movie from Files | Add > Movie again, and pick Files. | The iPad's picker opens, and the movie becomes a strip. |
| 43 | A strip's path | Add a movie from the app's own folder. Look at the strip's path in its sidebar. | The path is shown from the app's folder, not as a long system path. |
| 44 | Rendering card | Render an image with EEVEE, then with Workbench. | A Rendering card shows from the start to the end. The render shows in the main editor with a native Image header and Back. |
| 45 | Saving renders | Render, then save the image to Photos. Set an output folder the app cannot write and render an animation. Make a new file and render a movie. | The image is in Photos. The animation goes to Documents/Renders. The new file's movie is an MP4. |
| 46 | A file with a Preferences area | Open a .blend that has a Preferences or Project Settings area in it. Save it, then open it on a Mac. | In Touch that area is left out and the next editor takes its place. On the Mac, the area is still there. |
| 47 | Welcome after a style switch | Switch the Startup interface from Desktop to Touch and restart. | Blender's splash closes and Touch's welcome sheet shows instead. |

### Help and installing

| # | Test | Steps | Expected |
| --- | --- | --- | --- |
| 48 | The -=S=- guide | Open Help, then the splash's guide link, then About. | Each opens the [-=S=- guide](guide/README.md): what differs from Blender, every icon, and the touch, Pencil, controller and keyboard controls. |
| 49 | Discord link | Open the Help menu. | It has a link to the -=S=- Discord, and the link opens. |
| 50 | Sideloading | Install `S-beta-1.05.ipa` with AltStore or SideStore ([how](INSTALL.md#sideloading)). | It installs and opens. |

## Left out of Touch in 1.05

Touch leaves out 12 things whose native form is not built yet; check that each is absent in Touch.
Each is still in the Desktop style. A test fails if Blender's own drawing of any of them shows in
Touch.

| # | Left out | Where to look |
| --- | --- | --- |
| L1 | Blender's sidebar in full screen | File Browser and Asset Browser, full screen |
| L2 | Bookmarks (the folder shows as the header's path) | File Browser, in the drawer and full screen |
| L3 | The Sidebar row | Dope Sheet |
| L4 | Objects and 2D Stabilization panels | Movie Clip Editor |
| L5 | Sample Line, Histogram, Vectorscope and Waveform (Scopes) | Image Editor |
| L6 | The Node > Node panel | Node editors, in the drawer and full screen |
| L7 | Custom Properties | Sequencer |
| L8 | The tools in full screen | Texture Node Editor |
| L9 | The asset shelf in the drawer | Compositor |
| L10 | Preferences and Project Settings as editors | The Editors list; a file saved with one of them (test 46) |
| L11 | Close, Split and Duplicate Area; New Window; New Main Window; Manage Unused Data | View > Area, Window, File > Clean Up. Touch has its own drawer split. |
| L12 | The online banner | Asset Browser. Preferences > System > Network > Allow Online Access still works. |

## Known issues and what comes after beta 1.05

These are known; there is no need to report them.

- TestFlight is down for now. Sideload the `.ipa` or build from source
  ([how](INSTALL.md)).
- A screen that has nothing but Preferences or Project Settings areas keeps its last one, and that
  one is still drawn by Blender.
- In Curves Sculpt, Annotate Line fails until Blender's own fix for it lands.
- Grease Pencil's Vertex Smear does not work with a mouse.

Coming after beta 1.05:

- Native operator presets and native tooltips.
- The tool column on the 11-inch iPad.
- Render locking, and setting the dock's width by dragging.
- Larger gizmo handles.
- A native Compositor asset shelf, without its doubled catalog tabs.
- Mouse support: right and middle buttons and the scroll wheel.
