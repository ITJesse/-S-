/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edsculpt
 *
 * -=S=-: the draw tool's stroke, made cheaper per sample (`sharit_gp_stroke.hh`).
 */

#include <cstdio>

#include "BKE_curves.hh"

#include "BLI_bounds.hh"
#include "BLI_sharit_switch.hh"
#include "BLI_virtual_array.hh"

#include "sharit_gp_stroke.hh"

namespace blender::ed::sculpt_paint::greasepencil::sharit {

static SharedCache<Bounds<float3>> &bounds_cache(const bke::CurvesGeometry &curves,
                                                const int variant)
{
  return variant == 0 ? curves.runtime->bounds_cache : curves.runtime->bounds_with_radius_cache;
}

void sync_bounds_begin(SyncBounds &sync, const bke::CurvesGeometry &curves)
{
  sync = {};
  /* Only drawings of poly curves: there the bounds come from the points and their radii as they
   * are (other curve types are evaluated first). */
  if (!::sharit::switch_on("gp_sync_bounds") ||
      !(curves.is_empty() || curves.is_single_type(CURVE_TYPE_POLY)))
  {
    return;
  }
  sync.active = true;
  for (const int variant : {0, 1}) {
    if (curves.is_empty()) {
      sync.known[variant] = true;
    }
    else if (bounds_cache(curves, variant).is_cached()) {
      sync.known[variant] = true;
      sync.other[variant] = bounds_cache(curves, variant).data();
    }
  }
}

void sync_bounds_step(const SyncBounds &sync,
                      bke::CurvesGeometry &curves,
                      const IndexRange stroke_points)
{
  if (!sync.active || stroke_points.is_empty() || !curves.is_single_type(CURVE_TYPE_POLY)) {
    return;
  }
  const Span<float3> positions = curves.positions().slice(stroke_points);
  const bool verify = ::sharit::switch_on("gp_sync_bounds_verify", false);
  for (const int variant : {0, 1}) {
    if (!sync.known[variant]) {
      continue;
    }
    std::optional<Bounds<float3>> stroke;
    if (variant == 0) {
      stroke = bounds::min_max(positions);
    }
    else {
      const VArray<float> radius = curves.radius();
      if (const std::optional<float> radius_single = radius.get_if_single()) {
        stroke = bounds::min_max(positions);
        stroke->pad(*radius_single);
      }
      else {
        stroke = bounds::min_max_with_radii(positions,
                                            radius.get_internal_span().slice(stroke_points));
      }
    }
    const std::optional<Bounds<float3>> merged = bounds::merge(sync.other[variant], stroke);
    SharedCache<Bounds<float3>> &cache = bounds_cache(curves, variant);
    cache.tag_dirty();
    cache.ensure([&](Bounds<float3> &r_bounds) { r_bounds = *merged; });

    if (verify) {
      /* Blender's own computation, on a copy whose caches are its own. */
      bke::CurvesGeometry copy = curves;
      copy.tag_positions_changed();
      const std::optional<Bounds<float3>> full = copy.bounds_min_max(variant == 1);
      const bool equal = full.has_value() && full->min == merged->min &&
                         full->max == merged->max;
      ::sharit::switch_set(equal ? "gp_sync_bounds_verified" : "gp_sync_bounds_mismatch", 1);
      if (!equal) {
        printf("-=S=- gp_sync_bounds: the kept bounds (radius %d) differ from a full computation\n",
               variant);
      }
    }
  }
}

void TestClock::begin()
{
  fixed = ::sharit::switch_on("gp_test_fixed_clock", false);
  samples = 0;
}

}  // namespace blender::ed::sculpt_paint::greasepencil::sharit
