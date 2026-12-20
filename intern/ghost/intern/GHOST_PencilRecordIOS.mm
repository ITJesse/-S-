/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup GHOST
 *
 * -=S=- (gp-measure, 12-10): the Apple Pencil's touches for the Grease Pencil scoreboard, and a
 * real Pencil stroke recorded and replayed.
 *
 * - The touch hooks (`GHOST_iosPencilTouches`, one line in `GHOST_WindowIOS.mm` each where a
 *   Pencil touch begins, moves and ends) hand the scoreboard (`BKE_sharit_gp_timing.hh`) the
 *   Pencil's times and places, and while recording keep every UIKit sample: time, place, force,
 *   altitude and azimuth, coalesced and predicted.
 * - The event hook (`GHOST_iosPencilRecordEvent`, one line in `GHOST_System::pushEvent`) keeps,
 *   while recording, the GHOST events the Pencil made (moves, press, release, with their tablet
 *   data), each with its time.
 * - `GHOST_iosPencilReplay` pushes recorded GHOST events into GHOST's queue again at their own
 *   timing (from the main queue): everything after UIKit runs as it did for the real stroke,
 *   repeatably, in any build.
 */

#import <QuartzCore/QuartzCore.h>
#import <UIKit/UIKit.h>

#include <algorithm>
#include <atomic>
#include <mutex>
#include <vector>

#include "GHOST_EventButton.hh"
#include "GHOST_EventCursor.hh"
#include "GHOST_ISystem.hh"
#include "GHOST_System.hh"
#include "GHOST_Types.hh"
#include "GHOST_WindowManager.hh"

/* The scoreboard (`BKE_sharit_gp_timing.hh`). */
extern "C" void SHARIT_gp_timing_pencil_down(double timestamp, double x, double y);
extern "C" void SHARIT_gp_timing_pencil_sample(double timestamp, double x, double y);
extern "C" void SHARIT_gp_timing_pencil_up(double timestamp);
extern "C" bool SHARIT_gp_timing_on();

/** A recorded UIKit sample. */
struct GHOST_PencilTouchSample {
  /** 'b' began, 'c' coalesced (a move), 'p' predicted, 'e' ended, 'x' cancelled. */
  char kind;
  double time, x, y, force, max_force, altitude, azimuth;
};

/** A recorded GHOST event. */
struct GHOST_PencilEventSample {
  /** 'm' move, 'd' press, 'u' release. */
  char kind;
  double time;
  int32_t x, y;
  GHOST_TButton button;
  GHOST_TabletData tablet;
};

static struct {
  std::mutex mutex;
  /* Written under #mutex; also read without it (relaxed) so that a Pencil touch or event takes no
   * lock and does no work while nothing is recorded (gp-1211-measure-lockfree). */
  std::atomic<bool> recording = false;
  std::vector<GHOST_PencilTouchSample> touches;
  std::vector<GHOST_PencilEventSample> events;
  /* A replay running: its events are not recorded again, and real Pencil events don't mix in. */
  int replaying = 0;
  uint64_t replay_id = 0;
} g_rec;

static void record_touch(const char kind, UITouch *touch, UIView *view)
{
  const CGPoint p = [touch locationInView:view];
  g_rec.touches.push_back({kind,
                           touch.timestamp,
                           p.x,
                           p.y,
                           touch.force,
                           touch.maximumPossibleForce,
                           touch.altitudeAngle,
                           [touch azimuthAngleInView:view]});
}

/**
 * A Pencil touch began ('b'), moved ('m') or ended ('e', 'x' cancelled), in \a view's points.
 * For a move, the event's coalesced samples are taken (and while recording, its predicted ones).
 */
extern "C" void GHOST_iosPencilTouches(void *touch_ptr, void *event_ptr, void *view_ptr, char phase)
{
  UITouch *touch = (__bridge UITouch *)touch_ptr;
  UIEvent *event = (__bridge UIEvent *)event_ptr;
  UIView *view = (__bridge UIView *)view_ptr;
  if (touch == nil || touch.type != UITouchTypePencil) {
    return;
  }
  /* Nothing measured or recorded (the usual case): no lock, no work. */
  const bool measuring = SHARIT_gp_timing_on();
  if (!measuring && !g_rec.recording.load(std::memory_order_relaxed)) {
    return;
  }
  /* The lock guards only the recording; the scoreboard's calls lock on their own. */
  std::unique_lock<std::mutex> lock(g_rec.mutex, std::defer_lock);
  if (g_rec.recording.load(std::memory_order_relaxed)) {
    lock.lock();
  }
  const bool recording = lock.owns_lock() && g_rec.recording;
  if (!measuring && !recording) {
    return;
  }
  switch (phase) {
    case 'b': {
      const CGPoint p = [touch locationInView:view];
      if (measuring) {
        SHARIT_gp_timing_pencil_down(touch.timestamp, p.x, p.y);
      }
      if (recording) {
        record_touch('b', touch, view);
      }
      break;
    }
    case 'm': {
      NSArray<UITouch *> *coalesced = event ? [event coalescedTouchesForTouch:touch] : nil;
      if (coalesced.count == 0) {
        coalesced = @[ touch ];
      }
      for (UITouch *c in coalesced) {
        if (measuring) {
          const CGPoint p = [c locationInView:view];
          SHARIT_gp_timing_pencil_sample(c.timestamp, p.x, p.y);
        }
        if (recording) {
          record_touch('c', c, view);
        }
      }
      if (recording && event) {
        for (UITouch *p in [event predictedTouchesForTouch:touch]) {
          record_touch('p', p, view);
        }
      }
      break;
    }
    case 'e':
    case 'x':
      if (measuring) {
        SHARIT_gp_timing_pencil_up(touch.timestamp);
      }
      if (recording) {
        record_touch(phase, touch, view);
      }
      break;
    default:
      break;
  }
}

/** Every GHOST event pushed (`GHOST_System::pushEvent`): kept while recording when the Pencil
 * made it. */
extern "C" void GHOST_iosPencilRecordEvent(const GHOST_IEvent *event)
{
  if (event == nullptr || !g_rec.recording.load(std::memory_order_relaxed)) {
    return;
  }
  std::lock_guard lock(g_rec.mutex);
  if (!g_rec.recording || g_rec.replaying) {
    return;
  }
  GHOST_PencilEventSample s = {};
  s.time = CACurrentMediaTime();
  switch (event->getType()) {
    case GHOST_kEventCursorMove: {
      const GHOST_TEventCursorData *d = static_cast<const GHOST_TEventCursorData *>(
          event->getData());
      if (d->tablet.Active != GHOST_kTabletModeStylus) {
        return;
      }
      s.kind = 'm';
      s.x = d->x;
      s.y = d->y;
      s.tablet = d->tablet;
      break;
    }
    case GHOST_kEventButtonDown:
    case GHOST_kEventButtonUp: {
      const GHOST_TEventButtonData *d = static_cast<const GHOST_TEventButtonData *>(
          event->getData());
      if (d->tablet.Active != GHOST_kTabletModeStylus) {
        return;
      }
      s.kind = event->getType() == GHOST_kEventButtonDown ? 'd' : 'u';
      s.button = d->button;
      s.tablet = d->tablet;
      break;
    }
    default:
      return;
  }
  g_rec.events.push_back(s);
}

/** Starts recording (what was recorded before is dropped), or stops. */
extern "C" void GHOST_iosPencilRecord(const bool on)
{
  std::lock_guard lock(g_rec.mutex);
  if (on) {
    g_rec.touches.clear();
    g_rec.events.clear();
  }
  g_rec.recording = on;
}

/** The recorded touches, oldest first: \a each is called for every one. */
extern "C" void GHOST_iosPencilRecordedTouches(
    void (*each)(void *user, char kind, const double values[7]), void *user)
{
  std::lock_guard lock(g_rec.mutex);
  for (const GHOST_PencilTouchSample &s : g_rec.touches) {
    const double values[7] = {s.time, s.x, s.y, s.force, s.max_force, s.altitude, s.azimuth};
    each(user, s.kind, values);
  }
}

/** The recorded GHOST events, oldest first: (kind, time, x, y, button, active, pressure, x tilt,
 * y tilt, iOS touch flags). */
extern "C" void GHOST_iosPencilRecordedEvents(
    void (*each)(void *user, char kind, const double values[9]), void *user)
{
  std::lock_guard lock(g_rec.mutex);
  for (const GHOST_PencilEventSample &s : g_rec.events) {
    const double values[9] = {s.time,
                              double(s.x),
                              double(s.y),
                              double(s.button),
                              double(s.tablet.Active),
                              double(s.tablet.Pressure),
                              double(s.tablet.Xtilt),
                              double(s.tablet.Ytilt),
                              double(s.tablet.IOSTouch)};
    each(user, s.kind, values);
  }
}

/**
 * Pushes \a count GHOST events into GHOST's queue for the active window, each at its own time
 * from now (\a values as #GHOST_iosPencilRecordedEvents gives them, times relative to the
 * first). Returns false without an active window. A new replay or `GHOST_iosPencilReplayStop`
 * ends one still running (a press left down gets its release).
 */
extern "C" bool GHOST_iosPencilReplay(const char *kinds, const double (*values)[9], const int count)
{
  GHOST_System *system = static_cast<GHOST_System *>(GHOST_ISystem::getSystem());
  if (system == nullptr || count <= 0) {
    return false;
  }
  GHOST_IWindow *window = system->getWindowManager()->getActiveWindow();
  if (window == nullptr) {
    return false;
  }
  std::vector<GHOST_PencilEventSample> events(count);
  for (int i = 0; i < count; i++) {
    GHOST_PencilEventSample &s = events[i];
    s.kind = kinds[i];
    s.time = values[i][0] - values[0][0];
    s.x = int32_t(values[i][1]);
    s.y = int32_t(values[i][2]);
    s.button = GHOST_TButton(int(values[i][3]));
    s.tablet.Active = GHOST_TTabletMode(int(values[i][4]));
    s.tablet.Pressure = float(values[i][5]);
    s.tablet.Xtilt = float(values[i][6]);
    s.tablet.Ytilt = float(values[i][7]);
    s.tablet.IOSTouch = uint8_t(values[i][8]);
  }
  uint64_t id;
  {
    std::lock_guard lock(g_rec.mutex);
    id = ++g_rec.replay_id;
    g_rec.replaying = 1;
  }
  const double start = CACurrentMediaTime();
  auto *shared = new std::vector<GHOST_PencilEventSample>(std::move(events));
  auto *next = new size_t(0);
  auto *pressed = new bool(false);
  /* One block re-armed for each event: it runs on the main queue, as UIKit's touches do. */
  __block void (^step)(void);
  void (^body)(void) = ^{
    bool stop;
    {
      std::lock_guard lock(g_rec.mutex);
      stop = g_rec.replay_id != id;
    }
    GHOST_IWindow *win = system->getWindowManager()->getActiveWindow();
    while (!stop && *next < shared->size() &&
           (*shared)[*next].time <= CACurrentMediaTime() - start)
    {
      const GHOST_PencilEventSample &s = (*shared)[*next];
      if (win != nullptr) {
        if (s.kind == 'm') {
          system->pushEvent(std::make_unique<GHOST_EventCursor>(
              system->getMilliSeconds(), GHOST_kEventCursorMove, win, s.x, s.y, s.tablet));
        }
        else {
          *pressed = s.kind == 'd';
          system->pushEvent(std::make_unique<GHOST_EventButton>(
              system->getMilliSeconds(),
              s.kind == 'd' ? GHOST_kEventButtonDown : GHOST_kEventButtonUp,
              win,
              s.button,
              s.tablet));
        }
      }
      (*next)++;
    }
    if (!stop && *next < shared->size()) {
      const double wait = (*shared)[*next].time - (CACurrentMediaTime() - start);
      dispatch_after(dispatch_time(DISPATCH_TIME_NOW, int64_t(std::max(0.0, wait) * 1e9)),
                     dispatch_get_main_queue(),
                     step);
      return;
    }
    if (*pressed && win != nullptr) {
      /* Stopped with the press down: let go, as a cancelled touch does. */
      GHOST_TabletData tablet = GHOST_TABLET_DATA_NONE;
      tablet.Active = GHOST_kTabletModeStylus;
      system->pushEvent(std::make_unique<GHOST_EventButton>(system->getMilliSeconds(),
                                                            GHOST_kEventButtonUp,
                                                            win,
                                                            GHOST_kButtonMaskLeft,
                                                            tablet));
    }
    {
      std::lock_guard lock(g_rec.mutex);
      if (g_rec.replay_id == id) {
        g_rec.replaying = 0;
      }
    }
    delete shared;
    delete next;
    delete pressed;
    step = nil;
  };
  step = [body copy];
  dispatch_async(dispatch_get_main_queue(), step);
  return true;
}

/** Ends a running replay. */
extern "C" void GHOST_iosPencilReplayStop()
{
  std::lock_guard lock(g_rec.mutex);
  g_rec.replay_id++;
}

/** Whether a replay is running. */
extern "C" bool GHOST_iosPencilReplaying()
{
  std::lock_guard lock(g_rec.mutex);
  return g_rec.replaying != 0;
}
