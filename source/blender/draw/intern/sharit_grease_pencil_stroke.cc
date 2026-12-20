/* SPDX-FileCopyrightText: 2026 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup draw
 *
 * -=S=-: the Grease Pencil stroke being drawn gets buffers of its own
 * (`sharit_grease_pencil_stroke.hh`).
 */

#include <algorithm>
#include <cstdio>
#include <cstring>

#include "BKE_attribute.hh"
#include "BKE_curves.hh"
#include "BKE_grease_pencil.hh"
#include "BKE_material.hh"
#include "BKE_sharit_gp_live_stroke.hh"

#include "BLI_array.hh"
#include "BLI_offset_indices.hh"
#include "BLI_sharit_dev_switch.hh"
#include "BLI_sharit_switch.hh"
#include "BLI_virtual_array.hh"

#include "DEG_depsgraph_query.hh"

#include "DNA_grease_pencil_types.h"
#include "DNA_material_types.h"
#include "DNA_object_types.h"

#include "DRW_render.hh"

#include "ED_grease_pencil.hh"

#include "GPU_batch.hh"
#include "GPU_index_buffer.hh"
#include "GPU_vertex_buffer.hh"

#include "MEM_guardedalloc.h"

#include "sharit_grease_pencil_stroke.hh"
#include "BKE_sharit_gp_timing.hh" /* -=S=-: the gp scoreboard. */

namespace blender::draw {

/** Whether it is on, and how often each kind of buffers was built (the whole object's, the kept
 * ones, the stroke's own), for the tests. */
static bool g_stroke_cache_enabled = true;
static int g_stroke_cache_counts[3] = {0, 0, 0};
/** -=S=- (`gp_reuse_build`): how often a stroke's kept buffers were the whole build already made. */
static int g_stroke_cache_counts_reused = 0;

void grease_pencil_stroke_cache_count_whole_build()
{
  g_stroke_cache_counts[0]++;
}

void grease_pencil_geom_buffers_free(GreasePencilGeomBuffers &buffers)
{
  GPU_BATCH_DISCARD_SAFE(buffers.batch);
  GPU_VERTBUF_DISCARD_SAFE(buffers.vbo);
  GPU_VERTBUF_DISCARD_SAFE(buffers.vbo_col);
  GPU_INDEXBUF_DISCARD_SAFE(buffers.ibo);
  buffers = {};
}

struct GreasePencilStrokeCacheDrawing {
  int layer_index;
  int frame_number;
  int onion_id;
  float4x4 layer_to_object;
  /** The curves the kept buffers were built from (the stroke's own drawing: without it). */
  bke::CurvesGeometry curves;
};

struct GreasePencilStrokeCacheMaterial {
  const Material *material;
  int flag;
  int mode;
  int placement_mode;
  int placement_count;

  friend bool operator==(const GreasePencilStrokeCacheMaterial &a,
                         const GreasePencilStrokeCacheMaterial &b) = default;
};

struct GreasePencilStrokeCache {
  /* What the kept buffers were built for. */
  const bke::greasepencil::Drawing *drawing_orig = nullptr;
  bool on_back = false;
  Vector<GreasePencilStrokeCacheDrawing> drawings;
  Vector<GreasePencilStrokeCacheMaterial> materials;
  GreasePencilGeomBuffers kept;

  /* -=S=- (12-10, `gp_reuse_build`): the kept buffers are a whole build made while no stroke was
   * drawn (#drawings: every visible drawing as it was then), waiting for the next stroke to start
   * (#is_whole_build). Until the evaluated data's batch cache that the build was made for lets go
   * of them (#kept_owned), that cache owns them and #whole_link is its field pointing here. The
   * draw tool's start checks that the stroke's drawing is still exactly what was built
   * (#whole_base_drawing). */
  bool is_whole_build = false;
  bool kept_owned = true;
  void **whole_link = nullptr;
  const bke::greasepencil::Drawing *whole_base_drawing = nullptr;
  int whole_base_drawing_index = -1;

  /* The stroke alone, and the curves of its drawing it was built from. */
  GreasePencilGeomBuffers stroke;
  bke::CurvesGeometry stroke_drawing_curves;
  /* -=S=- (`gp_live_stroke`): or the live stroke's version it was built from (0: not live). */
  uint64_t stroke_live_version = 0;

  GreasePencilStrokeSplit split = {};
};

/** Whether two curves hold the very same data: the same arrays, not equal ones. */
static bool curves_share_all_data(const bke::CurvesGeometry &a, const bke::CurvesGeometry &b)
{
  if (a.points_num() != b.points_num() || a.curves_num() != b.curves_num()) {
    return false;
  }
  if (a.curves_num() > 0 && a.offsets().data() != b.offsets().data()) {
    return false;
  }
  const bke::AttributeAccessor attributes_a = a.attributes();
  const bke::AttributeAccessor attributes_b = b.attributes();
  int count_b = 0;
  attributes_b.foreach_attribute([&](const bke::AttributeIter & /*iter*/) { count_b++; });
  int count_a = 0;
  bool same = true;
  attributes_a.foreach_attribute([&](const bke::AttributeIter &iter) {
    count_a++;
    const bke::GAttributeReader reader_a = iter.get();
    const bke::GAttributeReader reader_b = attributes_b.lookup(iter.name);
    if (!reader_a || !reader_b || reader_a.domain != reader_b.domain ||
        reader_a.varray.type() != reader_b.varray.type() ||
        reader_a.varray.size() != reader_b.varray.size())
    {
      same = false;
      iter.stop();
      return;
    }
    const CommonVArrayInfo info_a = reader_a.varray.common_info();
    const CommonVArrayInfo info_b = reader_b.varray.common_info();
    if (info_a.type != info_b.type) {
      same = false;
    }
    else if (info_a.type == CommonVArrayInfo::Type::Span) {
      same = info_a.data == info_b.data;
    }
    else if (info_a.type == CommonVArrayInfo::Type::Single) {
      same = reader_a.varray.type().is_equal(info_a.data, info_b.data);
    }
    else {
      same = false;
    }
    if (!same) {
      iter.stop();
    }
  });
  return same && count_a == count_b;
}

static Vector<GreasePencilStrokeCacheMaterial> stroke_cache_materials(Object &object)
{
  Vector<GreasePencilStrokeCacheMaterial> materials;
  for (const int i : IndexRange(object.totcol)) {
    const Material *material = BKE_object_material_get(&object, i + 1);
    const MaterialGPencilStyle *gp_style = BKE_gpencil_material_settings(&object, i + 1);
    materials.append({material,
                      int(gp_style->flag),
                      int(gp_style->mode),
                      int(gp_style->placement_mode),
                      int(gp_style->placement_count)});
  }
  return materials;
}

/** -=S=- (`gp_reuse_build_verify`, a test's check): the bytes of two builds' buffers. */
static bool geom_buffers_equal(const GreasePencilGeomBuffers &a, const GreasePencilGeomBuffers &b)
{
  if (a.verts_num != b.verts_num || a.triangles_num != b.triangles_num ||
      a.drawing_first_vert != b.drawing_first_vert ||
      a.drawing_curves_end_vert != b.drawing_curves_end_vert)
  {
    return false;
  }
  for (const auto &[va, vb] : {std::pair(a.vbo, b.vbo), std::pair(a.vbo_col, b.vbo_col)}) {
    if ((va == nullptr) != (vb == nullptr)) {
      return false;
    }
    if (va == nullptr) {
      continue;
    }
    const size_t size = va->size_used_get();
    if (size != vb->size_used_get()) {
      return false;
    }
    Array<char> da(size), db(size);
    GPU_vertbuf_read(va, da.data());
    GPU_vertbuf_read(vb, db.data());
    if (memcmp(da.data(), db.data(), size) != 0) {
      return false;
    }
  }
  if ((a.ibo == nullptr) != (b.ibo == nullptr)) {
    return false;
  }
  if (a.ibo != nullptr) {
    const size_t size = a.ibo->size_get();
    if (size != b.ibo->size_get()) {
      return false;
    }
    Array<uint32_t> da(size / 4 + 1, 0), db(size / 4 + 1, 0);
    a.ibo->read(da.data());
    b.ibo->read(db.data());
    if (memcmp(da.data(), db.data(), size) != 0) {
      return false;
    }
  }
  return true;
}

/**
 * -=S=- (`gp_reuse_build_verify`): builds the kept buffers as the stroke's start does without
 * `gp_reuse_build` (the stroke's drawing without the stroke, every other drawing as it is) and
 * compares them byte for byte with the whole build that is used instead. The answer goes to the
 * switches `gp_reuse_build_verified` (1: equal) and `gp_reuse_build_mismatch` (1: not).
 */
static void stroke_cache_verify_reuse(Object &ob,
                                      const GreasePencil &grease_pencil_eval,
                                      Span<ed::greasepencil::DrawingInfo> drawings,
                                      const int stroke_drawing_i,
                                      const bke::CurvesGeometry &curves,
                                      const bool on_back,
                                      const GreasePencilStrokeCache &cache)
{
  using namespace blender::bke::greasepencil;
  Drawing drawing_without;
  drawing_without.strokes_for_write() = bke::curves_copy_curve_selection(
      curves, IndexRange(on_back ? 1 : 0, curves.curves_num() - 1), {});
  drawing_without.tag_topology_changed();
  Vector<ed::greasepencil::DrawingInfo> kept_drawings;
  for (const int i : drawings.index_range()) {
    const ed::greasepencil::DrawingInfo &info = drawings[i];
    kept_drawings.append({(i == stroke_drawing_i) ? drawing_without : info.drawing,
                          info.layer_index,
                          info.frame_number,
                          info.onion_id});
  }
  GreasePencilGeomBuffers built;
  grease_pencil_geom_buffers_build(ob, grease_pencil_eval, kept_drawings, built);
  const bool equal = geom_buffers_equal(built, cache.kept);
  grease_pencil_geom_buffers_free(built);
  sharit::switch_set(equal ? "gp_reuse_build_verified" : "gp_reuse_build_mismatch", 1);
  if (!equal) {
    printf("-=S=- gp_reuse_build: the whole build differs from the kept build\n");
  }
}

void grease_pencil_stroke_cache_free(GreasePencil &grease_pencil_orig)
{
  if (grease_pencil_orig.runtime == nullptr ||
      grease_pencil_orig.runtime->stroke_batch_cache == nullptr)
  {
    return;
  }
  GreasePencilStrokeCache *cache = grease_pencil_orig.runtime->stroke_batch_cache;
  if (cache->kept_owned) {
    grease_pencil_geom_buffers_free(cache->kept);
  }
  else if (cache->whole_link != nullptr) {
    /* -=S=-: the batch cache keeps them, and no longer hands them over. */
    *cache->whole_link = nullptr;
  }
  grease_pencil_geom_buffers_free(cache->stroke);
  MEM_delete(cache);
  grease_pencil_orig.runtime->stroke_batch_cache = nullptr;
}

/** The drawing of the evaluated data that is the original data's \a drawing_orig. */
static const bke::greasepencil::Drawing *stroke_cache_drawing_eval(
    const GreasePencil &grease_pencil_orig,
    const GreasePencil &grease_pencil_eval,
    const bke::greasepencil::Drawing &drawing_orig)
{
  const Span<const GreasePencilDrawingBase *> drawings_orig = grease_pencil_orig.drawings();
  const Span<const GreasePencilDrawingBase *> drawings_eval = grease_pencil_eval.drawings();
  if (drawings_orig.size() != drawings_eval.size()) {
    return nullptr;
  }
  for (const int i : drawings_orig.index_range()) {
    if (drawings_orig[i]->type != GP_DRAWING || drawings_eval[i]->type != GP_DRAWING) {
      continue;
    }
    if (&reinterpret_cast<const GreasePencilDrawing *>(drawings_orig[i])->wrap() == &drawing_orig)
    {
      return &reinterpret_cast<const GreasePencilDrawing *>(drawings_eval[i])->wrap();
    }
  }
  return nullptr;
}

const GreasePencilStrokeSplit *DRW_cache_grease_pencil_stroke_split_get(const Scene *scene,
                                                                        Object *ob)
{
  using namespace blender::bke::greasepencil;
  GreasePencil &grease_pencil_eval = DRW_object_get_data_for_drawing<GreasePencil>(*ob);
  GreasePencil *grease_pencil_orig = DEG_get_original(&grease_pencil_eval);
  if (grease_pencil_orig == nullptr || grease_pencil_orig == &grease_pencil_eval ||
      grease_pencil_orig->runtime == nullptr)
  {
    return nullptr;
  }
  bke::GreasePencilRuntime &runtime = *grease_pencil_orig->runtime;
  const Drawing *drawing_orig = runtime.drawing_stroke_drawing;
  /* -=S=- (12-10, `gp_live_stroke`): the stroke grows in a geometry of its own, not in the
   * drawing (`BKE_sharit_gp_live_stroke.hh`): it is drawn after the drawing's last curve. */
  const bke::CurvesGeometry *live = runtime.sharit_live_stroke;
  const auto no_split = [&]() -> const GreasePencilStrokeSplit * {
    /* -=S=- (`gp_reuse_build`): a whole build waits for the next stroke. */
    const GreasePencilStrokeCache *cache = runtime.stroke_batch_cache;
    if (!(cache != nullptr && cache->is_whole_build && !runtime.is_drawing_stroke)) {
      grease_pencil_stroke_cache_free(*grease_pencil_orig);
    }
    return nullptr;
  };
  /* (Live, the stroke is drawn only so: the switches that turn the split off don't.) */
  if ((live == nullptr && (!g_stroke_cache_enabled || SHARIT_DEV_SWITCH("gp_stroke_kept_off_"))) ||
      !runtime.is_drawing_stroke || drawing_orig == nullptr)
  {
    return no_split();
  }

  /* The stroke's drawing as it is evaluated: the original's own arrays (no modifier made others)
   * with the stroke as its last curve, or its first. */
  const Drawing *drawing_eval = stroke_cache_drawing_eval(
      *grease_pencil_orig, grease_pencil_eval, *drawing_orig);
  if (drawing_eval == nullptr) {
    /* (Live: the stroke's drawing isn't shown, nor is the stroke.) */
    return no_split();
  }
  const bke::CurvesGeometry &curves = drawing_eval->strokes();
  /* Live, the kept buffers are the whole build of the drawings as evaluated, whatever they hold;
   * the stroke's come from the live geometry. */
  if (live != nullptr ?
          live->curves_num() != bke::greasepencil::sharit_live::STROKE_CURVE + 1 :
          (curves.curves_num() == 0 || curves.points_num() == 0 ||
           curves.positions().data() != drawing_orig->strokes().positions().data() ||
           curves.has_curve_with_type(
               {CURVE_TYPE_BEZIER, CURVE_TYPE_NURBS, CURVE_TYPE_CATMULL_ROM})))
  {
    return no_split();
  }
  const bool on_back = runtime.drawing_stroke_on_back;
  const int stroke_curve = live ? curves.curves_num() : (on_back ? 0 : curves.curves_num() - 1);

  const Vector<ed::greasepencil::DrawingInfo> drawings =
      ed::greasepencil::retrieve_visible_drawings(*scene, grease_pencil_eval, true);
  int stroke_drawing_i = -1;
  for (const int i : drawings.index_range()) {
    if (&drawings[i].drawing == drawing_eval) {
      if (stroke_drawing_i != -1 || drawings[i].onion_id != 0) {
        /* The drawing shows more than once (an onion skin of itself). */
        if (live != nullptr) {
          /* -=S=-: never at the stroke's start (#DRW_grease_pencil_stroke_live_possible); after a
           * script changed what shows, the draw tool puts the stroke into the drawing. */
          runtime.sharit_live_refused = true;
        }
        return no_split();
      }
      stroke_drawing_i = i;
    }
  }
  if (stroke_drawing_i == -1) {
    return no_split();
  }
  const ed::greasepencil::DrawingInfo &stroke_info = drawings[stroke_drawing_i];
  const OffsetIndices<int> points_by_curve = curves.points_by_curve();
  const Span<const Layer *> layers = grease_pencil_eval.layers();
  const Vector<GreasePencilStrokeCacheMaterial> materials = stroke_cache_materials(*ob);

  /* Are the kept buffers still what the whole build would make of everything but the stroke? */
  const auto drawings_unchanged = [&](const GreasePencilStrokeCache &cache) {
    if (cache.drawings.size() != drawings.size() || cache.materials != materials) {
      return false;
    }
    for (const int i : drawings.index_range()) {
      const ed::greasepencil::DrawingInfo &info = drawings[i];
      const GreasePencilStrokeCacheDrawing &kept = cache.drawings[i];
      if (kept.layer_index != info.layer_index || kept.frame_number != info.frame_number ||
          kept.onion_id != info.onion_id ||
          kept.layer_to_object != layers[info.layer_index]->to_object_space(*ob))
      {
        return false;
      }
      if (i != stroke_drawing_i || live) {
        if (!curves_share_all_data(kept.curves, info.drawing.strokes())) {
          return false;
        }
      }
      else if (kept.curves.curves_num() + 1 != curves.curves_num()) {
        return false;
      }
      else {
        const OffsetIndices<int> kept_points_by_curve = kept.curves.points_by_curve();
        const int shift = on_back ? 1 : 0;
        for (const int curve_i : kept.curves.curves_range()) {
          if (kept_points_by_curve[curve_i].size() != points_by_curve[curve_i + shift].size()) {
            return false;
          }
        }
      }
    }
    return true;
  };
  GreasePencilStrokeCache *cache = runtime.stroke_batch_cache;
  bool kept_valid = cache != nullptr && !cache->is_whole_build && cache->kept.batch != nullptr &&
                    cache->drawing_orig == drawing_orig && cache->on_back == on_back &&
                    cache->split.drawing_index == stroke_drawing_i && drawings_unchanged(*cache);

  if (!kept_valid) {
    /* A fill the stroke shares with other curves is drawn with them: the whole build. */
    const bke::AttributeAccessor attributes = curves.attributes();
    const VArray<int> fill_ids = *attributes.lookup_or_default<int>(
        "fill_id", bke::AttrDomain::Curve, 0);
    const int stroke_fill_id = live ? 0 : fill_ids[stroke_curve];
    if (stroke_fill_id != 0) {
      for (const int curve_i : curves.curves_range()) {
        if (curve_i != stroke_curve && fill_ids[curve_i] == stroke_fill_id) {
          return no_split();
        }
      }
    }

    /* -=S=- (12-10, `gp_reuse_build`): the whole build made after the last change, of every
     * drawing as it was before the stroke started, is what the build below would make.
     * OFF by default: KNOWN TO DIFFER in "over other strokes, the first stroke"
     * (test_gpencil_reuse_build's byte check); do not enable until fixed. */
    if (cache != nullptr && cache->is_whole_build && cache->kept_owned &&
        cache->kept.batch != nullptr && cache->whole_base_drawing == drawing_orig &&
        cache->whole_base_drawing_index == stroke_drawing_i &&
        sharit::switch_on("gp_reuse_build", false) && drawings_unchanged(*cache))
    {
      cache->is_whole_build = false;
      cache->drawing_orig = drawing_orig;
      cache->on_back = on_back;
      grease_pencil_geom_buffers_free(cache->stroke);
      cache->split = {};
      cache->split.drawing_index = stroke_drawing_i;
      cache->split.first_vert = on_back ? cache->kept.drawing_first_vert[stroke_drawing_i] :
                                          cache->kept.drawing_curves_end_vert[stroke_drawing_i];
      g_stroke_cache_counts_reused++;
      if (sharit::switch_on("gp_reuse_build_verify", false)) {
        stroke_cache_verify_reuse(*ob, grease_pencil_eval, drawings, stroke_drawing_i, curves,
                                  on_back, *cache);
      }
      kept_valid = true;
    }
  }
  if (!kept_valid) {
    grease_pencil_stroke_cache_free(*grease_pencil_orig);
    cache = MEM_new<GreasePencilStrokeCache>(__func__);
    runtime.stroke_batch_cache = cache;
    cache->drawing_orig = drawing_orig;
    cache->on_back = on_back;
    cache->materials = materials;

    SHARIT_GP_TIME("drawcache.kept"); /* -=S=- */
    /* The stroke's drawing without the stroke (-=S=-: the drawing itself while it's live). */
    Drawing drawing_without;
    if (live == nullptr) {
      drawing_without.strokes_for_write() = bke::curves_copy_curve_selection(
          curves, IndexRange(on_back ? 1 : 0, curves.curves_num() - 1), {});
      drawing_without.tag_topology_changed();
    }

    Vector<ed::greasepencil::DrawingInfo> kept_drawings;
    for (const int i : drawings.index_range()) {
      const ed::greasepencil::DrawingInfo &info = drawings[i];
      const Drawing &drawing = (i == stroke_drawing_i && live == nullptr) ? drawing_without :
                                                                            info.drawing;
      kept_drawings.append({drawing, info.layer_index, info.frame_number, info.onion_id});
      cache->drawings.append({info.layer_index,
                              info.frame_number,
                              info.onion_id,
                              layers[info.layer_index]->to_object_space(*ob),
                              drawing.strokes()});
    }
    grease_pencil_geom_buffers_build(*ob, grease_pencil_eval, kept_drawings, cache->kept);
    g_stroke_cache_counts[1]++;

    cache->split = {};
    cache->split.drawing_index = stroke_drawing_i;
    /* Where the stroke's first vertex is in the whole build: after the curves before it. */
    cache->split.first_vert = on_back ? cache->kept.drawing_first_vert[stroke_drawing_i] :
                                        cache->kept.drawing_curves_end_vert[stroke_drawing_i];
  }

  /* The stroke alone, when its drawing has changed since it was built (-=S=-: or the live
   * stroke has). */
  const bke::CurvesGeometry &stroke_src = live ? *live : curves;
  const int stroke_src_curve = live ? bke::greasepencil::sharit_live::STROKE_CURVE : stroke_curve;
  if (cache->stroke.batch == nullptr ||
      (live == nullptr &&
       (cache->stroke_live_version != 0 ||
        !curves_share_all_data(cache->stroke_drawing_curves, curves))) ||
      (live != nullptr && cache->stroke_live_version != runtime.sharit_live_version))
  {
    grease_pencil_geom_buffers_free(cache->stroke);

    SHARIT_GP_TIME("drawcache.stroke"); /* -=S=- */
    Drawing drawing_stroke;
    drawing_stroke.strokes_for_write() = bke::curves_copy_curve_selection(
        stroke_src, IndexRange(stroke_src_curve, 1), {});
    drawing_stroke.tag_topology_changed();
    const ed::greasepencil::DrawingInfo info = {
        drawing_stroke, stroke_info.layer_index, stroke_info.frame_number, stroke_info.onion_id};
    grease_pencil_geom_buffers_build(*ob, grease_pencil_eval, Span(&info, 1), cache->stroke);
    g_stroke_cache_counts[2]++;
    if (live) {
      cache->stroke_drawing_curves = {};
      cache->stroke_live_version = runtime.sharit_live_version;
    }
    else {
      cache->stroke_drawing_curves = curves;
      cache->stroke_live_version = 0;
    }

    /* As the builder counts them: a vertex before and after the curve's points, one more for a
     * cyclic curve; two triangles for each of those points; the fill's triangles before them. */
    const int points_num = stroke_src.points_by_curve()[stroke_src_curve].size();
    const bool is_cyclic = stroke_src.cyclic()[stroke_src_curve] && points_num > 2;
    const bool is_visible = cache->stroke.drawing_curves_end_vert[0] > 0;
    const int stroke_verts_num = is_visible ? points_num + (is_cyclic ? 1 : 0) : 0;
    cache->split.verts_num = cache->stroke.drawing_curves_end_vert[0];
    cache->split.intersection_verts_num = cache->stroke.verts_num - cache->split.verts_num;
    cache->split.fill_triangles_num = cache->stroke.triangles_num - stroke_verts_num * 2;
  }

  cache->split.curve_index = stroke_curve;
  cache->split.live = live != nullptr;
  if (live) {
    /* The live draw calls (the engine's and the overlay's) ask the stroke's batch for
     * #live_index_count indices after its fill's: never more than its index buffer holds
     * (12-12: the first formula, `verts_num * 2 * 3`, asked for 12 more). Counted for the tests. */
    const int index_len = cache->stroke.triangles_num * 3;
    const int first = cache->split.fill_triangles_num * 3;
    sharit::counter_add("gp_live_stroke.ibo_checked");
    sharit::counter_add("gp_live_stroke.ibo_overread",
                        std::max(first + cache->split.live_index_count() - index_len, 0));
    sharit::counter_add("gp_live_stroke.ibo_overread_first_formula",
                        std::max(first + cache->split.verts_num * 2 * 3 - index_len, 0));
    const bke::AttributeAccessor live_attributes = live->attributes();
    const int live_curve = bke::greasepencil::sharit_live::STROKE_CURVE;
    cache->split.live_material_index = (*live_attributes.lookup_or_default<int>(
        "material_index", bke::AttrDomain::Curve, 0))[live_curve];
    cache->split.live_hide_stroke = (*live_attributes.lookup_or_default<bool>(
        "hide_stroke", bke::AttrDomain::Curve, false))[live_curve];
  }
  cache->split.kept_geom = cache->kept.batch;
  cache->split.kept_position_buf = cache->kept.vbo;
  cache->split.kept_color_buf = cache->kept.vbo_col;
  cache->split.stroke_geom = cache->stroke.batch;
  cache->split.stroke_position_buf = cache->stroke.vbo;
  cache->split.stroke_color_buf = cache->stroke.vbo_col;
  return &cache->split;
}

void grease_pencil_stroke_cache_whole_built(Object &ob,
                                            const GreasePencil &grease_pencil_eval,
                                            Span<ed::greasepencil::DrawingInfo> drawings,
                                            const GreasePencilGeomBuffers &buffers,
                                            void **r_link)
{
  *r_link = nullptr;
  GreasePencil *grease_pencil_orig = DEG_get_original(
      const_cast<GreasePencil *>(&grease_pencil_eval));
  if (grease_pencil_orig == nullptr || grease_pencil_orig == &grease_pencil_eval ||
      grease_pencil_orig->runtime == nullptr)
  {
    return;
  }
  bke::GreasePencilRuntime &runtime = *grease_pencil_orig->runtime;
  if (runtime.is_drawing_stroke) {
    /* A whole build while a stroke grows (it can't be split): not one to start a stroke from. */
    return;
  }
  /* Whatever was kept was made before this build: older. */
  grease_pencil_stroke_cache_free(*grease_pencil_orig);
  /* `gp_reuse_build`: OFF by default, known to differ in "over other strokes, the first stroke";
   * do not enable until fixed. */
  if (!sharit::switch_on("gp_reuse_build", false) || !g_stroke_cache_enabled ||
      SHARIT_DEV_SWITCH("gp_stroke_kept_off_") || (ob.mode & OB_MODE_PAINT_GREASE_PENCIL) == 0 ||
      buffers.batch == nullptr)
  {
    return;
  }
  const Span<const bke::greasepencil::Layer *> layers = grease_pencil_eval.layers();
  GreasePencilStrokeCache *cache = MEM_new<GreasePencilStrokeCache>(__func__);
  runtime.stroke_batch_cache = cache;
  cache->is_whole_build = true;
  cache->kept_owned = false;
  cache->kept = buffers;
  cache->materials = stroke_cache_materials(ob);
  for (const ed::greasepencil::DrawingInfo &info : drawings) {
    cache->drawings.append({info.layer_index,
                            info.frame_number,
                            info.onion_id,
                            layers[info.layer_index]->to_object_space(ob),
                            info.drawing.strokes()});
  }
  cache->whole_link = r_link;
  *r_link = cache;
}

bool grease_pencil_stroke_cache_whole_release(void *link)
{
  if (link == nullptr) {
    return false;
  }
  GreasePencilStrokeCache *cache = static_cast<GreasePencilStrokeCache *>(link);
  BLI_assert(cache->is_whole_build && !cache->kept_owned);
  cache->kept_owned = true;
  cache->whole_link = nullptr;
  return true;
}

void DRW_grease_pencil_stroke_cache_begin(GreasePencil &grease_pencil_orig,
                                          const bke::greasepencil::Drawing &drawing)
{
  if (grease_pencil_orig.runtime == nullptr) {
    return;
  }
  GreasePencilStrokeCache *cache = grease_pencil_orig.runtime->stroke_batch_cache;
  if (cache == nullptr || !cache->is_whole_build) {
    return;
  }
  /* The drawing the stroke starts on, as the whole build had it: the very same arrays (anyone
   * who wrote to it since had to copy them, the build's record holds them). */
  int found = -1;
  for (const int i : cache->drawings.index_range()) {
    if (cache->drawings[i].onion_id == 0 &&
        curves_share_all_data(cache->drawings[i].curves, drawing.strokes()))
    {
      if (found != -1) {
        found = -2;
        break;
      }
      found = i;
    }
  }
  if (found < 0) {
    grease_pencil_stroke_cache_free(grease_pencil_orig);
    return;
  }
  cache->whole_base_drawing = &drawing;
  cache->whole_base_drawing_index = found;
}

bool DRW_grease_pencil_stroke_live_possible(const Scene &scene,
                                            const Object &ob_eval,
                                            const GreasePencil &grease_pencil_orig,
                                            const bke::greasepencil::Drawing &drawing_orig)
{
  if (ob_eval.type != OB_GREASE_PENCIL || ob_eval.data == nullptr) {
    return false;
  }
  const GreasePencil &grease_pencil_eval = *reinterpret_cast<const GreasePencil *>(ob_eval.data);
  if (&grease_pencil_eval == &grease_pencil_orig) {
    return false;
  }
  const bke::greasepencil::Drawing *drawing_eval = stroke_cache_drawing_eval(
      grease_pencil_orig, grease_pencil_eval, drawing_orig);
  /* Evaluated from the drawing as it is (not one a change is still to reach). */
  if (drawing_eval == nullptr ||
      drawing_eval->strokes().offsets().data() != drawing_orig.strokes().offsets().data() ||
      drawing_eval->strokes().positions().data() != drawing_orig.strokes().positions().data())
  {
    return false;
  }
  int shown = 0;
  for (const ed::greasepencil::DrawingInfo &info :
       ed::greasepencil::retrieve_visible_drawings(scene, grease_pencil_eval, true))
  {
    if (&info.drawing == drawing_eval) {
      if (info.onion_id != 0) {
        return false;
      }
      shown++;
    }
  }
  return shown == 1;
}

void DRW_cache_grease_pencil_stroke_reuse_count(int *r_reused)
{
  *r_reused = g_stroke_cache_counts_reused;
}

void DRW_cache_grease_pencil_stroke_split_debug(const bool *enable, int r_builds[3])
{
  if (enable != nullptr) {
    g_stroke_cache_enabled = *enable;
  }
  if (r_builds != nullptr) {
    for (int i = 0; i < 3; i++) {
      r_builds[i] = g_stroke_cache_counts[i];
    }
  }
}

}  // namespace blender::draw
