/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup draw
 * -=S=-: the Grease Pencil engine's kept frame-buffer while a stroke grows
 * (`sharit_gp_kept_canvas.hh`).
 */

#include <cstring>
#include <string>

#include "BLI_sharit_switch.hh"

#include "GPU_texture.hh"

#include "sharit_gp_kept_canvas.hh"

namespace blender::draw::gpencil {

static int64_t format_bytes(const gpu::TextureFormat format)
{
  switch (format) {
    case gpu::TextureFormat::SFLOAT_16_16_16_16:
      return 8;
    case gpu::TextureFormat::UNORM_10_10_10_2:
      return 4;
    case gpu::TextureFormat::SFLOAT_32_DEPTH_UINT_8:
      /* Metal's Depth32Float_Stencil8: 8 bytes a pixel. */
      return 8;
    default:
      return 16;
  }
}

int64_t KeptCanvas::bytes_for(const int2 size,
                              const gpu::TextureFormat color,
                              const gpu::TextureFormat reveal,
                              const gpu::TextureFormat depth)
{
  return int64_t(size.x) * int64_t(size.y) *
         (format_bytes(color) + format_bytes(reveal) + format_bytes(depth));
}

static void ensure_like(draw::Texture &kept, gpu::Texture *like)
{
  const int2 size(GPU_texture_width(like), GPU_texture_height(like));
  const gpu::TextureFormat format = GPU_texture_format(like);
  const eGPUTextureUsage usage = GPU_TEXTURE_USAGE_SHADER_READ | GPU_TEXTURE_USAGE_ATTACHMENT;
  if (kept.is_valid() && GPU_texture_format(kept) == format && kept.size().xy() == size) {
    return;
  }
  kept.free();
  kept.ensure_2d(format, size, usage);
}

void KeptCanvas::capture(gpu::Texture *color,
                         gpu::Texture *reveal,
                         gpu::Texture *depth,
                         const Span<uint64_t> key)
{
  ensure_like(color_tx_, color);
  ensure_like(reveal_tx_, reveal);
  ensure_like(depth_tx_, depth);
  GPU_texture_copy(color_tx_, color);
  GPU_texture_copy(reveal_tx_, reveal);
  GPU_texture_copy(depth_tx_, depth);
  key_ = key;
  bytes_ = bytes_for(int2(GPU_texture_width(color), GPU_texture_height(color)),
                     GPU_texture_format(color),
                     GPU_texture_format(reveal),
                     GPU_texture_format(depth));
}

void KeptCanvas::restore(gpu::Texture *color, gpu::Texture *reveal, gpu::Texture *depth)
{
  GPU_texture_copy(color, color_tx_);
  GPU_texture_copy(reveal, reveal_tx_);
  GPU_texture_copy(depth, depth_tx_);
}

void KeptCanvas::free()
{
  if (color_tx_.is_valid() || reveal_tx_.is_valid() || depth_tx_.is_valid()) {
    color_tx_.free();
    reveal_tx_.free();
    depth_tx_.free();
  }
  key_.clear();
  bytes_ = 0;
}

void kept_key_add_bytes(Vector<uint64_t> &key, const void *data, const int64_t size)
{
  const int64_t words = (size + 7) / 8;
  const int64_t start = key.size();
  key.append_n_times(0, words);
  memcpy(key.data() + start, data, size_t(size));
}

void kept_count(const char *what)
{
  const std::string name = std::string("gp_kept_canvas.") + what;
  sharit::counter_add(name.c_str());
}

void kept_refuse(const char *why)
{
  const std::string name = std::string("gp_kept_canvas.refused.") + why;
  sharit::counter_add(name.c_str());
  sharit::counter_add("gp_kept_canvas.refused");
  sharit::note_set("gp_kept_canvas.why", why);
}

void kept_note_bytes(const int64_t bytes)
{
  sharit::note_set("gp_kept_canvas.bytes", std::to_string(bytes).c_str());
}

}  // namespace blender::draw::gpencil
