/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup draw
 *
 * -=S=- (12-11, switch `gp_kept_canvas`): while the Draw tool's stroke grows and nothing else
 * changes, the Grease Pencil engine draws everything but the stroke once, keeps what that left in
 * its frame-buffer (colour, revealage, depth and stencil), and on the next frames starts from a
 * copy of it and draws the stroke alone. The stroke is the last thing the object draws (its
 * drawing is the last one drawn and it is that drawing's last curve), so the frame-buffer after
 * it is what Blender's path leaves, operation for operation.
 *
 * Whether the kept frame-buffer is still what Blender would draw is decided by a key of
 * everything the draws read, gathered while the engine syncs (`Instance::sharit_kept_key_*`):
 * the view, the clear colours, every object's update counters (other objects reach the strokes
 * through the scene's depth), the object's matrix, its material and light buffers' bytes, every
 * layer's pass constants, every drawing walked, every draw call issued for it with the buffers
 * and textures it binds, and the generation of the draw cache's kept buffers. A key that differs
 * from the kept one's draws Blender's way and keeps that instead.
 *
 * Refused (Blender's path, counted as `gp_kept_canvas.refused.<why>`): masks, layer blending or
 * opacity (a layer frame-buffer), object effects, more than one Grease Pencil object, 3D stroke
 * order, multi-frame editing, a stroke on the back, a stroke whose drawing has others drawn after
 * it, and more memory than #KEPT_CANVAS_MAX_BYTES.
 */

#pragma once

#include <cstdint>

#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "DRW_gpu_wrapper.hh"
#include "DRW_render.hh"

namespace blender::draw::gpencil {

/** The kept frame-buffer's largest size: above it, Blender's path. */
constexpr int64_t KEPT_CANVAS_MAX_BYTES = int64_t(128) << 20;

class KeptCanvas {
  draw::Texture color_tx_ = {"sharit_kept_color_tx"};
  draw::Texture reveal_tx_ = {"sharit_kept_reveal_tx"};
  draw::Texture depth_tx_ = {"sharit_kept_depth_tx"};
  /** The key of what the kept textures hold; empty when they hold nothing. */
  Vector<uint64_t> key_;
  int64_t bytes_ = 0;

 public:
  /** The memory the three textures of \a size with these formats take. */
  static int64_t bytes_for(int2 size,
                           gpu::TextureFormat color,
                           gpu::TextureFormat reveal,
                           gpu::TextureFormat depth);

  /** Whether the kept textures hold the frame-buffer of \a key. */
  bool holds(Span<uint64_t> key) const
  {
    return !key_.is_empty() && key_.as_span() == key;
  }

  /** Copies the three textures into the kept ones (allocated when needed) and keeps \a key. */
  void capture(gpu::Texture *color, gpu::Texture *reveal, gpu::Texture *depth, Span<uint64_t> key);
  /** Copies the kept textures into the three. */
  void restore(gpu::Texture *color, gpu::Texture *reveal, gpu::Texture *depth);
  /** Frees the kept textures. */
  void free();

  int64_t bytes() const
  {
    return bytes_;
  }
};

/** Appends \a value's bytes to \a key (padded to whole words). */
void kept_key_add_bytes(Vector<uint64_t> &key, const void *data, int64_t size);
template<typename T> inline void kept_key_add(Vector<uint64_t> &key, const T &value)
{
  kept_key_add_bytes(key, &value, int64_t(sizeof(T)));
}

/** For the tests: counts \a what (`gp_kept_canvas.<what>`), with a note of the last refusal. */
void kept_count(const char *what);
void kept_refuse(const char *why);
void kept_note_bytes(int64_t bytes);

}  // namespace blender::draw::gpencil
