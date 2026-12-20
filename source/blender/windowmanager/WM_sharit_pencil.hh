/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup wm
 *
 * -=S=- (gp-input, 12-11): the Apple Pencil's predicted samples for Blender's side (gp-stroke's
 * predicted tip), with the pressure Blender's events carry: GHOST hands the raw force
 * (`GHOST_iosPencilPredicted`, as its events' `GHOST_TabletData.Pressure`); the window manager
 * maps every event's through #wm_pressure_curve (the Preferences' Input > Tablet threshold and
 * softness), and so does this, so the predicted tip's width joins the stroke's without a jump.
 *
 * iOS only (`WITH_APPLE_CROSSPLATFORM`; defined in `intern/wm_ios_input_table.cc`).
 */

#pragma once

/** UIKit's predicted samples of the newest Pencil delivery: window pixels (`wmEvent.xy`'s space,
 * y up), oldest first, at most \a max; the pressure as a #wmEvent's (#wm_pressure_curve), the time
 * in seconds (the touches' clock). Returns how many; 0 when there are none, the Pencil is up,
 * or both `gp_predicted_tip` and `gp_live_ink` are off. */
extern "C" int WM_sharit_pencil_predicted(float r_xy[][2],
                                          float *r_pressure,
                                          double *r_time,
                                          int max);
