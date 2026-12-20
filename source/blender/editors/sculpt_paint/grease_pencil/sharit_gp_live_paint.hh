/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edsculpt
 *
 * -=S=- (the Grease Pencil rebuild, 12-10, switch `gp_live_stroke`, off by default): the draw
 * tool's stroke grows in a small geometry of its own while the Pencil is down
 * (`BKE_sharit_gp_live_stroke.hh`), and goes into the drawing once, at the lift, before
 * Blender's post-processing of the stroke. Blender's tool resizes the whole drawing for every
 * sample (every attribute array of every stroke copied) and the object is evaluated again; live,
 * a sample costs what the stroke costs: the drawing and the evaluated object don't change until
 * the lift, the draw cache draws the stroke from the live geometry after the drawing's last curve,
 * and the object's bounds count it.
 *
 * Used only where everything shown and saved is Blender's to the bit, decided at the stroke's start
 * (anything else: Blender's path, unchanged, for the whole stroke): the stroke is the drawing's
 * last curve (not "Draw on Back"), has no fill, isn't a fill guide; the object has no modifiers;
 * the layer has no transform and no tint or radius offset; the drawing's curves are all poly; the
 * attributes the tool writes have the types it gives them; the object as evaluated shows the
 * drawing as it is, once (#DRW_grease_pencil_stroke_live_possible); no 3D view draws the object's
 * wireframe (its batch would be the drawing's); no Python handler of depsgraph updates other than
 * the app's own scripts' is registered (Blender calls them for every sample, live only at the
 * start and the lift). A save while the stroke grows writes the drawing with it
 * (#write_drawing_array). What differs: Python reading the original drawing while the Pencil is
 * down sees it without the growing stroke.
 */

#pragma once

#include "BKE_grease_pencil.hh"

struct bContext;
struct Object;
struct Scene;

namespace blender::ed::sculpt_paint::greasepencil::sharit {

struct LiveStroke {
  /** The live geometry, as a drawing for the tool to work on. */
  bke::greasepencil::Drawing drawing;
  /** The drawing the stroke goes into; null while the stroke isn't live. */
  bke::greasepencil::Drawing *real = nullptr;
  GreasePencil *grease_pencil = nullptr;

  LiveStroke() = default;
  LiveStroke(const LiveStroke &) = delete;
  LiveStroke &operator=(const LiveStroke &) = delete;
  /** A stroke ended without its lift (the tool cancelled) still goes into the drawing, as in
   * Blender's path, and the original data no longer points here. */
  ~LiveStroke();
};

/**
 * At the stroke's start, before its first point: if the stroke can grow live, \a r_drawing (the
 * tool's drawing, \a live's real one) is set to the live drawing. Returns whether it is live.
 */
bool live_stroke_begin(LiveStroke &live,
                       const bContext &C,
                       const Scene &scene,
                       Object &object,
                       const Object &object_eval,
                       GreasePencil &grease_pencil,
                       const bke::greasepencil::Layer &layer,
                       bool on_back,
                       bool use_fill,
                       bool fill_guides,
                       bke::greasepencil::Drawing *&r_drawing);

/**
 * After a sample changed the live stroke: the draw cache rebuilds its buffers. If the draw cache
 * could not draw it live, the stroke goes into the drawing now and Blender's path goes on (and
 * \a r_drawing is the real drawing again). Returns whether the stroke is (still) live: if not, the
 * drawing changed and the object needs its update.
 */
bool live_stroke_step(LiveStroke &live,
                      GreasePencil &grease_pencil,
                      bke::greasepencil::Drawing *&r_drawing);

/** At the lift (or before any other change of the drawing): the stroke goes into the drawing, and
 * \a r_drawing is the real one. */
void live_stroke_end(LiveStroke &live,
                     GreasePencil &grease_pencil,
                     bke::greasepencil::Drawing *&r_drawing);

}  // namespace blender::ed::sculpt_paint::greasepencil::sharit
