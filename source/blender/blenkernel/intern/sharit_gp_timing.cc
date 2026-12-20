/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup bke
 *
 * -=S=-: the Grease Pencil scoreboard's timers (`BKE_sharit_gp_timing.hh`).
 *
 * The stages timed, by name (each a one-line `SHARIT_GP_TIME` marked `-=S=-` where it runs):
 * - `stroke.begin`, `stroke.extended`, `stroke.done`: the draw tool's `PaintOperation` (paint.cc);
 *   `stroke.extended` is the per-sample paint step (M5).
 * - `undo.push`: `ED_undo_push` (the lift's undo step).
 * - `depsgraph.object_eval_grease_pencil`: `BKE_object_eval_grease_pencil`.
 * - `drawcache.whole`, `drawcache.kept`, `drawcache.stroke`: the GPU buffers' builds.
 * - `engine.<name>.sync`, `engine.<name>.draw`: each draw engine's init + sync of every object,
 *   and its draw (the Grease Pencil engine, the overlay, EEVEE...).
 * - `wm.draw_update`: Blender's whole redraw; `region.<editor>.<region>`: each region's draw.
 * - `ghost.swap`: the loop's swap (the drawable's wait and the last copy).
 *
 * And the Pencil's own times and places from GHOST (touch-down, samples, lift) with each
 * presented frame (the latency probe's), from which M1-M4 and M7 are worked out.
 */

#include <algorithm>
#include <cmath>
#include <cstring>
#include <mutex>
#include <time.h>
#include <unordered_map>
#include <unordered_set>

#include "DNA_screen_types.h"
#include "DNA_space_types.h"

#include "BKE_sharit_gp_timing.hh"

namespace sharit::gp_timing {

std::atomic<bool> g_on = false;

double now()
{
  /* `mach_absolute_time`'s clock, which `CACurrentMediaTime` and `UITouch.timestamp` use. */
  return double(clock_gettime_nsec_np(CLOCK_UPTIME_RAW)) * 1e-9;
}

namespace {

struct Sample {
  double t, x, y;
};

struct Frame {
  double presented, step, pencil, newest, handed;
  bool continuous;
};

struct Stroke {
  double down = 0.0, up = 0.0;
  /* The end of the stroke's first step (its first ink), of its end (`stroke.done`). */
  double first_step = 0.0, done = 0.0;
  /* Its samples, in #State::samples. */
  int first_sample = 0, samples_end = 0;
};

struct State {
  std::mutex mutex;
  std::unordered_map<std::string, std::vector<float>> stages;
  std::vector<Sample> samples;
  std::vector<Frame> frames;
  std::vector<Stroke> strokes;
  int dropped = 0;
  double start = 0.0, stop = 0.0;
};

State &state()
{
  static State s;
  return s;
}

/** A touch's time on #now's clock: the bench's made-up touches may carry another clock's. */
double touch_time(const double timestamp)
{
  const double t = now();
  return (timestamp > 0.0 && std::abs(timestamp - t) < 2.0) ? timestamp : t;
}

Stat stat_of(std::vector<double> values)
{
  Stat s;
  s.n = int(values.size());
  if (values.empty()) {
    return s;
  }
  std::sort(values.begin(), values.end());
  const auto at = [&](const double q) {
    return values[std::min(values.size() - 1, size_t(q * double(values.size())))];
  };
  for (const double v : values) {
    s.total += v;
  }
  s.p50 = at(0.5);
  s.p95 = at(0.95);
  s.max = values.back();
  return s;
}

/** Where the Pencil was at \a t during a stroke (its samples, linearly between them). */
bool pencil_at(const State &st, const Stroke &stroke, const double t, double r_xy[2])
{
  const int begin = stroke.first_sample, end = stroke.samples_end;
  if (begin >= end) {
    return false;
  }
  const Sample *first = st.samples.data() + begin;
  const Sample *last = st.samples.data() + end;
  if (t <= first->t) {
    r_xy[0] = first->x;
    r_xy[1] = first->y;
    return true;
  }
  const Sample *after = std::lower_bound(
      first, last, t, [](const Sample &s, const double v) { return s.t < v; });
  if (after == last) {
    r_xy[0] = (last - 1)->x;
    r_xy[1] = (last - 1)->y;
    return true;
  }
  const Sample *before = after - 1;
  const double span = after->t - before->t;
  const double f = span > 0.0 ? (t - before->t) / span : 1.0;
  r_xy[0] = before->x + (after->x - before->x) * f;
  r_xy[1] = before->y + (after->y - before->y) * f;
  return true;
}

}  // namespace

void add(const char *name, const double seconds, const double end)
{
  State &st = state();
  std::lock_guard lock(st.mutex);
  if (!on()) {
    return;
  }
  st.stages[name].push_back(float(seconds * 1e6));
  if (!st.strokes.empty()) {
    Stroke &stroke = st.strokes.back();
    if (stroke.first_step == 0.0 &&
        (std::strcmp(name, "stroke.begin") == 0 || std::strcmp(name, "stroke.extended") == 0))
    {
      stroke.first_step = end;
    }
    else if (std::strcmp(name, "stroke.done") == 0) {
      stroke.done = end;
    }
  }
}

const char *region_name(const blender::ScrArea *area, const blender::ARegion *region)
{
  using namespace blender;
  if (!on() || area == nullptr || region == nullptr) {
    return "region";
  }
  const char *editor = "OTHER";
  switch (area->spacetype) {
    case SPACE_VIEW3D: editor = "VIEW_3D"; break;
    case SPACE_ACTION: editor = "DOPESHEET"; break;
    case SPACE_GRAPH: editor = "GRAPH"; break;
    case SPACE_NLA: editor = "NLA"; break;
    case SPACE_PROPERTIES: editor = "PROPERTIES"; break;
    case SPACE_OUTLINER: editor = "OUTLINER"; break;
    case SPACE_TOPBAR: editor = "TOPBAR"; break;
    case SPACE_STATUSBAR: editor = "STATUSBAR"; break;
    case SPACE_IMAGE: editor = "IMAGE"; break;
    case SPACE_NODE: editor = "NODE"; break;
    case SPACE_SEQ: editor = "SEQUENCER"; break;
    case SPACE_TEXT: editor = "TEXT"; break;
    case SPACE_FILE: editor = "FILE"; break;
    case SPACE_INFO: editor = "INFO"; break;
    case SPACE_CONSOLE: editor = "CONSOLE"; break;
    case SPACE_CLIP: editor = "CLIP"; break;
    case SPACE_SPREADSHEET: editor = "SPREADSHEET"; break;
    default: break;
  }
  const char *kind = "OTHER";
  switch (region->regiontype) {
    case RGN_TYPE_WINDOW: kind = "WINDOW"; break;
    case RGN_TYPE_HEADER: kind = "HEADER"; break;
    case RGN_TYPE_CHANNELS: kind = "CHANNELS"; break;
    case RGN_TYPE_UI: kind = "UI"; break;
    case RGN_TYPE_TOOLS: kind = "TOOLS"; break;
    case RGN_TYPE_TOOL_HEADER: kind = "TOOL_HEADER"; break;
    case RGN_TYPE_FOOTER: kind = "FOOTER"; break;
    case RGN_TYPE_NAV_BAR: kind = "NAV_BAR"; break;
    case RGN_TYPE_HUD: kind = "HUD"; break;
    case RGN_TYPE_ASSET_SHELF: kind = "ASSET_SHELF"; break;
    case RGN_TYPE_ASSET_SHELF_HEADER: kind = "ASSET_SHELF_HEADER"; break;
    default: break;
  }
  /* Kept for the timer's life (a handful of names). */
  static std::mutex mutex;
  static std::unordered_set<std::string> names;
  std::lock_guard lock(mutex);
  return names.insert(std::string("region.") + editor + "." + kind).first->c_str();
}

const char *engine_name(const char *engine, const char *what)
{
  if (!on()) {
    return "engine";
  }
  static std::mutex mutex;
  static std::unordered_set<std::string> names;
  std::lock_guard lock(mutex);
  return names.insert(std::string("engine.") + engine + what).first->c_str();
}

void start()
{
  State &st = state();
  std::lock_guard lock(st.mutex);
  st.stages.clear();
  st.samples.clear();
  st.frames.clear();
  st.strokes.clear();
  st.dropped = 0;
  st.start = now();
  st.stop = 0.0;
  g_on.store(true, std::memory_order_relaxed);
}

void stop()
{
  State &st = state();
  std::lock_guard lock(st.mutex);
  g_on.store(false, std::memory_order_relaxed);
  st.stop = now();
}

Report report()
{
  State &st = state();
  std::lock_guard lock(st.mutex);
  Report r;
  const double stop = st.stop > 0.0 ? st.stop : now();
  r.seconds = stop - st.start;

  std::vector<std::string> names;
  for (const auto &item : st.stages) {
    names.push_back(item.first);
  }
  std::sort(names.begin(), names.end());
  for (const std::string &name : names) {
    const std::vector<float> &v = st.stages.at(name);
    r.stages_us.emplace_back(name, stat_of(std::vector<double>(v.begin(), v.end())));
  }

  std::vector<double> oldest, newest, draw, present, first_ink, tip_lag, gaps, lift, lift_cpu;
  for (const Frame &f : st.frames) {
    if (f.pencil > 0.0) {
      oldest.push_back((f.presented - f.pencil) * 1e3);
    }
    if (f.newest > 0.0) {
      newest.push_back((f.presented - f.newest) * 1e3);
    }
    if (f.step > 0.0 && f.handed > 0.0) {
      draw.push_back((f.handed - f.step) * 1e3);
      present.push_back((f.presented - f.handed) * 1e3);
    }
  }

  double down_seconds = 0.0;
  for (const Stroke &stroke : st.strokes) {
    const double up = stroke.up > 0.0 ? stroke.up : stop;
    down_seconds += std::max(0.0, up - stroke.down);
    bool inked = false, lifted = false;
    double previous = 0.0;
    for (const Frame &f : st.frames) {
      if (!inked && stroke.first_step > 0.0 && f.handed >= stroke.first_step) {
        first_ink.push_back((f.presented - stroke.down) * 1e3);
        inked = true;
      }
      if (!lifted && stroke.up > 0.0 && stroke.done > 0.0 && f.handed >= stroke.done) {
        lift.push_back((f.presented - stroke.up) * 1e3);
        lifted = true;
      }
      if (f.presented < stroke.down || f.presented > up) {
        continue;
      }
      r.frames_down++;
      if (previous > 0.0 && f.continuous) {
        gaps.push_back((f.presented - previous) * 1e3);
      }
      previous = f.presented;
      double at_frame[2], at_newest[2];
      if (f.newest > 0.0 && pencil_at(st, stroke, f.newest, at_newest) &&
          pencil_at(st, stroke, f.presented, at_frame))
      {
        tip_lag.push_back(
            std::hypot(at_frame[0] - at_newest[0], at_frame[1] - at_newest[1]));
      }
    }
    if (stroke.up > 0.0 && stroke.done > 0.0) {
      lift_cpu.push_back((stroke.done - stroke.up) * 1e3);
    }
  }

  r.pencil_oldest_ms = stat_of(oldest);
  r.pencil_newest_ms = stat_of(newest);
  r.draw_ms = stat_of(draw);
  r.present_ms = stat_of(present);
  r.first_ink_ms = stat_of(first_ink);
  r.tip_lag_pt = stat_of(tip_lag);
  r.frame_gap_ms = stat_of(gaps);
  r.lift_ms = stat_of(lift);
  r.lift_cpu_ms = stat_of(lift_cpu);
  r.fps = down_seconds > 0.0 ? r.frames_down / down_seconds : 0.0;
  r.strokes = int(st.strokes.size());
  r.samples = int(st.samples.size());
  r.frames = int(st.frames.size());
  r.dropped = st.dropped;
  return r;
}

}  // namespace sharit::gp_timing

using namespace sharit::gp_timing;

extern "C" bool SHARIT_gp_timing_on()
{
  return on();
}

extern "C" void SHARIT_gp_timing_add(const char *name, const double seconds)
{
  if (on()) {
    add(name, seconds, now());
  }
}

extern "C" void SHARIT_gp_timing_pencil_down(const double timestamp, const double x, const double y)
{
  if (!on()) {
    return;
  }
  State &st = state();
  std::lock_guard lock(st.mutex);
  Stroke stroke;
  stroke.down = touch_time(timestamp);
  stroke.first_sample = int(st.samples.size());
  st.samples.push_back({stroke.down, x, y});
  stroke.samples_end = int(st.samples.size());
  st.strokes.push_back(stroke);
}

extern "C" void SHARIT_gp_timing_pencil_sample(const double timestamp,
                                               const double x,
                                               const double y)
{
  if (!on()) {
    return;
  }
  State &st = state();
  std::lock_guard lock(st.mutex);
  if (st.strokes.empty() || st.strokes.back().up > 0.0) {
    return; /* A measurement started with the Pencil down: that stroke isn't counted. */
  }
  const double t = touch_time(timestamp);
  if (!st.samples.empty() && t < st.samples.back().t) {
    return; /* Out of order (a repeat): the samples stay sorted by time. */
  }
  st.samples.push_back({t, x, y});
  st.strokes.back().samples_end = int(st.samples.size());
}

extern "C" void SHARIT_gp_timing_pencil_up(const double timestamp)
{
  if (!on()) {
    return;
  }
  State &st = state();
  std::lock_guard lock(st.mutex);
  if (!st.strokes.empty() && st.strokes.back().up == 0.0) {
    st.strokes.back().up = touch_time(timestamp);
  }
}

extern "C" void SHARIT_gp_timing_presented(const double presented,
                                           const double step,
                                           const double pencil,
                                           const double pencil_newest,
                                           const bool continuous,
                                           const double handed_over)
{
  State &st = state();
  std::lock_guard lock(st.mutex);
  /* Frames handed over before the end still count when they show after it. */
  if (st.start == 0.0 || handed_over < st.start || (st.stop > 0.0 && handed_over > st.stop)) {
    return;
  }
  if (presented <= 0.0) {
    st.dropped++;
    return;
  }
  st.frames.push_back({presented, step, pencil, pencil_newest, handed_over, continuous});
}
