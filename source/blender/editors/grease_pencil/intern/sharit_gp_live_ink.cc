/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edgreasepencil
 *
 * -=S=- live ink, Blender's side (see `sharit_gp_live_ink.hh` and
 * `notes/gp-wetink-design-1210.md` §2-3). Every number the ink draws with comes from the functions
 * Blender's paint operator and Grease Pencil engine use; where the ink can't match them it refuses
 * and Blender's path draws the stroke as without it.
 */

#include "sharit_gp_live_ink.hh"

#if defined(WITH_APPLE_CROSSPLATFORM)

#  include <algorithm>
#  include <chrono>
#  include <cmath>
#  include <cstdio>
#  include <cstring>
#  include <string>

#  include "BLI_listbase.hh"
#  include "BLI_math_matrix.hh"
#  include "BLI_math_vector.hh"
#  include "BLI_math_vector_c.hh"
#  include "BLI_rect.hh"
#  include "BLI_sharit_switch.hh"
#  include "BLI_string.hh"
#  include "BLI_string_utf8.hh"

#  include "DNA_brush_types.h"
#  include "DNA_camera_types.h"
#  include "DNA_grease_pencil_types.h"
#  include "DNA_layer_types.h"
#  include "DNA_material_types.h"
#  include "DNA_modifier_types.h"
#  include "DNA_object_types.h"
#  include "DNA_scene_types.h"
#  include "DNA_screen_types.h"
#  include "DNA_shader_fx_types.h"
#  include "DNA_space_types.h"
#  include "DNA_userdef_types.h"
#  include "DNA_view3d_types.h"
#  include "DNA_windowmanager_types.h"
#  include "DNA_workspace_types.h"

#  include "BKE_brush.hh"
#  include "BKE_camera.h"
#  include "BKE_colortools.hh"
#  include "BKE_context.hh"
#  include "BKE_curves.hh"
#  include "BKE_global.hh"
#  include "BKE_grease_pencil.hh"
#  include "BKE_layer.hh"
#  include "BKE_main.hh"
#  include "BKE_material.hh"
#  include "BKE_paint.hh"
#  include "BKE_scene.hh"
#  include "BKE_screen.hh"
#  include "BKE_wm_runtime.hh"

#  include "DEG_depsgraph_query.hh"

#  include "IMB_colormanagement.hh"

#  include "ED_grease_pencil.hh"
#  include "ED_view3d.hh"

#  include "WM_api.hh"

#  include "../../../../../intern/ghost/intern/GHOST_LiveInkIOS.h"

namespace blender {
/* `windowmanager/wm_event_system.hh` (not on the editors' include path). */
float wm_pressure_curve(float raw_pressure);
}  // namespace blender

namespace blender::ed::greasepencil {

static bool switch_on()
{
  /* One owner of the default: the ink's own read (`GHOST_LiveInkIOS.mm`). */
  return GHOST_iosLiveInkOn();
}

/** The radius in px Grease Pencil's vertex shader draws a stored radius at: object scale,
 * `winmat[1][1]` and the viewport height, over `w` and halved (`draw_grease_pencil_lib.glsl`:
 * gpencil_stroke_thickness_modulate, `radius1 = ... / 2.0`, ndc_and_radius_to_screen_space). */
static float displayed_radius_px(const RegionView3D &rv3d,
                                 const ARegion &region,
                                 const Object &ob,
                                 const float3 &world_position,
                                 const float radius)
{
  const float3x3 obmat3 = float3x3(ob.object_to_world());
  const float scaled = math::length(obmat3 * float3(radius * float(M_SQRT1_3)));
  const float w = mul_project_m4_v3_zfac(rv3d.persmat, world_position);
  if (!(w > 1e-8f)) {
    return 0.0f;
  }
  return scaled * rv3d.winmat[1][1] * float(region.winy) / 2.0f / w;
}

/** The view settings the viewport's colour management uses (`draw_color_management.cc`
 * drw_color_management_type_for_v3d and viewport_settings_apply). */
static void viewport_view_settings(const Scene &scene,
                                   const View3D &v3d,
                                   ColorManagedViewSettings &r_settings)
{
  const bool use_workbench = BKE_scene_uses_blender_workbench(&scene);
  const bool use_scene_lights = V3D_USES_SCENE_LIGHTS(&v3d);
  const bool use_scene_world = V3D_USES_SCENE_WORLD(&v3d);
  if ((use_workbench && v3d.shading.type == OB_RENDER) || use_scene_lights || use_scene_world) {
    r_settings = scene.view_settings;
    return;
  }
  BKE_color_managed_view_settings_init(&r_settings, &scene.display_settings, nullptr);
  if (v3d.shading.type >= OB_MATERIAL) {
    STRNCPY_UTF8(r_settings.view_transform, scene.view_settings.view_transform);
    STRNCPY_UTF8(r_settings.look, scene.view_settings.look);
  }
}

/** Whether the paint mode's brush draws vertex colour (`paint_common.cc`
 * brush_using_vertex_color). */
static bool brush_uses_vertex_color(const GpPaint &gp_paint, const Brush &brush)
{
  const int brush_draw_mode = brush.gpencil_settings->brush_draw_mode;
  if (brush_draw_mode != GP_BRUSH_MODE_ACTIVE) {
    return brush_draw_mode == GP_BRUSH_MODE_VERTEXCOLOR;
  }
  return gp_paint.mode == GPPAINT_FLAG_USE_VERTEXCOLOR;
}

struct ArmPlace {
  Scene *scene = nullptr;
  ViewLayer *view_layer = nullptr;
  Object *ob = nullptr;
  ScrArea *area = nullptr;
  ARegion *region = nullptr;
  View3D *v3d = nullptr;
  RegionView3D *rv3d = nullptr;
};

/** The one 3D view of \a win that can take ink, or the reason there is none. */
static const char *find_place(bContext *C, wmWindow *win, ArmPlace &r_place)
{
  wmWindowManager *wm = CTX_wm_manager(C);
  if (wm == nullptr || !wm->windows.is_single()) {
    return "more than one window";
  }
  r_place.scene = WM_window_get_active_scene(win);
  r_place.view_layer = WM_window_get_active_view_layer(win);
  if (r_place.scene == nullptr || r_place.view_layer == nullptr) {
    return "no scene";
  }
  BKE_view_layer_synced_ensure(*CTX_data_main(C), r_place.scene, r_place.view_layer);
  r_place.ob = BKE_view_layer_active_object_get(r_place.view_layer);
  if (r_place.ob == nullptr || r_place.ob->type != OB_GREASE_PENCIL ||
      r_place.ob->mode != OB_MODE_PAINT_GREASE_PENCIL)
  {
    return "not Grease Pencil Draw Mode";
  }
  bScreen *screen = WM_window_get_active_screen(win);
  int views = 0;
  for (ScrArea &area : screen->areabase) {
    if (area.spacetype != SPACE_VIEW3D) {
      continue;
    }
    views++;
    r_place.area = &area;
  }
  if (views != 1) {
    return views == 0 ? "no 3D view" : "more than one 3D view";
  }
  int windows = 0;
  for (ARegion &region : r_place.area->regionbase) {
    if (region.regiontype == RGN_TYPE_WINDOW) {
      windows++;
      r_place.region = &region;
    }
  }
  if (windows != 1 || r_place.region->regiondata == nullptr) {
    return "quad view";
  }
  r_place.v3d = reinterpret_cast<View3D *>(r_place.area->spacedata.first());
  r_place.rv3d = static_cast<RegionView3D *>(r_place.region->regiondata);
  const bToolRef *tool = r_place.area->runtime.tool;
  if (tool == nullptr || !STREQ(tool->idname, "builtin.brush")) {
    return "not the brush tool";
  }
  return nullptr;
}

/** Fills \a st for the place, or returns why the ink can't match Blender there. */
static const char *compute_style(const ArmPlace &place, wmWindow *win, GHOST_LiveInkStyle &st)
{
  const Scene &scene = *place.scene;
  Object &ob = *place.ob;
  const View3D &v3d = *place.v3d;
  const RegionView3D &rv3d = *place.rv3d;
  const ARegion &region = *place.region;
  ToolSettings *ts = scene.toolsettings;
  if (ts == nullptr || ts->gp_paint == nullptr) {
    return "no paint settings";
  }
  GpPaint &gp_paint = *ts->gp_paint;
  Paint &paint = gp_paint.paint;
  Brush *brush = BKE_paint_brush(&paint);
  if (brush == nullptr || brush->gpencil_settings == nullptr) {
    return "no brush";
  }
  BrushGpencilSettings &settings = *brush->gpencil_settings;

  /* The brush (paint.cc: what it does that the ink doesn't). */
  if (brush->gpencil_brush_type != GPAINT_BRUSH_TYPE_DRAW) {
    return "brush is not a draw brush";
  }
  if ((settings.flag2 & GP_BRUSH_USE_STROKE) == 0) {
    return "brush makes no stroke";
  }
  if (settings.flag2 & GP_BRUSH_USE_FILL) {
    return "brush fills";
  }
  if (settings.flag & GP_BRUSH_GROUP_RANDOM) {
    return "brush randomizes";
  }
  if (BKE_brush_color_jitter_get_settings(&paint, brush).has_value()) {
    return "brush colour jitter";
  }
  if ((settings.flag & GP_BRUSH_STABILIZE_MOUSE) || (brush->flag & BRUSH_SMOOTH_STROKE)) {
    return "stabilizer";
  }
  if (settings.draw_angle_factor > 0.0f) {
    return "brush angle factor";
  }
  if (settings.aspect_ratio[0] != settings.aspect_ratio[1]) {
    return "brush aspect";
  }
  if (settings.caps_type != GP_STROKE_CAP_TYPE_ROUND) {
    return "flat caps";
  }
  if (ts->gpencil_flags & GP_TOOL_FLAG_PAINT_ONBACK) {
    return "draw on back";
  }

  /* The material (gpencil_draw_data.cc, gpencil_frag.glsl). */
  Material *material = BKE_grease_pencil_object_material_from_brush_get(&ob, brush);
  if (material == nullptr) {
    material = BKE_material_default_gpencil();
  }
  const MaterialGPencilStyle *gp_style = material ? material->gp_style : nullptr;
  if (gp_style == nullptr) {
    return "no material";
  }
  if (gp_style->mode != GP_MATERIAL_MODE_LINE) {
    return "dots or squares";
  }
  if (gp_style->stroke_style != GP_MATERIAL_STROKE_STYLE_SOLID) {
    return "textured stroke";
  }
  if (gp_style->flag & (GP_MATERIAL_HIDE | GP_MATERIAL_DISABLE_STENCIL |
                        GP_MATERIAL_IS_STROKE_HOLDOUT))
  {
    return "material hidden, self overlap or holdout";
  }
  if (!(gp_style->stroke_rgba[3] > 0.0f)) {
    return "stroke alpha 0";
  }

  /* The layer and the object (gpencil_cache_utils.cc, gpencil_engine_c.cc). */
  const GreasePencil &grease_pencil = *id_cast<const GreasePencil *>(ob.data);
  const bke::greasepencil::Layer *layer = grease_pencil.get_active_layer();
  if (layer == nullptr || !layer->is_visible() || layer->is_locked()) {
    return "no visible unlocked active layer";
  }
  if (layer->opacity < 1.0f) {
    return "layer opacity";
  }
  if (layer->blend_mode != GP_LAYER_BLEND_NONE) {
    return "layer blend mode";
  }
  if (layer->use_masks() && !layer->masks.is_empty()) {
    return "layer masks";
  }
  {
    bool above = false;
    for (const bke::greasepencil::Layer *other : grease_pencil.layers()) {
      if (other == layer) {
        above = true;
        continue;
      }
      if (!above || !other->is_visible()) {
        continue;
      }
      const bke::greasepencil::Drawing *drawing = grease_pencil.get_drawing_at(*other,
                                                                               scene.r.cfra);
      if (drawing && drawing->strokes().curves_num() > 0) {
        return "a layer with strokes above the active one";
      }
    }
  }
  if (v3d.shading.type > OB_SOLID && (layer->base.flag & GP_LAYER_TREE_NODE_USE_LIGHTS) &&
      (ob.dtx & OB_USE_GPENCIL_LIGHTS))
  {
    return "lights on the stroke";
  }
  for (const ModifierData &md : ob.modifiers) {
    if (md.mode & eModifierMode_Realtime) {
      return "modifier";
    }
  }
  for (const ShaderFxData &fx : ob.shader_fx) {
    if (fx.mode & eShaderFxMode_Realtime) {
      return "visual effect";
    }
  }
  for (Base &base : *BKE_view_layer_object_bases_get(place.view_layer)) {
    if (base.object == &ob || !BASE_VISIBLE(&v3d, &base)) {
      continue;
    }
    if (!ELEM(base.object->type, OB_CAMERA, OB_LAMP, OB_EMPTY, OB_SPEAKER, OB_LIGHTPROBE)) {
      return "another visible object";
    }
  }

  /* The view. */
  if (v3d.shading.type == OB_RENDER || v3d.shading.type == OB_WIRE) {
    return "rendered or wireframe shading";
  }
  if (v3d.shading.type == OB_SOLID && v3d.shading.color_type != V3D_SHADING_MATERIAL_COLOR) {
    return "solid shading not by material";
  }
  if (XRAY_ENABLED(&v3d) && XRAY_ALPHA(&v3d) < 1.0f) {
    return "x-ray";
  }
  if (rv3d.persp == RV3D_CAMOB && (rv3d.camroll != 0.0f || (rv3d.rflag & RV3D_FLIP_X))) {
    return "camera roll or flip";
  }

  Depsgraph *depsgraph = BKE_scene_get_depsgraph(place.scene, place.view_layer);
  if (depsgraph == nullptr) {
    return "no depsgraph";
  }
  const Object *ob_eval = DEG_get_evaluated(depsgraph, &ob);
  if (ob_eval == nullptr) {
    return "no evaluated object";
  }
  const DrawingPlacement placement(scene, region, v3d, *ob_eval, layer);
  if (placement.use_project_to_surface() || placement.use_project_to_stroke()) {
    return "surface or stroke placement";
  }

  std::memset(&st, 0, sizeof(st));

  /* Radius: the operator's stored radius (radius_from_input_sample) as the engine draws it, at
   * pressure 1 without the size curve; affine in window px for a placement plane. */
  const bool size_pressure = BKE_brush_use_size_pressure(brush);
  if (settings.curve_sensitivity) {
    BKE_curvemapping_init(settings.curve_sensitivity);
  }
  if (settings.curve_strength) {
    BKE_curvemapping_init(settings.curve_strength);
  }
  const float curve_at_1 = size_pressure ?
                               BKE_curvemapping_evaluateF(settings.curve_sensitivity, 0, 1.0f) :
                               1.0f;
  if (!(curve_at_1 > 1e-4f)) {
    return "size curve 0 at full pressure";
  }
  const float4x4 to_world = placement.to_world_space();
  const float winx = float(region.winx), winy = float(region.winy);
  const float2 probes[4] = {float2(0.25f * winx, 0.25f * winy),
                            float2(0.75f * winx, 0.25f * winy),
                            float2(0.25f * winx, 0.75f * winy),
                            float2(0.75f * winx, 0.75f * winy)};
  float px[4];
  for (int i = 0; i < 4; i++) {
    const float3 position = placement.project(probes[i]);
    const float stored = radius_from_input_sample(
                             &rv3d, &region, paint, brush, 1.0f, position, to_world, &settings) /
                         curve_at_1;
    px[i] = displayed_radius_px(
        rv3d, region, ob, math::transform_point(to_world, position), stored);
    if (!(px[i] > 0.0f) || !std::isfinite(px[i])) {
      return "radius not drawable";
    }
  }
  {
    /* Window px of the probes; solve r = a*x + b*y + c from the first three. */
    const float x0 = probes[0].x + region.winrct.xmin, y0 = probes[0].y + region.winrct.ymin;
    const float x1 = probes[1].x + region.winrct.xmin;
    const float y2 = probes[2].y + region.winrct.ymin;
    const float a = (px[1] - px[0]) / (x1 - x0);
    const float b = (px[2] - px[0]) / (y2 - y0);
    const float c = px[0] - a * x0 - b * y0;
    st.radius_affine[0] = a;
    st.radius_affine[1] = b;
    st.radius_affine[2] = c;
    const float x3 = probes[3].x + region.winrct.xmin, y3 = probes[3].y + region.winrct.ymin;
    const float predicted = a * x3 + b * y3 + c;
    if (std::abs(predicted - px[3]) > 0.005f * px[3]) {
      return "radius not affine on screen";
    }
  }

  /* Pressure curves, as tables (checked between entries), of the pressure the brush sees. The
   * ink gets the Pencil's raw pressure (its samples and the predicted ones alike,
   * `GHOST_WindowIOS.mm`); Blender's stroke gets every event's through #wm_pressure_curve (the
   * Preferences' Input > Tablet threshold and softness). The ink applies the same two numbers to
   * each sample before it reads the tables (not folded into the tables: a softness curve is too
   * steep at 0 for them), so the ink's width and opacity are the stroke's. */
  st.pressure_max = U.pressure_threshold_max;
  st.pressure_exponent = (U.pressure_softness != 0.0f) ? powf(4.0f, -U.pressure_softness) : 1.0f;
  float max_error = 0.0f;
  for (int i = 0; i < GHOST_LIVE_INK_CURVE_LEN; i++) {
    const float p = float(i) / float(GHOST_LIVE_INK_CURVE_LEN - 1);
    st.radius_curve[i] = size_pressure ?
                             BKE_curvemapping_evaluateF(settings.curve_sensitivity, 0, p) :
                             1.0f;
    st.opacity_curve[i] = opacity_from_input_sample(p, paint, brush, &settings);
  }
  for (int i = 0; i + 1 < GHOST_LIVE_INK_CURVE_LEN; i++) {
    const float p = (float(i) + 0.5f) / float(GHOST_LIVE_INK_CURVE_LEN - 1);
    const float r = size_pressure ?
                        BKE_curvemapping_evaluateF(settings.curve_sensitivity, 0, p) :
                        1.0f;
    const float o = opacity_from_input_sample(p, paint, brush, &settings);
    max_error = std::max({max_error,
                          std::abs(r - 0.5f * (st.radius_curve[i] + st.radius_curve[i + 1])),
                          std::abs(o - 0.5f * (st.opacity_curve[i] + st.opacity_curve[i + 1]))});
  }
  if (max_error > 0.002f) {
    return "pressure curve too sharp for the table";
  }
  st.hardness = settings.hardness;

  /* Colour: gpencil_vert.glsl gpencil_color_output for a solid stroke (layer tint is zero
   * outside onion skin; layer opacity is 1 here), then the viewport's view transform. */
  float4 color = float4(gp_style->stroke_rgba);
  if (brush_uses_vertex_color(gp_paint, *brush)) {
    const float3 vertex = BKE_brush_color_get(&paint, brush);
    const float factor = settings.vertex_factor * v3d.overlay.gpencil_vertex_paint_opacity;
    color.x = color.x + (vertex.x - color.x) * factor;
    color.y = color.y + (vertex.y - color.y) * factor;
    color.z = color.z + (vertex.z - color.z) * factor;
  }
  {
    ColorManagedViewSettings view_settings;
    viewport_view_settings(scene, v3d, view_settings);
    const float pixel[4] = {color.x, color.y, color.z, 1.0f};
    float display[4];
    IMB_colormanagement_pixel_to_display_space_v4(
        display, pixel, &view_settings, &scene.display_settings);
    st.color[0] = display[0];
    st.color[1] = display[1];
    st.color[2] = display[2];
    st.color[3] = color.w;
  }

  /* Where it may draw: the region, inside the camera's passepartout (view3d_draw.cc
   * drawviewborder), minus regions drawn over it. */
  float clip[4] = {float(region.winrct.xmin),
                   float(region.winrct.ymin),
                   float(region.winrct.xmax + 1),
                   float(region.winrct.ymax + 1)};
  if (rv3d.persp == RV3D_CAMOB && v3d.camera && v3d.camera->type == OB_CAMERA) {
    const Camera *camera = id_cast<const Camera *>(v3d.camera->data);
    if ((camera->flag & CAM_SHOWPASSEPARTOUT) && camera->passepartalpha > 0.000001f &&
        (v3d.flag2 & V3D_SHOW_CAMERA_PASSEPARTOUT))
    {
      const rctf border = BKE_camera_view_border(
          &scene, depsgraph, &v3d, &rv3d, region.winx, region.winy, false, false, true);
      const float x1i = float(int(border.xmin - 1.0001f));
      const float y1i = float(int(border.ymin - 1.0001f));
      const float x2i = float(int(border.xmax + (1.0f - 0.0001f)));
      const float y2i = float(int(border.ymax + (1.0f - 0.0001f)));
      clip[0] = std::max(clip[0], region.winrct.xmin + x1i);
      clip[1] = std::max(clip[1], region.winrct.ymin + y1i);
      clip[2] = std::min(clip[2], region.winrct.xmin + x2i);
      clip[3] = std::min(clip[3], region.winrct.ymin + y2i);
    }
  }
  std::copy(clip, clip + 4, st.clip);
  for (const ARegion &other_region : place.area->regionbase) {
    const ARegion *other = &other_region;
    if (other == &region || !other->overlap || other->runtime == nullptr ||
        !other->runtime->visible || (other->flag & RGN_FLAG_HIDDEN))
    {
      continue;
    }
    if (!BLI_rcti_isect(&other->winrct, &region.winrct, nullptr)) {
      continue;
    }
    if (st.exclude_len >= GHOST_LIVE_INK_MAX_EXCLUDE) {
      return "too many regions over the view";
    }
    float *e = st.exclude[st.exclude_len++];
    e[0] = float(other->winrct.xmin);
    e[1] = float(other->winrct.ymin);
    e[2] = float(other->winrct.xmax + 1);
    e[3] = float(other->winrct.ymax + 1);
  }
  st.window_height = WM_window_native_pixel_y(win);
  return nullptr;
}

static bool g_armed = false;
static std::string g_last_refusal;

const char *sharit_gp_live_ink_arm(bContext *C, wmWindow *win)
{
  if (!switch_on()) {
    if (g_armed) {
      GHOST_iosLiveInkArm(win ? win->runtime->ghostwin : nullptr, nullptr);
      g_armed = false;
    }
    return nullptr;
  }
  if (win == nullptr) {
    if (g_armed) {
      GHOST_iosLiveInkArm(nullptr, nullptr);
      g_armed = false;
    }
    g_last_refusal = "no window";
    return "no window";
  }
  /* What the arm costs the main thread each redraw (gp-present's review): `gp_counters` sums. */
  const auto t0 = std::chrono::steady_clock::now();
  ArmPlace place;
  const char *reason = find_place(C, win, place);
  GHOST_LiveInkStyle st;
  if (reason == nullptr) {
    reason = compute_style(place, win, st);
  }
  sharit::counter_add("gp_live_ink.arm_us",
                      int(std::chrono::duration_cast<std::chrono::microseconds>(
                              std::chrono::steady_clock::now() - t0)
                              .count()));
  sharit::counter_add("gp_live_ink.arms", 1);
  g_last_refusal = reason ? reason : "";
  if (reason) {
    if (g_armed) {
      GHOST_iosLiveInkArm(win->runtime->ghostwin, nullptr);
      g_armed = false;
    }
    return reason;
  }
  GHOST_iosLiveInkArm(win->runtime->ghostwin, &st);
  g_armed = true;
  return nullptr;
}

void sharit_gp_live_ink_stroke_begin(const bContext &C)
{
  if (!switch_on()) {
    return;
  }
  bContext *C_mut = const_cast<bContext *>(&C);
  wmWindow *win = CTX_wm_window(C_mut);
  bool accepted = false;
  if (win) {
    accepted = sharit_gp_live_ink_arm(C_mut, win) == nullptr;
  }
  GHOST_iosLiveInkStrokeBegin(accepted);
}

void sharit_gp_live_ink_step(const bContext &C,
                             const float3 &position,
                             const float radius,
                             const float opacity,
                             const float4x4 &layer_to_world)
{
  if (!switch_on()) {
    return;
  }
  const ARegion *region = CTX_wm_region(&C);
  const RegionView3D *rv3d = CTX_wm_region_view3d(&C);
  const Object *ob = CTX_data_active_object(&C);
  if (region == nullptr || rv3d == nullptr || ob == nullptr) {
    GHOST_iosLiveInkStep(nullptr);
    return;
  }
  const float3 world = math::transform_point(layer_to_world, position);
  float2 region_xy;
  if (ED_view3d_project_float_global(region, world, region_xy, V3D_PROJ_TEST_NOP) !=
      V3D_PROJ_RET_OK)
  {
    GHOST_iosLiveInkStep(nullptr);
    return;
  }
  GHOST_LiveInkTip tip;
  tip.x = region_xy.x + float(region->winrct.xmin);
  tip.y = region_xy.y + float(region->winrct.ymin);
  tip.radius = displayed_radius_px(*rv3d, *region, *ob, world, std::max(radius, 0.0f));
  tip.opacity = opacity;
  GHOST_iosLiveInkStep(&tip);
}

void sharit_gp_live_ink_stroke_done()
{
  if (!switch_on()) {
    return;
  }
  GHOST_iosLiveInkStrokeDone();
}

bool sharit_gp_live_ink_active()
{
  return switch_on() && GHOST_iosLiveInkActive();
}

}  // namespace blender::ed::greasepencil

/** Tests (`_sharit_frame.gp_live_ink("arm")` through GHOST): arms from the first window as
 * the redraw hook would, and says what it armed or why it refused. */
extern "C" const char *SHARIT_gp_live_ink_arm_test()
{
  using namespace blender;
  static std::string text;
  Main *bmain = G_MAIN;
  if (bmain == nullptr) {
    return "refused: no main";
  }
  wmWindowManager *wm = bmain ? bmain->wm.first() : nullptr;
  wmWindow *win = wm ? wm->windows.first() : nullptr;
  if (win == nullptr) {
    return "refused: no window";
  }
  bContext *C = CTX_create();
  CTX_data_main_set(C, bmain);
  CTX_wm_manager_set(C, wm);
  CTX_wm_window_set(C, win);
  const char *reason = ed::greasepencil::sharit_gp_live_ink_arm(C, win);
  if (reason) {
    text = std::string("refused: ") + reason;
  }
  else if (!ed::greasepencil::switch_on()) {
    text = "off";
  }
  else {
    /* What was armed, for the test to check against Blender's own numbers. */
    ed::greasepencil::ArmPlace place;
    ed::greasepencil::find_place(C, win, place);
    GHOST_LiveInkStyle st;
    ed::greasepencil::compute_style(place, win, st);
    /* The tables as the ink reads them for a raw pressure of 0.5 (the Preferences' mapping
     * first, then between two entries). */
    const float half_f = wm_pressure_curve(0.5f) * float(GHOST_LIVE_INK_CURVE_LEN - 1);
    const int half_i = std::min(int(half_f), GHOST_LIVE_INK_CURVE_LEN - 2);
    const float half_t = half_f - float(half_i);
    const float half_radius = st.radius_curve[half_i] * (1.0f - half_t) +
                              st.radius_curve[half_i + 1] * half_t;
    const float half_opacity = st.opacity_curve[half_i] * (1.0f - half_t) +
                               st.opacity_curve[half_i + 1] * half_t;
    char buf[640];
    std::snprintf(buf,
                  sizeof(buf),
                  "armed color %.6f %.6f %.6f %.6f radius_affine %.8g %.8g %.8g "
                  "radius_curve_1 %.6f opacity_curve_1 %.6f hardness %.4f clip %.1f %.1f %.1f "
                  "%.1f exclude %d window_height %d radius_curve_half %.6f opacity_curve_half "
                  "%.6f",
                  st.color[0],
                  st.color[1],
                  st.color[2],
                  st.color[3],
                  st.radius_affine[0],
                  st.radius_affine[1],
                  st.radius_affine[2],
                  st.radius_curve[GHOST_LIVE_INK_CURVE_LEN - 1],
                  st.opacity_curve[GHOST_LIVE_INK_CURVE_LEN - 1],
                  st.hardness,
                  st.clip[0],
                  st.clip[1],
                  st.clip[2],
                  st.clip[3],
                  st.exclude_len,
                  st.window_height,
                  half_radius,
                  half_opacity);
    text = buf;
  }
  CTX_free(C);
  return text.c_str();
}

#else

namespace blender::ed::greasepencil {
const char *sharit_gp_live_ink_arm(bContext * /*C*/, wmWindow * /*win*/)
{
  return nullptr;
}
void sharit_gp_live_ink_stroke_begin(const bContext & /*C*/) {}
void sharit_gp_live_ink_step(const bContext & /*C*/,
                             const float3 & /*position*/,
                             float /*radius*/,
                             float /*opacity*/,
                             const float4x4 & /*layer_to_world*/)
{
}
void sharit_gp_live_ink_stroke_done() {}
bool sharit_gp_live_ink_active()
{
  return false;
}
}  // namespace blender::ed::greasepencil

#endif
