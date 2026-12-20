# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""-=S=- (usd, 12-15) Pictures from Photos, two follow-ups of `test_photos_source.py`.

1. A picture with a rotation tag (a phone held upright stores the picture lying on its side and
   a tag saying how to turn it; Blender does not read the tag) comes in upright.
2. The same picture picked twice gives one file in `Documents/Photos`, not "name 2": compared by
   content, not by name.

The bench hands a picture over as the photo picker's answer does (`photo:<path under
Documents>`), through the same copy and the same answer."""

import base64
import glob
import os

import test_photos_source as photos

picker = photos.picker

# 16 x 8 as stored, left half red, right half blue, tagged orientation 6 ("turn a quarter
# clockwise to show"): upright it is 8 wide and 16 high, red above, blue below. Made on a Mac
# with ImageIO.
ROT_JPG = (
    "/9j/4AAQSkZJRgABAQAASABIAAD/4QBYRXhpZgAATU0AKgAAAAgAAgESAAMAAAABAAYAAIdpAAQAAAABAAAA"
    "JgAAAAAAA6ABAAMAAAABAAEAAKACAAQAAAABAAAAEKADAAQAAAABAAAACAAAAAD/7QA4UGhvdG9zaG9wIDMu"
    "MAA4QklNBAQAAAAAAAA4QklNBCUAAAAAABDUHYzZjwCyBOmACZjs+EJ+/8AAEQgACAAQAwERAAIRAQMRAf/E"
    "AB8AAAEFAQEBAQEBAAAAAAAAAAABAgMEBQYHCAkKC//EALUQAAIBAwMCBAMFBQQEAAABfQECAwAEEQUSITFB"
    "BhNRYQcicRQygZGhCCNCscEVUtHwJDNicoIJChYXGBkaJSYnKCkqNDU2Nzg5OkNERUZHSElKU1RVVldYWVpj"
    "ZGVmZ2hpanN0dXZ3eHl6g4SFhoeIiYqSk5SVlpeYmZqio6Slpqeoqaqys7S1tre4ubrCw8TFxsfIycrS09TV"
    "1tfY2drh4uPk5ebn6Onq8fLz9PX29/j5+v/EAB8BAAMBAQEBAQEBAQEAAAAAAAABAgMEBQYHCAkKC//EALUR"
    "AAIBAgQEAwQHBQQEAAECdwABAgMRBAUhMQYSQVEHYXETIjKBCBRCkaGxwQkjM1LwFWJy0QoWJDThJfEXGBka"
    "JicoKSo1Njc4OTpDREVGR0hJSlNUVVZXWFlaY2RlZmdoaWpzdHV2d3h5eoKDhIWGh4iJipKTlJWWl5iZmqKj"
    "pKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uLj5OXm5+jp6vLz9PX29/j5+v/bAEMAAQEBAQEB"
    "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAf/bAEMB"
    "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEB"
    "Af/dAAQAAv/aAAwDAQACEQMRAD8A/F+v8pz/AL+D8h6/9VA/818//9k=")
ROT_HEIC = (
    "AAAAJGZ0eXBoZWljAAAAAG1pZjFNaUhFTWlQcm1pYWZoZWljAAABxG1ldGEAAAAAAAAAIWhkbHIAAAAAAAAA"
    "AHBpY3QAAAAAAAAAAAAAAAAAAAAAJGRpbmYAAAAcZHJlZgAAAAAAAAABAAAADHVybCAAAAABAAAADnBpdG0A"
    "AAAAAAEAAAA4aWluZgAAAAAAAgAAABVpbmZlAgAAAAABAABodmMxAAAAABVpbmZlAgAAAQACAABFeGlmAAAA"
    "ABppcmVmAAAAAAAAAA5jZHNjAAIAAQABAAAA52lwcnAAAADGaXBjbwAAABNjb2xybmNseAACAAIABoAAAAAM"
    "Y2xsaQDLAEAAAAAUaXNwZQAAAAAAAAAQAAAACAAAAAlpcm90AwAAABBwaXhpAAAAAAMICAgAAAByaHZjQwEE"
    "CAAAAL4IAAAAAB7wAPz/+PgAAAsDoAABABdAAQwB//8ECAAAAwC+CAAAAwAAHhcCQKEAAQAkQgEBBAgAAAMA"
    "vggAAAMAAB6QAoQIOAkYOcQL3IsKm4EBAwBAogABAAlEAcBg1BCKqyAAAAAZaXBtYQAAAAAAAAABAAEGgQID"
    "BYaEAAAALGlsb2MAAAAARAAAAgABAAAAAQAAAhwAAAFzAAIAAAABAAAB+AAAACQAAAABbWRhdAAAAAAAAAGn"
    "AAAABkV4aWYAAE1NACoAAAAIAAEBEgADAAAAAQAGAAAAAAAAAAABbygBroTYoC78f7sL3//3F7c/FIqRkZGR"
    "lIyMjIyMjIqp//+c1l//+4vbvZORIkSJEsWLFixYsTTv/xU2AF3mqcyXJph4cAcAcAcAcX8X8X8X8X8X8X8Y"
    "bqP9/s8B//8qUTILBbdu3buXbt27du3O2/4yQALPZrezAbGZXZFJRSUUlFJRTBUwVMFTBUwVMFTBUmInSgv/"
    "/3j/vDe7F3GtStStStStU9U9U9U9U9U9U9TSfcBm9B3//3nu8Z+ippsuy7Lsu3Zdl2XZdl2XZOQEgF//+K7R"
    "O8LR9LGMYxjGMpqmqapqmqappmFVDf//4d3w0fBd3uttLbS20ttLbhW4VuFbhW4VuFbhW1wm/N2A8G5//2ET"
    "Qe+u6668rLLLLLJ+WO///+t6dal1Wml4nAJwCcAnAJygcoHKBygcoHKBygcBN1v//9N/pf6H8z8T8T8T8T8V"
    "8V8V8V8V8V8V8Uk9RyzorfUilZICuqDBm+KWkYA=")

TOP_BOTTOM = ("_i = [i for i in bpy.data.images if i.name.startswith(%r)][0]\n"
              "_w, _h = _i.size\n_p = list(_i.pixels)\n"
              "def _at(x, y):\n    return [round(v, 1) for v in _p[(y * _w + x) * 4:(y * _w + x) * 4 + 3]]\n"
              "result = [[_w, _h], _at(_w // 2, _h - 2), _at(_w // 2, 1)]")


def _photos(b, start):
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(b.docs, "Photos", start + "*")))


def _forget(b, start):
    for path in glob.glob(os.path.join(b.docs, "Photos", start + "*")):
        os.remove(path)
    b.py("import shutil, os\n"
         "for _i in [i for i in bpy.data.images if i.name.startswith(%r)]:\n"
         "    bpy.data.images.remove(_i)\n"
         "shutil.rmtree(os.path.expanduser('~/Documents/bench_photos'), ignore_errors=True)\n"
         "result = 0" % start)


def _hand_over(b, name, data):
    folder = os.path.join(b.docs, "bench_photos")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "wb") as f:
        f.write(data)


def _pick(b, name):
    """Image > Open asked, and `name` handed over as the photo picker's answer; that answer."""
    photos._invoke(b, "image.open")
    picker.wait_selector(b, "open file")
    answer = picker.files(b, "photo:bench_photos/" + name)
    assert answer.startswith("photo taken"), answer
    photos._gone(b)
    return answer


def _upright(b, name, data):
    start = os.path.splitext(name)[0]
    b.reset()
    _forget(b, start)
    _hand_over(b, name, data)
    try:
        _pick(b, name)
        b.wait_until(lambda: b.py("result = len([i for i in bpy.data.images "
                                  "if i.name.startswith(%r)])" % start), timeout=10.0,
                     what="the picture opened")
        size, top, bottom = b.py(TOP_BOTTOM % start)
        assert size == [8, 16], "not upright: %r (%r)" % (size, _photos(b, start))
        assert top[0] > 0.7 and top[2] < 0.3, "the top is not the red half: %r" % (top,)
        assert bottom[2] > 0.7 and bottom[0] < 0.3, "the bottom is not the blue half: %r" % (bottom,)
    finally:
        if not picker.files(b, "read").startswith("none"):
            picker.files(b, "cancel")
        _forget(b, start)


def test_a_heic_with_a_rotation_tag_comes_in_upright(b):
    _upright(b, "IMG_0606.HEIC", base64.b64decode(ROT_HEIC))


def test_a_jpeg_with_a_rotation_tag_comes_in_upright(b):
    _upright(b, "IMG_0707.JPG", base64.b64decode(ROT_JPG))


def _twice(b, name, data, other):
    start = os.path.splitext(name)[0]
    b.reset()
    _forget(b, start)
    _hand_over(b, name, data)
    try:
        first = _pick(b, name)
        once = _photos(b, start)
        assert len(once) == 1, once
        second = _pick(b, name)
        assert _photos(b, start) == once, "picked twice: %r" % (_photos(b, start),)
        assert second == first, (first, second)
        # Another picture under the same name is another file: by content, not by name.
        _hand_over(b, name, other)
        _pick(b, name)
        assert len(_photos(b, start)) == 2, _photos(b, start)
    finally:
        if not picker.files(b, "read").startswith("none"):
            picker.files(b, "cancel")
        _forget(b, start)


def test_the_same_picture_picked_twice_gives_one_file(b):
    """A picture Blender reads as it is (copied in)."""
    b.py("import os\n_d = os.path.expanduser('~/Documents/bench_twice')\n"
         "os.makedirs(_d, exist_ok=True)\n"
         "for _n, _c in (('a.png', (1, 0, 0, 1)), ('b.png', (0, 1, 0, 1))):\n"
         "    _i = bpy.data.images.new('twice_src', 4, 2)\n"
         "    _i.generated_color = _c\n"
         "    _i.filepath_raw = os.path.join(_d, _n); _i.file_format = 'PNG'; _i.save()\n"
         "    bpy.data.images.remove(_i)\nresult = 0")
    folder = os.path.join(b.docs, "bench_twice")
    try:
        a = open(os.path.join(folder, "a.png"), "rb").read()
        other = open(os.path.join(folder, "b.png"), "rb").read()
        assert a != other
        _twice(b, "IMG_0808.png", a, other)
    finally:
        import shutil
        shutil.rmtree(folder, ignore_errors=True)


def test_the_same_heic_picked_twice_gives_one_converted_file(b):
    """A picture that is converted on the way in."""
    _twice(b, "IMG_0909.HEIC", base64.b64decode(ROT_HEIC), base64.b64decode(photos.HEIC))
