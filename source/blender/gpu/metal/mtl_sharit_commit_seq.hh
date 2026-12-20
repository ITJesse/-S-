/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

#pragma once

/** \file
 * \ingroup gpu
 *
 * -=S=- gp-present (12-10): the main command buffers' commits counted, and their completions, so
 * that a storage buffer read on unified memory waits only for the GPU work that wrote it
 * (`MTLStorageBuf::read`, switch `gp_storagebuf_wait`; `notes/gp-present-path-1209.md` 6 (a)).
 *
 * While the switch is on, every commit of #MTLCommandBufferManager::submit gets the next number,
 * in commit order, and reports its completion with it (a completed handler of its own). While it
 * is off nothing is numbered and no handler is added: Blender's commits as they were. "Completed up to N" is said only when every commit numbered 1
 * to N has completed, whatever order the GPU finished them in: a read that needs commit N never
 * relies on Metal completing command buffers in commit order, nor on one queue.
 *
 * The commits from before the numbering (re)started are not counted, so a read narrows only once
 * a full wait (#GPU_finish) since then has seen them done ("clean").
 */

#include <atomic>
#include <cstdint>
#include <mutex>
#include <set>

namespace blender::gpu::sharit_commit_seq {

struct State {
  std::mutex mutex;
  uint64_t committed = 0;
  uint64_t completed_upto = 0;
  /* Completed out of order, above `completed_upto`. */
  std::set<uint64_t> ahead;
  /* The last commit was numbered (the switch on), and a full wait since numbering began. */
  std::atomic<bool> numbering{false};
  bool clean = false;
  /* For tests: times the numbering (re)started, and times it became clean. */
  int starts = 0, cleans = 0;
};

inline State &state()
{
  static State s;
  return s;
}

/** Just before a commit: its number while \a on (the switch), else 0 (not counted). */
inline uint64_t commit_if(const bool on)
{
  State &s = state();
  if (!on) {
    /* (Off: no lock, nothing, unless numbering just stopped.) */
    if (s.numbering.load(std::memory_order_relaxed)) {
      std::lock_guard lock(s.mutex);
      s.numbering = false;
    }
    return 0;
  }
  std::lock_guard lock(s.mutex);
  if (!s.numbering) {
    s.numbering = true;
    s.clean = false;
    s.starts++;
  }
  return ++s.committed;
}

/** After a full wait (#GPU_finish): every commit so far, counted or not, is done. */
inline void mark_clean()
{
  State &s = state();
  std::lock_guard lock(s.mutex);
  if (s.numbering && !s.clean) {
    s.clean = true;
    s.cleans++;
  }
}

/** For tests: (re)starts and cleans since the last call. */
inline void take_counts(int *r_starts, int *r_cleans)
{
  State &s = state();
  std::lock_guard lock(s.mutex);
  *r_starts = s.starts;
  *r_cleans = s.cleans;
  s.starts = s.cleans = 0;
}

/** Whether a read may wait for counted commits only (see above). */
inline bool clean()
{
  State &s = state();
  std::lock_guard lock(s.mutex);
  return s.numbering && s.clean;
}

/** A commit's completion (any thread). */
inline void completed(const uint64_t seq)
{
  State &s = state();
  std::lock_guard lock(s.mutex);
  if (seq != s.completed_upto + 1) {
    s.ahead.insert(seq);
    return;
  }
  s.completed_upto++;
  while (!s.ahead.empty() && *s.ahead.begin() == s.completed_upto + 1) {
    s.ahead.erase(s.ahead.begin());
    s.completed_upto++;
  }
}

/** The number of the newest commit so far. */
inline uint64_t last_committed()
{
  State &s = state();
  std::lock_guard lock(s.mutex);
  return s.committed;
}

/** Whether every commit up to \a seq has completed. */
inline bool done(const uint64_t seq)
{
  State &s = state();
  std::lock_guard lock(s.mutex);
  return s.completed_upto >= seq;
}

}  // namespace blender::gpu::sharit_commit_seq
