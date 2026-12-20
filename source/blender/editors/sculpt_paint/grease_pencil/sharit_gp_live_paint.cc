/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edsculpt
 *
 * -=S=-: the draw tool's stroke grows live (`sharit_gp_live_paint.hh`).
 */

#include "BKE_attribute.hh"
#include "BKE_curves.hh"
#include "BLI_color_types.hh"
#include "BKE_sharit_gp_live_stroke.hh"

#include "BLI_listbase_iterator.hh"
#include "BLI_math_matrix.hh"
#include "BLI_sharit_switch.hh"

#include "BKE_context.hh"

#include "DNA_object_types.h"
#include "DNA_screen_types.h"
#include "DNA_space_types.h"
#include "DNA_view3d_types.h"
#include "DNA_windowmanager_types.h"

#include "WM_api.hh"

#ifdef WITH_PYTHON
#  include "python/BPY_extern_run.hh"
#endif

#include "sharit_gp_live_paint.hh"

namespace blender::draw {
/* `draw/intern/sharit_grease_pencil_stroke.hh`. */
bool DRW_grease_pencil_stroke_live_possible(const Scene &scene,
                                            const Object &ob_eval,
                                            const GreasePencil &grease_pencil_orig,
                                            const bke::greasepencil::Drawing &drawing_orig);
}  // namespace blender::draw

namespace blender::ed::sculpt_paint::greasepencil::sharit {

namespace live_ns = bke::greasepencil::sharit_live;

static bool layer_is_plain(const GreasePencil &grease_pencil, const int layer_index)
{
  const bke::greasepencil::Layer &layer = grease_pencil.layer(layer_index);
  if (layer.local_transform() != float4x4::identity()) {
    return false;
  }
  /* The layer adjustments the object's evaluation applies (#grease_pencil_do_layer_adjustments)
   * would make the evaluated drawing differ from the live stroke. */
  const bke::AttributeAccessor attributes = grease_pencil.attributes();
  if (attributes.contains("radius_offset") &&
      (*attributes.lookup_or_default<float>(
          "radius_offset", bke::AttrDomain::Layer, 0.0f))[layer_index] != 0.0f)
  {
    return false;
  }
  if (attributes.contains("tint_color") &&
      (*attributes.lookup_or_default<ColorGeometry4f>(
          "tint_color", bke::AttrDomain::Layer, ColorGeometry4f(0.0f, 0.0f, 0.0f, 0.0f)))[layer_index]
              .a != 0.0f)
  {
    return false;
  }
  return true;
}

/** Whether a 3D view of the window manager draws the object's wireframe overlay
 * (`overlay_wireframe.hh`: wireframe shading, or overlays shown with Wireframe on, or the object
 * shown as wire). */
static bool wireframe_shown(const bContext &C, const Object &object)
{
  if (object.dt == OB_WIRE || (object.dtx & OB_DRAWWIRE)) {
    return true;
  }
  const wmWindowManager *wm = CTX_wm_manager(&C);
  if (wm == nullptr) {
    return true;
  }
  for (const wmWindow &win : wm->windows) {
    const bScreen *screen = WM_window_get_active_screen(&win);
    if (screen == nullptr) {
      continue;
    }
    for (const ScrArea &area : screen->areabase) {
      for (const SpaceLink &sl : area.spacedata) {
        if (sl.spacetype != SPACE_VIEW3D) {
          continue;
        }
        const View3D *v3d = reinterpret_cast<const View3D *>(&sl);
        if (v3d->shading.type == OB_WIRE ||
            ((v3d->flag2 & V3D_HIDE_OVERLAYS) == 0 &&
             (v3d->overlay.flag & V3D_OVERLAY_WIREFRAMES) != 0))
        {
          return true;
        }
      }
    }
  }
  return false;
}

/** Whether a Python handler of depsgraph updates is registered that isn't the app's own (defined
 * in a script of the app's bundle). */
static bool foreign_depsgraph_handlers(const bContext &C)
{
#ifdef WITH_PYTHON
  const char *imports[] = {"bpy", nullptr};
  double count = 0.0;
  if (!BPY_run_string_as_number(
          const_cast<bContext *>(&C),
          imports,
          "(lambda _own: sum(1 for _l in (bpy.app.handlers.depsgraph_update_pre, "
          "bpy.app.handlers.depsgraph_update_post) for _f in _l if not getattr(getattr(_f, "
          "'__code__', None), 'co_filename', '').startswith(_own)))"
          "(bpy.utils.system_resource('SCRIPTS'))",
          nullptr,
          &count))
  {
    return true;
  }
  return count != 0.0;
#else
  UNUSED_VARS(C);
  return false;
#endif
}

bool live_stroke_begin(LiveStroke &live,
                       const bContext &C,
                       const Scene &scene,
                       Object &object,
                       const Object &object_eval,
                       GreasePencil &grease_pencil,
                       const bke::greasepencil::Layer &layer,
                       const bool on_back,
                       const bool use_fill,
                       const bool fill_guides,
                       bke::greasepencil::Drawing *&r_drawing)
{
  live.real = nullptr;
  if (!::sharit::switch_on("gp_live_stroke", false) || on_back || use_fill || fill_guides ||
      r_drawing == nullptr || grease_pencil.runtime == nullptr ||
      !object.modifiers.is_empty())
  {
    return false;
  }
  const std::optional<int> layer_index = grease_pencil.get_layer_index(layer);
  if (!layer_index || !layer_is_plain(grease_pencil, *layer_index)) {
    return false;
  }
  const bke::CurvesGeometry &curves = r_drawing->strokes();
  if ((!curves.is_empty() && !curves.is_single_type(CURVE_TYPE_POLY)) ||
      !live_ns::live_stroke_supported(curves) ||
      !draw::DRW_grease_pencil_stroke_live_possible(scene, object_eval, grease_pencil, *r_drawing) ||
      wireframe_shown(C, object) || foreign_depsgraph_handlers(C))
  {
    return false;
  }
  live.drawing.strokes_for_write() = live_ns::live_stroke_make(curves);
  live.drawing.tag_topology_changed();
  live.real = r_drawing;
  live.grease_pencil = &grease_pencil;
  r_drawing = &live.drawing;

  bke::GreasePencilRuntime &runtime = *grease_pencil.runtime;
  runtime.sharit_live_stroke = &live.drawing.strokes();
  runtime.sharit_live_layer_index = *layer_index;
  runtime.sharit_live_version++;
  runtime.sharit_live_refused = false;
  /* For the tests: a stroke went live. */
  ::sharit::switch_set("gp_live_stroke_used", 1);
  return true;
}

bool live_stroke_step(LiveStroke &live,
                      GreasePencil &grease_pencil,
                      bke::greasepencil::Drawing *&r_drawing)
{
  if (live.real == nullptr) {
    return false;
  }
  if (grease_pencil.runtime->sharit_live_refused) {
    /* For the tests: a stroke stopped being live (a script changed what shows). */
    ::sharit::switch_set("gp_live_stroke_refused", 1);
    live_stroke_end(live, grease_pencil, r_drawing);
    return false;
  }
  grease_pencil.runtime->sharit_live_version++;
  return true;
}

void live_stroke_end(LiveStroke &live,
                     GreasePencil &grease_pencil,
                     bke::greasepencil::Drawing *&r_drawing)
{
  if (live.real == nullptr) {
    return;
  }
  bke::GreasePencilRuntime &runtime = *grease_pencil.runtime;
  runtime.sharit_live_stroke = nullptr;
  runtime.sharit_live_layer_index = -1;
  runtime.sharit_live_version++;
  runtime.sharit_live_refused = false;

  const bool merged = live_ns::live_stroke_merge(live.real->strokes_for_write(),
                                                 live.drawing.strokes());
  BLI_assert(merged);
  UNUSED_VARS_NDEBUG(merged);
  live.real->tag_topology_changed();
  r_drawing = live.real;
  live.real = nullptr;
  live.drawing.strokes_for_write() = {};
}

LiveStroke::~LiveStroke()
{
  if (this->real != nullptr) {
    bke::greasepencil::Drawing *drawing = nullptr;
    live_stroke_end(*this, *this->grease_pencil, drawing);
  }
}

}  // namespace blender::ed::sculpt_paint::greasepencil::sharit
