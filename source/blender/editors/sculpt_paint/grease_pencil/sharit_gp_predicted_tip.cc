/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edsculpt
 *
 * -=S=- the predicted tip (`sharit_gp_predicted_tip.hh`, switch `gp_predicted_tip`).
 */

#include "sharit_gp_predicted_tip.hh"

#if defined(WITH_APPLE_CROSSPLATFORM)

#  include <algorithm>
#  include <cmath>
#  include <cstdio>

#  include "BLI_math_matrix.hh"
#  include "BLI_math_constants.hh"
#  include "BLI_math_vector.hh"
#  include "BLI_math_vector_c.hh"
#  include "BLI_rect.hh"
#  include "BLI_sharit_switch.hh"

#  include "DNA_brush_types.h"
#  include "DNA_grease_pencil_types.h"
#  include "DNA_material_types.h"
#  include "DNA_view3d_types.h"
#  include "DNA_windowmanager_types.h"

#  include "BKE_brush.hh"
#  include "BKE_colortools.hh"
#  include "BKE_grease_pencil.hh"
#  include "BKE_material.hh"
#  include "BKE_paint.hh"
#  include "BKE_wm_runtime.hh"

#  include "IMB_colormanagement.hh"

#  include "GPU_immediate.hh"

#  include "ED_grease_pencil.hh"
#  include "ED_view3d.hh"

#  include "WM_sharit_pencil.hh" /* gp-input: the predictions, pressure as the events'. */
#  include "WM_types.hh"

#  include "editors/sculpt_paint/paint_cursor.hh"

#  include "../../grease_pencil/intern/sharit_gp_live_ink.hh"
#  include "grease_pencil_intern.hh"


namespace blender::ed::sculpt_paint {

/** The length of motion the tip may show: ~1.5 refreshes of a 120 Hz display. */
static constexpr double CLAMP_SECONDS = 1.5 / 120.0;
static constexpr int MAX_PREDICTED = 16;

/** The Draw tool's newest sample's pressure (main thread only). */
static float g_sample_pressure = 1.0f;

void sharit_gp_predicted_tip_sample(const float pressure)
{
  g_sample_pressure = pressure;
}

static void refused(const char *why)
{
  sharit::note_set("gp_predicted_tip.why", why);
  sharit::counter_add("gp_predicted_tip.refused");
}

/** The radius in px Grease Pencil's vertex shader draws a stored radius at
 * (`draw_grease_pencil_lib.glsl`: gpencil_stroke_thickness_modulate, `radius1 = ... / 2.0`,
 * ndc_and_radius_to_screen_space; as gp-wetink's live ink computes it). */
static float displayed_radius_px(const RegionView3D &rv3d,
                                 const ARegion &region,
                                 const float4x4 &to_world,
                                 const float3 &world_position,
                                 const float radius)
{
  const float3x3 m3 = float3x3(to_world);
  const float scaled = math::length(m3 * float3(radius * float(M_SQRT1_3)));
  const float w = mul_project_m4_v3_zfac(rv3d.persmat, world_position);
  if (!(w > 1e-8f)) {
    return 0.0f;
  }
  return scaled * rv3d.winmat[1][1] * float(region.winy) / 2.0f / w;
}

void sharit_gp_predicted_tip_draw(PaintCursorContext &pcontext)
{
  if (!sharit::switch_on("gp_predicted_tip", false)) {
    return;
  }
  /* gp-wetink's live ink owns the stroke: it draws its own predicted tip on its layer. */
  if (ed::greasepencil::sharit_gp_live_ink_active()) {
    refused("live ink draws the tip");
    return;
  }
  Object *object = pcontext.object;
  Brush *brush = pcontext.brush;
  Paint *paint = pcontext.paint;
  ARegion *region = pcontext.region;
  if (object == nullptr || object->type != OB_GREASE_PENCIL || brush == nullptr ||
      brush->gpencil_settings == nullptr || paint == nullptr || region == nullptr ||
      pcontext.vc.rv3d == nullptr || pcontext.win == nullptr || pcontext.win->runtime->eventstate == nullptr)
  {
    refused("no draw context");
    return;
  }
  GreasePencil &grease_pencil = *id_cast<GreasePencil *>(object->data);
  const BrushGpencilSettings &settings = *brush->gpencil_settings;
  if (brush->gpencil_brush_type != GPAINT_BRUSH_TYPE_DRAW || grease_pencil.runtime->temp_use_eraser)
  {
    refused("not the draw brush");
    return;
  }
  if ((settings.flag & GP_BRUSH_STABILIZE_MOUSE) || (brush->flag & BRUSH_SMOOTH_STROKE)) {
    refused("stabilizer");
    return;
  }

  /* What the stroke is drawn with. */
  Material *material = BKE_grease_pencil_object_material_from_brush_get(object, brush);
  if (material == nullptr) {
    material = BKE_material_default_gpencil();
  }
  const MaterialGPencilStyle *gp_style = material ? material->gp_style : nullptr;
  if (gp_style == nullptr || (settings.flag2 & GP_BRUSH_USE_STROKE) == 0 ||
      !(gp_style->stroke_rgba[3] > 0.0f))
  {
    refused("no stroke");
    return;
  }
  if (gp_style->mode != GP_MATERIAL_MODE_LINE ||
      gp_style->stroke_style != GP_MATERIAL_STROKE_STYLE_SOLID)
  {
    refused("textured material");
    return;
  }
  if ((settings.flag2 & GP_BRUSH_USE_FILL) && gp_style->fill_style != GP_MATERIAL_FILL_STYLE_SOLID)
  {
    refused("gradient or textured fill");
    return;
  }
  if (gp_style->flag & (GP_MATERIAL_HIDE | GP_MATERIAL_IS_STROKE_HOLDOUT)) {
    refused("hidden or holdout material");
    return;
  }
  const bke::greasepencil::Layer *layer = grease_pencil.get_active_layer();
  if (layer == nullptr || layer->blend_mode != GP_LAYER_BLEND_NONE) {
    refused("layer blend mode");
    return;
  }

  /* The prediction. */
  float xy[MAX_PREDICTED][2];
  float pressure[MAX_PREDICTED];
  double time[MAX_PREDICTED];
  const int n = WM_sharit_pencil_predicted(xy, pressure, time, MAX_PREDICTED);
  if (n <= 0) {
    sharit::counter_add("gp_predicted_tip.none");
    return;
  }

  /* From the newest real sample (the cursor's position, window px) to the furthest prediction,
   * clamped to ~1.5 refreshes of the predictions' own speed. */
  const float2 start = float2(pcontext.mval);
  float2 end = float2(xy[n - 1][0], xy[n - 1][1]);
  if (n >= 2) {
    const double dt = time[n - 1] - time[0];
    if (dt > 0.0) {
      const float speed = math::distance(float2(xy[0][0], xy[0][1]), end) / float(dt);
      const float max_len = speed * float(CLAMP_SECONDS);
      const float len = math::distance(start, end);
      if (len > max_len) {
        end = (len > 0.0f) ? start + (end - start) * (max_len / len) : start;
      }
    }
  }
  {
    /* For the tests: the drawn length and the unclamped one, px. */
    char text[64];
    snprintf(text,
             sizeof(text),
             "%.2f %.2f",
             math::distance(start, end),
             math::distance(start, float2(xy[n - 1][0], xy[n - 1][1])));
    sharit::note_set("gp_predicted_tip.length", text);
  }
  if (math::distance(start, end) < 0.5f) {
    sharit::counter_add("gp_predicted_tip.short");
    return;
  }

  /* The radius at the newest real pressure, as the draw tool stores it and the engine shows it. */
  const ed::greasepencil::DrawingPlacement placement(
      *pcontext.scene, *region, *pcontext.vc.v3d, *object, layer);
  const float2 coordinate = start - float2(region->winrct.xmin, region->winrct.ymin);
  bool clipped = false;
  const float3 pos = placement.project(coordinate, clipped);
  if (clipped) {
    refused("clipped");
    return;
  }
  const float4x4 to_world = placement.to_world_space();
  const float3 world = math::transform_point(to_world, pos);
  const float real_pressure = g_sample_pressure;
  const float radius = ed::greasepencil::radius_from_input_sample(pcontext.vc.rv3d,
                                                                  region,
                                                                  *paint,
                                                                  brush,
                                                                  real_pressure,
                                                                  pos,
                                                                  to_world,
                                                                  &settings);
  const float radius_px = displayed_radius_px(
      *pcontext.vc.rv3d, *region, object->object_to_world(), world, radius);
  if (!(radius_px >= 0.5f)) {
    refused("radius below half a pixel");
    return;
  }

  /* The colour: the brush's vertex colour or the material's stroke colour (as the paint cursor
   * shows it), and the stroke's opacity at the newest pressure. */
  float3 color;
  if (greasepencil::brush_using_vertex_color(pcontext.scene->toolsettings->gp_paint, brush)) {
    color = BKE_brush_color_get(paint, brush);
  }
  else {
    color = float4(gp_style->stroke_rgba).xyz();
  }
  IMB_colormanagement_scene_linear_to_srgb_v3(color, color);
  const float opacity = ed::greasepencil::opacity_from_input_sample(
                            real_pressure, *paint, brush, &settings) *
                        gp_style->stroke_rgba[3] * layer->opacity;

  /* One convex shape: the segment's body and a round cap at its end (none at the start, where
   * Blender's own round tip is), so no pixel of the tip is drawn twice. */
  const float2 dir = math::normalize(end - start);
  const float2 side = float2(-dir.y, dir.x) * radius_px;
  constexpr int CAP_SEGMENTS = 12;
  immUniformColor4f(color.x, color.y, color.z, std::clamp(opacity, 0.0f, 1.0f));
  immBegin(GPU_PRIM_TRI_FAN, 4 + CAP_SEGMENTS);
  immVertex2fv(pcontext.pos, start);
  immVertex2fv(pcontext.pos, start + side);
  for (int i = 0; i <= CAP_SEGMENTS; i++) {
    /* From +side round the front to -side. */
    const float a = float(M_PI) * float(i) / float(CAP_SEGMENTS);
    const float2 p = end + side * std::cos(a) + dir * radius_px * std::sin(a);
    immVertex2fv(pcontext.pos, p);
  }
  immVertex2fv(pcontext.pos, start - side);
  immEnd();
  sharit::counter_add("gp_predicted_tip.drawn");
}

}  // namespace blender::ed::sculpt_paint

#else

namespace blender::ed::sculpt_paint {
void sharit_gp_predicted_tip_draw(PaintCursorContext & /*pcontext*/) {}
void sharit_gp_predicted_tip_sample(const float /*pressure*/) {}
}  // namespace blender::ed::sculpt_paint

#endif
