/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edgreasepencil
 *
 * -=S=- live ink, Blender's side (`intern/ghost/intern/GHOST_LiveInkIOS.h` draws it): what the
 * ink draws with, computed through Blender's own functions, the cases it refuses, and the paint
 * operator's stroke begin / step / done. Display only: nothing here writes Blender data. Switch
 * `gp_live_ink` (default off); every call returns at once while it is off.
 */

#pragma once

#include "BLI_math_matrix_types.hh"
#include "BLI_math_vector_types.hh"

namespace blender {
struct bContext;
struct wmWindow;
}  // namespace blender

namespace blender::ed::greasepencil {

/** After a window's redraw (`wm_draw.cc`): arms the ink for the window's 3D view, or disarms it.
 * \return The reason it refused, or null when armed (or off). */
const char *sharit_gp_live_ink_arm(bContext *C, wmWindow *win);

/** The paint operator's `on_stroke_begin`: the ink takes the stroke only if it matches. */
void sharit_gp_live_ink_stroke_begin(const bContext &C);

/** The paint operator's `on_stroke_extended`, after the step: the stroke's last point as it is
 * drawn (layer space position, radius and opacity as stored). */
void sharit_gp_live_ink_step(const bContext &C,
                             const float3 &position,
                             float radius,
                             float opacity,
                             const float4x4 &layer_to_world);

/** The paint operator's `on_stroke_done`. */
void sharit_gp_live_ink_stroke_done();

/** Whether the ink owns the current stroke (Blender's own predicted tip is then not drawn). */
bool sharit_gp_live_ink_active();

}  // namespace blender::ed::greasepencil
