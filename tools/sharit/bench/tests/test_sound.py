# SPDX-FileCopyrightText: 2026 SHARiT
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Sound in -=S=- (plan decision 36, notes/master-audio-plan-1205.md).

Written from Blender's manual, Preferences > System > Sound > Audio Device
(`editors/preferences/system.rst`: "CoreAudio: on macOS, CoreAudio is the native audio API. This
is the default setting ... and should be preferred"; "None: no audio playback support"), and from
Audaspace's CoreAudio device (`extern/audaspace/plugins/coreaudio`), which on iPadOS plays through
the RemoteIO output unit in an AVAudioSession.

The tests read Blender's state; they never listen. Anything they play has its volume at 0.
"""

import array
import math
import os
import subprocess
import time
import wave

import test_usd as usd
import workspace_steps as steps

# Keeps the test's playback handle alive between calls (each `b.py` runs in a fresh namespace).
_KEEP = "bpy.app.driver_namespace"


def test_sound_is_built_and_coreaudio_is_the_device(b):
    """Audaspace is in the build and the iPad's own audio API is the one Blender opens."""
    built = b.py(
        "o = bpy.app.build_options\n"
        "result = [o.audaspace, o.coreaudio]"
    )
    assert built == [True, True], built
    # The list is made while Blender runs (rna_userdef_audio_device_itemf), so it is read from
    # the error that names the valid values.
    names = b.py(
        "p = bpy.context.preferences.system\n"
        "try:\n"
        "    p.audio_device = '_no_such_device_'\n"
        "    items = 'set'\n"
        "except TypeError as e:\n"
        "    items = str(e)\n"
        "result = [p.audio_device, items]"
    )
    device, items = names
    assert "'CoreAudio'" in items, items
    # The highest-priority device comes first and is Blender's default (the manual: "This is
    # the default setting ... and should be preferred").
    assert device == "CoreAudio", names


def test_the_coreaudio_device_plays(b):
    """Blender's sound device (CoreAudio, not the silent "None" device) plays a sound: the
    output unit takes the mixed samples, so the handle's position runs on past what the
    device's own buffer could hold, and its status stays "playing"."""
    device = b.py("result = bpy.context.preferences.system.audio_device")
    assert device == "CoreAudio", device
    b.py(
        "import aud\n"
        "d = aud.Device()\n"
        "s = aud.Sound.sine(440.0, d.rate).limit(0.0, 3.0)\n"
        "h = d.play(s)\n"
        "h.volume = 0.0\n"
        f"{_KEEP}['_sharit_sound_test'] = h\n"
        "result = None"
    )
    try:
        position = f"result = {_KEEP}['_sharit_sound_test'].position"
        # Audaspace mixes ahead into a ring buffer of two buffers (about 0.05 s at 48 kHz); the
        # position only runs past that when the output unit really reads the samples.
        b.wait_until(lambda: b.py(position) > 0.5, timeout=10.0,
                     what="the handle's position running past 0.5 s")
        status = b.py(
            "import aud\n"
            f"result = {_KEEP}['_sharit_sound_test'].status == aud.STATUS_PLAYING"
        )
        assert status, "the handle stopped before its end"
        rate = b.py("import aud\nresult = aud.Device().rate")
        assert rate > 0, rate
    finally:
        b.py(
            f"h = {_KEEP}.pop('_sharit_sound_test', None)\n"
            "if h is not None:\n"
            "    h.stop()\n"
            "result = None"
        )


# --- A2: playback with a sound strip ------------------------------------------------------------
#
# From the manual, Timeline > Playback (`animation/animation_editors.rst`): "Sync to Audio: drop
# frames if playback becomes too slow to remain synced with audio". With it Blender takes each
# frame from the sound device's synchronizer (`BKE_sound_sync_scene` in `sound.cc`, used by
# `screen_animation_step` in `screen_ops.cc`), which on the iPad is the CoreAudio device's clock.

FRAME = "result = bpy.context.scene.frame_current"
PLAYING = "result = bool(bpy.context.screen.is_animation_playing)"


def _sound_strip_scene(b, seconds=6.0, volume=0.0):
    """A sound strip from frame 1 in the scene's Sequencer (a sine written with Audaspace), the
    scene's volume at `volume` (0 unless nothing plays), and a handler that notes (host time,
    frame, the scene's playback handle) at every frame change."""
    b.py(
        "import aud, os, time\n"
        "path = os.path.join(bpy.app.tempdir, 'sharit_tone.wav')\n"
        f"aud.Sound.sine(440.0, 48000).limit(0.0, {seconds}).write(path, rate=48000, channels=1,"
        " format=aud.FORMAT_S16, container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)\n"
        "s = bpy.context.scene\n"
        f"s.audio_volume = {volume}\n"
        "se = s.sequence_editor_create()\n"
        "se.strips.new_sound('tone', path, 1, 1)\n"
        "s.frame_set(1)\n"
        "notes = []\n"
        "import _sharit_frame\n"
        "def _note(scene, depsgraph=None):\n"
        "    note = [time.monotonic(), scene.frame_current, None]\n"
        "    notes.append(note)\n"
        "    if depsgraph is None:\n"
        "        return\n"
        "    pointer = depsgraph.scene_eval.as_pointer()\n"
        "    fps = scene.render.fps / scene.render.fps_base\n"
        "    # The scene's sound a moment later, once Blender has sought (and scrubbed) it: how far\n"
        "    # its handle is past the frame's time (a bit that played leaves it a frame on).\n"
        "    def _later():\n"
        "        state = _sharit_frame.sound(pointer, 0.0)\n"
        "        note[2] = state['position'] - note[1] / fps if state['playback'] != 'none' else None\n"
        "    bpy.app.timers.register(_later, first_interval=0.01)\n"
        f"{_KEEP}['_sharit_frame_notes'] = notes\n"
        "bpy.app.handlers.frame_change_post.append(_note)\n"
        f"{_KEEP}['_sharit_frame_note'] = _note\n"
        "result = None"
    )


def _drop_notes(b):
    b.py(
        f"h = {_KEEP}.pop('_sharit_frame_note', None)\n"
        "if h in bpy.app.handlers.frame_change_post:\n"
        "    bpy.app.handlers.frame_change_post.remove(h)\n"
        f"{_KEEP}.pop('_sharit_frame_notes', None)\n"
        "result = None"
    )


def _press(b, label):
    """Taps the transport button named exactly `label` ("Play", not "Play Reverse")."""
    transport = b.wait_for(ident="header:transport")
    b.tap(b.one(text=label, inside=transport))


def _open_timeline(b):
    steps.switch_workspace(b, "Layout")
    if not b.find(ident="drawer.bar"):
        b.tap(b.one(text="Drawer", cls="SKToggleButton"))
    b.wait_for(ident="drawer.bar")


def test_sync_to_audio_plays_at_the_scene_rate_from_where_it_starts(b):
    """With "Sync to Audio" and a sound strip, Play runs the frames at the scene's rate, taken
    from the CoreAudio device's clock, from the frame it was started at (the clock is sought
    there) and stops where the stop leaves it."""
    _sound_strip_scene(b)
    try:
        b.py("s = bpy.context.scene\n"
             "s.sync_mode = 'AUDIO_SYNC'\n"
             "s.frame_set(40)\n"
             f"{_KEEP}['_sharit_frame_notes'].clear()\n"
             "result = None")
        _open_timeline(b)
        _press(b, "Play")
        b.wait_until(lambda: b.py(PLAYING), what="playback running")
        b.wait_until(lambda: b.py(FRAME) >= 40 + 48, timeout=15.0, what="two seconds of frames")
        # The button under the finger now stops the playback (Blender's play button toggles).
        transport = b.one(ident="header:transport")
        _press(b, "Pause" if b.find(text="Pause", inside=transport) else "Play")
        b.wait_until(lambda: not b.py(PLAYING), what="playback stopped")
        notes = b.py(f"result = list({_KEEP}['_sharit_frame_notes'])")
        fps = b.py("r = bpy.context.scene.render\nresult = r.fps / r.fps_base")
    finally:
        _drop_notes(b)
    playing = [n for n in notes if n[1] >= 40]
    assert len(playing) >= 10, notes
    first_t, first_f = playing[0][:2]
    # Started where the playhead was: the synchronizer was sought to frame 40.
    assert 40 <= first_f <= 44, playing[:5]
    # Never backwards while playing.
    frames = [n[1] for n in playing]
    assert all(b2 >= a2 for a2, b2 in zip(frames, frames[1:])), frames
    # The frames follow the clock at the scene's rate (frames may drop, never drift): the rate
    # over the whole run within 10 %.
    last_t, last_f = playing[-1][:2]
    rate = (last_f - first_f) / (last_t - first_t)
    assert abs(rate - fps) < fps * 0.10, (rate, fps, playing[:3], playing[-3:])


# --- A2: what the scene plays, read from Blender's own state -------------------------------------
#
# `_sharit_frame.sound` reports the evaluated scene's playback handle (Blender's
# `SceneAudioRuntime`) and the peak of the scene's own mix over a moment from the current frame:
# Audaspace's sequence read by a reader of its own, as Render > Render Audio does, with the
# scene's volume and mute and each strip's volume, pan and mute. Nothing is played or listened to.

SOUND = ("import _sharit_frame\n"
         "result = _sharit_frame.sound("
         "bpy.context.evaluated_depsgraph_get().scene_eval.as_pointer(), %r)")


def _sound(b, seconds=0.0):
    return b.py(SOUND % float(seconds))


def _peak(b):
    """The scene's mix at the current frame: the peak of each channel over 0.2 s."""
    return _sound(b, 0.2)["peak"]


def test_the_strip_plays_while_the_timeline_plays(b):
    """The manual (Sequencer > Sound strips): sound strips are "mixed together during playback".
    Play tapped: the scene's sound plays on Blender's device, at the playhead's time; stop
    tapped: it stops."""
    _sound_strip_scene(b)
    try:
        b.py("bpy.context.scene.frame_set(20)\nresult = None")
        _open_timeline(b)
        _press(b, "Play")
        b.wait_until(lambda: b.py(PLAYING), what="playback running")
        b.wait_until(lambda: b.py(FRAME) >= 50, timeout=10.0, what="a second of frames")
        state = _sound(b)
        frame, fps = b.py("s = bpy.context.scene\nresult = [s.frame_current, s.render.fps / s.render.fps_base]")
        transport = b.one(ident="header:transport")
        _press(b, "Pause" if b.find(text="Pause", inside=transport) else "Play")
        b.wait_until(lambda: not b.py(PLAYING), what="playback stopped")
        after = _sound(b)
        device = b.py("result = bpy.context.preferences.system.audio_device")
    finally:
        _drop_notes(b)
    assert device == "CoreAudio", device
    assert state["device_open"] and state["playback"] == "playing", state
    # The sound is where the picture is (Blender's frame time is frame / fps).
    assert abs(state["position"] - frame / fps) < 0.25, (state, frame, fps)
    assert after["playback"] != "playing", after


def _playback_popover(b):
    """The Timeline's Playback popover (manual: Timeline > Playback), opened by touch."""
    _open_timeline(b)
    b.tap(b.one(text="Playback", cls="SKButton", inside=b.one(ident="drawer.bar")))
    return b.wait_for(cls="SKPopoverContainer")


def test_play_audio_off_mutes_all_sound(b):
    """The manual, Timeline > Playback: "Audio -- Play Audio: uncheck to mute all sound". The
    switch in the popover, by touch: the scene's mix is silent, and sounds again when it is
    switched back on."""
    _sound_strip_scene(b, volume=1.0)
    try:
        b.py("bpy.context.scene.frame_set(30)\nresult = None")
        before = _peak(b)
        assert before and min(before) > 0.5, before
        pop = _playback_popover(b)
        b.tap(b.one(text="Play Audio", cls="SKSwitch", inside=pop))
        b.wait_until(lambda: max(_peak(b)) == 0.0, what="the scene's mix silent (%r)" % _peak(b))
        b.tap(b.one(text="Play Audio", cls="SKSwitch", inside=b.wait_for(cls="SKPopoverContainer")))
        b.wait_until(lambda: min(_peak(b)) > 0.5, what="the scene's mix back (%r)" % _peak(b))
    finally:
        _drop_notes(b)


def test_scrubbing_plays_bits_of_sound_in_one_audio_session(b):
    """The manual, Timeline > Playback: "Audio -- Scrubbing: play bits of the sound in the
    animation ... while you drag the Playhead around". Switched on by touch, a drag along the
    frame strip plays the scene's sound at the frames passed. Each bit starts the output again:
    the iPad's audio session stays active across them (activating it is a call to the system's
    audio server, on the main thread), so a whole drag activates it at most once."""
    _sound_strip_scene(b)
    try:
        b.py("bpy.context.scene.frame_set(1)\nresult = None")
        pop = _playback_popover(b)
        b.tap(b.one(text="Scrubbing", cls="SKSwitch", inside=pop))
        b.wait_until(lambda: b.py("result = bpy.context.scene.use_audio_scrub"), what="Scrubbing on")
        # A tap outside closes the popover (in the 3D View, right of the popover and the cube).
        b.tap(b.view3d_point(0.85, 0.85))
        b.wait_gone(cls="SKPopoverContainer")
        b.py(f"{_KEEP}['_sharit_frame_notes'].clear()\nresult = None")
        activations = _sound(b)["session_activations"]
        x, y, w, h = b.one(cls="SHFrameStripView").visible
        cy = y + h / 2.0
        # Slowly, a frame about every quarter second: each bit has ended (and the output
        # stopped) before the next.
        b.drag((x + 0.05 * w, cy), (x + 0.05 * w + 12 * w / 250.0, cy), ms=3500)
        time.sleep(0.3)
        notes = b.py(f"result = list({_KEEP}['_sharit_frame_notes'])")
        state = _sound(b)
    finally:
        _drop_notes(b)
    frames = sorted({n[1] for n in notes})
    assert len(frames) >= 8, notes
    assert not b.py(PLAYING)
    # Each frame change played a bit: Blender seeks the scene's handle to the frame and plays
    # it for a frame (its scrub handle pauses it then), so the handle is up to a frame past the
    # frame's time; without a bit it stays at that time.
    fps = b.py("r = bpy.context.scene.render\nresult = r.fps / r.fps_base")
    played = [n for n in notes if n[2] is not None and 0.2 / fps < n[2] < 3.0 / fps]
    assert len(played) >= len(notes) // 2, (fps, notes)
    assert state["device_open"], state
    if state["session_activations"] >= 0:
        assert state["session_activations"] - activations <= 1, (activations, state, len(notes))


def _strip_tab(b):
    """The Properties editor's Strip tab for the scene's sound strip (manual: Sequencer > Strip
    Properties), by touch."""
    b.py("sc = bpy.context.scene\n"
         "for w in bpy.data.workspaces:\n"
         "    w.sequencer_scene = sc\n"
         "s = sc.sequence_editor.strips['tone']\n"
         "sc.sequence_editor.active_strip = s\n"
         "s.select = True\n"
         "bpy.ops.ed.undo_push(message='strip')\n"
         "result = None")
    steps.switch_workspace(b, "Layout")
    if not b.dock_tabs():
        b.tap(b.one(text="Properties", cls="SKToggleButton"))
    b.tap(b.wait_for(text="Strip", cls="SKTabButton"))
    return b.wait_for(text="Volume", cls="SKNumberField")


STRIP = "result = bpy.context.scene.sequence_editor.strips['tone']."


def test_a_strips_volume_pan_and_mute_set_by_touch_change_the_mix(b):
    """The manual, Sequencer > Sound strips: each strip has its own volume, "allowing dialogue,
    music, ambience, and sound effects to be mixed separately"; Strip > Mute: "uncheck to prevent
    the strip from producing output". Volume, Mono with Pan, and Mute, set in the Strip tab by
    touch, change what the scene mixes (a mono sine, centred: 0.707 in each channel)."""
    _sound_strip_scene(b, volume=1.0)
    try:
        b.py("bpy.context.scene.frame_set(30)\nresult = None")
        full = _peak(b)
        assert len(full) == 2 and min(full) > 0.6, full
        field = _strip_tab(b)
        b.type_number(field, "0.5")
        b.wait_until(lambda: b.py(STRIP + "volume") == 0.5, what="Volume 0.5")
        b.wait_until(lambda: abs(max(_peak(b)) - max(full) * 0.5) < 0.05,
                     what="the mix at half (%r, full %r)" % (_peak(b), full))
        b.type_number(b.one(text="Volume", cls="SKNumberField"), "1")
        b.tap(b.one(text="Mono", cls="SKSwitch"))
        b.wait_until(lambda: b.py("result = bpy.context.scene.sequence_editor.strips['tone'].sound.use_mono"),
                     what="Mono on")
        b.type_number(b.one(text="Pan", cls="SKNumberField"), "-1")
        b.wait_until(lambda: b.py(STRIP + "pan") == -1.0, what="Pan -1")
        b.wait_until(lambda: _peak(b)[0] > 0.5 and _peak(b)[1] < 0.05,
                     what="the mix on the left only (%r)" % _peak(b))
        # The Mute toggle is the row's button beside "Keyframe Mute".
        row = [r for r in b.find(cls="SKPropertyRow") if b.find(text="Keyframe Mute", inside=r)][0]
        b.tap(b.one(cls="SKToggleButton", inside=row))
        b.wait_until(lambda: b.py(STRIP + "mute") is True, what="the strip muted")
        b.wait_until(lambda: max(_peak(b)) == 0.0, what="the mix silent (%r)" % _peak(b))
    finally:
        _drop_notes(b)



# --- A3: Render Audio, Speaker objects, waveforms ------------------------------------------------

def _read_wav(path):
    """(samples a second, channels, the samples as floats -1..1, interleaved) of a 16-bit WAV."""
    with wave.open(path) as w:
        assert w.getsampwidth() == 2, w.getsampwidth()
        frames = array.array("h", w.readframes(w.getnframes()))
        return w.getframerate(), w.getnchannels(), [v / 32768.0 for v in frames]


def _audio_dir(b):
    path = os.path.join(b.docs, "audio_bench")
    os.makedirs(path, exist_ok=True)
    return path


def _write_tone(path, seconds, rate=48000):
    """A 440 Hz sine, full scale, mono, as a 16-bit WAV (written on the Mac, in the app's
    Documents)."""
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(array.array("h", (int(32767 * math.sin(2 * math.pi * 440 * i / rate))
                                        for i in range(int(seconds * rate)))).tobytes())


def test_render_audio_by_touch_writes_the_scenes_mix(b):
    """The manual, Render > Render Audio (`render/output/audio/introduction.rst`): "Audio can be
    rendered from the Topbar's Render menu" (`sound.mixdown`, FLAC by default). Done by touch
    through the Save sheet: the file is as long as the scene's frame range, has the strip's
    sound where the strip is and silence after it (read back on the Mac)."""
    usd._selector_closed(b)
    out = os.path.join(_audio_dir(b), "touch_mix.flac")
    if os.path.exists(out):
        os.remove(out)
    _sound_strip_scene(b, seconds=4.0, volume=1.0)
    _drop_notes(b)
    b.py("s = bpy.context.scene\ns.frame_start = 1\ns.frame_end = 120\nresult = None")
    fps = b.py("s = bpy.context.scene\nresult = s.render.fps / s.render.fps_base")
    steps.switch_workspace(b, "Layout")
    menu = usd._menu_rows(b, "Render")
    row = [r for r in menu if r.text == "Render Audio..."]
    assert row, [r.text for r in menu]
    b.tap(row[0])
    usd.picker.wait_selector(b, "save")
    assert usd.picker.files(b, "name:touch_mix.flac") == "name set"
    assert usd.picker.files(b, "folder:audio_bench") == "folder set"
    b.tap(usd._sheet_button(b, "Save"))
    # (A job in the background; the file is complete when its size stops changing.)
    b.wait_until(lambda: os.path.exists(out) and os.path.getsize(out) > 1000, timeout=20.0,
                 what="the FLAC written")
    sizes = []
    b.wait_until(lambda: sizes.append(os.path.getsize(out)) or sizes[-2:] == [sizes[-1]] * 2,
                 timeout=20.0, what="the FLAC complete")
    wav = os.path.join(_audio_dir(b), "touch_mix_read.wav")
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16", out, wav], check=True, timeout=60)
    rate, channels, samples = _read_wav(wav)
    seconds = len(samples) / channels / rate
    assert abs(seconds - 120 / fps) < 1.0 / fps, (seconds, 120 / fps)

    def peak(a, z):
        return max(abs(v) for v in samples[int(a * rate) * channels:int(z * rate) * channels])
    # (A mono sine, centred in the stereo mix: 0.707 a channel.)
    assert peak(0.1, 3.9) > 0.6, peak(0.1, 3.9)
    assert peak(4.1, 120 / fps) < 0.01, peak(4.1, 120 / fps)


def test_a_speaker_added_and_given_a_sound_by_touch_plays_in_the_scene(b):
    """The manual, Speaker Objects (`render/output/audio/speaker.rst`): a speaker plays its sound
    in the 3D scene, from the frame its NLA sound strip starts ("newly added speaker objects
    automatically receive a sound strip at the current frame"); Data > Sound > Open loads the
    file; Distance: "the loudness decreases as the listener moves away"; Mute "disables the
    speaker's audio output". Added (Add > Speaker), given its sound (the Open button and the
    picker) and muted by touch; the scene's mix is read at the camera, the listener."""
    usd._selector_closed(b)
    _write_tone(os.path.join(_audio_dir(b), "speaker_tone.wav"), 4.0)
    b.py("s = bpy.context.scene\n"
         "for o in list(bpy.data.objects):\n"
         "    bpy.data.objects.remove(o)\n"
         "cam = bpy.data.objects.new('Listener', bpy.data.cameras.new('Listener'))\n"
         "s.collection.objects.link(cam)\n"
         "s.camera = cam\n"  # (at the origin, looking down -Z)
         "s.cursor.location = (0.0, 0.0, -2.0)\n"
         "s.audio_volume = 1.0\n"
         "s.frame_set(1)\n"
         "bpy.ops.ed.undo_push(message='listener')\n"
         "result = None")
    steps.switch_workspace(b, "Layout")
    b.tap(b.one(text="View, Select, Add, Object", cls="SKButton"))
    b.tap(b.wait_at_rest(text="Add", cls=steps.MENU_ROW))
    b.tap(b.wait_at_rest(text="Speaker", cls=steps.MENU_ROW))
    SPEAKER = "o = bpy.context.scene.objects.get('Speaker')\n"
    b.wait_until(lambda: b.py(SPEAKER + "result = o and o.type"), what="a speaker added")
    nla = b.py(SPEAKER + "result = [[st.type, st.frame_start] for t in o.animation_data.nla_tracks"
               " for st in t.strips] + [list(o.location)]")
    assert nla == [["SOUND", 1.0], [0.0, 0.0, -2.0]], nla
    if not b.dock_tabs():
        b.tap(b.one(text="Properties", cls="SKToggleButton"))
    b.tap(b.wait_for(text="Data", cls="SKTabButton"))
    field = b.wait_for(text="Sound", cls="SKSearchField")
    x, y, w, h = field.frame
    b.tap([v for v in b.find(text="Open", cls="SKButton") if abs(v.frame[1] - y) < 2][0])
    usd.picker.wait_selector(b, "open file")
    assert usd.picker.files(b, "pick:audio_bench/speaker_tone.wav").startswith("picked")
    b.wait_until(lambda: b.py(SPEAKER + "result = o.data.sound and o.data.sound.name")
                 == "speaker_tone.wav", what="the speaker's sound")
    b.py("bpy.context.scene.frame_set(24)\nresult = None")
    near = _peak(b)
    assert len(near) == 2 and max(near) > 0.2, near
    b.py(SPEAKER + "o.location = (0.0, 0.0, -40.0)\nbpy.context.scene.frame_set(24)\nresult = None")
    far = _peak(b)
    # (Inverse Clamped, reference 1 m: 1/2 at 2 m, 1/40 at 40 m.)
    assert max(far) < max(near) / 10 and max(far) > 0.0, (far, near)
    b.tap(b.wait_for(text="Mute", cls="SKSwitch"))
    b.wait_until(lambda: b.py(SPEAKER + "result = o.data.muted"), what="the speaker muted")
    b.wait_until(lambda: max(_peak(b)) == 0.0, what="the mix silent (%r)" % _peak(b))


WAVEFORM = ("import _sharit_frame\n"
            "result = _sharit_frame.sound_waveform("
            "bpy.context.scene.sequence_editor.strips['tone'].sound.as_pointer())")


def test_display_waveform_set_by_touch_draws_the_strips_waveform(b):
    """The manual, Sequencer > Sound strips > Waveform: "each strip has an option Display
    Waveform", used when the Overlay is set to the strip's option. Switched on in the Strip tab
    by touch with the Sequencer's timeline shown: Blender reads the waveform (250 values a
    second, computed in the background as the timeline draws it) and it holds the sound."""
    _sound_strip_scene(b, seconds=4.0)
    _drop_notes(b)
    b.py("sc = bpy.context.scene\n"
         "for w in bpy.data.workspaces:\n"
         "    w.sequencer_scene = sc\n"
         "st = sc.sequence_editor.strips['tone']\n"
         "st.show_waveform = False\n"
         "sc.sequence_editor.active_strip = st\n"
         "st.select = True\n"
         "bpy.ops.ed.undo_push(message='strip')\n"
         "result = None")
    # Layout, its drawer's Timeline made the Sequencer's timeline (the Properties editor shows the
    # Strip tab there).
    _open_timeline(b)
    b.py("a = [a for a in bpy.context.screen.areas if a.type == 'DOPESHEET_EDITOR'"
         " and a.ui_type == 'TIMELINE'][0]\n"
         "a.type = 'SEQUENCE_EDITOR'\n"
         "sp = a.spaces.active\n"
         "sp.view_type = 'SEQUENCER'\n"
         "sp.timeline_overlay.waveform_display_type = 'DEFAULT_WAVEFORMS'\n"
         "r = [r for r in a.regions if r.type == 'WINDOW'][0]\n"
         "with bpy.context.temp_override(area=a, region=r):\n"
         "    bpy.ops.sequencer.view_all()\n"
         "result = None")
    time.sleep(1.5)
    assert b.py(WAVEFORM) is None, "a waveform before Display Waveform"
    if not b.dock_tabs():
        b.tap(b.one(text="Properties", cls="SKToggleButton"))
    b.tap(b.wait_for(text="Strip", cls="SKTabButton"))
    b.tap(b.wait_for(text="Display Waveform", cls="SKSwitch"))
    b.wait_until(lambda: b.py("result = bpy.context.scene.sequence_editor.strips['tone']"
                              ".show_waveform"), what="Display Waveform on")
    b.wait_until(lambda: b.py(WAVEFORM) is not None, timeout=15.0, what="the waveform read")
    wave_read = b.py(WAVEFORM)
    assert abs(wave_read["samples"] - 4 * 250) <= 2, wave_read
    assert wave_read["peak"] > 0.9, wave_read


# --- A4: the iPad takes the sound away ------------------------------------------------------------
#
# From Apple's audio session documentation (`AVFAudio/AVAudioSession.h`, iPadOS 27.2 SDK) and the
# master's decisions (12-07): an interruption (a call, Siri, another app's audio) stops the
# timeline where it is, and it plays on when it ends only if it was playing and the system says it
# should resume (`AVAudioSessionInterruptionOptionShouldResume`); "most media playback apps are
# expected to pause playback if the route change reason is ...OldDeviceUnavailable" (headphones
# pulled out); a new device plays on; leaving the app stops the timeline and releases the session
# at once (no background audio); a reset of the audio services opens Blender's device again. The
# bench posts the system's notifications (`_sharit_frame.audio_post`); the app's own observers act.

INTERRUPTION_BEGAN, INTERRUPTION_ENDED, ROUTE_CHANGE, SERVICES_RESET, BACKGROUND, FOREGROUND = range(1, 7)
# AVAudioSessionRouteChangeReason
NEW_DEVICE_AVAILABLE, OLD_DEVICE_UNAVAILABLE = 1, 2


def _post(b, what, value=0):
    b.py("import _sharit_frame\n_sharit_frame.audio_post(%d, %d)\nresult = None" % (what, value))


def _playing_from(b, frame=20):
    """A sound strip (volume 0) and Play tapped in the timeline at `frame`, running."""
    _sound_strip_scene(b)
    b.py("bpy.context.scene.frame_set(%d)\nresult = None" % frame)
    _open_timeline(b)
    _press(b, "Play")
    b.wait_until(lambda: b.py(PLAYING), what="playback running")
    b.wait_until(lambda: _sound(b)["playback"] == "playing", what="the scene's sound playing")
    b.wait_until(lambda: _sound(b)["session_active"], what="the audio session active")


def _stop_if_playing(b):
    if b.py(PLAYING):
        transport = b.one(ident="header:transport")
        _press(b, "Pause" if b.find(text="Pause", inside=transport) else "Play")
        b.wait_until(lambda: not b.py(PLAYING), what="playback stopped")


def _stops_and_stays(b):
    """Playback stops; the frame stays where it stopped (Pause, not Stop's return)."""
    b.wait_until(lambda: not b.py(PLAYING), what="playback stopped")
    frame = b.py(FRAME)
    assert frame > 20, frame
    time.sleep(0.5)
    assert b.py(FRAME) == frame and not b.py(PLAYING), (frame, b.py(FRAME))
    assert _sound(b)["playback"] != "playing", _sound(b)
    # Blender's own pause: the transport shows Play again, not Pause.
    transport = b.one(ident="header:transport")
    assert b.find(text="Play", inside=transport) and not b.find(text="Pause", inside=transport), \
        sorted(v.text for v in b.find(inside=transport) if v.text)
    return frame


def test_an_interruption_stops_playback_and_it_resumes_when_the_system_says(b):
    """A call or Siri interrupts: the timeline stops where it is; the interruption ends with
    "should resume": it plays on from there, and its sound plays again (the session activated
    anew, as the system deactivated it)."""
    try:
        _playing_from(b)
        before = _sound(b)["session_activations"]
        _post(b, INTERRUPTION_BEGAN)
        frame = _stops_and_stays(b)
        _post(b, INTERRUPTION_ENDED, 1)
        b.wait_until(lambda: b.py(PLAYING), what="playback resumed")
        b.wait_until(lambda: b.py(FRAME) > frame + 10, timeout=5.0, what="frames running on")
        b.wait_until(lambda: _sound(b)["playback"] == "playing", what="the sound playing again")
        state = _sound(b)
        assert state["session_active"] and state["session_activations"] == before + 1, (before, state)
    finally:
        _stop_if_playing(b)
        _drop_notes(b)


def test_an_interruption_without_should_resume_leaves_playback_stopped(b):
    """The interruption ends without "should resume" (the system's call, e.g. another app took
    the audio): the timeline stays stopped; Play still plays it."""
    try:
        _playing_from(b)
        _post(b, INTERRUPTION_BEGAN)
        _stops_and_stays(b)
        _post(b, INTERRUPTION_ENDED, 0)
        time.sleep(1.0)
        assert not b.py(PLAYING), "playback resumed without should-resume"
        _press(b, "Play")
        b.wait_until(lambda: b.py(PLAYING), what="Play plays again")
        b.wait_until(lambda: _sound(b)["playback"] == "playing" and _sound(b)["session_active"],
                     what="the sound playing again")
    finally:
        _stop_if_playing(b)
        _drop_notes(b)


def test_headphones_gone_stop_playback_and_a_new_device_plays_on(b):
    """A route change: a new device (AirPods connecting) plays on; the old device gone
    (headphones pulled out) stops the timeline, and the interruption-free end of it doesn't
    resume it."""
    try:
        _playing_from(b)
        _post(b, ROUTE_CHANGE, NEW_DEVICE_AVAILABLE)
        time.sleep(1.0)
        assert b.py(PLAYING) and _sound(b)["playback"] == "playing", "a new device stopped it"
        _post(b, ROUTE_CHANGE, OLD_DEVICE_UNAVAILABLE)
        _stops_and_stays(b)
        _post(b, INTERRUPTION_ENDED, 1)
        time.sleep(1.0)
        assert not b.py(PLAYING), "resumed after the headphones went"
    finally:
        _stop_if_playing(b)
        _drop_notes(b)


def test_leaving_the_app_stops_playback_and_releases_the_audio_session(b):
    """-=S=- leaves the screen (no background audio): the timeline stops, and the session is
    released at once, not after the grace that scrubbing keeps (other apps' audio comes back);
    back on screen nothing plays by itself."""
    try:
        _playing_from(b)
        _post(b, BACKGROUND)
        _stops_and_stays(b)
        b.wait_until(lambda: not _sound(b)["session_active"], timeout=2.0,
                     what="the session released (before the 3 s grace)")
        _post(b, FOREGROUND)
        time.sleep(1.0)
        assert not b.py(PLAYING), "playback started on return"
    finally:
        _post(b, FOREGROUND)
        _stop_if_playing(b)
        _drop_notes(b)


def test_a_reset_of_the_audio_services_opens_the_sound_device_again(b):
    """The system's audio server restarted (every audio object of the app gone): the timeline
    stops, Blender makes its sound device anew (CoreAudio; Blender opens it while sound plays and
    closes it when idle), and Play plays sound on it."""
    try:
        _playing_from(b)
        _post(b, SERVICES_RESET)
        _stops_and_stays(b)
        assert b.py("result = bpy.context.preferences.system.audio_device") == "CoreAudio"
        _press(b, "Play")
        b.wait_until(lambda: b.py(PLAYING), what="Play plays again")
        b.wait_until(lambda: _sound(b)["device_open"] and _sound(b)["playback"] == "playing"
                     and _sound(b)["session_active"],
                     what="the sound playing on the device made anew")
    finally:
        _stop_if_playing(b)
        _drop_notes(b)


# --- A5: Preferences > System > Sound lists what the iPad has ------------------------------------
#
# From the manual, Preferences > System > Sound (`editors/preferences/system.rst`): "Audio Device:
# sets the audio engine to use to process and output audio" (None, CoreAudio, OpenAL ...);
# "Channels"; "Mixing Buffer: sets the number of samples used by the audio mixing buffer"; "Sample
# Rate: sets the audio sampling rate"; "Sample Format". These are what Blender mixes at; -=S=-
# shows under them an Output group: what the iPad's output is now (the audio session's route, and
# the hardware's rate, buffer and channels), which the output unit converts Blender's mix to
# (`sharit_audio_output.mm`). OpenAL is not offered on the iPad (the master, 12-08:
# `BKE_sound_device_hidden`), and a preference saved with it opens CoreAudio.

import prefs_steps as prefs  # noqa: E402

SYSTEM = "bpy.context.preferences.system"
# (Blender makes the device list while it runs, `rna_userdef_audio_device_itemf`: read from the
# error that names the valid values, as in the first test.)
DEVICE_ITEMS = ("p = bpy.context.preferences.system\n"
                "try:\n"
                "    p.audio_device = '_no_such_device_'\n"
                "    result = []\n"
                "except TypeError as e:\n"
                "    result = eval(str(e)[str(e).index(' not found in ') + 14:])\n"
                "    result = list(result) if isinstance(result, tuple) else [result]\n")
OUTPUT = "import _sharit_frame\nresult = _sharit_frame.audio_output()"
ROWS = ("device", "rate", "buffer", "channels")


def _flat(items):
    out = []
    for item in items:
        out += _flat(item["children"]) if item.get("children") else [item]
    return out


def _open_sound(b):
    """Preferences (the native sheet) > System, its Sound panel opened by a tap on its header (it
    starts closed, as in Blender)."""
    prefs.open_native(b)
    prefs.show_section(b, "System")
    scroller = b.first(cls="SKScrollView", inside=b.one(ident=prefs.DETAIL))
    b.tap(b.scroll_to(scroller, text="Sound", cls="SKSectionHeader"), settle=0.8)
    return scroller


def _expected_rows(output):
    """The Output group's values in the user's terms, from the audio session's own values."""
    name, rate, io_seconds, channels = output
    return {"device": name,
            "rate": "%g kHz" % (round(rate / 100.0) / 10.0),
            "buffer": "%.1f ms" % (io_seconds * 1000.0),
            "channels": {1: "Mono", 2: "Stereo"}.get(channels, str(channels))}


def _rows(b, scroller):
    b.scroll_to(scroller, ident="prefs.sound.channels")
    # (Each value as VoiceOver says it after its row's label: the value label's accessibility
    # value; its accessibility label is the row's.)
    return {k: next((v.get("v") for v in b.find(ident="prefs.sound." + k, shown=False)), None)
            for k in ROWS}


def test_sound_preferences_list_the_devices_and_show_the_ipads_output(b):
    """Preferences > System > Sound: Audio Device offers CoreAudio and None, no OpenAL (the same
    as Blender's own list; two choices, drawn as segments), CoreAudio chosen; Blender's settings show their values; under them
    the Output group, read-only rows (a label and a value, no control) of what the iPad has now, as
    the audio session says: the device it plays on, the sample rate in kHz, the buffer in ms and
    the channels (Mono, Stereo or a count)."""
    output = b.py(OUTPUT)
    assert output and output[0] and output[1] > 0 and output[3] > 0, output
    scroller = _open_sound(b)
    try:
        # (Two choices: the panel draws them as segments, as Blender's expanded enum.)
        device = b.scroll_to(scroller, text="CoreAudio")
        assert device, "Audio Device shows no CoreAudio"
        # (Each segment is an `SKSegmentView` of its own, "1 of 2": its siblings are the rest.)
        segment = b.find(cls="SKSegmentView", text="CoreAudio", shown=False)
        assert segment, "Audio Device isn't a segmented control: %r" % device
        assert segment[0].get("sel") and segment[0].get("v") == "1 of 2", segment[0]
        titles = [v.text for v in b.find(cls="SKSegmentView", shown=False)
                  if v.get("p") == segment[0].get("p")]
        assert titles == ["CoreAudio", "None"], titles
        assert titles == b.py(DEVICE_ITEMS), (titles, b.py(DEVICE_ITEMS))
        assert b.py("result = %s.audio_device" % SYSTEM) == "CoreAudio"
        for value in ("Stereo", "2048 Samples", "48 kHz", "32-bit Float"):
            assert b.scroll_to(scroller, text=value), "Sound shows no %s" % value
        heading = b.scroll_to(scroller, ident="prefs.sound.heading")
        assert heading and heading.text == "Output", heading
        rows = _rows(b, scroller)
        assert rows == _expected_rows(b.py(OUTPUT)), (rows, output)
        labels = {k: b.one(ident="prefs.sound." + k).get("l") for k in ROWS}
        assert labels == {"device": "Device", "rate": "Sample Rate", "buffer": "Buffer",
                          "channels": "Channels"}, labels
        # (Read-only: the value is the kit's label, which takes no touch; no field, switch or menu.)
        for k in ROWS:
            value = b.one(ident="prefs.sound." + k)
            assert value.cls == "SKLabel" and value.get("ui") == 0, (k, value)
    finally:
        prefs.close_native(b)


def test_the_output_rows_follow_a_route_change(b):
    """A route change (the system's notification, as when headphones go in, posted by the bench):
    the Output rows still show what the audio session says after it. (The bench's route stays the
    Mac's own, so its values don't change: this shows the rows survive a route change and match
    the session; that the notification itself redraws them is read in `sharit_audio_output.mm`,
    and the once-a-second look would catch a change it missed.)"""
    scroller = _open_sound(b)
    try:
        assert _rows(b, scroller) == _expected_rows(b.py(OUTPUT))
        # (A new device available: playback goes on, nothing stops.)
        b.py("import _sharit_frame\n_sharit_frame.audio_post(3, 1)\nresult = None")
        b.wait_until(lambda: _rows(b, scroller) == _expected_rows(b.py(OUTPUT)), timeout=2.0,
                     what="the Output rows after the route change")
    finally:
        prefs.close_native(b)


def test_a_sample_rate_picked_in_sound_opens_the_device_at_it(b):
    """Sample Rate's menu lists Blender's rates; 44.1 kHz picked there is the preference, and
    Blender's sound device runs at it (the output unit converts to the hardware's rate, which the
    Output group keeps showing); 48 kHz picked puts it back."""
    scroller = _open_sound(b)
    try:
        rate = b.scroll_to(scroller, text="48 kHz")
        titles = [i["title"] for i in _flat(b.system_menu(rate))]
        assert titles == ["44.1 kHz", "48 kHz", "96 kHz", "192 kHz"], titles
        b.system_menu(rate, pick="44.1 kHz")
        b.wait_until(lambda: b.py("result = %s.audio_sample_rate" % SYSTEM) == "RATE_44100",
                     what="the preference at 44.1 kHz")
        b.wait_until(lambda: _sound(b)["device_rate"] == 44100.0, timeout=5.0,
                     what="Blender's sound device at 44.1 kHz (%r)" % _sound(b)["device_rate"])
        assert b.scroll_to(scroller, text="44.1 kHz"), "the row still says 48 kHz"
        assert _rows(b, scroller) == _expected_rows(b.py(OUTPUT))
        b.system_menu(b.scroll_to(scroller, text="44.1 kHz"), pick="48 kHz")
        b.wait_until(lambda: b.py("result = %s.audio_sample_rate" % SYSTEM) == "RATE_48000",
                     what="the preference back at 48 kHz")
        b.wait_until(lambda: _sound(b)["device_rate"] == 48000.0, timeout=5.0,
                     what="Blender's sound device back at 48 kHz (%r)" % _sound(b)["device_rate"])
    finally:
        b.py("%s.audio_sample_rate = 'RATE_48000'\nresult = None" % SYSTEM)
        prefs.close_native(b)


def test_a_preference_saved_with_openal_opens_coreaudio(b):
    """A preference saved with OpenAL (an older one, or carried from a desktop: the device's index
    in the preference file, put there by the bench): when Blender opens its sound device (as at
    start, or when a sound setting changes), it opens CoreAudio, not OpenAL and not None; the
    preference then says CoreAudio, and sound plays, in stereo at the chosen rate (OpenAL would be
    mono at 44.1 kHz)."""
    try:
        index = b.py("import _sharit_frame\nresult = _sharit_frame.audio_device_saved('OpenAL')")
        assert index > 0, index
        b.py("%s.audio_channels = 'STEREO'\nresult = None" % SYSTEM)  # (opens the device again)
        assert b.py("result = %s.audio_device" % SYSTEM) == "CoreAudio"
        state = _sound(b)
        assert [state["device_name"], state["device_rate"], state["device_channels"]] == \
            ["CoreAudio", 48000.0, 2], state
        b.py("import aud\n"
             "d = aud.Device()\n"
             "h = d.play(aud.Sound.sine(440.0, d.rate).limit(0.0, 3.0))\n"
             "h.volume = 0.0\n"
             f"{_KEEP}['_sharit_sound_test'] = h\n"
             "result = None")
        b.wait_until(lambda: b.py(f"result = {_KEEP}['_sharit_sound_test'].position") > 0.5,
                     timeout=10.0, what="the sound playing")
    finally:
        b.py(f"h = {_KEEP}.pop('_sharit_sound_test', None)\n"
             "if h is not None:\n"
             "    h.stop()\n"
             "%s.audio_device = 'CoreAudio'\nresult = None" % SYSTEM)
