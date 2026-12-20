/* SPDX-FileCopyrightText: 2026 SHARiT
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

#pragma once

/** \file
 * \ingroup bke
 *
 * -=S=- (usd, 12-15, GitHub issue 6): where a render is written when the scene's Output path
 * can't be written on the iPad ("/tmp/", a desktop's folder, a folder outside the app that was
 * never picked here). The path stored in the scene is never changed: each place that forms a
 * render's file path from it asks here for the base to use, at the time of writing. The app sets
 * the function (`editors/sharit/sharit_render_output.mm`); without one the stored path is used.
 */

namespace blender::bke::sharit {

/** `base`: the scene's Output path as stored; `relbase`: the .blend file's path ("" when not
 * saved). Returns `base`, or `r_base` (`FILE_MAX`) filled with the base to write to instead. May
 * be called from a render's thread. */
using RenderOutputBaseFn = const char *(*)(const char *base, const char *relbase, char *r_base);

inline RenderOutputBaseFn render_output_base_fn = nullptr;

inline const char *render_output_base(const char *base, const char *relbase, char *r_base)
{
  return render_output_base_fn ? render_output_base_fn(base, relbase, r_base) : base;
}

}  // namespace blender::bke::sharit
