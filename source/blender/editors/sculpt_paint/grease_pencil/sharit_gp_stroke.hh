/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edsculpt
 *
 * -=S=- (the Grease Pencil rebuild, 12-10): the draw tool's stroke, made cheaper per sample
 * without changing what it makes.
 *
 * `gp_sync_bounds` (on by default): while the stroke grows, the drawing's cached bounds are kept
 * valid. Blender's step resizes the drawing and tags its topology changed, which drops the bounds
 * cache, and the next update of the object computes the bounds of every point of the drawing again
 * (at 300,000 points, 11 % of the main thread while drawing on the Mac bench). The bounds of
 * everything but the stroke do not change during the stroke; the stroke's are computed from its
 * own points, and the two are merged. Bounds are minima and maxima, exact in floating point, so
 * the cache holds what Blender's full computation gives (the test hook `gp_sync_bounds_verify`
 * compares the two at every step).
 */

#pragma once

#include <optional>

#include "BLI_bounds_types.hh"
#include "BLI_index_range.hh"
#include "BLI_math_vector_types.hh"

namespace blender::bke {
class CurvesGeometry;
}

namespace blender::ed::sculpt_paint::greasepencil::sharit {

struct SyncBounds {
  bool active = false;
  /** Per variant (0: without the radius, 1: with it): whether the bounds of everything but the
   * stroke are known, and what they are (nothing for no points). */
  bool known[2] = {false, false};
  std::optional<Bounds<float3>> other[2];
};

/** Before the stroke's first point is added to \a curves (the drawing's strokes). */
void sync_bounds_begin(SyncBounds &sync, const bke::CurvesGeometry &curves);
/** After a step changed the stroke's points \a stroke_points (and tagged the drawing). */
void sync_bounds_step(const SyncBounds &sync,
                      bke::CurvesGeometry &curves,
                      IndexRange stroke_points);

/**
 * -=S=- (12-10, switch `gp_test_fixed_clock`, default off, for tests only): Blender's draw tool
 * seeds its randomness from the time and stamps "init_time" and "delta_time" from the clock, so
 * two strokes made from the same samples differ. With the switch on (read once at the stroke's
 * start), the seed is fixed and the clock is the stroke's sample count times #step, from
 * #start_time: strokes from the same samples are equal bit for bit, randomness and times
 * included. Off, the tool takes the time and seed exactly as Blender does.
 */
struct TestClock {
  static constexpr double start_time = 1000.0;
  static constexpr double step = 1.0 / 120.0;
  bool fixed = false;
  int samples = 0;

  /** At the stroke's start: whether the clock is fixed; resets the count. */
  void begin();
  /** The stroke's start time: #start_time if fixed, else \a now. */
  double start(double now) const
  {
    return fixed ? start_time : now;
  }
  /** For the next extension sample: the fixed clock's time, else \a now. */
  double next(double now)
  {
    return fixed ? start_time + step * double(++samples) : now;
  }
};

}  // namespace blender::ed::sculpt_paint::greasepencil::sharit
