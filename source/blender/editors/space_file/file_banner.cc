/* SPDX-FileCopyrightText: 2026 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spfile
 */

#include "DNA_space_types.h"

#include "BLI_function_ref.hh"

#include "file_banner.hh"
#include "file_intern.hh"

#ifdef WITH_APPLE_CROSSPLATFORM
#  include "ED_sharit_frame.hh"
#endif

namespace blender {

/* -=S=- (editors, 12-16; the master, by the user's rule of 12-14) Touch draws no banner over the
 * file list and keeps no band for one: a banner is Blender's own small buttons in the canvas. Left
 * out of Touch for 1.05, Desktop keeps it. The online access banner's switch and its two buttons
 * are native in Preferences (System > Network; Get Extensions). Nothing is set for the person. */
static bool file_banners_left_out()
{
#ifdef WITH_APPLE_CROSSPLATFORM
  return ed::sharit::frame_active();
#else
  return false;
#endif
}

static bool file_banners_any_visible(const SpaceFile &sfile)
{
  if (file_banners_left_out()) {
    return false;
  }
  for (BannerType &banner : banner_types) {
    if (banner.poll && banner.poll(sfile)) {
      return true;
    }
  }
  return false;
}

void file_banners_update(const SpaceFile &sfile)
{
  const bool any_visible = file_banners_any_visible(sfile);

  if (sfile.runtime->banners_state.any_visible != any_visible) {
#ifdef WITH_APPLE_CROSSPLATFORM
    /* SHARiT: not made yet on an Asset Browser's first draw (ED_fileselect_init_layout runs after
     * this in file_main_region_draw); a layout made next is computed fresh anyway. */
    if (sfile.layout) {
      sfile.layout->dirty = true;
    }
#else
    sfile.layout->dirty = true;
#endif
    sfile.runtime->banners_state.any_visible = any_visible;
  }
}

void file_banners_for_first_visible(const SpaceFile &sfile,
                                    FunctionRef<void(const BannerType &)> fn)
{
  if (file_banners_left_out()) {
    return;
  }
  for (BannerType &banner : banner_types) {
    if (banner.poll && banner.poll(sfile)) {
      BLI_assert(sfile.runtime->banners_state.any_visible == true);
      fn(banner);
      return;
    }
  }

  BLI_assert(sfile.runtime->banners_state.any_visible == false);
}

}  // namespace blender
