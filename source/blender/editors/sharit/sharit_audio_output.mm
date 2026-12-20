/* SPDX-FileCopyrightText: 2026 SHARiT
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup sharit
 *
 * -=S=- (audio, A5; the master's conditions, 12-08): Preferences > System > Sound shows what the
 * iPad's audio output is now, under Blender's own settings (which are what Blender mixes at; the
 * output unit converts to the hardware's format). An "Output" group of plain read-only rows
 * (label left, value right, no control), in the user's terms: Device, where the sound plays (the
 * audio session's current route: "Speaker", "AirPods Pro"); Sample Rate in kHz; Buffer in ms;
 * Channels as Mono, Stereo or a count. Live while shown: read again at a route change
 * (headphones in or out, AirPods, AirPlay) and once a second, as the session's values change when
 * it becomes active.
 *
 * The values are the CoreAudio device's session's (`AUD_coreaudio_ios_session_output` in
 * `CoreAudioSessionIOS.mm`), so the rows and the bench's check read the same thing.
 */

#import <AVFAudio/AVFAudio.h>
#import <UIKit/UIKit.h>

#include <cmath>

#include "sharit_internal.hh"

#import "SKLabel.h"
#import "SKPanel.h"

#if !__has_feature(objc_arc)
#  error "This file must be compiled with ARC."
#endif

extern "C" bool AUD_coreaudio_ios_session_output(
    char *name, int name_size, double *rate, double *io_seconds, int *channels)
    __attribute__((weak_import));

@interface SHAudioOutputView : UIStackView
@property(nonatomic, strong) SKLabel *device;
@property(nonatomic, strong) SKLabel *rate;
@property(nonatomic, strong) SKLabel *buffer;
@property(nonatomic, strong) SKLabel *channels;
@property(nonatomic, strong) NSArray<UIView *> *detail_rows;
@property(nonatomic, strong) NSTimer *timer;
@property(nonatomic, strong) id route_observer;
@end

/** The value, shown and spoken: the row gives its label as the accessibility label (VoiceOver:
 * "Sample Rate, 48 kHz"). */
static void set_text(SKLabel *label, NSString *text)
{
  if (![label.text isEqualToString:text]) {
    label.text = text;
    label.accessibilityValue = text;
  }
}

@implementation SHAudioOutputView

- (void)didMoveToWindow
{
  [super didMoveToWindow];
  [self.timer invalidate];
  self.timer = nil;
  if (self.route_observer) {
    [[NSNotificationCenter defaultCenter] removeObserver:self.route_observer];
    self.route_observer = nil;
  }
  if (self.window == nil) {
    return;
  }
  __weak SHAudioOutputView *weak_self = self;
  self.timer = [NSTimer scheduledTimerWithTimeInterval:1.0
                                               repeats:YES
                                                 block:^(NSTimer *) { [weak_self refresh]; }];
  self.route_observer = [[NSNotificationCenter defaultCenter]
      addObserverForName:AVAudioSessionRouteChangeNotification
                  object:nil
                   queue:[NSOperationQueue mainQueue]
              usingBlock:^(NSNotification *) { [weak_self refresh]; }];
  [self refresh];
}

- (void)refresh
{
  char name[256] = "";
  double rate = 0.0, io_seconds = 0.0;
  int channels = 0;
  const bool routed = AUD_coreaudio_ios_session_output &&
                      AUD_coreaudio_ios_session_output(
                          name, sizeof(name), &rate, &io_seconds, &channels);
  set_text(self.device, routed ? ([NSString stringWithUTF8String:name] ?: @"") : @"None");
  for (UIView *row in self.detail_rows) {
    row.hidden = !routed;
  }
  if (!routed) {
    return;
  }
  /* "48 kHz", "44.1 kHz". */
  set_text(self.rate, [NSString stringWithFormat:@"%@ kHz", @(std::round(rate / 100.0) / 10.0)]);
  set_text(self.buffer, [NSString stringWithFormat:@"%.1f ms", io_seconds * 1000.0]);
  set_text(self.channels,
           channels == 1 ? @"Mono" :
           channels == 2 ? @"Stereo" :
                           [NSString stringWithFormat:@"%d", channels]);
}

@end

namespace blender::ed::sharit {

static SKLabel *value_label(NSString *identifier)
{
  SKLabel *label = [SKLabel labelWithText:@"" icon:nil];
  label.accessibilityIdentifier = identifier;
  return label;
}

UIView *audio_output_live_view()
{
  SHAudioOutputView *view = [[SHAudioOutputView alloc] init];
  view.axis = UILayoutConstraintAxisVertical;
  view.spacing = 4.0;
  SKLabel *heading = [SKLabel labelWithText:@"Output" icon:nil];
  heading.style = SKLabelStyleSecondary;
  heading.accessibilityTraits |= UIAccessibilityTraitHeader;
  heading.accessibilityIdentifier = @"prefs.sound.heading";
  [view addArrangedSubview:heading];
  view.device = value_label(@"prefs.sound.device");
  view.rate = value_label(@"prefs.sound.rate");
  view.buffer = value_label(@"prefs.sound.buffer");
  view.channels = value_label(@"prefs.sound.channels");
  NSMutableArray<UIView *> *details = [NSMutableArray array];
  for (NSArray *pair in @[@[@"Device", view.device],
                          @[@"Sample Rate", view.rate],
                          @[@"Buffer", view.buffer],
                          @[@"Channels", view.channels]])
  {
    SKPropertyRow *row = [[SKPropertyRow alloc] initWithLabel:pair[0] control:pair[1] decorator:nil];
    [view addArrangedSubview:row];
    if (pair[1] != view.device) {
      [details addObject:row];
    }
  }
  view.detail_rows = details;
  [view refresh];
  return view;
}

}  // namespace blender::ed::sharit
