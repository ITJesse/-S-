# SPDX-FileCopyrightText: 2026 -=S=-
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""What the Grease Pencil speed tests share (the gp rebuild, 12-10): the scoreboard's measured
strokes, and the identity helpers every speed path is proven with.

- `measured_stroke(b, points, ms)`: one Pencil stroke inside `_sharit_frame.gp_measure`, its
  scoreboard (M1-M7, every stage's timer) as a dict.
- `fixed_path(b)`: the scoreboard's stroke, a zigzag of about 1,200 points across the canvas.
- `dump(b)`: every attribute of every stroke of every drawing of the active object, bit for bit
  (each attribute's raw bytes and their SHA-256), and `compare(a, b)`: what differs.
- `replay(b, samples)`: the same Pencil samples again (a touch script, the same every time).
- `settled_same(b, tag)`: the screen, settled, is the same picture twice (and the pictures).

Attributes the paint tool fills from the clock or a random seed differ between two strokes of the
same samples in Blender itself (`paint.cc`: `delta_time` and `init_time` from
`BLI_time_now_seconds`, the randomize options from `RandomNumberGenerator::from_random_seed`):
`compare` leaves out `CLOCK_ATTRIBUTES` unless asked (`compare(a, c, clock_skip(b))` compares
them too while gp-stroke's `gp_test_fixed_clock` switch fixes the seed and the clock), and without
it a brush with randomize on must be compared within one stroke, not across two."""

import json
import math
import os
import time

# Filled from the clock, different in every stroke (Blender's own paint tool).
CLOCK_ATTRIBUTES = ("delta_time", "init_time")

SCOREBOARD = os.path.expanduser("~/Developer/sharit_parallel/notes/gp-scoreboard")

MEASURE_ON = "import _sharit_frame\n_sharit_frame.gp_measure(True)\nresult = None\n"
MEASURE_OFF = "import _sharit_frame\nresult = _sharit_frame.gp_measure(False)\n"


def pencil_samples(points, ms, pressure=0.7, step=4):
    """A touch script's Apple Pencil samples along `points` at an even speed over `ms`, one every
    `step` ms (240 Hz, as the Pencil's coalesced samples), then a lift."""
    lengths = [math.dist(points[i], points[i + 1]) for i in range(len(points) - 1)]
    total = sum(lengths) or 1.0
    out = [(0, 1, "b", points[0][0], points[0][1], pressure)]
    n = max(2, int(ms / step))
    seg, seg_start = 0, 0.0
    for i in range(1, n + 1):
        d = total * i / n
        while seg < len(lengths) - 1 and d > seg_start + lengths[seg]:
            seg_start += lengths[seg]
            seg += 1
        t = (d - seg_start) / (lengths[seg] or 1.0)
        p0, p1 = points[seg], points[seg + 1]
        out.append((int(round(ms * i / n)), 1, "m", p0[0] + (p1[0] - p0[0]) * t,
                    p0[1] + (p1[1] - p0[1]) * t, pressure))
    out.append((ms + 60, 1, "e", points[-1][0], points[-1][1], 0.0))
    return out


def path_length(points):
    return sum(math.dist(points[i], points[i + 1]) for i in range(len(points) - 1))


def fixed_path(b, length=1200.0):
    """The scoreboard's stroke: a zigzag over the middle of the largest 3D view, about `length`
    points long (as long as the view allows)."""
    def zig(height):
        return [b.view3d_point(0.25 + 0.5 * k / 4.0, 0.5 + (height if k % 2 else -height))
                for k in range(5)]
    lo, hi = 0.02, 0.3
    for _ in range(20):
        mid = (lo + hi) / 2.0
        if path_length(zig(mid)) < length:
            lo = mid
        else:
            hi = mid
    return zig((lo + hi) / 2.0)


def touch_refreshes(b, timeout=2.0):
    """The touch layout's refreshes so far (`touch_puck_request` "refreshes", from
    interface-1210-refresh-holds-for-strokes): (count, ms), or None in a build without it."""
    import re
    tag = "gpm%d" % int(time.time() * 1000)
    out = os.path.join(b.docs, "run", "touch_puck.txt")
    b._write(os.path.join(b.docs, "touch_puck_request"), "%s|refreshes" % tag)
    end = time.time() + timeout
    while time.time() < end:
        try:
            with open(out) as f:
                text = f.read()
        except OSError:
            text = ""
        if tag in text:
            count = re.search(r"count=(\d+)", text)
            total = re.search(r"ms=([0-9.]+)", text)
            if count and total:
                return int(count.group(1)), float(total.group(1))
            return None
        time.sleep(0.05)
    return None


def measured_stroke(b, points, ms, pressure=0.7, step=16, settle=0.8):
    """One Pencil stroke along `points` over `ms`, measured: the scoreboard's dict
    (`_sharit_frame.gp_measure`), with the stroke's length in points.

    A sample every 16 ms: the bench's touch injector delivers about one touch a frame, and at
    4 ms (the Pencil's 240 Hz) it fell seconds behind (12-10: sample->delivery p50 0.8-2.9 s),
    which every sample-based number then carried. The Pencil's own rate is the iPad method's."""
    samples = pencil_samples(points, ms, pressure, step)
    refreshes_before = touch_refreshes(b)
    b.py(MEASURE_ON)
    try:
        b.touch(samples, timeout=ms / 1000.0 * 3 + 20.0)
        time.sleep(settle)
    finally:
        result = b.py(MEASURE_OFF)
    refreshes_after = touch_refreshes(b) if refreshes_before else None
    if refreshes_before and refreshes_after:
        # The touch layout's refreshes over the stroke (and its settle): 0 once they hold.
        result["touch_refreshes"] = refreshes_after[0] - refreshes_before[0]
        result["touch_refresh_ms"] = round(refreshes_after[1] - refreshes_before[1], 2)
    result["path_pt"] = round(path_length(points), 1)
    result["ms"] = ms
    result["touch_samples"] = len(samples)
    return result


def replay(b, samples, settle=0.6):
    """The same Pencil samples again (a touch script from `pencil_samples`)."""
    b.touch(samples, timeout=max(s[0] for s in samples) / 1000.0 * 3 + 20.0)
    time.sleep(settle)


# Every attribute of every stroke of every drawing of the active object: per drawing (layer,
# frame), the curve and point counts and each attribute's domain, type, length, bytes (hex)
# and SHA-256. Bytes come from `foreach_get` into arrays of the attribute's own C type, so a
# float is its 32 bits.
DUMP = r'''
import array, hashlib
_o = bpy.context.object
_codes = {"FLOAT": ("f", "value", 1), "INT": ("i", "value", 1), "INT8": ("i", "value", 1),
          "BOOLEAN": ("b", "value", 1), "FLOAT_VECTOR": ("f", "vector", 3),
          "FLOAT_COLOR": ("f", "color", 4), "BYTE_COLOR": ("f", "color", 4),
          "FLOAT2": ("f", "vector", 2), "INT32_2D": ("i", "value", 2),
          "QUATERNION": ("f", "value", 4), "FLOAT4X4": ("f", "value", 16),
          "STRING": (None, None, 0)}
_out = {}
for _li, _layer in enumerate(_o.data.layers):
    for _frame in _layer.frames:
        _d = _frame.drawing
        _key = "%d:%s:%d" % (_li, _layer.name, _frame.frame_number)
        _attrs = {}
        for _a in _d.attributes:
            _code, _prop, _width = _codes.get(_a.data_type, (None, None, 0))
            if _code is None:
                _attrs[_a.name] = [_a.domain, _a.data_type, len(_a.data), "", "unread"]
                continue
            _buf = array.array(_code, [0]) * (len(_a.data) * _width)
            if _a.data_type == "BOOLEAN":
                _buf = [False] * len(_a.data)
                _a.data.foreach_get("value", _buf)
                _raw = bytes(int(v) for v in _buf)
            else:
                _a.data.foreach_get(_prop, _buf)
                _raw = _buf.tobytes()
            _attrs[_a.name] = [_a.domain, _a.data_type, len(_a.data), _raw.hex() if %(raw)s else "",
                               hashlib.sha256(_raw).hexdigest()]
        _out[_key] = {"curves": len(_d.strokes), "points": sum(len(s.points) for s in _d.strokes),
                      "attributes": _attrs}
result = _out
'''


def dump(b, raw=False):
    """Every attribute of every stroke of the active object's drawings (`DUMP`)."""
    return b.py(DUMP % {"raw": "True" if raw else "False"}, timeout=120.0)


def clock_skip(b):
    """The attributes `compare` leaves out: none while gp-stroke's test switch
    `gp_test_fixed_clock` is on (a fixed seed, the clock from the replayed events), else
    `CLOCK_ATTRIBUTES`."""
    on = b.py("import _sharit_frame\nresult = _sharit_frame.gp_switch('gp_test_fixed_clock')\n")
    return () if on else CLOCK_ATTRIBUTES


def compare(a, c, skip=CLOCK_ATTRIBUTES):
    """What differs between two dumps: a list of lines (empty: bit for bit the same, but for the
    attributes in `skip`)."""
    out = []
    for key in sorted(set(a) | set(c)):
        if key not in a or key not in c:
            out.append("%s: only in %s" % (key, "the first" if key in a else "the second"))
            continue
        da, dc = a[key], c[key]
        for what in ("curves", "points"):
            if da[what] != dc[what]:
                out.append("%s: %s %d != %d" % (key, what, da[what], dc[what]))
        names = set(da["attributes"]) | set(dc["attributes"])
        for name in sorted(names):
            if name in skip:
                continue
            x, y = da["attributes"].get(name), dc["attributes"].get(name)
            if x is None or y is None:
                out.append("%s: attribute %r only in %s" % (key, name, "the first" if y is None else "the second"))
            elif x[:3] != y[:3] or x[4] != y[4]:
                out.append("%s: attribute %r differs (%r vs %r)" % (key, name, x[:3], y[:3]))
    return out


REDRAW = ("for _a in bpy.context.window.screen.areas:\n"
          "    _a.tag_redraw()\n")


def settle(b, frames=3):
    for _ in range(frames):
        b.py(REDRAW)
        time.sleep(0.25)


def differ(p, q, tol=0):
    """How many pixels differ by more than `tol` (of 255) in any channel between two pictures
    (`b.picture`), the whole screen."""
    w, h, rows_p, bpp, bpc = p
    assert (w, h, bpp, bpc) == (q[0], q[1], q[3], q[4]), "the pictures' sizes differ"
    n = 0
    for y in range(h):
        a, c = rows_p[y], q[2][y]
        if a == c:
            continue
        for x in range(0, w * bpp, bpp):
            if any(abs(a[x + k * bpc] - c[x + k * bpc]) > tol for k in range(3)):
                n += 1
    return n


def settled_picture(b, tag):
    """The screen once it has settled (a few redraws, nothing moving)."""
    settle(b)
    return b.picture(tag)


def settled_same(b, tag, other=None):
    """Settled frames equal to the pixel: the screen now against `other` (a picture), or against
    itself a moment later. Returns (differing pixels, the picture)."""
    p = settled_picture(b, tag)
    q = other if other is not None else settled_picture(b, tag + "_again")
    return differ(p, q), p


def write_scoreboard(label, case, record):
    """Adds `record` under `case` to `notes/gp-scoreboard/<label>.json`."""
    os.makedirs(SCOREBOARD, exist_ok=True)
    path = os.path.join(SCOREBOARD, label + ".json")
    data = {}
    if os.path.exists(path):
        with open(path) as f:
            data = json.load(f)
    data.setdefault("cases", {})[case] = record
    data["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, path)
    return path


QUIET = os.path.expanduser("~/Developer/sharit_bench/quiet.sh")


class quiet_hold:
    """A quiet ticket taken from inside a bench run (gp master, 12-11): the run waits in the bench's
    queue holding nothing, and builds pause only while it is at the bench.

    Starts `quiet.sh -t <minutes>` with a command that touches `<dir>/go` and then waits while
    `<dir>/hold` exists and this process lives; waits for `go` at most `minutes` (else raises
    "load_high", after giving quiet.sh up). On leaving (any way out, failures included) `hold` goes,
    so quiet.sh ends and gives its ticket back; a killed test's quiet.sh ends too (the pid check).
    `waited` is the seconds spent waiting for `go`."""

    def __init__(self, minutes=10):
        self.minutes = minutes
        self.waited = 0.0

    def __enter__(self):
        import subprocess
        import tempfile
        self.dir = tempfile.mkdtemp(prefix="gp-quiet-")
        self.go = os.path.join(self.dir, "go")
        self.hold = os.path.join(self.dir, "hold")
        open(self.hold, "w").close()
        inner = "touch %s; while [[ -e %s ]] && kill -0 %d 2>/dev/null; do sleep 1; done" % (
            self.go, self.hold, os.getpid())
        self.proc = subprocess.Popen(["zsh", QUIET, "-t", str(self.minutes), "zsh", "-c", inner])
        start = time.monotonic()
        while not os.path.exists(self.go):
            if self.proc.poll() is not None or time.monotonic() - start > self.minutes * 60 + 30:
                self._release()
                raise AssertionError("load_high: no quiet turn within %d min (load %.1f)" % (
                    self.minutes, os.getloadavg()[0]))
            time.sleep(1.0)
        self.waited = round(time.monotonic() - start, 1)
        print("gp-scoreboard: quiet after %.0f s (load %.1f)" % (self.waited, os.getloadavg()[0]))
        return self

    def _release(self):
        import shutil
        try:
            os.remove(self.hold)
        except OSError:
            pass
        try:
            self.proc.wait(timeout=30)
        except Exception:
            self.proc.terminate()
        shutil.rmtree(self.dir, ignore_errors=True)

    def __exit__(self, *exc):
        self._release()
        return False
