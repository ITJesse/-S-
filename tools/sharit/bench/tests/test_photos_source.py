# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""An image can come from Photos (GitHub issue 30's wish): an operator that asks for an image
(Image > Open, an Image Texture node's Open, Replace) first offers "Photos" or "Files". Photos is
the system's photo picker (`PHPickerViewController`: it runs outside the app and needs no
permission); what is picked there is copied into the app's `Documents/Photos` folder, because the
picker lends a file only for a moment, and Blender opens the copy as it opens a file from the
document picker. An operator that takes no image (an importer) goes straight to Files.

The system's pickers run out of process: a script can't tap in them. The bench presses the
choice's buttons (`source:photos`, `source:files`) and hands a picture over as the photo picker's
answer does (`photo:<path under Documents>`), through the same copy and the same answer."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_modifier_reach as picker  # noqa: E402  (the file selector's development request)


def _invoke(b, idname):
    b.py("bpy.ops.%s('INVOKE_DEFAULT')\nresult = None" % idname)


def _gone(b):
    b.wait_until(lambda: picker.files(b, "read").startswith("none"), timeout=6.0,
                 what="the selector gone")


def test_an_image_request_offers_photos_or_files(b):
    b.reset()
    _invoke(b, "image.open")
    try:
        answer = picker.wait_selector(b, "open file")
        assert "source choice shown" in answer, answer
        assert picker.files(b, "source:photos") == "photos", "the choice's Photos button"
        b.wait_until(lambda: "photos picker shown" in picker.files(b, "read"), timeout=6.0,
                     what="the system's photo picker")
    finally:
        picker.files(b, "cancel")
    _gone(b)
    _invoke(b, "image.open")
    try:
        picker.wait_selector(b, "open file")
        assert picker.files(b, "source:files") == "files", "the choice's Files button"

        def files_picker():
            answer = picker.files(b, "read")
            return "system picker shown" in answer and "source choice" not in answer
        b.wait_until(files_picker, timeout=6.0, what="the document picker after Files")
    finally:
        picker.files(b, "cancel")
    _gone(b)


def test_a_picture_from_photos_is_copied_in_and_opened(b):
    b.reset()
    b.py("import os\n"
         "_d = os.path.expanduser('~/Documents/bench_photos')\n"
         "os.makedirs(_d, exist_ok=True)\n"
         "_i = bpy.data.images.new('from_photos_src', 4, 2)\n"
         "_i.filepath_raw = os.path.join(_d, 'IMG_0042.png'); _i.file_format = 'PNG'; _i.save()\n"
         "bpy.data.images.remove(_i)\n"
         "_p = os.path.expanduser('~/Documents/Photos/IMG_0042.png')\n"
         "if os.path.exists(_p):\n"
         "    os.remove(_p)\n"
         "result = 0")
    _invoke(b, "image.open")
    try:
        picker.wait_selector(b, "open file")
        assert picker.files(b, "photo:bench_photos/IMG_0042.png").startswith("photo taken"), \
            "the photo picker's answer"

        def loaded():
            return b.py("import os\n"
                        "result = [[os.path.relpath(bpy.path.abspath(i.filepath),\n"
                        "                           os.path.expanduser('~/Documents')),\n"
                        "           list(i.size)] for i in bpy.data.images\n"
                        "          if i.name.startswith('IMG_0042')]")
        b.wait_until(loaded, timeout=10.0, what="the picture opened")
        assert loaded() == [["Photos/IMG_0042.png", [4, 2]]], loaded()
    finally:
        if not picker.files(b, "read").startswith("none"):
            picker.files(b, "cancel")
        b.py("import os, shutil\n"
             "for _i in [i for i in bpy.data.images if i.name.startswith('IMG_0042')]:\n"
             "    bpy.data.images.remove(_i)\n"
             "shutil.rmtree(os.path.expanduser('~/Documents/bench_photos'), ignore_errors=True)\n"
             "_p = os.path.expanduser('~/Documents/Photos/IMG_0042.png')\n"
             "if os.path.exists(_p):\n"
             "    os.remove(_p)\n"
             "result = 0")


def test_an_importer_is_not_offered_photos(b):
    b.reset()
    _invoke(b, "wm.obj_import")
    try:
        answer = picker.wait_selector(b, "open file")
        assert "source choice" not in answer and "system picker shown" in answer, answer
    finally:
        picker.files(b, "cancel")
    _gone(b)


# A real HEIC (HEVC in HEIF, 8 x 8, made on a Mac with `sips -s format heic`): what an iPad's
# camera saves. This build's Blender reads none (its image library has no HEVC decoder).
HEIC = ("AAAAJGZ0eXBoZWljAAAAAG1pZjFNaVBybWlhZk1pSEJoZWljAAABhm1ldGEAAAAAAAAAIWhkbHIAAAAA"
        "AAAAAHBpY3QAAAAAAAAAAAAAAAAAAAAAJGRpbmYAAAAcZHJlZgAAAAAAAAABAAAADHVybCAAAAABAAAA"
        "DnBpdG0AAAAAAAEAAAAjaWluZgAAAAAAAQAAABVpbmZlAgAAAAABAABodmMxAAAAAOZpcHJwAAAAxWlw"
        "Y28AAAATY29scm5jbHgAAgACAAaAAAAADGNsbGkAywBAAAAAFGlzcGUAAAAAAAAACAAAAAgAAAAJaXJv"
        "dAAAAAAQcGl4aQAAAAADCAgIAAAAcWh2Y0MBA3AAAACwAAAAAAAe8AD8/fj4AAALA6AAAQAXQAEMAf//"
        "A3AAAAMAsAAAAwAAAwAecCShAAEAI0IBAQNwAAADALAAAAMAAAMAHqAUIEHAmw7iHuRZVNwICBgCogAB"
        "AAlEAcBhcshEU2QAAAAZaXBtYQAAAAAAAAABAAEGgQIDBYaEAAAAHmlsb2MAAAAARAAAAQABAAAAAQAA"
        "AboAAABCAAAAAW1kYXQAAAAAAAAAUgAAAD4oAa+jWxpgRd/pV/7T7J9j0RMUGAGSLIY25zMxd6PCeoHg"
        "cNUPXAAv2NYcr26lhXexUXoyUMGVdO+kDHTL/A==")


def _forget_heic(b):
    import glob
    for path in glob.glob(os.path.join(b.docs, "Photos", "IMG_0077*")):
        os.remove(path)


def test_a_heic_from_photos_is_converted_and_opened(b):
    import base64
    b.reset()
    folder = os.path.join(b.docs, "bench_photos")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "IMG_0077.HEIC"), "wb") as f:
        f.write(base64.b64decode(HEIC))
    _forget_heic(b)
    _invoke(b, "image.open")
    try:
        picker.wait_selector(b, "open file")
        answer = picker.files(b, "photo:bench_photos/IMG_0077.HEIC")
        assert answer.startswith("photo taken") and answer.endswith("Photos/IMG_0077.jpg"), answer

        def loaded():
            return b.py("result = [[i.file_format, list(i.size), i.has_data or len(i.pixels) > 0]\n"
                        "          for i in bpy.data.images if i.name.startswith('IMG_0077')]")
        b.wait_until(loaded, timeout=10.0, what="the converted picture opened")
        assert loaded() == [["JPEG", [8, 8], True]], loaded()
    finally:
        if not picker.files(b, "read").startswith("none"):
            picker.files(b, "cancel")
        b.py("import os, shutil\n"
             "for _i in [i for i in bpy.data.images if i.name.startswith('IMG_0077')]:\n"
             "    bpy.data.images.remove(_i)\n"
             "shutil.rmtree(os.path.expanduser('~/Documents/bench_photos'), ignore_errors=True)\n"
             "result = 0")
        _forget_heic(b)
