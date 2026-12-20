/* SPDX-FileCopyrightText: 2026 SHARiT
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edsharit
 *
 * -=S=- (usd, 12-15, GitHub issue 6): a render is written where the iPad lets it be written.
 *
 * Blender's scenes come with the Output path "/tmp/", and a file from a desktop carries that
 * desktop's folder: neither can be written inside the app's sandbox, and the render ended with
 * "cannot save". The path stored in the scene is never changed. At the time of writing, a path
 * that can't be written is answered with `Documents/Renders/<the file's name, or "Untitled">/`
 * (shown in Files under the app), keeping the path's own file-name part; a report then says where
 * the render went, in Files' words. A path inside the app's own folders that can be written is
 * used as it is. So is a folder picked here with the folder picker: when its permission has ended,
 * the render is not sent elsewhere without a word: Blender reports that it can't save and a second
 * report says why.
 *
 * Blender's own rules for overwriting are untouched: only the base of the path changes.
 */

#import <UIKit/UIKit.h>

#include <atomic>
#include <mutex>
#include <string>
#include <unistd.h>

#include "BLI_fileops.hh"
#include "BLI_path_utils.hh"
#include "BLI_string.hh"
#include "BLI_string_ref.hh"

#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_image_format.hh"
#include "BKE_main.hh"
#include "BKE_report.hh"
#include "BKE_sharit_render_output.hh"

#include "DNA_scene_types.h"

#include "GHOST_ISystem.hh"

#include "MOV_write.hh"

#include "WM_api.hh"

#include "sharit_internal.hh"

extern "C" bool GHOST_iosFileAccessKnown(const char *filepath);

namespace blender::ed::sharit {

namespace {

enum class Verdict { Keep, Redirect, Lapsed };

struct Decision {
  std::string key;
  Verdict verdict = Verdict::Keep;
  /** For a redirect: the base to write to (the folder, a slash, the stored path's name part). */
  std::string base;
  /** The folder as Files names it ("On My iPad > <app> > Renders > Untitled"), or for a lapsed
   * permission the picked folder's name. */
  std::string place;
};

std::mutex g_mutex;
/** The last decision (one scene renders at a time). */
Decision g_decision;
/** What the next main-loop turn after the render reports: where a redirected render went, or the
 * folder whose permission ended. */
std::string g_used_place;
std::string g_lapsed_place;
double g_decided_at = 0.0;
/** A path is only being asked for (where a movie was written, for the report or for Save to
 * Photos): nothing is being written, so nothing is to be reported. */
std::atomic<bool> g_asking_only{false};

bool inside(const std::string &path, const std::string &root)
{
  return !root.empty() && (StringRef(path).startswith(root + "/") || path == root ||
                           StringRef(path).startswith("/private" + root + "/"));
}

/** A file can be written in the folder, or the folder can be made (Blender makes it when it
 * writes): its nearest folder that exists can be written to. Nothing is made here. */
bool folder_writable(std::string folder)
{
  while (!folder.empty() && !BLI_exists(folder.c_str())) {
    const size_t slash = folder.find_last_of('/');
    if (slash == std::string::npos || slash == 0) {
      return false;
    }
    folder = folder.substr(0, slash);
  }
  return !folder.empty() && BLI_is_dir(folder.c_str()) && access(folder.c_str(), W_OK) == 0;
}

std::string app_name()
{
  NSString *name = [NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleDisplayName"] ?:
                   [NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleName"];
  return name.UTF8String ?: "";
}

Decision decide(const char *base, const char *relbase, const bool main_thread)
{
  Decision r;
  r.key = std::string(base) + "\n" + relbase;
  /* (The stored path's two parts: its folder and its file-name part, "shot_" of "/out/shot_".
   * A desktop's path may use backslashes.) */
  std::string stored = base;
  const size_t slash = stored.find_last_of("/\\");
  const std::string name_part = slash == std::string::npos ? stored : stored.substr(slash + 1);
  bool resolved = true;
  char abs[FILE_MAX];
  STRNCPY(abs, base);
  if (BLI_path_is_rel(abs)) {
    /* ("//": beside the .blend file; nowhere while the file is not saved.) */
    resolved = relbase[0] != '\0';
    if (resolved) {
      BLI_path_abs(abs, relbase);
    }
  }
  std::string folder = abs;
  const size_t abs_slash = folder.find_last_of('/');
  folder = abs_slash == std::string::npos ? "" : folder.substr(0, abs_slash);
  const std::string home = NSHomeDirectory().UTF8String ?: "";
  if (resolved && abs[0] == '/' && inside(folder, home)) {
    if (folder_writable(folder)) {
      return r;
    }
  }
  else if (resolved && abs[0] == '/' && GHOST_iosFileAccessKnown(folder.c_str())) {
    /* A folder picked here: its access taken as Blender's file read takes it (the main thread
     * only: GHOST keeps what it holds there). */
    if (main_thread) {
      GHOST_ISystem::getSystem()->startSecurityScopedFileAccess(folder.c_str());
    }
    if (!folder_writable(folder)) {
      r.verdict = Verdict::Lapsed;
      r.place = BLI_path_basename(folder.c_str());
    }
    return r;
  }
  /* Elsewhere: Documents/Renders/<file's name>/. */
  std::string file = "Untitled";
  if (relbase[0]) {
    char name[FILE_MAXFILE];
    STRNCPY(name, BLI_path_basename(relbase));
    BLI_path_extension_strip(name);
    if (name[0]) {
      file = name;
    }
  }
  const std::string target = documents_dir() + "/Renders/" + file;
  if (!folder_writable(target)) {
    return r; /* (Nothing better to offer: Blender reports.) */
  }
  r.verdict = Verdict::Redirect;
  r.base = target + "/" + name_part;
  r.place = "On My iPad > " + app_name() + " > Renders > " + file;
  return r;
}

/** #bke::sharit::RenderOutputBaseFn. */
const char *output_base(const char *base, const char *relbase, char *r_base)
{
  if (base == nullptr || r_base == nullptr) {
    return base;
  }
  relbase = relbase ? relbase : "";
  const std::string key = std::string(base) + "\n" + relbase;
  const bool main_thread = NSThread.isMainThread;
  std::lock_guard lock(g_mutex);
  if (g_decision.key != key) {
    g_decision = decide(base, relbase, main_thread);
  }
  if (g_decision.verdict == Verdict::Lapsed) {
    if (!g_asking_only) {
      g_lapsed_place = g_decision.place;
    }
    return base;
  }
  if (g_decision.verdict != Verdict::Redirect) {
    return base;
  }
  if (!g_asking_only) {
    g_used_place = g_decision.place;
  }
  BLI_strncpy(r_base, g_decision.base.c_str(), FILE_MAX);
  return r_base;
}

}  // namespace

void render_movie_path(const Scene *scene, char *r_filepath)
{
  g_asking_only = true;
  MOV_filepath_from_settings(r_filepath, scene, nullptr, &scene->r, false, "", nullptr);
  g_asking_only = false;
}

void render_output_watch(bContext *C)
{
  if (bke::sharit::render_output_base_fn == nullptr) {
    bke::sharit::render_output_base_fn = output_base;
  }
  if (G.is_rendering) {
    return;
  }
  std::string used, lapsed;
  {
    std::lock_guard lock(g_mutex);
    used.swap(g_used_place);
    lapsed.swap(g_lapsed_place);
  }
  if (!used.empty()) {
    /* (One written file, a movie, is named, so it can be found in Files; frames: the folder.) */
    const Scene *scene_now = C ? CTX_data_scene(C) : nullptr;
    if (scene_now && BKE_imtype_is_movie(scene_now->r.im_format.imtype)) {
      char movie[FILE_MAX] = "";
      render_movie_path(scene_now, movie);
      if (BLI_exists(movie) && !BLI_is_dir(movie)) {
        used += std::string(" > ") + BLI_path_basename(movie);
      }
    }
    WM_global_reportf(RPT_INFO, "Render saved to %s", used.c_str());
    trace("render output: saved to %s", used.c_str());
  }
  if (!lapsed.empty()) {
    WM_global_reportf(RPT_ERROR,
                      "The permission to write to the Output folder “%s” has ended: "
                      "choose the folder again in the Output properties",
                      lapsed.c_str());
    trace("render output: the permission for %s has ended", lapsed.c_str());
  }
  /* The active scene's Output path decided here, on the main thread (a picked folder's access
   * is taken only here), before a render's thread asks: when the path or the file changed, and
   * now and then (a folder may have been made or removed). */
  const Scene *scene = C ? CTX_data_scene(C) : nullptr;
  Main *bmain = C ? CTX_data_main(C) : nullptr;
  if (scene == nullptr || bmain == nullptr) {
    return;
  }
  const char *relbase = BKE_main_blendfile_path(bmain);
  const std::string key = std::string(scene->r.pic) + "\n" + relbase;
  const double now = NSProcessInfo.processInfo.systemUptime;
  std::lock_guard lock(g_mutex);
  if (g_decision.key != key || now - g_decided_at > 2.0) {
    g_decision = decide(scene->r.pic, relbase, true);
    g_decided_at = now;
  }
}

}  // namespace blender::ed::sharit
