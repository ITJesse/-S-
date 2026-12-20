/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

#pragma once

/** \file
 * \ingroup bke
 *
 * -=S=- (the Grease Pencil rebuild, 12-10, switch `gp_live_stroke`): the draw tool's stroke grows
 * in a small geometry of its own while the Pencil is down, and goes into the drawing once, at the
 * lift, before Blender's post-processing of the stroke runs.
 *
 * Blender's draw tool resizes the whole drawing for every Pencil sample (#CurvesGeometry::resize:
 * every attribute array of every stroke allocated again and copied), so a sample costs as much as
 * the drawing is large. The live geometry has the drawing's attributes (the same names, types,
 * domains, storage and order) and two curves: curve 0 of one point, the "stand-in" for every
 * curve and point the drawing already has, and curve 1, the stroke. The draw tool runs on it
 * unchanged, so the stroke's values are made by Blender's own code. What the stand-in is for: an
 * attribute the tool adds during the stroke (`delta_time`, `u_scale`, ...) is given its initial
 * value on the stand-in exactly as on the drawing's other elements in Blender's path, and an
 * attribute the tool turns from one value into an array keeps that value on the stand-in; at the
 * lift those values are what the drawing's other elements get.
 *
 * #live_stroke_merge then makes of the drawing what Blender's path would have made: the same
 * sizes, the new curve's offsets, every attribute in the same order with the same values (the
 * stroke's from the live geometry). Only the drawing's last curve can be the stroke ("Draw on
 * Back" uses Blender's path).
 */

#include "BLI_bounds_types.hh"
#include "BLI_math_matrix_types.hh"
#include "BLI_math_vector_types.hh"

#include <optional>

namespace blender::bke {
class CurvesGeometry;
}

namespace blender::bke::greasepencil::sharit_live {

/** The stroke's curve in the live geometry. */
constexpr int STROKE_CURVE = 1;

/** Whether the attributes the draw tool writes have, where \a drawing has them, the type and
 * domain the tool gives them (else the tool would convert them: Blender's path is used). */
bool live_stroke_supported(const CurvesGeometry &drawing);

/** The live geometry for a stroke on \a drawing: its attributes, the stand-in curve of one point
 * and no stroke yet (the draw tool's start adds it). */
CurvesGeometry live_stroke_make(const CurvesGeometry &drawing);

/** The stroke of \a live goes into \a drawing as its last curve, as Blender's path would have
 * put it there. Returns false (and changes nothing) if \a live has no stroke or an attribute the
 * drawing has is missing from it. */
bool live_stroke_merge(CurvesGeometry &drawing, const CurvesGeometry &live);

/** The stroke's bounds as #CurvesGeometry::bounds_min_max of a drawing holding it computes them
 * for its points (all poly), in \a transform's space (identity: the layer's). */
std::optional<Bounds<float3>> live_stroke_bounds(const CurvesGeometry &live,
                                                 bool use_radius,
                                                 const float4x4 *transform);

}  // namespace blender::bke::greasepencil::sharit_live
