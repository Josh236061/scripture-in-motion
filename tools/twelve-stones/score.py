"""Original D Dorian score for Twelve Stones, with frame-aligned cue timing."""
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io.wavfile import write

RATE = 48_000
HARMONY = [
    ([38, 57, 62, 65], [74, 76, 77, 81]),
    ([34, 53, 57, 62], [74, 72, 69, 67]),
    ([43, 55, 59, 62], [67, 69, 71, 74]),
    ([45, 55, 60, 64], [76, 74, 72, 69]),
    ([38, 53, 60, 65], [65, 67, 69, 72]),
    ([36, 55, 62, 64], [76, 79, 76, 74]),
    ([38, 57, 64, 65], [74, 76, 77, 81]),
    ([43, 55, 62, 65], [77, 76, 74, 69]),
    ([34, 53, 60, 65], [74, 72, 69, 65]),
    ([38, 53, 57, 64], [69, 74, 76, 77]),
    ([43, 55, 59, 62], [67, 71, 74, 76]),
    ([45, 57, 62, 64], [76, 74, 72, 69]),
    ([34, 53, 60, 65], [72, 69, 65, 67]),
    ([36, 55, 60, 64], [72, 74, 76, 79]),
    ([43, 55, 59, 62], [71, 74, 76, 74]),
    ([38, 53, 57, 64], [74, 72, 69, 67]),
    ([38, 57, 62, 64], [74, 76, 74, 69]),
    ([38, 50, 57, 62], [74, 69, 62, 62]),
]

def synth(seconds, pitch, voice, rng):
    t = np.arange(round(seconds * RATE), dtype=np.float64) / RATE
    freq = 440 * 2 ** ((pitch - 69) / 12)
    cycle = 2 * np.pi * freq * t
    edge = lambda a, b: np.minimum(1, t / a) * np.clip((seconds - t) / b, 0, 1)
    sine = np.sin
    if voice == "bow":
        phase = cycle + 0.25 * sine(2 * np.pi * 4.3 * t) * np.minimum(1, t / 1.8)
        tone = sum(sine(phase * partial) / partial**1.55 for partial in range(1, 9))
        return tone * edge(1.7, 2.3) * (0.82 + 0.18 * sine(t * 1.4))
    if voice == "reed":
        phase = cycle + 0.32 * sine(2 * np.pi * 4.6 * t) * np.minimum(1, t / 0.9)
        breath = signal.sosfilt(signal.butter(2, [900, 3900], fs=RATE,
                                                 btype="bandpass", output="sos"), rng.normal(size=t.size))
        return (sine(phase) + .18*sine(phase*2) + .07*sine(phase*3) +
                .09*breath) * edge(.21, .65) * (.92 + .08*sine(t * 4.3))
    tone = sum((-1)**partial * sine(cycle * partial * (1 + .00006*partial**2)) *
               np.exp(-t * (.73 + .66 * partial)) / partial**1.3 for partial in range(1, 9))
    return tone * edge(.01, .45)

def render_score(shots, out: Path):
    duration = sum(shot["seconds"] for shot in shots)
    rng = np.random.default_rng(7264)
    dry = np.zeros((duration * RATE, 2), np.float32)
    start = 0

    def add(voice, t, length, pitch, volume, pan):
        offset = round(t * RATE)
        wave = synth(min(length, (len(dry) - offset) / RATE), pitch, voice, rng)
        for channel, gain in enumerate((np.sqrt(1-pan), np.sqrt(pan))):
            dry[offset:offset+len(wave), channel] += wave * volume * gain

    for i, (shot, harmony) in enumerate(zip(shots, HARMONY, strict=True)):
        seconds = shot["seconds"]
        chord, motif = harmony
        for voice, pitch in enumerate(chord):
            add("bow", start, seconds+1.65, pitch, .055 if voice == 0 else .028, .30 + .14*voice)
        for step, fraction in enumerate((.08,.29,.49,.70,.85)):
            add("pluck", start + seconds*fraction, 4, chord[(step+1)%4]+(12 if step%3==1 else 0),
                .10 - .009*step, .36 if step%2 else .63)
        for step, fraction in enumerate((.18, .39, .56, .73)):
            if i in (0, 4, 12) and step < 2:
                continue
            add("reed", start+seconds*fraction, min(4.4, seconds * (.30 if step == 3 else .185)),
                motif[step], .058 if step == 2 else .047, .43)
        if shot["fx"] in ("flood", "rush", "edge", "recede", "twilight"):
            t = np.arange(seconds * RATE) / RATE
            water = signal.sosfilt(signal.butter(2, [72, 950], fs=RATE,
                                                 btype="bandpass", output="sos"), rng.normal(size=t.size))
            contour = np.sin(t / seconds * np.pi)**.75 * (.84 + .16*np.sin(t * 2.3))
            water *= contour * (.105 if shot["fx"] == "rush" else .051)
            sl = slice(start * RATE, (start+seconds)*RATE)
            dry[sl,0] += water
            dry[sl,1] += np.roll(water, 358) * .83
        start += seconds

    # Short diffuse reflections behind the strings, plucks and reed.
    for channel in range(2):
        impulse = np.zeros(RATE * 2, np.float32)
        impulse[0] = 1
        offsets = rng.integers(900, len(impulse), 950)
        np.add.at(impulse, offsets, rng.normal(0,.010,offsets.size) * np.exp(-offsets/(RATE*.44)))
        dry[:,channel] = signal.oaconvolve(dry[:,channel], impulse)[:len(dry)]
    dry[:RATE] *= np.linspace(0,1,RATE)[:,None]
    dry[-3*RATE:] *= np.linspace(1,0,3*RATE)[:,None]
    dry *= .84 / np.max(np.abs(dry))
    write(out, RATE, (dry * 32767).astype(np.int16))
