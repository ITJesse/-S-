/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edsculpt
 *
 * -=S=- (12-11, switch `gp_predicted_tip`, default off): while the Draw tool's stroke grows, the
 * paint cursor draws a short segment from the Pencil's newest real sample to UIKit's predicted
 * position (`WM_sharit_pencil_predicted`), in the stroke's colour and its radius at the newest
 * pressure, clamped to ~1.5 refreshes of motion. Display only: nothing is stored, and the next
 * frame draws it again from the newest samples. Refused (nothing drawn) for what it can't match:
 * textured or gradient materials, non-normal layer blends, layer or stroke opacity below 1,
 * stabilizer, a non-Draw brush or the eraser. While gp-wetink's live ink owns the stroke it
 * draws its own predicted tip, and this one is not drawn.
 */

#pragma once

namespace blender::ed::sculpt_paint {

struct PaintCursorContext;

/** From `grease_pencil_cursor_draw` while a stroke is being drawn (the cursor's immediate-mode
 * shader bound, window coordinates). Draws the tip or nothing. */
void sharit_gp_predicted_tip_draw(PaintCursorContext &pcontext);

/** From the Draw tool, at each of its samples: the pressure the newest stored point was made
 * with (the window's event state does not carry the pressure). */
void sharit_gp_predicted_tip_sample(float pressure);

}  // namespace blender::ed::sculpt_paint
