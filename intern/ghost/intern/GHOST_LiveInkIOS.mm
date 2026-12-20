/* SPDX-FileCopyrightText: 2026 -=S=-
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup GHOST
 *
 * -=S=- live ink (see `GHOST_LiveInkIOS.h` and `notes/gp-wetink-design-1210.md`).
 *
 * Threads: the Pencil, the arm, the steps and the handovers come on the main thread; a frame's
 * completion on a Metal thread. All of them only change the state under `g_ink.mutex` and ask for
 * a render; rendering (`nextDrawable`, encoding, present) runs on the ink's own serial queue, so a
 * wait for a drawable never holds the main thread. Compiled with ARC.
 */

#include "GHOST_LiveInkIOS.h"

#include "../../../source/blender/blenlib/BLI_sharit_switch.hh"

#import <ImageIO/ImageIO.h>
#import <Metal/Metal.h>
#import <MetalKit/MetalKit.h>
#import <QuartzCore/QuartzCore.h>
#import <UIKit/UIKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

/* -------------------------------------------------------------------- */
/** \name State
 * \{ */

namespace {

struct Sample {
  float x_pt, y_pt, pressure;
  double time;
  long seq;
};

struct FrameRecord {
  void *drawable;
  long id; /* Its number, for the gap check. */
  bool has_tip;
  GHOST_LiveInkTip tip;
  long consumed_seq;
  bool done;
};

struct InkPoint {
  float x, y, r, a; /* Ink layer pixels (y down), radius px, opacity. */
};

struct Uniforms {
  float size[2];   /* The layer's px. */
  float origin[2]; /* The layer's top left in the window's px: window = layer + origin. */
  float color[4];  /* Linear RGB, alpha. */
  float anchor[4]; /* x, y, radius, valid. */
  float hardness;
  int exclude_len;
  float pad1[2];
  float exclude[GHOST_LIVE_INK_MAX_EXCLUDE][4];
};

struct Ink {
  std::mutex mutex;

  /* Style: Blender's arm, or the test style. */
  bool armed = false;
  bool test_style = false;
  GHOST_LiveInkStyle style = {};

  /* The stroke. */
  bool stroke = false;    /* Between DOWN and the clear after the lift. */
  bool begun = false;     /* The paint operator said it takes the stroke. */
  bool withdrawn = false; /* Not drawn for the rest of this stroke. */
  bool lifted = false;
  bool done = false; /* The operator finished: the next completed frame clears all. */
  int handovers_unbegun = 0;
  std::vector<Sample> samples;
  std::vector<Sample> predicted;
  long next_seq = 1;
  long delivered_seq = 0;

  /* Blender's newest step, not yet handed over. */
  bool pending_has_tip = false;
  GHOST_LiveInkTip pending_tip = {};
  long pending_seq = 0;
  bool pending_done = false;
  std::vector<FrameRecord> frames;

  /* The anchor: the tip of Blender's newest completed frame. */
  /* The Pencil came down before any redraw armed the ink (12-10, the bench: the switch turned on
   * and the stroke at once): its samples are kept, nothing is drawn, and the paint operator's
   * stroke begin arms it (its re-arm) and starts the drawing. */
  bool waiting_arm = false;
  bool anchor_valid = false;
  GHOST_LiveInkTip anchor = {};
  long anchor_seq = 0;

  /* Geometry, set on the main thread: the window's px (Blender's view, where every coordinate
   * here lives), and the layer's rect in it (px, y down from the top). The layer covers only the
   * 3D view's clip (its region, inside the camera border), not the window: 12-10, the full window
   * took 65 MB of drawables on the 13" iPad. It changes only between strokes. */
  float scale = 2.0f;
  int width_px = 0, height_px = 0;
  int layer_x = 0, layer_y = 0, layer_w = 0, layer_h = 0;
};

Ink g_ink;

struct Stats {
  std::mutex mutex;
  long deliveries = 0, renders = 0, presented = 0, dropped = 0, withdrawn = 0, refused = 0;
  long link_frames = 0;
  std::vector<float> glass_ms, main_us, render_us, gpu_us, handed_to_gpu_ms, gpu_to_glass_ms;
  std::vector<float> next_drawable_us; /* The wait in nextDrawable ("held" and "free"). */
  long next_drawable_over_1ms = 0;
  long released = 0; /* #release_drawables. */
  /* The gap check (gp-present's review, 12-11), per Blender frame handed over in a stroke: the
   * ink's first frame without that frame's piece reaches the glass at ti, Blender's frame at tb.
   * ti < tb: the piece is on neither layer for tb - ti (a gap, never allowed); ti >= tb: on both
   * for ti - tb (an overlap, up to a refresh allowed). */
  std::vector<float> gap_ms, overlap_ms;
  long gaps_over_1ms = 0;
};
Stats g_stats;

/* The gap check's pairs, newest last (any thread, under its own lock). */
struct GapEntry {
  long id;
  double tb, ti;
};
struct GapTable {
  std::mutex mutex;
  std::vector<GapEntry> entries;
  /* The ink's presents (anchor id, time), newest last: Blender's time can come after the ink's
   * frame that dropped its piece (exactly the gap). */
  std::vector<std::pair<long, double>> ink;
};
GapTable g_gaps;
/* The newest frame record the ink re-anchored on (kept across strokes for the last frame). */
std::atomic<long> g_anchor_id = 0;
long g_next_frame_id = 1; /* Under g_ink.mutex. */
/* Where the ink drops a frame's piece: "completed" (Blender's command buffer done, the first
 * design) or "presented" (Blender's drawable on the glass, the design note's own plan). */
std::atomic<bool> g_anchor_presented = false;

std::atomic<bool> g_render_queued = false;
/* Pacing. Rendering on every delivery queued all of the layer's drawables and put the ink that
 * many refreshes deep (milestone 1, 12-10: 59-72 ms p50 against Blender's 40-56). Three pacings,
 * chosen with `gp_live_ink("pacing", ...)`; the bench's A/B (12-10 11:14, 3 s replay, p50 sample ->
 * glass) picked the default:
 * - "held" (the default, 34 ms; GPU done -> glass 24 ms, under Blender's own 28): render on the
 *   ink's queue with at most 1 drawable between nextDrawable and its presented handler; a render
 *   asked for meanwhile waits for that handler, which comes right after a vsync.
 * - "link" (iOS 17; 51 ms at the screen's 120, 60 ms at 60): the ink's own CAMetalDisplayLink
 *   (`preferredFrameLatency` 1) on its own thread; a delivery only marks the ink dirty and the
 *   link's callback draws into the drawable the link hands over. "link_always" draws at every
 *   callback (51 ms). Kept for the iPad's A/B (`notes/gp-wetink-ipad-probe-1210.py`).
 * - "free": the first version, a render per delivery (68 ms).
 * The layer's format (8-bit or Blender's f16) and host (inside the MTKView or its sibling) made no
 * difference on the bench. The `g_in_flight` group is touched only on the ink's queue. */
enum class Pacing { Link, Held, Free };
std::atomic<Pacing> g_pacing = Pacing::Held;
int g_in_flight = 0;
bool g_render_held = false;
double g_oldest_in_flight = 0.0;
std::atomic<bool> g_dirty = false;
std::atomic<bool> g_hide_pending = false;
std::atomic<bool> g_link_paused = true;
id g_link = nil;      /* CAMetalDisplayLink (iOS 17). */
id g_link_driver = nil;
std::atomic<CFRunLoopRef> g_link_runloop = nullptr;
int g_link_idle = 0; /* Link thread only. */
std::atomic<bool> g_link_always = false; /* "link_always": a frame at every callback (A/B). */
int g_link_rate = 0;                     /* 0: the screen's maximum. */
dispatch_queue_t g_queue = nil;
id<MTLDevice> g_device = nil;
id<MTLCommandQueue> g_command_queue = nil;
id<MTLRenderPipelineState> g_pipeline = nil;
id<MTLRenderPipelineState> g_pipeline_offscreen = nil;
/* The layer's settings for the A/B (`gp_live_ink("layer", "<8|f16> <child|sibling>")`): 8-bit
 * sRGB (the ink's own), or Blender's RGBA16Float in extended sRGB; the ink view inside Blender's
 * MTKView (below its native panels) or its sibling directly above it. */
id<MTLRenderPipelineState> g_pipeline_f16 = nil;
std::atomic<bool> g_layer_f16 = false;
bool g_host_sibling = false;
CAMetalLayer *g_layer = nil; /* Owned by g_view. */
UIView *g_view = nil;
/* The layer's drawables: "held" has at most 1 waiting to show while 1 is shown, so 2 suffice
 * (12-10, the gp master: 2 at 2753 x 1648 BGRA8 is ~36 MB, 3 is ~54). `gp_live_ink("drawables",
 * "3")` for the A/B; the probe counts every nextDrawable wait over 1 ms. */
int g_drawable_count = 2;
CGRect g_window_frame = CGRectZero; /* Blender's view in the ink view's superview (points). */
bool g_layer_shown = false;

std::string g_reply;

const char *SWITCH_NAME = "gp_live_ink";

bool switch_on()
{
  return sharit::switch_on(SWITCH_NAME, false);
}

}  // namespace

/** \} */

/* -------------------------------------------------------------------- */
/** \name The layer and the pipeline
 * \{ */

@interface GHOSTLiveInkView : UIView
@end

@implementation GHOSTLiveInkView
+ (Class)layerClass
{
  return [CAMetalLayer class];
}
@end

static void link_frame(id link, id<CAMetalDrawable> drawable);

API_AVAILABLE(ios(17.0))
@interface GHOSTLiveInkLinkDriver : NSObject <CAMetalDisplayLinkDelegate>
@end

@implementation GHOSTLiveInkLinkDriver
- (void)metalDisplayLink:(CAMetalDisplayLink *)link needsUpdate:(CAMetalDisplayLinkUpdate *)update
{
  link_frame(link, update.drawable);
}
@end

/** The link's own thread (made once): its run loop runs for the life of the app. */
static bool link_thread_ensure()
{
  static std::once_flag once;
  std::call_once(once, [] {
    dispatch_semaphore_t ready = dispatch_semaphore_create(0);
    NSThread *thread = [[NSThread alloc] initWithBlock:^{
      /* A port keeps the run loop alive while no link is in it. */
      [NSRunLoop.currentRunLoop addPort:[NSMachPort port] forMode:NSDefaultRunLoopMode];
      g_link_runloop.store(CFRunLoopGetCurrent());
      dispatch_semaphore_signal(ready);
      while (true) {
        @autoreleasepool {
          [NSRunLoop.currentRunLoop runMode:NSDefaultRunLoopMode
                                 beforeDate:[NSDate dateWithTimeIntervalSinceNow:10.0]];
        }
      }
    }];
    thread.name = @"sharit.live_ink.link";
    thread.qualityOfService = NSQualityOfServiceUserInteractive;
    [thread start];
    dispatch_semaphore_wait(ready, dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC));
  });
  return g_link_runloop.load() != nullptr;
}

/** Runs `block` on the link's thread and waits for it (up to a second). */
static void link_thread_sync(void (^block)())
{
  CFRunLoopRef runloop = g_link_runloop.load();
  if (runloop == nullptr) {
    return;
  }
  dispatch_semaphore_t done = dispatch_semaphore_create(0);
  CFRunLoopPerformBlock(runloop, kCFRunLoopCommonModes, ^{
    block();
    dispatch_semaphore_signal(done);
  });
  CFRunLoopWakeUp(runloop);
  dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC));
}

/** Main thread: the link off. A layer with a link must never be asked for `nextDrawable`. */
static void stop_link()
{
  if (@available(iOS 17.0, *)) {
    CAMetalDisplayLink *link = (CAMetalDisplayLink *)g_link;
    if (link == nil) {
      return;
    }
    link_thread_sync(^{
      [link invalidate];
    });
    g_link = nil;
    g_link_driver = nil;
    g_link_paused.store(true);
  }
}

/** Main thread, once the layer exists: "link" pacing when the system has CAMetalDisplayLink. */
static bool start_link(CAMetalLayer *layer)
{
  if (@available(iOS 17.0, *)) {
    if (g_link != nil) {
      return true;
    }
    if (layer == nil || !link_thread_ensure()) {
      return false;
    }
    CAMetalDisplayLink *link = [[CAMetalDisplayLink alloc] initWithMetalLayer:layer];
    link.preferredFrameLatency = 1.0f;
    const float rate = float(g_link_rate > 0 ?
                                 g_link_rate :
                                 std::max<NSInteger>(60, UIScreen.mainScreen.maximumFramesPerSecond));
    link.preferredFrameRateRange = CAFrameRateRangeMake(rate, rate, rate);
    GHOSTLiveInkLinkDriver *driver = [[GHOSTLiveInkLinkDriver alloc] init];
    link.delegate = driver;
    const bool paused = !g_dirty.load();
    link.paused = paused;
    g_link_paused.store(paused);
    g_link = link;
    g_link_driver = driver;
    g_pacing = Pacing::Link;
    link_thread_sync(^{
      [link addToRunLoop:NSRunLoop.currentRunLoop forMode:NSRunLoopCommonModes];
    });
    return true;
  }
  return false;
}

static const char *INK_MSL = R"MSL(
#include <metal_stdlib>
using namespace metal;

struct Uniforms {
  float2 size;
  float2 origin;
  float4 color;
  float4 anchor;
  float hardness;
  int exclude_len;
  float2 pad1;
  float4 exclude[16];
};

struct VOut {
  float4 pos [[position]];
  float2 p1 [[flat]];
  float2 p2 [[flat]];
  float2 radius [[flat]];
  float2 alpha [[flat]];
};

vertex VOut ink_vert(uint vid [[vertex_id]],
                     uint iid [[instance_id]],
                     const device float4 *pts [[buffer(0)]],
                     constant Uniforms &u [[buffer(1)]])
{
  float4 a = pts[iid];
  float4 b = pts[iid + 1];
  float r = max(a.z, b.z) + 1.5;
  float2 lo = min(a.xy, b.xy) - r;
  float2 hi = max(a.xy, b.xy) + r;
  float2 corner = float2((vid & 1) ? hi.x : lo.x, (vid & 2) ? hi.y : lo.y);
  VOut o;
  /* The points are in the window's px; the layer starts at `origin`. */
  o.pos = float4((corner - u.origin) / u.size * float2(2.0, -2.0) + float2(-1.0, 1.0), 0.0, 1.0);
  o.p1 = a.xy;
  o.p2 = b.xy;
  o.radius = float2(a.z, b.z);
  o.alpha = float2(a.w, b.w);
  return o;
}

/* The segment's coverage as Grease Pencil's stroke mask makes it (`draw_grease_pencil_lib.glsl`,
 * gpencil_stroke_segment_mask with round corners and gpencil_stroke_hardess_mask), with an
 * analytic one pixel edge where Grease Pencil's edge is hard (its engine smooths it after). */
fragment float4 ink_frag(VOut in [[stage_in]], constant Uniforms &u [[buffer(0)]])
{
  float2 p = in.pos.xy + u.origin;
  for (int i = 0; i < u.exclude_len; i++) {
    float4 e = u.exclude[i];
    if (p.x >= e.x && p.x < e.z && p.y >= e.y && p.y < e.w) {
      discard_fragment();
    }
  }
  float2 line = in.p2 - in.p1;
  float len_sq = dot(line, line);
  float t = len_sq > 1e-6 ? saturate(dot(p - in.p1, line) / len_sq) : 0.0;
  float dist = length(p - (in.p1 + t * line));
  float radius = mix(in.radius.x, in.radius.y, t);
  float opacity = mix(in.alpha.x, in.alpha.y, t);
  float cov;
  if (u.hardness > 0.999) {
    cov = saturate(radius - dist + 0.5);
  }
  else {
    float v = saturate(1.0 - dist / max(radius, 1e-4));
    v = pow(v, mix(0.0, 10.0, 1.0 - u.hardness));
    cov = smoothstep(0.0, 1.0, v);
  }
  /* Blender's own tip: its round cap is on the glass already. */
  if (u.anchor.w > 0.0) {
    cov *= saturate(length(p - u.anchor.xy) - u.anchor.z + 0.5);
  }
  float alpha = cov * opacity * u.color.a;
  return float4(u.color.rgb * alpha, alpha);
}
)MSL";

static id<MTLRenderPipelineState> make_pipeline(id<MTLLibrary> library, MTLPixelFormat format)
{
  MTLRenderPipelineDescriptor *desc = [[MTLRenderPipelineDescriptor alloc] init];
  desc.vertexFunction = [library newFunctionWithName:@"ink_vert"];
  desc.fragmentFunction = [library newFunctionWithName:@"ink_frag"];
  MTLRenderPipelineColorAttachmentDescriptor *color = desc.colorAttachments[0];
  color.pixelFormat = format;
  /* One colour per stroke: MAX of the premultiplied colour is the colour at the largest
   * coverage, so the ink never darkens where its own segments overlap. */
  color.blendingEnabled = YES;
  color.rgbBlendOperation = MTLBlendOperationMax;
  color.alphaBlendOperation = MTLBlendOperationMax;
  color.sourceRGBBlendFactor = MTLBlendFactorOne;
  color.destinationRGBBlendFactor = MTLBlendFactorOne;
  color.sourceAlphaBlendFactor = MTLBlendFactorOne;
  color.destinationAlphaBlendFactor = MTLBlendFactorOne;
  NSError *error = nil;
  id<MTLRenderPipelineState> pipeline = [g_device newRenderPipelineStateWithDescriptor:desc
                                                                                 error:&error];
  if (pipeline == nil) {
    NSLog(@"-=S=- live ink: pipeline failed: %@", error);
  }
  return pipeline;
}

/** Device, queue, pipelines (once; any thread). */
static bool ensure_metal()
{
  static std::once_flag once;
  std::call_once(once, [] {
    g_queue = dispatch_queue_create(
        "sharit.live_ink",
        dispatch_queue_attr_make_with_qos_class(
            DISPATCH_QUEUE_SERIAL, QOS_CLASS_USER_INTERACTIVE, 0));
    g_device = MTLCreateSystemDefaultDevice();
    if (g_device == nil) {
      return;
    }
    g_command_queue = [g_device newCommandQueue];
    MTLCompileOptions *options = [[MTLCompileOptions alloc] init];
    if (@available(iOS 18.0, *)) {
      options.mathMode = MTLMathModeSafe;
    }
    NSError *error = nil;
    id<MTLLibrary> library = [g_device newLibraryWithSource:@(INK_MSL)
                                                    options:options
                                                      error:&error];
    if (library == nil) {
      NSLog(@"-=S=- live ink: shader failed: %@", error);
      return;
    }
    g_pipeline = make_pipeline(library, MTLPixelFormatBGRA8Unorm_sRGB);
    g_pipeline_offscreen = make_pipeline(library, MTLPixelFormatBGRA8Unorm_sRGB);
    g_pipeline_f16 = make_pipeline(library, MTLPixelFormatRGBA16Float);
  });
  return g_pipeline != nil && g_pipeline_offscreen != nil;
}

/** The window's Metal view: the largest MTKView in the app's windows (one window: a second one
 * is refused by Blender's side). Main thread. */
static MTKView *find_metal_view(UIView *view)
{
  MTKView *best = nil;
  if ([view isKindOfClass:[MTKView class]]) {
    best = (MTKView *)view;
  }
  for (UIView *sub in view.subviews) {
    if (sub == g_view) {
      continue;
    }
    MTKView *found = find_metal_view(sub);
    if (found && (best == nil || found.bounds.size.width * found.bounds.size.height >
                                     best.bounds.size.width * best.bounds.size.height))
    {
      best = found;
    }
  }
  return best;
}

/** The last one found (weak: the window owns it). */
static __weak MTKView *g_metal_view = nil;

static MTKView *app_metal_view()
{
  MTKView *cached = g_metal_view;
  if (cached != nil && cached.window != nil) {
    return cached;
  }
  MTKView *best = nil;
  for (UIScene *scene in UIApplication.sharedApplication.connectedScenes) {
    if (![scene isKindOfClass:[UIWindowScene class]]) {
      continue;
    }
    for (UIWindow *window in ((UIWindowScene *)scene).windows) {
      MTKView *found = find_metal_view(window);
      if (found && (best == nil || found.bounds.size.width * found.bounds.size.height >
                                       best.bounds.size.width * best.bounds.size.height))
      {
        best = found;
      }
    }
  }
  g_metal_view = best;
  return best;
}

/** Under the lock: the layer's rect in the window's px (y down): the style's clip (the 3D view's
 * region inside the camera border) in whole px, else the whole window. */
static void layer_rect_locked(Ink &ink)
{
  int x0 = 0, y0 = 0, x1 = ink.width_px, y1 = ink.height_px;
  const GHOST_LiveInkStyle &st = ink.style;
  if ((ink.armed || ink.test_style) && st.clip[2] > st.clip[0] && st.clip[3] > st.clip[1]) {
    /* Window px y up to the layer's y down, as the scissor (#build_piece). */
    x0 = std::clamp(int(std::floor(st.clip[0])), 0, ink.width_px);
    x1 = std::clamp(int(std::ceil(st.clip[2])), 0, ink.width_px);
    y0 = std::clamp(int(std::floor(float(ink.height_px) - st.clip[3])), 0, ink.height_px);
    y1 = std::clamp(int(std::ceil(float(ink.height_px) - st.clip[1])), 0, ink.height_px);
    if (x1 <= x0 || y1 <= y0) {
      x0 = y0 = 0;
      x1 = ink.width_px;
      y1 = ink.height_px;
    }
  }
  ink.layer_x = x0;
  ink.layer_y = y0;
  ink.layer_w = x1 - x0;
  ink.layer_h = y1 - y0;
}

/** Main thread: the ink view's frame and the layer's drawables to the layer's rect (kept while a
 * stroke shows: its drawables must not change size under it). True when there is a layer. */
static bool fit_layer()
{
  if (g_view == nil || g_layer == nil) {
    return false;
  }
  int x, y, w, h;
  float scale;
  {
    std::lock_guard lock(g_ink.mutex);
    if (!g_ink.stroke || g_ink.waiting_arm) {
      layer_rect_locked(g_ink);
    }
    x = g_ink.layer_x;
    y = g_ink.layer_y;
    w = g_ink.layer_w;
    h = g_ink.layer_h;
    scale = g_ink.scale;
  }
  if (w <= 0 || h <= 0 || scale <= 0.0f) {
    return false;
  }
  const CGRect frame = CGRectMake(g_window_frame.origin.x + CGFloat(x) / scale,
                                  g_window_frame.origin.y + CGFloat(y) / scale,
                                  CGFloat(w) / scale,
                                  CGFloat(h) / scale);
  const CGSize size = CGSizeMake(w, h);
  if (!CGRectEqualToRect(g_view.frame, frame) || !CGSizeEqualToSize(g_layer.drawableSize, size)) {
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    g_view.frame = frame;
    g_layer.drawableSize = size;
    [CATransaction commit];
  }
  return true;
}

static void release_drawables();

/** Puts the ink view right above Blender's Metal view (below every native view above it) and
 * matches its size. Main thread. */
static bool ensure_view()
{
  if (!ensure_metal()) {
    return false;
  }
  MTKView *metal_view = app_metal_view();
  if (metal_view == nil) {
    return false;
  }
  if (g_view == nil) {
    g_view = [[GHOSTLiveInkView alloc] initWithFrame:metal_view.bounds];
    g_view.userInteractionEnabled = NO;
    g_view.opaque = NO;
    g_view.backgroundColor = UIColor.clearColor;
    g_view.hidden = YES;
    g_layer = (CAMetalLayer *)g_view.layer;
    g_layer.device = g_device;
    g_layer.pixelFormat = MTLPixelFormatBGRA8Unorm_sRGB;
    g_layer.framebufferOnly = YES;
    g_layer.opaque = NO;
    g_layer.maximumDrawableCount = NSUInteger(g_drawable_count);
    g_layer.presentsWithTransaction = NO;
    CGColorSpaceRef colorspace = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    g_layer.colorspace = colorspace;
    CGColorSpaceRelease(colorspace);
    [NSNotificationCenter.defaultCenter
        addObserverForName:UIApplicationDidReceiveMemoryWarningNotification
                    object:nil
                     queue:NSOperationQueue.mainQueue
                usingBlock:^(NSNotification *) {
                  release_drawables();
                }];
  }
  /* Blender's view is the root view or inside one: subviews draw above their view's own layer,
   * and the first subview below every later one (the native panels). */
  if (g_host_sibling && metal_view.superview != nil) {
    if (g_view.superview != metal_view.superview) {
      [g_view removeFromSuperview];
      [metal_view.superview insertSubview:g_view aboveSubview:metal_view];
    }
    g_window_frame = metal_view.frame;
  }
  else if (metal_view.superview == nil || metal_view.superview == metal_view.window) {
    if (g_view.superview != metal_view) {
      [g_view removeFromSuperview];
      [metal_view insertSubview:g_view atIndex:0];
    }
    g_window_frame = metal_view.bounds;
  }
  else {
    if (g_view.superview != metal_view.superview) {
      [g_view removeFromSuperview];
      [metal_view.superview insertSubview:g_view aboveSubview:metal_view];
    }
    g_window_frame = metal_view.frame;
  }
  /* -=S=- (editors, 12-14: scale hardening, with issue 34) The window's pixels per point as
   * `GHOST_WindowIOS::getWindowScaleFactor` has them (the drawable's width over the view's), so
   * the wet ink and the settled stroke use one number; the view's content scale when there is no
   * drawable yet. */
  const CGSize size = metal_view.drawableSize;
  CGFloat scale = metal_view.contentScaleFactor;
  if (size.width > 0.0 && metal_view.bounds.size.width > 0.0) {
    scale = size.width / metal_view.bounds.size.width;
  }
  g_view.contentScaleFactor = scale;
  g_layer.contentsScale = scale;
  {
    std::lock_guard lock(g_ink.mutex);
    g_ink.scale = float(scale);
    g_ink.width_px = int(size.width);
    g_ink.height_px = int(size.height);
  }
  return fit_layer();
}

/** Main thread: the layer's drawables go (36 MB at 2752 x 1648, 2 x BGRA8; gp-present's review,
 * 12-11) when the ink is disarmed (Draw Mode left, the 3D view changed) and on a memory warning,
 * unless a stroke shows. A 1 px pool replaces them; #fit_layer gives the real size back at the
 * next arm, and CAMetalLayer makes drawables only at the next ink draw. */
static void release_drawables()
{
  if (g_layer == nil) {
    return;
  }
  {
    std::lock_guard lock(g_ink.mutex);
    if (g_ink.stroke) {
      return;
    }
  }
  if (!CGSizeEqualToSize(g_layer.drawableSize, CGSizeMake(1, 1))) {
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    g_layer.drawableSize = CGSizeMake(1, 1);
    [CATransaction commit];
    std::lock_guard lock(g_stats.mutex);
    g_stats.released++;
  }
}

static void show_layer(const bool show)
{
  if (g_view != nil && g_layer_shown != show) {
    g_layer_shown = show;
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    g_view.hidden = !show;
    [CATransaction commit];
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Building the piece
 * \{ */

static float curve_at(const float *curve, const float pressure)
{
  const float f = std::clamp(pressure, 0.0f, 1.0f) * float(GHOST_LIVE_INK_CURVE_LEN - 1);
  const int i = std::min(int(f), GHOST_LIVE_INK_CURVE_LEN - 2);
  const float t = f - float(i);
  return curve[i] * (1.0f - t) + curve[i + 1] * t;
}

static float srgb_to_linear(const float c)
{
  return c <= 0.04045f ? c / 12.92f : std::pow((c + 0.055f) / 1.055f, 2.4f);
}

/** A sample in the ink layer's pixels where Blender has its event: GHOST's cursor events carry
 * the point times the window scale truncated to int (`scalePointToWindow`, `GHOST_EventCursor`),
 * and Blender flips y (`wm_cursor_position_from_ghost_client_coords`); a window y-up coordinate Y
 * is the layer's `height - Y`. */
static void sample_to_ink(const Ink &ink, const Sample &s, float *r_x, float *r_y, float *r_bx, float *r_by)
{
  const float px = std::trunc(s.x_pt * ink.scale);
  const float py = std::trunc(s.y_pt * ink.scale);
  *r_bx = px;
  *r_by = float(ink.height_px - 1) - py;
  *r_x = px;
  *r_y = float(ink.height_px) - *r_by;
}

static InkPoint ink_point(const Ink &ink, const Sample &s)
{
  float x, y, bx, by;
  sample_to_ink(ink, s, &x, &y, &bx, &by);
  const GHOST_LiveInkStyle &st = ink.style;
  const float base = st.radius_affine[0] * bx + st.radius_affine[1] * by + st.radius_affine[2];
  /* The Preferences' mapping first, as Blender's events get it (`wm_pressure_curve`). */
  float pressure = s.pressure;
  if (st.pressure_max != 0.0f) {
    pressure /= st.pressure_max;
  }
  pressure = std::clamp(pressure, 0.0f, 1.0f);
  if (st.pressure_exponent > 0.0f && st.pressure_exponent != 1.0f) {
    pressure = std::pow(pressure, st.pressure_exponent);
  }
  return {x,
          y,
          std::max(0.0f, base * curve_at(st.radius_curve, pressure)),
          curve_at(st.opacity_curve, pressure)};
}

/** Appends a point with Blender's rule for points closer than 2 px (`paint.cc`
 * process_extension_sample: the last point moves there, its radius and opacity become the larger;
 * the stroke's first point keeps its place). Blender's own tip (the anchor) is never changed. */
static void append_point(std::vector<InkPoint> &pts, const InkPoint &p, const bool anchored)
{
  if (!pts.empty()) {
    InkPoint &last = pts.back();
    if (std::hypot(p.x - last.x, p.y - last.y) < 2.0f) {
      if (pts.size() > 1) {
        last.x = p.x;
        last.y = p.y;
      }
      if (pts.size() > 1 || !anchored) {
        last.r = std::max(last.r, p.r);
        last.a = std::max(last.a, p.a);
      }
      return;
    }
  }
  pts.push_back(p);
}

struct Piece {
  std::vector<InkPoint> pts;
  Uniforms uniforms = {};
  MTLScissorRect scissor = {0, 0, 0, 0};
  int width = 0, height = 0;
  double newest_time = 0.0;
  bool empty = true;
  long anchor_id = 0;
};

/** Under the lock: what the ink shows now. */
static Piece build_piece(const Ink &ink)
{
  Piece piece;
  piece.width = ink.layer_w;
  piece.height = ink.layer_h;
  piece.anchor_id = g_anchor_id.load();
  if (!ink.stroke || ink.withdrawn || ink.waiting_arm || piece.width <= 0 || piece.height <= 0) {
    return piece;
  }
  const GHOST_LiveInkStyle &st = ink.style;
  const bool fixed = ink.anchor_valid;
  if (ink.anchor_valid) {
    piece.pts.push_back({ink.anchor.x,
                         float(ink.height_px) - ink.anchor.y,
                         ink.anchor.radius,
                         ink.anchor.opacity});
  }
  for (const Sample &s : ink.samples) {
    if (s.seq > ink.anchor_seq) {
      piece.newest_time = std::max(piece.newest_time, s.time);
      append_point(piece.pts, ink_point(ink, s), fixed);
    }
  }
  if (!ink.lifted) {
    for (const Sample &s : ink.predicted) {
      append_point(piece.pts, ink_point(ink, s), fixed);
    }
  }
  if (piece.pts.empty() || (ink.anchor_valid && piece.pts.size() == 1)) {
    piece.pts.clear();
    return piece;
  }
  if (piece.pts.size() == 1) {
    piece.pts.push_back(piece.pts[0]); /* A dot. */
  }
  piece.empty = false;

  Uniforms &u = piece.uniforms;
  u.size[0] = float(piece.width);
  u.size[1] = float(piece.height);
  u.origin[0] = float(ink.layer_x);
  u.origin[1] = float(ink.layer_y);
  for (int i = 0; i < 3; i++) {
    /* An 8-bit sRGB target encodes linear values; an extended sRGB float target takes them
     * encoded. */
    const float c = std::clamp(st.color[i], 0.0f, 1.0f);
    u.color[i] = g_layer_f16.load() ? c : srgb_to_linear(c);
  }
  u.color[3] = st.color[3];
  if (ink.anchor_valid) {
    u.anchor[0] = ink.anchor.x;
    u.anchor[1] = float(ink.height_px) - ink.anchor.y;
    u.anchor[2] = ink.anchor.radius;
    u.anchor[3] = 1.0f;
  }
  u.hardness = st.hardness;
  u.exclude_len = std::clamp(st.exclude_len, 0, GHOST_LIVE_INK_MAX_EXCLUDE);
  for (int i = 0; i < u.exclude_len; i++) {
    /* Window px (y up) to the layer's (y down). */
    u.exclude[i][0] = st.exclude[i][0];
    u.exclude[i][1] = float(ink.height_px) - st.exclude[i][3];
    u.exclude[i][2] = st.exclude[i][2];
    u.exclude[i][3] = float(ink.height_px) - st.exclude[i][1];
  }
  /* The clip in the window's px (y down), then in the layer's. */
  const int x0 = std::clamp(int(std::floor(st.clip[0])) - ink.layer_x, 0, piece.width);
  const int x1 = std::clamp(int(std::ceil(st.clip[2])) - ink.layer_x, 0, piece.width);
  const int y0 = std::clamp(
      int(std::floor(float(ink.height_px) - st.clip[3])) - ink.layer_y, 0, piece.height);
  const int y1 = std::clamp(
      int(std::ceil(float(ink.height_px) - st.clip[1])) - ink.layer_y, 0, piece.height);
  piece.scissor = {NSUInteger(x0), NSUInteger(y0), NSUInteger(std::max(0, x1 - x0)),
                   NSUInteger(std::max(0, y1 - y0))};
  if (piece.scissor.width == 0 || piece.scissor.height == 0) {
    piece.pts.clear();
    piece.empty = true;
  }
  return piece;
}

static void encode_piece(id<MTLCommandBuffer> cmdbuf,
                         id<MTLTexture> target,
                         id<MTLRenderPipelineState> pipeline,
                         const Piece &piece)
{
  MTLRenderPassDescriptor *pass = [MTLRenderPassDescriptor renderPassDescriptor];
  pass.colorAttachments[0].texture = target;
  pass.colorAttachments[0].loadAction = MTLLoadActionClear;
  pass.colorAttachments[0].clearColor = MTLClearColorMake(0, 0, 0, 0);
  pass.colorAttachments[0].storeAction = MTLStoreActionStore;
  id<MTLRenderCommandEncoder> enc = [cmdbuf renderCommandEncoderWithDescriptor:pass];
  /* (A drawable from a released pool, #release_drawables, is smaller than the piece: nothing.) */
  if (!piece.empty && piece.pts.size() >= 2 && piece.scissor.x < target.width &&
      piece.scissor.y < target.height)
  {
    [enc setRenderPipelineState:pipeline];
    MTLScissorRect scissor = piece.scissor;
    scissor.width = std::min<NSUInteger>(scissor.width, target.width - scissor.x);
    scissor.height = std::min<NSUInteger>(scissor.height, target.height - scissor.y);
    [enc setScissorRect:scissor];
    const size_t bytes = piece.pts.size() * sizeof(InkPoint);
    if (bytes <= 4096) {
      [enc setVertexBytes:piece.pts.data() length:bytes atIndex:0];
    }
    else {
      id<MTLBuffer> buffer = [g_device newBufferWithBytes:piece.pts.data()
                                                   length:bytes
                                                  options:MTLResourceStorageModeShared];
      [enc setVertexBuffer:buffer offset:0 atIndex:0];
    }
    [enc setVertexBytes:&piece.uniforms length:sizeof(Uniforms) atIndex:1];
    [enc setFragmentBytes:&piece.uniforms length:sizeof(Uniforms) atIndex:0];
    [enc drawPrimitives:MTLPrimitiveTypeTriangleStrip
            vertexStart:0
            vertexCount:4
          instanceCount:piece.pts.size() - 1];
  }
  [enc endEncoding];
}

static void push_stat(std::vector<float> &values, const float value)
{
  if (values.size() < 100000) {
    values.push_back(value);
  }
}

static void render_now();

/** Encode the piece into `drawable`, present and commit; the statistics' handlers. Any thread. */
template<typename Match> static void anchor_on(const Match &match);

/** Records one side of the gap check; a pair complete on both sides goes to the stats. */
static void gap_record(const long frame_id, const double tb, const double ti)
{
  std::vector<float> gaps, overlaps;
  {
    std::lock_guard lock(g_gaps.mutex);
    auto &entries = g_gaps.entries;
    if (tb > 0.0) {
      double first = 0.0;
      for (const auto &[anchor, t] : g_gaps.ink) {
        if (anchor >= frame_id && (first == 0.0 || t < first)) {
          first = t;
        }
      }
      entries.push_back({frame_id, tb, first});
      if (entries.size() > 64) {
        entries.erase(entries.begin());
      }
    }
    if (ti > 0.0) {
      g_gaps.ink.emplace_back(frame_id, ti);
      if (g_gaps.ink.size() > 64) {
        g_gaps.ink.erase(g_gaps.ink.begin());
      }
      /* The ink's frame shows the re-anchor on `frame_id`: every frame up to it has left the ink. */
      for (GapEntry &e : entries) {
        if (e.id <= frame_id && e.ti == 0.0) {
          e.ti = ti;
        }
      }
    }
    for (auto it = entries.begin(); it != entries.end();) {
      if (it->tb > 0.0 && it->ti > 0.0) {
        const float d = float((it->ti - it->tb) * 1000.0);
        (d < 0.0f ? gaps : overlaps).push_back(std::abs(d));
        it = entries.erase(it);
      }
      else {
        ++it;
      }
    }
  }
  if (gaps.empty() && overlaps.empty()) {
    return;
  }
  std::lock_guard lock(g_stats.mutex);
  for (const float g : gaps) {
    push_stat(g_stats.gap_ms, g);
    g_stats.gaps_over_1ms += g > 1.0f;
  }
  for (const float o : overlaps) {
    push_stat(g_stats.overlap_ms, o);
  }
}

static void present_piece(const Piece &piece, id<CAMetalDrawable> drawable, const double start)
{
  id<MTLCommandBuffer> cmdbuf = [g_command_queue commandBuffer];
  encode_piece(cmdbuf,
               drawable.texture,
               drawable.texture.pixelFormat == MTLPixelFormatRGBA16Float ? g_pipeline_f16 :
                                                                           g_pipeline,
               piece);
  const double newest = piece.newest_time;
  const bool held = g_pacing != Pacing::Link;
  const bool hide = piece.empty && g_hide_pending.exchange(false);
  const long anchor_id = piece.anchor_id;
  /* The present split, as gp-present reports Blender's: handed over -> GPU done -> on the glass. */
  auto gpu_end = std::make_shared<std::atomic<double>>(0.0);
  [drawable addPresentedHandler:^(id<MTLDrawable> shown) {
    if (held) {
      dispatch_async(g_queue, ^{
        g_in_flight = std::max(0, g_in_flight - 1);
        g_oldest_in_flight = CACurrentMediaTime();
        if (g_render_held) {
          render_now();
        }
      });
    }
    if (hide) {
      dispatch_async(dispatch_get_main_queue(), ^{
        std::lock_guard lock(g_ink.mutex);
        if (!g_ink.stroke) {
          show_layer(false);
        }
      });
    }
    if (shown.presentedTime > 0.0 && anchor_id > 0) {
      gap_record(anchor_id, 0.0, shown.presentedTime);
    }
    std::lock_guard lock(g_stats.mutex);
    if (shown.presentedTime <= 0.0) {
      g_stats.dropped++;
      return;
    }
    g_stats.presented++;
    if (newest > 0.0) {
      push_stat(g_stats.glass_ms, float((shown.presentedTime - newest) * 1000.0));
    }
    const double end = gpu_end->load();
    if (end > 0.0) {
      push_stat(g_stats.gpu_to_glass_ms, float((shown.presentedTime - end) * 1000.0));
    }
  }];
  [cmdbuf presentDrawable:drawable];
  const double handed = CACurrentMediaTime();
  [cmdbuf addCompletedHandler:^(id<MTLCommandBuffer> cb) {
    gpu_end->store(cb.GPUEndTime);
    std::lock_guard lock(g_stats.mutex);
    if (cb.GPUEndTime > cb.GPUStartTime) {
      push_stat(g_stats.gpu_us, float((cb.GPUEndTime - cb.GPUStartTime) * 1e6));
      push_stat(g_stats.handed_to_gpu_ms, float((cb.GPUEndTime - handed) * 1000.0));
    }
  }];
  [cmdbuf commit];
  std::lock_guard lock(g_stats.mutex);
  g_stats.renders++;
  push_stat(g_stats.render_us, float((CACurrentMediaTime() - start) * 1e6));
}

/** "held" pacing, on the ink's queue: draw what the ink shows now and present it. */
static void render_now()
{
  g_render_queued.store(false);
  const double start = CACurrentMediaTime();
  Piece piece;
  {
    std::lock_guard lock(g_ink.mutex);
    piece = build_piece(g_ink);
  }
  CAMetalLayer *layer = g_layer;
  if (layer == nil || piece.width <= 0) {
    return;
  }
  /* A presented handler that never comes (the layer left the screen) must not stop the ink. */
  if (g_pacing == Pacing::Held && g_in_flight >= 1 && start - g_oldest_in_flight < 0.1) {
    g_render_held = true;
    return;
  }
  g_render_held = false;
  const double wait_start = CACurrentMediaTime();
  id<CAMetalDrawable> drawable = [layer nextDrawable];
  {
    const double wait_us = (CACurrentMediaTime() - wait_start) * 1e6;
    std::lock_guard lock(g_stats.mutex);
    push_stat(g_stats.next_drawable_us, float(wait_us));
    if (wait_us > 1000.0) {
      g_stats.next_drawable_over_1ms++;
    }
  }
  if (drawable == nil) {
    return;
  }
  if (g_in_flight == 0 || start - g_oldest_in_flight >= 0.1) {
    g_oldest_in_flight = start;
  }
  g_in_flight++;
  present_piece(piece, drawable, start);
}

/** "link" pacing, on the link's thread: the link's frame. */
static void link_frame(id link, id<CAMetalDrawable> drawable)
{
  if (!g_dirty.exchange(false)) {
    /* Nothing new: the drawable goes back unused. Idle for half a second: the link sleeps. */
    if (++g_link_idle > 60) {
      if (@available(iOS 17.0, *)) {
        ((CAMetalDisplayLink *)link).paused = YES;
        g_link_paused.store(true);
        /* A request between the check and the pause must not be lost. */
        if (g_dirty.load() && g_link_paused.exchange(false)) {
          ((CAMetalDisplayLink *)link).paused = NO;
        }
      }
      return;
    }
    if (!g_link_always.load()) {
      return;
    }
  }
  else {
    g_link_idle = 0;
  }
  const double start = CACurrentMediaTime();
  Piece piece;
  {
    std::lock_guard lock(g_ink.mutex);
    piece = build_piece(g_ink);
  }
  if (piece.width <= 0 || drawable == nil) {
    return;
  }
  {
    std::lock_guard lock(g_stats.mutex);
    g_stats.link_frames++;
  }
  present_piece(piece, drawable, start);
}

static void request_render()
{
  if (g_layer == nil) {
    return;
  }
  if (g_pacing == Pacing::Link) {
    g_dirty.store(true);
    CFRunLoopRef runloop = g_link_runloop.load();
    if (runloop != nullptr && g_link_paused.exchange(false)) {
      CFRunLoopPerformBlock(runloop, kCFRunLoopCommonModes, ^{
        if (@available(iOS 17.0, *)) {
          CAMetalDisplayLink *link = (CAMetalDisplayLink *)g_link;
          link.paused = NO;
        }
      });
      CFRunLoopWakeUp(runloop);
    }
    return;
  }
  if (g_queue == nil) {
    return;
  }
  if (!g_render_queued.exchange(true)) {
    dispatch_async(g_queue, ^{
      render_now();
    });
  }
}

/** Under the lock: the stroke is over for the ink. */
static void clear_stroke_locked(Ink &ink)
{
  ink.stroke = false;
  ink.waiting_arm = false;
  ink.begun = false;
  ink.lifted = false;
  ink.done = false;
  ink.handovers_unbegun = 0;
  ink.samples.clear();
  ink.predicted.clear();
  ink.pending_has_tip = false;
  ink.pending_done = false;
  ink.pending_seq = 0;
  ink.frames.clear();
  ink.anchor_valid = false;
  ink.anchor_seq = 0;
  ink.next_seq = 1;
  ink.delivered_seq = 0;
}

/** Main thread: hide the layer once it shows nothing (the presented handler of an empty frame). */
static void hide_when_clear()
{
  bool stroke;
  {
    std::lock_guard lock(g_ink.mutex);
    stroke = g_ink.stroke;
  }
  if (!stroke) {
    g_hide_pending.store(true);
    request_render();
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Entry points
 * \{ */

void GHOST_iosLiveInkArm(void * /*ghost_window*/, const GHOST_LiveInkStyle *style)
{
  if (style == nullptr || !switch_on()) {
    {
      std::lock_guard lock(g_ink.mutex);
      g_ink.armed = false;
    }
    release_drawables();
    return;
  }
  ensure_view();
  std::unique_lock lock(g_ink.mutex);
  if (g_ink.stroke && g_ink.waiting_arm) {
    /* Nothing drawn yet: this arm is the stroke's. */
    g_ink.style = *style;
    g_ink.armed = true;
    g_ink.test_style = false;
    layer_rect_locked(g_ink);
    lock.unlock();
    fit_layer();
    return;
  }
  if (g_ink.stroke) {
    /* The view must not change under a stroke: a different arm withdraws it. */
    if (std::memcmp(&g_ink.style, style, sizeof(GHOST_LiveInkStyle)) != 0 && !g_ink.test_style) {
      g_ink.withdrawn = true;
    }
    return;
  }
  g_ink.style = *style;
  g_ink.armed = true;
  g_ink.test_style = false;
  lock.unlock();
  fit_layer();
}

static void deliver(const GHOST_LiveInkPhase phase,
                    const GHOST_LiveInkSample *samples,
                    const int samples_len,
                    const GHOST_LiveInkSample *predicted,
                    const int predicted_len)
{
  const double start = CACurrentMediaTime();
  if (phase == GHOST_LIVE_INK_DOWN) {
    if (!ensure_view()) {
      return;
    }
  }
  bool render = false;
  bool show = false;
  {
    std::lock_guard lock(g_ink.mutex);
    Ink &ink = g_ink;
    if (phase == GHOST_LIVE_INK_DOWN) {
      clear_stroke_locked(ink);
      ink.stroke = true;
      ink.withdrawn = false;
      ink.waiting_arm = !(ink.armed || ink.test_style);
      show = !ink.waiting_arm;
    }
    if (!ink.stroke || ink.withdrawn) {
      return;
    }
    for (int i = 0; i < samples_len; i++) {
      const GHOST_LiveInkSample &s = samples[i];
      ink.samples.push_back({s.x, s.y, s.pressure, s.time, ink.next_seq++});
    }
    ink.delivered_seq = ink.next_seq - 1;
    ink.predicted.clear();
    for (int i = 0; i < predicted_len; i++) {
      const GHOST_LiveInkSample &s = predicted[i];
      ink.predicted.push_back({s.x, s.y, s.pressure, s.time, 0});
    }
    if (phase == GHOST_LIVE_INK_UP) {
      ink.lifted = true;
      ink.predicted.clear();
    }
    else if (phase == GHOST_LIVE_INK_CANCEL) {
      clear_stroke_locked(ink);
    }
    render = true;
  }
  if (show) {
    show_layer(true);
  }
  if (render) {
    request_render();
  }
  if (phase == GHOST_LIVE_INK_CANCEL) {
    hide_when_clear();
  }
  std::lock_guard lock(g_stats.mutex);
  g_stats.deliveries++;
  push_stat(g_stats.main_us, float((CACurrentMediaTime() - start) * 1e6));
}

void GHOST_iosLiveInkPencil(const GHOST_LiveInkPhase phase,
                            const GHOST_LiveInkSample *samples,
                            const int samples_len,
                            const GHOST_LiveInkSample *predicted,
                            const int predicted_len)
{
  if (!switch_on()) {
    return;
  }
  deliver(phase, samples, samples_len, predicted, predicted_len);
}

void GHOST_iosLiveInkStrokeBegin(const bool accepted)
{
  bool withdraw = false;
  bool start = false;
  {
    std::lock_guard lock(g_ink.mutex);
    if (!g_ink.stroke) {
      return;
    }
    g_ink.begun = true;
    if (g_ink.waiting_arm && accepted && g_ink.armed) {
      g_ink.waiting_arm = false;
      start = true;
    }
    if (!accepted && !g_ink.withdrawn) {
      g_ink.withdrawn = true;
      withdraw = true;
    }
  }
  if (start) {
    show_layer(true);
    request_render();
  }
  if (withdraw) {
    {
      std::lock_guard lock(g_stats.mutex);
      g_stats.refused++;
    }
    request_render();
  }
}

/** A step that consumed every sample up to \a seq. */
static void step_to(const GHOST_LiveInkTip *tip, const long seq)
{
  std::lock_guard lock(g_ink.mutex);
  if (!g_ink.stroke) {
    return;
  }
  if (tip) {
    g_ink.pending_has_tip = true;
    g_ink.pending_tip = *tip;
  }
  g_ink.pending_seq = seq;
}

void GHOST_iosLiveInkStep(const GHOST_LiveInkTip *tip)
{
  long seq;
  {
    std::lock_guard lock(g_ink.mutex);
    seq = g_ink.delivered_seq;
  }
  step_to(tip, seq);
}

void GHOST_iosLiveInkStrokeDone()
{
  std::lock_guard lock(g_ink.mutex);
  if (g_ink.stroke) {
    g_ink.pending_done = true;
  }
}

/** The record of a frame Blender hands over: what the ink may drop when that frame is on the
 * glass. Only the ADDRESS of \a drawable is kept and compared (the bench replay passes a stand-in
 * that is no object: it must never be used as one). False when no stroke shows. */
static bool handover_record(void *drawable, long &r_frame_id)
{
  bool withdraw = false;
  {
    std::lock_guard lock(g_ink.mutex);
    Ink &ink = g_ink;
    if (!ink.stroke) {
      return false;
    }
    if (!ink.begun && ++ink.handovers_unbegun > 3 && !ink.withdrawn) {
      /* The touch made no stroke (a gizmo, a button): the ink goes. */
      ink.withdrawn = true;
      withdraw = true;
    }
    if (ink.frames.size() >= 16) {
      ink.frames.erase(ink.frames.begin());
    }
    r_frame_id = g_next_frame_id++;
    ink.frames.push_back({drawable,
                          r_frame_id,
                          ink.pending_has_tip,
                          ink.pending_tip,
                          ink.pending_seq,
                          ink.pending_done});
  }
  if (withdraw) {
    {
      std::lock_guard lock(g_stats.mutex);
      g_stats.withdrawn++;
    }
    request_render();
  }
  return true;
}

void GHOST_iosLiveInkHandover(void *drawable)
{
  long frame_id = 0;
  if (!handover_record(drawable, frame_id) || drawable == nullptr) {
    return;
  }
  /* Blender's drawable is not presented yet (this runs before its present): when it reaches the
   * glass, the gap check gets its time, and in "presented" anchoring the ink drops its piece.
   * (Blender's real drawable only: `GHOST_ContextIOS.mm` is this function's one caller.) */
  id<CAMetalDrawable> blender_drawable = (__bridge id<CAMetalDrawable>)drawable;
  [blender_drawable addPresentedHandler:^(id<MTLDrawable> shown) {
    if (shown.presentedTime > 0.0) {
      gap_record(frame_id, shown.presentedTime, 0.0);
    }
    if (g_anchor_presented.load()) {
      anchor_on([&](const FrameRecord &f) { return f.id == frame_id; });
    }
  }];
}

/** A frame record's state is on the glass now (its command buffer completed). */
static bool apply_frame_locked(Ink &ink, const FrameRecord &frame)
{
  if (frame.has_tip) {
    ink.anchor_valid = true;
    ink.anchor = frame.tip;
  }
  ink.anchor_seq = std::max(ink.anchor_seq, frame.consumed_seq);
  if (frame.done) {
    clear_stroke_locked(ink);
    return true;
  }
  return false;
}

/** Blender's frame matching `match` is on the glass (or done, by the anchoring): the ink drops
 * its piece. Any thread. */
template<typename Match> static void anchor_on(const Match &match)
{
  bool cleared = false;
  {
    std::lock_guard lock(g_ink.mutex);
    Ink &ink = g_ink;
    if (!ink.stroke || ink.frames.empty()) {
      return;
    }
    auto it = std::find_if(ink.frames.begin(), ink.frames.end(), match);
    if (it == ink.frames.end()) {
      return;
    }
    const FrameRecord frame = *it;
    ink.frames.erase(ink.frames.begin(), it + 1);
    g_anchor_id.store(frame.id);
    cleared = apply_frame_locked(ink, frame);
  }
  /* A tiny job submitted now reaches the compositor with Blender's frame. Called on a Metal
   * thread: the render is asked for on the ink's own serial queue, where `render_now` reads the
   * layer too (gp-present's review, 12-11), not on the main thread (busy with Blender's turn).
   * `g_queue` is made once and never released. */
  if (dispatch_queue_t queue = g_queue) {
    dispatch_async(queue, ^{
      request_render();
    });
  }
  if (cleared) {
    dispatch_async(dispatch_get_main_queue(), ^{
      hide_when_clear();
    });
  }
}

void GHOST_iosLiveInkFrameCompleted(const void *drawable)
{
  if (g_anchor_presented.load()) {
    return;
  }
  anchor_on([&](const FrameRecord &f) { return f.drawable == drawable; });
}

bool GHOST_iosLiveInkOn()
{
  return switch_on();
}

bool GHOST_iosLiveInkActive()
{
  if (!switch_on()) {
    return false;
  }
  std::lock_guard lock(g_ink.mutex);
  return g_ink.stroke && !g_ink.withdrawn;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Replay (milestone 1: the layer alone, with a stand-in for Blender's frames)
 * \{ */

/* A figure of eight of about 1,200 pt across the middle of the view, 240 samples a second,
 * delivered at each display refresh as UIKit delivers coalesced touches. A stand-in for Blender
 * steps and completes a frame `latency` after each sample (its tip is the newest consumed
 * sample), so the ink's hand-back runs as with Blender. */
@interface GHOSTLiveInkReplay : NSObject
@property(nonatomic) double start, seconds, latency;
@property(nonatomic) CGPoint center;
@property(nonatomic) CGFloat span;
@property(nonatomic) int total, delivered, consumed;
@property(nonatomic) bool finished;
@property(nonatomic, strong) CADisplayLink *link;
@end

static GHOSTLiveInkReplay *g_replay = nil;

@implementation GHOSTLiveInkReplay

- (GHOST_LiveInkSample)sampleAt:(int)i
{
  const double u = double(i) / double(std::max(1, self.total - 1));
  const double a = 2.0 * M_PI * u;
  GHOST_LiveInkSample s;
  s.x = float(self.center.x + self.span * 0.5 * std::sin(a));
  s.y = float(self.center.y + self.span * 0.25 * std::sin(2.0 * a));
  s.pressure = float(0.5 + 0.4 * std::sin(3.0 * a));
  s.time = self.start + double(i) / 240.0;
  return s;
}

- (void)tick:(CADisplayLink *)link
{
  const double now = CACurrentMediaTime();
  /* Deliver. */
  std::vector<GHOST_LiveInkSample> batch;
  while (self.delivered < self.total && [self sampleAt:self.delivered].time <= now) {
    batch.push_back([self sampleAt:self.delivered]);
    self.delivered++;
  }
  if (!batch.empty()) {
    GHOST_LiveInkSample predicted[2];
    int predicted_len = 0;
    for (int k = 0; k < 2 && self.delivered + k < self.total; k++) {
      predicted[predicted_len++] = [self sampleAt:self.delivered + k];
    }
    const bool first = self.delivered == int(batch.size());
    deliver(first ? GHOST_LIVE_INK_DOWN : GHOST_LIVE_INK_MOVE,
            batch.data(),
            int(batch.size()),
            predicted,
            predicted_len);
    if (first) {
      GHOST_iosLiveInkStrokeBegin(true);
    }
    if (self.delivered == self.total) {
      deliver(GHOST_LIVE_INK_UP, nullptr, 0, nullptr, 0);
    }
  }
  /* The stand-in for Blender: a step and its frame completed for what is `latency` old. */
  int consumed = self.consumed;
  while (consumed < self.delivered && [self sampleAt:consumed].time <= now - self.latency) {
    consumed++;
  }
  if (consumed > self.consumed) {
    self.consumed = consumed;
    long seq;
    GHOST_LiveInkTip tip;
    {
      std::lock_guard lock(g_ink.mutex);
      /* The seq of the stand-in's newest consumed sample: samples are numbered from 1 at DOWN. */
      seq = std::min<long>(g_ink.delivered_seq, long(consumed));
      Sample s = {0, 0, 0, 0, 0};
      const GHOST_LiveInkSample last = [self sampleAt:consumed - 1];
      s.x_pt = last.x;
      s.y_pt = last.y;
      s.pressure = last.pressure;
      const InkPoint p = ink_point(g_ink, s);
      float x, y, bx, by;
      sample_to_ink(g_ink, s, &x, &y, &bx, &by);
      tip = {bx, by, p.r, p.a};
    }
    step_to(&tip, seq);
    if (consumed == self.total) {
      GHOST_iosLiveInkStrokeDone();
    }
    /* The replay's stand-in for Blender's frame is an address, not a drawable: the record only
     * (never #GHOST_iosLiveInkHandover, which asks the drawable for its presented time). */
    static char stand_in;
    long frame_id = 0;
    handover_record(&stand_in, frame_id);
    GHOST_iosLiveInkFrameCompleted(&stand_in);
  }
  if (consumed == self.total) {
    self.finished = true;
    [link invalidate];
    self.link = nil;
  }
}
@end

static std::string replay_start(const char *arg)
{
  double seconds = 1.0, latency_ms = 45.0;
  if (arg && *arg) {
    std::sscanf(arg, "%lf %lf", &seconds, &latency_ms);
  }
  if (!ensure_view()) {
    return "error: no Metal view";
  }
  if (g_replay && !g_replay.finished) {
    return "error: a replay is running";
  }
  {
    std::lock_guard lock(g_ink.mutex);
    if (!g_ink.armed && !g_ink.test_style) {
      return "error: not armed and no test_style";
    }
  }
  GHOSTLiveInkReplay *replay = [[GHOSTLiveInkReplay alloc] init];
  /* The middle of the layer, in Blender's view's points (where the Pencil's samples are). */
  const CGRect bounds = g_view.bounds;
  replay.center = CGPointMake(CGRectGetMidX(g_view.frame) - g_window_frame.origin.x,
                              CGRectGetMidY(g_view.frame) - g_window_frame.origin.y);
  /* About 1,200 pt of path: a figure of eight 2s wide and s/2 tall is about 2.4 s long. */
  replay.span = std::min<CGFloat>(500.0, bounds.size.width * 0.8);
  replay.seconds = std::max(0.1, seconds);
  replay.latency = std::max(0.0, latency_ms) / 1000.0;
  replay.total = std::max(2, int(replay.seconds * 240.0));
  replay.start = CACurrentMediaTime() + 0.05;
  replay.link = [CADisplayLink displayLinkWithTarget:replay selector:@selector(tick:)];
  if (@available(iOS 15.0, *)) {
    replay.link.preferredFrameRateRange = CAFrameRateRangeMake(60, 120, 120);
  }
  [replay.link addToRunLoop:NSRunLoop.mainRunLoop forMode:NSRunLoopCommonModes];
  g_replay = replay;
  char text[128];
  std::snprintf(text, sizeof(text), "replay %d samples over %.2f s, stand-in latency %.0f ms",
                replay.total, replay.seconds, latency_ms);
  return text;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Commands
 * \{ */

static std::string summary(std::vector<float> values, const char *unit)
{
  if (values.empty()) {
    return std::string("n 0");
  }
  std::sort(values.begin(), values.end());
  const auto at = [&](const double q) {
    return values[std::min(values.size() - 1, size_t(q * double(values.size())))];
  };
  char text[160];
  std::snprintf(text, sizeof(text), "p50 %.2f p95 %.2f max %.2f %s n %zu", at(0.5), at(0.95),
                values.back(), unit, values.size());
  return text;
}

static const char *pacing_name()
{
  switch (g_pacing.load()) {
    case Pacing::Link:
      return g_link_always.load() ? "link_always" : "link";
    case Pacing::Held:
      return "held";
    case Pacing::Free:
      break;
  }
  return "free";
}

/** `dot <x y>` (the window's px, y up, as Blender's events and regions): draws one dot there the
 * way a stroke's point is drawn, into an offscreen copy of the layer, and gives back the covered
 * pixels' centre in the window's px (y up) and the layer's rect, so a test can check that the ink
 * lands where Blender puts the point. */
static std::string dot_test(const char *arg)
{
  float x = 0.0f, y = 0.0f;
  if (!arg || std::sscanf(arg, "%f %f", &x, &y) != 2) {
    return "error: dot <x y>";
  }
  ensure_view();
  Piece piece;
  int layer_x, layer_y, height;
  CGRect frame = g_view ? g_view.frame : CGRectZero;
  {
    std::lock_guard lock(g_ink.mutex);
    layer_x = g_ink.layer_x;
    layer_y = g_ink.layer_y;
    height = g_ink.height_px;
    piece.width = g_ink.layer_w;
    piece.height = g_ink.layer_h;
    if (piece.width <= 0 || piece.height <= 0) {
      return "error: no layer";
    }
    /* As a stroke's point (#sample_to_ink, #build_piece's anchor): Blender's (x, y up) is the
     * layer's (x, height - y) in the window's px. */
    const InkPoint p = {x, float(height) - y, 4.0f, 1.0f};
    piece.pts = {p, p};
    piece.empty = false;
    Uniforms &u = piece.uniforms;
    u.size[0] = float(piece.width);
    u.size[1] = float(piece.height);
    u.origin[0] = float(layer_x);
    u.origin[1] = float(layer_y);
    u.color[0] = u.color[1] = u.color[2] = u.color[3] = 1.0f;
    u.hardness = 1.0f;
    piece.scissor = {0, 0, NSUInteger(piece.width), NSUInteger(piece.height)};
  }
  MTLTextureDescriptor *desc = [MTLTextureDescriptor
      texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm_sRGB
                                   width:NSUInteger(piece.width)
                                  height:NSUInteger(piece.height)
                               mipmapped:NO];
  desc.usage = MTLTextureUsageRenderTarget;
  desc.storageMode = MTLStorageModeShared;
  id<MTLTexture> texture = [g_device newTextureWithDescriptor:desc];
  id<MTLCommandBuffer> cmdbuf = [g_command_queue commandBuffer];
  encode_piece(cmdbuf, texture, g_pipeline_offscreen, piece);
  [cmdbuf commit];
  [cmdbuf waitUntilCompleted];
  const size_t row = size_t(piece.width) * 4;
  std::vector<uint8_t> bytes(row * size_t(piece.height));
  [texture getBytes:bytes.data()
        bytesPerRow:row
         fromRegion:MTLRegionMake2D(0, 0, NSUInteger(piece.width), NSUInteger(piece.height))
        mipmapLevel:0];
  double sx = 0.0, sy = 0.0, n = 0.0;
  for (int j = 0; j < piece.height; j++) {
    for (int i = 0; i < piece.width; i++) {
      const double w = bytes[size_t(j) * row + size_t(i) * 4 + 3] / 255.0;
      sx += w * (i + 0.5);
      sy += w * (j + 0.5);
      n += w;
    }
  }
  if (n <= 0.0) {
    return "covered 0";
  }
  /* The layer's px to the window's (y down), then back as above. */
  const double wx = sx / n + layer_x;
  const double wy = double(height) - (sy / n + layer_y);
  char text[256];
  std::snprintf(text, sizeof(text),
                "dot %.2f %.2f layer %d %d %d %d frame_pt %.2f %.2f %.2f %.2f window_frame_pt "
                "%.2f %.2f",
                wx, wy, layer_x, layer_y, piece.width, piece.height, frame.origin.x,
                frame.origin.y, frame.size.width, frame.size.height, g_window_frame.origin.x,
                g_window_frame.origin.y);
  return text;
}

static std::string stats_text()
{
  std::string text;
  {
    std::lock_guard lock(g_stats.mutex);
    char head[256];
    std::snprintf(head, sizeof(head),
                  "deliveries %ld renders %ld presented %ld dropped %ld withdrawn %ld refused %ld\n",
                  g_stats.deliveries, g_stats.renders, g_stats.presented, g_stats.dropped,
                  g_stats.withdrawn, g_stats.refused);
    text += head;
    text += "sample_to_ink_glass " + summary(g_stats.glass_ms, "ms") + "\n";
    text += "main_cpu_per_delivery " + summary(g_stats.main_us, "us") + "\n";
    text += "render_cpu " + summary(g_stats.render_us, "us") + "\n";
    text += "gpu_per_ink_frame " + summary(g_stats.gpu_us, "us") + "\n";
    text += "handed_over_to_gpu_done " + summary(g_stats.handed_to_gpu_ms, "ms") + "\n";
    text += "gpu_done_to_glass " + summary(g_stats.gpu_to_glass_ms, "ms") + "\n";
    text += "next_drawable_wait " + summary(g_stats.next_drawable_us, "us") +
            " over_1ms " + std::to_string(g_stats.next_drawable_over_1ms) + "\n";
    text += "released " + std::to_string(g_stats.released) + "\n";
    text += std::string("anchor ") + (g_anchor_presented.load() ? "presented" : "completed") +
            " gap " + summary(g_stats.gap_ms, "ms") + " gaps_over_1ms " +
            std::to_string(g_stats.gaps_over_1ms) + " overlap " +
            summary(g_stats.overlap_ms, "ms") + "\n";
    char pacing[96];
    std::snprintf(pacing, sizeof(pacing), "pacing %s link_frames %ld rate %ld\n",
                  pacing_name(), g_stats.link_frames,
                  long(UIScreen.mainScreen.maximumFramesPerSecond));
    text += pacing;
  }
  std::lock_guard lock(g_ink.mutex);
  char tail[256];
  const double mb = double(g_ink.layer_w) * g_ink.layer_h * (g_layer_f16.load() ? 8.0 : 4.0) *
                    double(g_drawable_count) / (1024.0 * 1024.0);
  std::snprintf(tail, sizeof(tail),
                "layer %dx%d px at %d %d window %dx%d scale %.2f drawables_mb %.1f stroke %d "
                "withdrawn %d armed %d replay_done %d shown %d in_window %d",
                g_ink.layer_w, g_ink.layer_h, g_ink.layer_x, g_ink.layer_y, g_ink.width_px,
                g_ink.height_px, g_ink.scale, mb, int(g_ink.stroke),
                int(g_ink.withdrawn), int(g_ink.armed || g_ink.test_style),
                int(g_replay == nil || g_replay.finished), int(g_layer_shown),
                int(g_view != nil && g_view.window != nil));
  text += tail;
  return text;
}

/** Draws what the ink shows now into an offscreen texture: covered pixel count, and a PNG. */
static std::string snapshot(const char *path)
{
  if (!ensure_metal()) {
    return "error: no Metal";
  }
  Piece piece;
  {
    std::lock_guard lock(g_ink.mutex);
    piece = build_piece(g_ink);
  }
  if (piece.width <= 0 || piece.height <= 0) {
    return "covered 0 (no layer)";
  }
  MTLTextureDescriptor *desc = [MTLTextureDescriptor
      texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm_sRGB
                                   width:NSUInteger(piece.width)
                                  height:NSUInteger(piece.height)
                               mipmapped:NO];
  desc.usage = MTLTextureUsageRenderTarget;
  desc.storageMode = MTLStorageModeShared;
  id<MTLTexture> texture = [g_device newTextureWithDescriptor:desc];
  id<MTLCommandBuffer> cmdbuf = [g_command_queue commandBuffer];
  encode_piece(cmdbuf, texture, g_pipeline_offscreen, piece);
  [cmdbuf commit];
  [cmdbuf waitUntilCompleted];
  const size_t row = size_t(piece.width) * 4;
  std::vector<uint8_t> bytes(row * size_t(piece.height));
  [texture getBytes:bytes.data()
        bytesPerRow:row
         fromRegion:MTLRegionMake2D(0, 0, NSUInteger(piece.width), NSUInteger(piece.height))
        mipmapLevel:0];
  long covered = 0;
  for (size_t i = 3; i < bytes.size(); i += 4) {
    covered += bytes[i] != 0;
  }
  std::string written;
  if (path && *path) {
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGContextRef context = CGBitmapContextCreate(bytes.data(), size_t(piece.width),
                                                 size_t(piece.height), 8, row, space,
                                                 uint32_t(kCGImageAlphaPremultipliedFirst) |
                                                     uint32_t(kCGBitmapByteOrder32Little));
    CGImageRef image = context ? CGBitmapContextCreateImage(context) : nullptr;
    if (image) {
      NSURL *url = [NSURL fileURLWithPath:@(path)];
      CGImageDestinationRef dest = CGImageDestinationCreateWithURL(
          (__bridge CFURLRef)url, (__bridge CFStringRef)UTTypePNG.identifier, 1, nullptr);
      if (dest) {
        CGImageDestinationAddImage(dest, image, nullptr);
        written = CGImageDestinationFinalize(dest) ? " written" : " write failed";
        CFRelease(dest);
      }
      CGImageRelease(image);
    }
    if (context) {
      CGContextRelease(context);
    }
    CGColorSpaceRelease(space);
  }
  return "covered " + std::to_string(covered) + " points " + std::to_string(piece.pts.size()) +
         written;
}

/* Blender's side, for tests: arms as the redraw hook would (`sharit_gp_live_ink.cc`). Weak: GHOST
 * doesn't depend on Blender's modules. */
extern "C" const char *SHARIT_gp_live_ink_arm_test() __attribute__((weak_import));

const char *GHOST_iosLiveInkCommand(const char *cmd, const char *arg)
{
  const std::string c = cmd ? cmd : "";
  if (c == "help") {
    g_reply =
        "switch <1|0|-1>, status, stats, stats_reset, "
        "test_style <r g b a radius_px hardness [clip x0 y0 x1 y1]>, "
        "dot <x y>, drawables <2|3>, replay <seconds latency_ms>, pacing <link|link_always [rate]|held|free>, layer <8|f16> <child|sibling>, arm, snapshot <png path or empty>, clear";
  }
  else if (c == "switch") {
    const int value = (arg && *arg) ? std::atoi(arg) : -1;
    sharit::switch_set(SWITCH_NAME, value);
    g_reply = std::string("gp_live_ink ") + (switch_on() ? "on" : "off");
  }
  else if (c == "pacing") {
    char want[32] = "";
    int rate = 0;
    if (arg && *arg) {
      std::sscanf(arg, "%31s %d", want, &rate);
    }
    const std::string w = want;
    if (w == "held" || w == "free") {
      stop_link();
      g_pacing = w == "held" ? Pacing::Held : Pacing::Free;
    }
    else if (w == "link" || w == "link_always") {
      if (rate != g_link_rate) {
        stop_link();
        g_link_rate = rate;
      }
      g_link_always = w == "link_always";
      start_link(g_layer);
    }
    g_reply = std::string("pacing ") + pacing_name();
  }
  else if (c == "layer") {
    char format[16] = "8", host[16] = "child";
    if (arg && *arg) {
      std::sscanf(arg, "%15s %15s", format, host);
    }
    const bool relink = g_link != nil;
    stop_link();
    g_host_sibling = std::string(host) == "sibling";
    g_layer_f16 = std::string(format) == "f16";
    if (g_layer != nil) {
      g_layer.pixelFormat = g_layer_f16 ? MTLPixelFormatRGBA16Float :
                                          MTLPixelFormatBGRA8Unorm_sRGB;
      g_layer.wantsExtendedDynamicRangeContent = g_layer_f16.load();
      CGColorSpaceRef colorspace = CGColorSpaceCreateWithName(
          g_layer_f16 ? kCGColorSpaceExtendedSRGB : kCGColorSpaceSRGB);
      g_layer.colorspace = colorspace;
      CGColorSpaceRelease(colorspace);
    }
    ensure_view();
    if (relink) {
      start_link(g_layer);
    }
    g_reply = std::string("layer ") + (g_layer_f16 ? "f16" : "8") + " " +
              (g_host_sibling ? "sibling" : "child") + " in " +
              (g_view.superview ? NSStringFromClass([g_view.superview class]).UTF8String : "-");
  }
  else if (c == "stats" || c == "status") {
    g_reply = stats_text();
  }
  else if (c == "stats_reset") {
    std::lock_guard lock(g_stats.mutex);
    g_stats.deliveries = g_stats.renders = g_stats.presented = g_stats.dropped = 0;
    g_stats.withdrawn = g_stats.refused = 0;
    g_stats.glass_ms.clear();
    g_stats.main_us.clear();
    g_stats.render_us.clear();
    g_stats.gpu_us.clear();
    g_stats.handed_to_gpu_ms.clear();
    g_stats.gpu_to_glass_ms.clear();
    g_stats.next_drawable_us.clear();
    g_stats.next_drawable_over_1ms = 0;
    g_stats.link_frames = 0;
    g_stats.released = 0;
    g_stats.gap_ms.clear();
    g_stats.overlap_ms.clear();
    g_stats.gaps_over_1ms = 0;
    g_reply = "ok";
  }
  else if (c == "test_style") {
    float r = 0.1f, g = 0.1f, b = 0.1f, a = 1.0f, radius = 6.0f, hardness = 1.0f;
    float clip[4] = {0.0f, 0.0f, 0.0f, 0.0f}; /* Window px, y up; none: the whole window. */
    if (arg && *arg) {
      std::sscanf(arg, "%f %f %f %f %f %f %f %f %f %f", &r, &g, &b, &a, &radius, &hardness,
                  &clip[0], &clip[1], &clip[2], &clip[3]);
    }
    ensure_view();
    std::unique_lock lock(g_ink.mutex);
    GHOST_LiveInkStyle &st = g_ink.style;
    st = {};
    st.color[0] = r;
    st.color[1] = g;
    st.color[2] = b;
    st.color[3] = a;
    st.radius_affine[2] = radius;
    for (int i = 0; i < GHOST_LIVE_INK_CURVE_LEN; i++) {
      /* Size pressure on, a linear curve; full opacity. */
      st.radius_curve[i] = float(i) / float(GHOST_LIVE_INK_CURVE_LEN - 1);
      st.opacity_curve[i] = 1.0f;
    }
    st.pressure_max = 1.0f;
    st.pressure_exponent = 1.0f;
    st.hardness = hardness;
    if (clip[2] > clip[0] && clip[3] > clip[1]) {
      std::copy(clip, clip + 4, st.clip);
    }
    else {
      st.clip[2] = float(g_ink.width_px);
      st.clip[3] = float(g_ink.height_px);
    }
    st.window_height = g_ink.height_px;
    g_ink.test_style = true;
    lock.unlock();
    fit_layer();
    g_reply = "test style set";
  }
  else if (c == "replay") {
    g_reply = switch_on() ? replay_start(arg) : "error: gp_live_ink is off";
  }
  else if (c == "arm") {
    g_reply = SHARIT_gp_live_ink_arm_test ? SHARIT_gp_live_ink_arm_test() : "error: no arm";
  }
  else if (c == "probe_view") {
    /* Capture probe (12-11): `hide` the ink's view, `remove` it from the tree, `show` it, or
     * `put` it back where #ensure_view puts it. Main thread (Python's). */
    const std::string w = arg ? arg : "";
    if (g_view != nil) {
      [CATransaction begin];
      [CATransaction setDisableActions:YES];
      if (w == "hide" || w == "show") {
        g_view.hidden = w == "hide";
        g_layer_shown = w == "show";
      }
      else if (w == "remove") {
        [g_view removeFromSuperview];
      }
      else if (w == "put") {
        ensure_view();
      }
      [CATransaction commit];
    }
    g_reply = std::string("view ") + (g_view == nil ? "none" :
                                      g_view.window == nil ? "removed" :
                                      g_view.hidden ? "hidden" : "shown");
  }
  else if (c == "anchor") {
    /* `gp_live_ink("anchor", "completed|presented")`: where the ink drops a frame's piece. */
    if (arg && (std::string(arg) == "completed" || std::string(arg) == "presented")) {
      g_anchor_presented.store(std::string(arg) == "presented");
    }
    g_reply = std::string("anchor ") + (g_anchor_presented.load() ? "presented" : "completed");
  }
  else if (c == "drawables") {
    const int n = (arg && *arg) ? std::atoi(arg) : 0;
    if (n == 2 || n == 3) {
      g_drawable_count = n;
      if (g_layer != nil) {
        g_layer.maximumDrawableCount = NSUInteger(n);
      }
    }
    g_reply = "drawables " + std::to_string(g_drawable_count);
  }
  else if (c == "dot") {
    g_reply = dot_test(arg);
  }
  else if (c == "snapshot") {
    g_reply = snapshot(arg);
  }
  else if (c == "clear") {
    {
      std::lock_guard lock(g_ink.mutex);
      clear_stroke_locked(g_ink);
      g_ink.test_style = false;
    }
    hide_when_clear();
    g_reply = "cleared";
  }
  else {
    g_reply = "unknown command (help)";
  }
  return g_reply.c_str();
}

/** \} */
