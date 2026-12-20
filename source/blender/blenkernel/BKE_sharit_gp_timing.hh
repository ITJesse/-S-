/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

#pragma once

/** \file
 * \ingroup bke
 *
 * -=S=-: the Grease Pencil scoreboard's timers (the gp rebuild, 12-10; `gp-rebuild-plan-1210.md`,
 * M1-M7).
 *
 * While a measurement runs (`_sharit_frame.gp_measure(True)` ... `gp_measure(False)`), every
 * stage on the Pencil's way to the screen records how long each of its calls took, by name:
 *
 *   SHARIT_GP_TIME("stroke.extended");  // times the rest of the enclosing block
 *
 * Outside a measurement a timer is one relaxed atomic load. Any thread may time (the depsgraph's
 * evaluation runs on workers). Names in use: `sharit_gp_timing.cc` lists them for the report.
 *
 * GHOST's side (the Pencil's touches and the presented frames) calls the `extern "C"` functions
 * below; it declares them itself.
 */

#include <atomic>
#include <string>
#include <utility>
#include <vector>

namespace blender {
struct ARegion;
struct ScrArea;
}  // namespace blender

namespace sharit::gp_timing {

/** Whether a measurement runs. */
extern std::atomic<bool> g_on;

inline bool on()
{
  return g_on.load(std::memory_order_relaxed);
}

/** The clock of `CACurrentMediaTime()` and `UITouch.timestamp`, in seconds. */
double now();

/** One call of \a name took \a seconds, ending at \a end (seconds, #now). */
void add(const char *name, double seconds, double end);

/** Times the rest of its block under a name (a string that outlives the block). */
class Scope {
  const char *name_;
  double start_;

 public:
  explicit Scope(const char *name) : name_(name), start_(on() ? now() : 0.0) {}
  ~Scope()
  {
    if (start_ != 0.0) {
      const double end = now();
      add(name_, end - start_, end);
    }
  }
  Scope(const Scope &) = delete;
  Scope &operator=(const Scope &) = delete;
};

/** A region's timer name: "region.<editor>.<region>" (`region.VIEW_3D.WINDOW`). */
const char *region_name(const blender::ScrArea *area, const blender::ARegion *region);
/** A draw engine's timer name: "engine.<engine><what>" (`engine.Grease Pencil.draw`). */
const char *engine_name(const char *engine, const char *what);

/** Starts a measurement (what was recorded before is dropped). */
void start();
/** Ends it (#report reads what it recorded). */
void stop();

/** A set of values: how many, their sum, median, 95th percentile and largest. */
struct Stat {
  int n = 0;
  double total = 0.0;
  double p50 = 0.0, p95 = 0.0, max = 0.0;
};

/** What the last measurement recorded (the scoreboard's M1-M7). */
struct Report {
  /* Each stage's calls, microseconds (sorted by name). */
  std::vector<std::pair<std::string, Stat>> stages_us;
  /* M1: a frame's oldest and newest Pencil sample to its present (ms); the step to the frame
   * handed over, handed over to presented (ms). */
  Stat pencil_oldest_ms, pencil_newest_ms, draw_ms, present_ms;
  /* M2: touch-down to the first presented frame drawn after the stroke's first step (ms). */
  Stat first_ink_ms;
  /* M3: at each presented frame while the Pencil is down, the distance (points) from where the
   * Pencil was at the frame's newest sample to where it was when the frame was presented. */
  Stat tip_lag_pt;
  /* M4: presented frames while the Pencil was down, per second; gaps between frames drawn back
   * to back (ms). */
  double fps = 0.0;
  int frames_down = 0;
  Stat frame_gap_ms;
  /* M7: Pencil up -> the first frame presented after the stroke's end (ms); Pencil up -> the
   * stroke's end done (ms). */
  Stat lift_ms, lift_cpu_ms;
  int strokes = 0, samples = 0, frames = 0, dropped = 0;
  double seconds = 0.0;
};

Report report();

}  // namespace sharit::gp_timing

#define SHARIT_GP_TIME_CAT2(a, b) a##b
#define SHARIT_GP_TIME_CAT(a, b) SHARIT_GP_TIME_CAT2(a, b)
/** -=S=-: times the rest of the enclosing block as \a name (the gp scoreboard). */
#define SHARIT_GP_TIME(name) \
  ::sharit::gp_timing::Scope SHARIT_GP_TIME_CAT(sharit_gp_time_, __LINE__)(name)
/** -=S=-: a draw engine's timer name (the engine's name read only while measuring). */
#define SHARIT_GP_ENGINE(instance, what) \
  ::sharit::gp_timing::engine_name( \
      ::sharit::gp_timing::on() ? (instance).name_get().c_str() : "", what)

extern "C" {
/** GHOST: the Pencil touched down at \a timestamp (`UITouch.timestamp`), in the window view's points. */
void SHARIT_gp_timing_pencil_down(double timestamp, double x, double y);
/** GHOST: one of the Pencil's (coalesced) samples, in the window view's points. */
void SHARIT_gp_timing_pencil_sample(double timestamp, double x, double y);
/** GHOST: the Pencil lifted at \a timestamp. */
void SHARIT_gp_timing_pencil_up(double timestamp);
/** GHOST: a frame was presented (the latency probe's own arguments,
 * `GHOST_iosLatencyPresented`). */
void SHARIT_gp_timing_presented(double presented,
                                double step,
                                double pencil,
                                double pencil_newest,
                                bool continuous,
                                double handed_over);
/** GHOST: a stage measured there (the swap), \a seconds long, ending now. */
void SHARIT_gp_timing_add(const char *name, double seconds);
/** Whether a measurement runs (for GHOST). */
bool SHARIT_gp_timing_on();
}
