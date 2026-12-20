/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup GHOST
 *
 * -=S=- (gp-input, 2026-12-10): see `GHOST_PencilIOS.h`.
 */

#include "GHOST_LiveInkIOS.h" /* -=S=- (gp-wetink): the one owner of `gp_live_ink`'s default. */
#include "GHOST_PencilIOS.h"

#include <cstdio>
#include <mutex>
#include <string>

#include "../../../source/blender/blenlib/BLI_sharit_switch.hh"

bool GHOST_iosPencilTouchdownInk(void)
{
  return sharit::switch_on("gp_touchdown_ink", true);
}

void GHOST_iosPencilTouchdownCount(const char *what, const int n)
{
  const std::string name = std::string("gp_touchdown_ink.") + what;
  sharit::counter_add(name.c_str(), n);
}

void GHOST_iosPencilTouchdownForce(const float pressure)
{
  static std::mutex mutex;
  static float last[16];
  static int count = 0;
  std::lock_guard lock(mutex);
  last[count % 16] = pressure;
  count++;
  std::string text;
  const int n = count < 16 ? count : 16;
  for (int i = count - n; i < count; i++) {
    char word[16];
    snprintf(word, sizeof(word), i + 1 < count ? "%.3f " : "%.3f", last[i % 16]);
    text += word;
  }
  sharit::note_set("gp_touchdown_ink.began_force", text.c_str());
}

/* -------------------------------------------------------------------- */
/** \name Predicted samples and hover
 * \{ */

#define SHARIT_PENCIL_EXPORT __attribute__((used, visibility("default")))

namespace {

constexpr int PREDICTED_MAX = 16;

struct PencilShared {
  std::mutex mutex;
  int predicted_len = 0;
  float predicted_xy[PREDICTED_MAX][2] = {};
  float predicted_pressure[PREDICTED_MAX] = {};
  double predicted_time[PREDICTED_MAX] = {};
  bool hovering = false;
  float hover_xy[2] = {0.0f, 0.0f};
  int bench_count = 0;
  double bench_step = 0.0;
};

PencilShared &shared()
{
  static PencilShared data;
  return data;
}

}  // namespace

bool GHOST_iosPencilPredictedOn(void)
{
  /* One source of predictions for both readers: the predicted tip and the live ink. */
  return sharit::switch_on("gp_predicted_tip", false) || GHOST_iosLiveInkOn();
}

/* Kept and exported: read from a script (ctypes, `CDLL(None)`) as well as from C. */
SHARIT_PENCIL_EXPORT int GHOST_iosPencilPredicted(float r_xy[][2], float *r_pressure, double *r_time, const int max)
{
  if (!GHOST_iosPencilPredictedOn()) {
    return 0;
  }
  PencilShared &s = shared();
  std::lock_guard lock(s.mutex);
  const int n = (max < s.predicted_len) ? max : s.predicted_len;
  for (int i = 0; i < n; i++) {
    if (r_xy) {
      r_xy[i][0] = s.predicted_xy[i][0];
      r_xy[i][1] = s.predicted_xy[i][1];
    }
    if (r_pressure) {
      r_pressure[i] = s.predicted_pressure[i];
    }
    if (r_time) {
      r_time[i] = s.predicted_time[i];
    }
  }
  return n > 0 ? n : 0;
}

/* Kept and exported: read from a script (ctypes, `CDLL(None)`) as well as from C. */
SHARIT_PENCIL_EXPORT bool GHOST_iosPencilHovering(float r_xy[2])
{
  PencilShared &s = shared();
  std::lock_guard lock(s.mutex);
  if (s.hovering && r_xy) {
    r_xy[0] = s.hover_xy[0];
    r_xy[1] = s.hover_xy[1];
  }
  return s.hovering;
}

void GHOST_iosPencilPredictedSet(const float (*xy)[2],
                                 const float *pressure,
                                 const double *time,
                                 int n)
{
  PencilShared &s = shared();
  std::lock_guard lock(s.mutex);
  n = (n < 0) ? 0 : (n > PREDICTED_MAX ? PREDICTED_MAX : n);
  for (int i = 0; i < n; i++) {
    s.predicted_xy[i][0] = xy[i][0];
    s.predicted_xy[i][1] = xy[i][1];
    s.predicted_pressure[i] = pressure[i];
    s.predicted_time[i] = time[i];
  }
  s.predicted_len = n;
}

void GHOST_iosPencilHoverSet(const bool hovering, const float x, const float y)
{
  PencilShared &s = shared();
  std::lock_guard lock(s.mutex);
  s.hovering = hovering;
  s.hover_xy[0] = x;
  s.hover_xy[1] = y;
}

/* Kept and exported: read from a script (ctypes, `CDLL(None)`) as well as from C. */
SHARIT_PENCIL_EXPORT void GHOST_iosPencilPredictedBench(const int n, const double step_s)
{
  PencilShared &s = shared();
  std::lock_guard lock(s.mutex);
  s.bench_count = (n < 0) ? 0 : (n > PREDICTED_MAX ? PREDICTED_MAX : n);
  s.bench_step = step_s;
}

int GHOST_iosPencilPredictedBenchCount(double *r_step_s)
{
  PencilShared &s = shared();
  std::lock_guard lock(s.mutex);
  if (r_step_s) {
    *r_step_s = s.bench_step;
  }
  return s.bench_count;
}

/** \} */
