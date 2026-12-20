/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup GHOST
 *
 * -=S=- live ink (Grease Pencil, 2026-12-10): while the Apple Pencil draws in Draw Mode, the
 * newest piece of the stroke is drawn by -=S=- in its own transparent Metal layer above the 3D
 * view, one refresh after the Pencil's samples arrive, and given back to Blender's own drawing as
 * each of Blender's frames that contains it is ready. Nothing is stored. Display only.
 *
 * The ink starts at the tip of Blender's newest frame (as Blender draws it, after its smoothing),
 * draws the samples Blender has not consumed yet and the predicted ones, and leaves out the disc
 * of Blender's round tip so no pixel is covered by both. It re-anchors when Blender's frame's
 * present command buffer completes (`GHOST_iosLiveInkFrameCompleted`), so the two layers reach the
 * compositor together.
 *
 * Switch `gp_live_ink` (`BLI_sharit_switch.hh`), default OFF. Plain C: no Blender types here.
 *
 * Coordinates: "window px" are Blender's window pixels (x right, y UP from the bottom, as in
 * `wmEvent::xy` and `ARegion::winrct`). Samples are given in the window view's points (UIKit's
 * `locationInView:`), exactly what the Pencil's touches carry.
 */

#pragma once

#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

#define GHOST_LIVE_INK_CURVE_LEN 256
#define GHOST_LIVE_INK_MAX_EXCLUDE 16

/** What the ink draws with, computed by Blender's side (`sharit_gp_live_ink.cc`) from the brush,
 * the material, the layer and the view, through Blender's own functions. */
typedef struct GHOST_LiveInkStyle {
  /** Display-encoded (as Blender's drawable holds it) straight RGB, and the stroke's alpha before
   * the per-point opacity. */
  float color[4];
  /** Displayed radius in px at pressure 1 (before #radius_curve) at window px (x, y):
   * `radius_affine[0] * x + radius_affine[1] * y + radius_affine[2]`. */
  float radius_affine[3];
  /** Factor of the radius at pressure `i / (LEN - 1)` (all 1 without size pressure). */
  float radius_curve[GHOST_LIVE_INK_CURVE_LEN];
  /** Point opacity at pressure `i / (LEN - 1)` (brush strength times its pressure curve). */
  float opacity_curve[GHOST_LIVE_INK_CURVE_LEN];
  /** The Preferences' pressure mapping (Input > Tablet), which Blender applies to every event's
   * pressure before the brush sees it (`wm_pressure_curve`); the ink applies it to each sample's
   * raw pressure before it reads the two tables: `pow(clamp(p / pressure_max, 0, 1),
   * pressure_exponent)`. `pressure_max` 0: no division. `pressure_exponent` 1 (or 0): none. */
  float pressure_max;
  float pressure_exponent;
  /** Material/brush hardness, 1 = hard edge. */
  float hardness;
  /** The 3D view region the stroke is drawn in, window px: xmin, ymin, xmax, ymax (exclusive). */
  float clip[4];
  /** Regions drawn over the 3D view (region overlap), window px; the ink leaves them out. */
  int exclude_len;
  float exclude[GHOST_LIVE_INK_MAX_EXCLUDE][4];
  /** Blender's window height in px (the drawable's), for the flip to the layer's pixels. */
  int window_height;
} GHOST_LiveInkStyle;

/** One Pencil sample. */
typedef struct GHOST_LiveInkSample {
  /** In the window view's points (`locationInView:` of the window's view). */
  float x, y;
  /** `force / maximumPossibleForce` as the Pencil's events carry it (1 when unknown). */
  float pressure;
  /** `UITouch.timestamp` (CACurrentMediaTime's clock). */
  double time;
} GHOST_LiveInkSample;

/** The tip of Blender's stroke after a step: its last point as Blender draws it. */
typedef struct GHOST_LiveInkTip {
  /** Window px. */
  float x, y;
  /** Displayed radius in px. */
  float radius;
  /** The point's opacity. */
  float opacity;
} GHOST_LiveInkTip;

typedef enum GHOST_LiveInkPhase {
  GHOST_LIVE_INK_DOWN = 0,
  GHOST_LIVE_INK_MOVE = 1,
  GHOST_LIVE_INK_UP = 2,
  GHOST_LIVE_INK_CANCEL = 3,
} GHOST_LiveInkPhase;

/** Blender's side, after every redraw of a window whose 3D view can take ink (null: nothing
 * there can; the ink is disarmed). `ghost_window` is the window's `GHOST_WindowHandle`. */
void GHOST_iosLiveInkArm(void *ghost_window, const GHOST_LiveInkStyle *style);

/** The Pencil (main thread): the samples of one delivery, oldest first, and UIKit's predicted
 * ones for after them (replaced every delivery, never kept). */
void GHOST_iosLiveInkPencil(GHOST_LiveInkPhase phase,
                            const GHOST_LiveInkSample *samples,
                            int samples_len,
                            const GHOST_LiveInkSample *predicted,
                            int predicted_len);

/** The paint operator: its stroke began (`accepted` false: the ink can't match it, withdraw). */
void GHOST_iosLiveInkStrokeBegin(bool accepted);
/** The paint operator made a step: every sample delivered so far is in it; `tip` is its tip. */
void GHOST_iosLiveInkStep(const GHOST_LiveInkTip *tip);
/** The paint operator finished the stroke (the frame after this holds the final stroke). */
void GHOST_iosLiveInkStrokeDone(void);

/** A Blender frame is handed over to be presented (`GHOST_ContextIOS::metalSwapBuffers`). */
void GHOST_iosLiveInkHandover(void *drawable);
/** That frame's present command buffer completed on the GPU (any thread). */
void GHOST_iosLiveInkFrameCompleted(const void *drawable);

/** Whether `gp_live_ink` is on: callers check it before any work of their own (one relaxed
 * atomic load). */
bool GHOST_iosLiveInkOn(void);

/** Whether the ink owns the current stroke (Blender's own predicted tip is then not drawn). */
bool GHOST_iosLiveInkActive(void);

/** Tests and probes (`_sharit_frame.gp_live_ink(cmd, arg)`). Returns text owned by the ink, valid
 * until the next call. Commands: `help`, `switch` (arg 1, 0 or -1), `stats`, `stats_reset`,
 * `replay` (arg "seconds latency_ms [path]"), `test_style` (arg "r g b a radius_px hardness"),
 * `snapshot` (arg: a PNG path or ""), `status`, `clear`. */
const char *GHOST_iosLiveInkCommand(const char *cmd, const char *arg);

#ifdef __cplusplus
}
#endif
