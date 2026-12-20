/* SPDX-FileCopyrightText: 2026 SHARiT
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edsharit
 *
 * -=S=- (usd, 12-15, GitHub issue 6): Render > Save to Photos.
 *
 * One operator, `RENDER_OT_save_to_photos`, a row of Blender's Render menu in every interface
 * style. It gives the photo library what was rendered last: after a Render Animation that wrote
 * a movie file, that file as it is; otherwise the Render Result as it is seen (the view transform
 * applied, as Image > Save As with Save As Render), an 8-bit PNG, with alpha when the film is
 * transparent.
 *
 * The library is asked for add-only access (`PHAccessLevelAddOnly`: the app can add, never
 * read), at the first use of the row, never at launch. Refused: Touch says so natively with
 * "Open Settings" and Cancel; the Desktop style reports it.
 */

#import <Photos/Photos.h>
#import <UIKit/UIKit.h>

#include <string>

#include "BLI_fileops.hh"
#include "BLI_path_utils.hh"
#include "BLI_sharit_dev_switch.hh"
#include "BLI_string.hh"

#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_image.hh"
#include "BKE_image_format.hh"
#include "BKE_image_save.hh"
#include "BKE_main.hh"
#include "BKE_report.hh"

#include "DNA_image_types.h"
#include "DNA_scene_types.h"

#include "ED_sharit_frame.hh"

#include "RE_pipeline.h"

#include "WM_api.hh"
#include "WM_types.hh"

#include "sharit_internal.hh"

namespace blender::ed::sharit {

/** The last render started from a button was an animation (#render_started_note). */
static bool g_last_was_animation = false;

void render_started_note(const bool animation)
{
  g_last_was_animation = animation;
}

/** The movie file the last Render Animation wrote, "" when it wrote none (frames, or no such
 * file). */
static std::string last_movie(const Scene *scene)
{
  if (!g_last_was_animation || !BKE_imtype_is_movie(scene->r.im_format.imtype)) {
    return "";
  }
  char filepath[FILE_MAX] = "";
  render_movie_path(scene, filepath);
  return BLI_exists(filepath) && !BLI_is_dir(filepath) ? filepath : "";
}

static bool render_result_there(const Scene *scene)
{
  Render *re = RE_GetSceneRender(scene);
  if (re == nullptr) {
    return false;
  }
  RenderResult *rr = RE_AcquireResultRead(re);
  const bool there = rr != nullptr && rr->rectx > 0 && rr->recty > 0 &&
                     (rr->have_combined || rr->layers.first() != nullptr);
  RE_ReleaseResult(re);
  return there;
}

static void report_later(const eReportType type, const std::string &text)
{
  enqueue_edit(nullptr, [type, text](bContext * /*C*/) { WM_global_report(type, text.c_str()); });
}

/** The permission was refused (or the device does not allow it). */
static void refused_say(bContext *C)
{
  const bool asked = alert_native(
      C, "Photos Access Is Off",
      "To save renders to Photos, allow the app to add photos in Settings.",
      {{"Open Settings", 1, true, false, false}, {"Cancel", 0, false, true, false}},
      [](bContext * /*C*/, const int id) {
        if (id == 1) {
          NSURL *url = [NSURL URLWithString:UIApplicationOpenSettingsURLString];
          [UIApplication.sharedApplication openURL:url options:@{} completionHandler:nil];
        }
      });
  if (!asked) {
    /* (The Desktop style, or another question up.) */
    WM_global_report(RPT_ERROR,
                     "Photos access is off: allow the app to add photos in Settings, then save again");
  }
}

/** `path` added to the photo library; `temporary`: removed afterwards. */
static void library_add(const std::string &path, const bool video, const bool temporary)
{
  NSURL *url = [NSURL fileURLWithPath:[NSString stringWithUTF8String:path.c_str()] ?: @""];
  [PHPhotoLibrary.sharedPhotoLibrary performChanges:^{
    PHAssetCreationRequest *request = [PHAssetCreationRequest creationRequestForAsset];
    [request addResourceWithType:video ? PHAssetResourceTypeVideo : PHAssetResourceTypePhoto
                         fileURL:url
                         options:nil];
  }
      completionHandler:^(BOOL success, NSError *error) {
        if (temporary) {
          [NSFileManager.defaultManager removeItemAtURL:url error:nil];
        }
        if (success) {
          report_later(RPT_INFO, "Saved to Photos");
        }
        else {
          report_later(RPT_ERROR, std::string("Could not save to Photos: ") +
                                      (error.localizedDescription.UTF8String ?: "unknown error"));
        }
      }];
}

/** The hand-over: the permission asked when it was never asked, then the file added. */
static void hand_over(bContext *C, const std::string &path, const bool video, const bool temporary)
{
#ifndef WITH_SHARIT_IPAD
  /* Development (never in the iPad build): `Documents/photos_save_stub` holding "authorized" or
   * "denied" stands in for the library, which would ask a person: what would be handed over is
   * copied to `run/photos_saved/` and told in `run/photos_save.txt` ("photo|<copy>|<source>"). */
  {
    NSString *stub = [NSString
        stringWithContentsOfFile:[NSString stringWithUTF8String:(documents_dir() + "/photos_save_stub").c_str()]
                        encoding:NSUTF8StringEncoding
                           error:nil];
    if (stub != nil) {
      if ([stub hasPrefix:@"denied"]) {
        refused_say(C);
      }
      else {
        const std::string folder = documents_dir() + "/run/photos_saved";
        BLI_dir_create_recursive(folder.c_str());
        const std::string copy = folder + "/" + BLI_path_basename(path.c_str());
        BLI_delete(copy.c_str(), false, false);
        BLI_copy(path.c_str(), copy.c_str());
        if (FILE *out = fopen((documents_dir() + "/run/photos_save.txt").c_str(), "a")) {
          fprintf(out, "%s|%s|%s\n", video ? "video" : "photo", copy.c_str(), path.c_str());
          fclose(out);
        }
        WM_global_report(RPT_INFO, "Saved to Photos");
      }
      if (temporary) {
        BLI_delete(path.c_str(), false, false);
      }
      return;
    }
  }
#endif
  const PHAuthorizationStatus status = [PHPhotoLibrary
      authorizationStatusForAccessLevel:PHAccessLevelAddOnly];
  if (status == PHAuthorizationStatusNotDetermined) {
    [PHPhotoLibrary requestAuthorizationForAccessLevel:PHAccessLevelAddOnly
                                               handler:^(PHAuthorizationStatus answer) {
                                                 if (answer == PHAuthorizationStatusAuthorized ||
                                                     answer == PHAuthorizationStatusLimited)
                                                 {
                                                   library_add(path, video, temporary);
                                                 }
                                                 else {
                                                   /* (Just refused in the system's own
                                                    * question: no second one on top of it.) */
                                                   if (temporary) {
                                                     BLI_delete(path.c_str(), false, false);
                                                   }
                                                 }
                                               }];
    return;
  }
  if (status == PHAuthorizationStatusAuthorized || status == PHAuthorizationStatusLimited) {
    library_add(path, video, temporary);
    return;
  }
  if (temporary) {
    BLI_delete(path.c_str(), false, false);
  }
  refused_say(C);
}

static bool save_to_photos_poll(bContext *C)
{
  const Scene *scene = CTX_data_scene(C);
  if (scene == nullptr || G.is_rendering) {
    return false;
  }
  if (!render_result_there(scene) && last_movie(scene).empty()) {
    return false;
  }
  return true;
}

static wmOperatorStatus save_to_photos_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  const std::string movie = last_movie(scene);
  if (!movie.empty()) {
    if (!UIVideoAtPathIsCompatibleWithSavedPhotosAlbum(
            [NSString stringWithUTF8String:movie.c_str()] ?: @""))
    {
      BKE_report(op->reports, RPT_ERROR,
                 "Photos can't add this kind of movie. It is in Files, under Renders.");
      return OPERATOR_CANCELLED;
    }
    hand_over(C, movie, true, false);
    return OPERATOR_FINISHED;
  }
  /* The Render Result as it is seen, written beside the app's temporary files. */
  Image *ima = BKE_image_ensure_viewer(bmain, IMA_TYPE_R_RESULT, "Render Result");
  ImageUser iuser{};
  BKE_imageuser_default(&iuser);
  iuser.scene = scene;
  ImageSaveOptions opts;
  if (!BKE_image_save_options_init(&opts, bmain, scene, ima, &iuser, false, true)) {
    BKE_image_save_options_free(&opts);
    BKE_report(op->reports, RPT_ERROR, "There is no render to save");
    return OPERATOR_CANCELLED;
  }
  BKE_image_format_set(&opts.im_format, &scene->id, R_IMF_IMTYPE_PNG);
  opts.im_format.depth = R_IMF_CHAN_DEPTH_8;
  opts.im_format.color_mode = scene->r.alphamode == R_ALPHAPREMUL ? ImColorMode::RGBA :
                                                                    ImColorMode::RGB;
  opts.im_format.compress = 15;
  const std::string path = std::string(NSTemporaryDirectory().UTF8String ?: "/tmp/") +
                           "Render " + (NSUUID.UUID.UUIDString.UTF8String ?: "x") + ".png";
  STRNCPY(opts.filepath, path.c_str());
  opts.relative = false;
  opts.save_copy = true;
  opts.save_as_render = true;
  const bool saved = BKE_image_save(op->reports, bmain, ima, &iuser, &opts);
  BKE_image_save_options_free(&opts);
  if (!saved || !BLI_exists(path.c_str())) {
    BKE_report(op->reports, RPT_ERROR, "The render could not be written for Photos");
    return OPERATOR_CANCELLED;
  }
  hand_over(C, path, false, true);
  return OPERATOR_FINISHED;
}

static void RENDER_OT_save_to_photos(wmOperatorType *ot)
{
  ot->name = "Save to Photos";
  ot->idname = "RENDER_OT_save_to_photos";
  ot->description =
      "Save the last render to the photo library: the picture as it is seen, or the movie file";
  ot->exec = save_to_photos_exec;
  ot->poll = save_to_photos_poll;
}

void render_operatortypes()
{
  WM_operatortype_append(RENDER_OT_save_to_photos);
}

}  // namespace blender::ed::sharit
