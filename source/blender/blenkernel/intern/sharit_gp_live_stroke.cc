/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup bke
 *
 * -=S=-: the draw tool's stroke in a geometry of its own while it grows
 * (`BKE_sharit_gp_live_stroke.hh`).
 */

#include "BKE_attribute.hh"
#include "BKE_attribute_storage.hh"
#include "BKE_curves.hh"
#include "BKE_sharit_gp_live_stroke.hh"

#include "BLI_bounds.hh"
#include "BLI_math_matrix.hh"
#include "BLI_utildefines.hh"

namespace blender::bke::greasepencil::sharit_live {

/* The attributes the draw tool writes (`grease_pencil/paint.cc`, the drawing's `*_for_write`,
 * #Drawing::set_texture_matrices), with the domain and type it gives them. */
struct ToolAttribute {
  const char *name;
  AttrDomain domain;
  AttrType type;
};
static const ToolAttribute tool_attributes[] = {
    {"position", AttrDomain::Point, AttrType::Float3},
    {"radius", AttrDomain::Point, AttrType::Float},
    {"opacity", AttrDomain::Point, AttrType::Float},
    {"vertex_color", AttrDomain::Point, AttrType::ColorFloat},
    {"delta_time", AttrDomain::Point, AttrType::Float},
    {"rotation", AttrDomain::Point, AttrType::Float},
    {"fill_color", AttrDomain::Curve, AttrType::ColorFloat},
    {"material_index", AttrDomain::Curve, AttrType::Int32},
    {"cyclic", AttrDomain::Curve, AttrType::Bool},
    {"softness", AttrDomain::Curve, AttrType::Float},
    {"u_scale", AttrDomain::Curve, AttrType::Float},
    {"aspect_ratio", AttrDomain::Curve, AttrType::Float},
    {"hide_stroke", AttrDomain::Curve, AttrType::Bool},
    {"fill_id", AttrDomain::Curve, AttrType::Int32},
    {"start_cap", AttrDomain::Curve, AttrType::Int8},
    {"end_cap", AttrDomain::Curve, AttrType::Int8},
    {"fill_opacity", AttrDomain::Curve, AttrType::Float},
    {"init_time", AttrDomain::Curve, AttrType::Float},
    {".is_fill_guide", AttrDomain::Curve, AttrType::Bool},
    {"curve_type", AttrDomain::Curve, AttrType::Int8},
    {"uv_rotation", AttrDomain::Curve, AttrType::Float},
    {"uv_translation", AttrDomain::Curve, AttrType::Float2},
    {"uv_scale", AttrDomain::Curve, AttrType::Float2},
};

bool live_stroke_supported(const CurvesGeometry &drawing)
{
  const AttributeAccessor attributes = drawing.attributes();
  for (const ToolAttribute &tool : tool_attributes) {
    const std::optional<AttributeMetaData> meta = attributes.lookup_meta_data(tool.name);
    if (meta && (meta->domain != tool.domain || meta->data_type != tool.type)) {
      return false;
    }
  }
  /* Vertex groups live in the point custom data, which is resized as Blender's path does; the
   * tool doesn't write them during a stroke. Every other attribute is in the storage. */
  return true;
}

CurvesGeometry live_stroke_make(const CurvesGeometry &drawing)
{
  /* A copy shares the drawing's arrays; the resize gives it arrays of one element, the first of
   * the drawing's (any value: only what the tool does to the stand-in counts). */
  CurvesGeometry live = drawing;
  live.resize(1, 1);
  MutableSpan<int> offsets = live.offsets_for_write();
  offsets[0] = 0;
  offsets[1] = 1;
  live.tag_topology_changed();
  return live;
}

static IndexRange domain_new_range(const AttrDomain domain,
                                   const CurvesGeometry &drawing_after,
                                   const int old_points,
                                   const int old_curves)
{
  return domain == AttrDomain::Point ?
             IndexRange::from_begin_end(old_points, drawing_after.points_num()) :
             IndexRange::from_begin_end(old_curves, drawing_after.curves_num());
}

bool live_stroke_merge(CurvesGeometry &drawing, const CurvesGeometry &live)
{
  if (live.curves_num() != STROKE_CURVE + 1) {
    return false;
  }
  const AttributeStorage &src_storage = live.attribute_storage.wrap();
  /* Every attribute of the drawing is in the live geometry (it started with all of them). */
  for (const Attribute &attr : drawing.attribute_storage.wrap()) {
    const Attribute *src = src_storage.lookup(attr.name());
    if (src == nullptr || src->domain() != attr.domain() || src->data_type() != attr.data_type()) {
      return false;
    }
  }
  const IndexRange stroke_points = live.points_by_curve()[STROKE_CURVE];
  const int old_points = drawing.points_num();
  const int old_curves = drawing.curves_num();

  /* As #add_single_curve and #resize_single_curve leave it: the old elements kept, a curve
   * more, its points after the old ones. */
  drawing.resize(old_points + int(stroke_points.size()), old_curves + 1);
  MutableSpan<int> offsets = drawing.offsets_for_write();
  offsets[old_curves] = old_points;
  offsets[old_curves + 1] = drawing.points_num();

  AttributeStorage &dst_storage = drawing.attribute_storage.wrap();
  for (const Attribute &src : src_storage) {
    const CPPType &type = attribute_type_to_cpp_type(src.data_type());
    const AttrDomain domain = src.domain();
    const int64_t dst_size = domain == AttrDomain::Point ? drawing.points_num() :
                                                           drawing.curves_num();
    const int64_t old_size = domain == AttrDomain::Point ? old_points : old_curves;
    const IndexRange src_new = domain == AttrDomain::Point ? stroke_points :
                                                             IndexRange(STROKE_CURVE, 1);
    const IndexRange dst_new = domain_new_range(domain, drawing, old_points, old_curves);
    BLI_assert(src_new.size() == dst_new.size());

    /* The live values: the stand-in's (element 0) and the stroke's. */
    const void *stand_in = nullptr;
    const void *stroke = nullptr;
    bool src_is_single = false;
    if (const auto *array = std::get_if<Attribute::ArrayData>(&src.data())) {
      stand_in = array->data;
      stroke = POINTER_OFFSET(array->data, type.size * src_new.start());
    }
    else {
      stand_in = std::get<Attribute::SingleData>(src.data()).value;
      src_is_single = true;
    }

    Attribute *dst = dst_storage.lookup(src.name());
    if (dst != nullptr && dst->storage_type() == AttrStorageType::Single && src_is_single) {
      /* Never written during the stroke: one value for all, as in Blender's path. */
      continue;
    }
    if (dst == nullptr || dst->storage_type() == AttrStorageType::Single) {
      /* Added during the stroke, or made an array from one value: the drawing's other elements
       * have what the stand-in got. */
      auto data = Attribute::ArrayData::from_uninitialized(type, dst_size);
      type.fill_construct_n(stand_in, data.data, old_size);
      if (src_is_single) {
        type.fill_construct_n(stand_in, POINTER_OFFSET(data.data, type.size * old_size),
                              dst_new.size());
      }
      else {
        type.copy_construct_n(stroke,
                              POINTER_OFFSET(data.data, type.size * dst_new.start()),
                              dst_new.size());
      }
      if (dst == nullptr) {
        dst_storage.add(std::string(src.name()), domain, src.data_type(), std::move(data));
      }
      else {
        dst->assign_data(std::move(data));
      }
      continue;
    }
    /* An array already: the stroke's elements. */
    auto &dst_array = std::get<Attribute::ArrayData>(dst->data_for_write());
    void *dst_new_data = POINTER_OFFSET(dst_array.data, type.size * dst_new.start());
    if (src_is_single) {
      type.fill_assign_n(stand_in, dst_new_data, dst_new.size());
    }
    else {
      type.copy_assign_n(stroke, dst_new_data, dst_new.size());
    }
  }
  drawing.update_curve_types();
  drawing.tag_topology_changed();
  return true;
}

std::optional<Bounds<float3>> live_stroke_bounds(const CurvesGeometry &live,
                                                 const bool use_radius,
                                                 const float4x4 *transform)
{
  if (live.curves_num() != STROKE_CURVE + 1) {
    return std::nullopt;
  }
  const IndexRange points = live.points_by_curve()[STROKE_CURVE];
  if (points.is_empty()) {
    return std::nullopt;
  }
  Span<float3> positions = live.positions().slice(points);
  Array<float3> transformed;
  if (transform != nullptr) {
    transformed.reinitialize(points.size());
    math::transform_points(positions, *transform, transformed);
    positions = transformed;
  }
  if (!use_radius) {
    return bounds::min_max(positions);
  }
  const VArray<float> radius = live.radius();
  if (const std::optional<float> radius_single = radius.get_if_single()) {
    std::optional<Bounds<float3>> result = bounds::min_max(positions);
    result->pad(*radius_single);
    return result;
  }
  return bounds::min_max_with_radii(positions, radius.get_internal_span().slice(points));
}

}  // namespace blender::bke::greasepencil::sharit_live
