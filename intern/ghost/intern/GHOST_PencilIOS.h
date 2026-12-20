/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

#pragma once

/** \file
 * \ingroup GHOST
 *
 * -=S=- (gp-input, the Grease Pencil rebuild, 2026-12-10): the Apple Pencil's own input, the
 * parts that do not need the window's gesture state (`GHOST_WindowIOS.mm` keeps that).
 *
 * Ink at touch-down (switch `gp_touchdown_ink`, on by default): where the Pencil's press paints
 * (the input table's `pencil_down_view3d_paint` row), Blender's button goes down when the Pencil
 * touches the glass, and every sample after it goes to Blender as it arrives, as a desktop
 * tablet's pen does: not when UIKit has known the drag (about 10 points of travel). Off: the
 * press waits for UIKit's drag, as before.
 */

#ifdef __cplusplus
extern "C" {
#endif

/** The switch `gp_touchdown_ink` (default on). */
bool GHOST_iosPencilTouchdownInk(void);

/** Counts for the bench (`_sharit_frame.gp_counters("gp_touchdown_ink.")`): \a what is
 * "press" (a press sent at contact), "moves" (samples sent before UIKit knew the drag, \a n of
 * them), "release", "release_cancelled", "stale" (a press left down by a touch the view never
 * heard end, let go at the next). */
void GHOST_iosPencilTouchdownCount(const char *what, int n);
/** The force the Pencil touched down with (the first sample of touchesBegan's delivery, over its
 * maximum: 0 when it touched down too lightly to say): the last 16, oldest first, kept in the
 * note `gp_touchdown_ink.began_force` (`_sharit_frame.gp_counters("gp_touchdown_ink.")`), for the
 * iPad probe to show what a real Pencil gives there. */
void GHOST_iosPencilTouchdownForce(float pressure);

#ifdef __cplusplus
}
#endif

/* -------------------------------------------------------------------- */
/** \name Predicted samples and hover (the gp workers' shared interface, `notes/gp-briefs-1210.md`
 * section D)
 *
 * Main thread: `GHOST_WindowIOS.mm` sets them as UIKit delivers; readers (the predicted tip, the
 * live ink) read them on the main thread between deliveries. A lock keeps another thread safe.
 * \{ */

#ifdef __cplusplus
extern "C" {
#endif

/** UIKit's predicted samples of the newest Pencil delivery (`predictedTouchesForTouch:`), in
 * Blender's window pixel coordinates (the events' space, `wmEvent.xy`: y up from the window's
 * bottom), oldest first: at most \a max written; returns how many. 0 when there are none or the Pencil is up. Each has its pressure
 * (0..1) and time (seconds, the touches' clock: system uptime). */
int GHOST_iosPencilPredicted(float r_xy[][2], float *r_pressure, double *r_time, int max);

/** The Pencil hovers over a Blender window (above the glass, not touching): where (window
 * pixels, y up as #GHOST_iosPencilPredicted). False when it does not, or it touches. */
bool GHOST_iosPencilHovering(float r_xy[2]);

/** The predictions are kept while either reader is on: the switch `gp_predicted_tip` (the predicted
 * tip draws the tip briefly where the Pencil is going) or `gp_live_ink` (gp-wetink's layer); both
 * default OFF. With both off, the window keeps no predictions (nothing is read from UIKit) and
 * #GHOST_iosPencilPredicted gives 0. */
bool GHOST_iosPencilPredictedOn(void);
/** Set by the window (`GHOST_WindowIOS.mm`): \a n samples (0 clears). */
void GHOST_iosPencilPredictedSet(const float (*xy)[2], const float *pressure, const double *time,
                                 int n);
/** Set by the window: hovering at \a x, \a y (window pixels), or not. */
void GHOST_iosPencilHoverSet(bool hovering, float x, float y);

/** Bench only (its made-up touches have no predictions): \a n > 0 makes the window predict \a n
 * samples \a step_s apart by carrying on the delivery's last motion, as a stand-in for UIKit's;
 * 0 turns that off. Set from a script through ctypes. */
void GHOST_iosPencilPredictedBench(int n, double step_s);
/** The bench's stand-in setting (0: off). */
int GHOST_iosPencilPredictedBenchCount(double *r_step_s);

#ifdef __cplusplus
}
#endif

/** \} */
