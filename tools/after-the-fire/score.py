"""Original score for After the Fire. All sounds are synthesized locally."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io.wavfile import write

RATE = 48_000
# Cues follow the order of timeline.json. Chords span each visual scene.
CUES = [
    ((43, 55, 62, 70), (74, 72, 67)),
    ((39, 55, 58, 62), (70, 67, 65)),
    ((46, 53, 60, 65), (65, 67, 70)),
    ((43, 50, 58, 62), (70, 69, 62)),
    ((39, 55, 58, 65), (67, 65, 62)),
    ((48, 55, 63, 67), (67, 70, 75)),
    ((46, 53, 62, 65), (74, 72, 70)),
    ((41, 53, 60, 63), (72, 75, 77)),
    ((43, 58, 62, 67), (74, 70, 67)),
    ((48, 55, 62, 63), (67, 70, 74)),
    ((39, 55, 58, 62), (74, 70, 65)),
    ((43, 50, 57, 62), (69, 67, 62)),
    ((39, 55, 58, 62), (67, 65, 62)),
    ((44, 50, 56, 63), (63, 62, 60)),
    ((41, 53, 56, 62), (62, 60, 56)),
    ((38, 53, 57, 60), (69, 65, 60)),
    ((43, 55, 62, 67), (67, 69, 74)),
    ((43, 55, 62, 70), (74, 77, 79)),
    ((46, 53, 60, 65), (74, 72, 70)),
    ((48, 55, 63, 67), (75, 74, 70)),
    ((43, 55, 62, 67), (74, 70, 67)),
]


def voice(pitch, length, kind, rng):
    time = np.arange(round(length * RATE)) / RATE
    note = 2*np.pi*440*2**((pitch-69)/12)*time

    def envelope(attack, release):
        return np.sin(np.minimum(time / attack, 1) * np.pi / 2) * np.minimum((length-time)/release, 1)

    if kind == "bow":
        phase = note + .18*np.sin(time*24.7)*(1-np.exp(-time*1.3))
        bank = sum(np.sin(phase*n) / n**1.75 for n in range(1, 7))
        return bank * envelope(1.9, 2.7) * (.89+.11*np.cos(time*1.2))
    if kind == "flute":
        phase = note + .31*np.sin(time*27.3)*(1-np.exp(-time))
        air_filter = signal.butter(2, [850, 4200], fs=RATE, btype="bandpass", output="sos")
        breath = signal.sosfilt(air_filter, rng.normal(size=time.size))
        bank = np.sin(phase)+.13*np.sin(phase*2)+.059*np.sin(phase*3)+.1*breath
        return bank * envelope(.29, .76)
    bank = sum(np.sin(note*n*(1+.0014*n)) * np.exp(-time*(1.2+n*.79)) / n**1.35 for n in range(1, 6))
    bank += .31*np.sin(note*1.005)*np.exp(-time*1.8)
    return bank*envelope(.013,.35)


def render_score(shots, output: Path):
    rng = np.random.default_rng(1918)
    total = sum(s[1] for s in shots)
    mix = np.zeros((total*RATE,2), dtype=np.float32)

    def add(start, length, pitch, kind, volume, pan):
        offset = round(start*RATE)
        waveform = voice(pitch, min(length, (len(mix)-offset)/RATE), kind, rng)
        sl = mix[offset:offset+len(waveform)]
        sl[:,0] += waveform*volume*np.sqrt(1-pan)
        sl[:,1] += waveform*volume*np.sqrt(pan)

    start = 0
    for i, (shot, (chord, line)) in enumerate(zip(shots, CUES, strict=True)):
        seconds, effect = shot[1], shot[3]
        quiet = effect == "still"
        dramatic = effect in {"wind","quake","fire"}
        for part,pitch in enumerate(chord):
            gain = (.048 if not part else .022) * (.49 if quiet else 1)
            add(start + (2.7 if quiet else 0), seconds + (0 if dramatic else 1.3),
                pitch, "bow",gain,.28+.15*part)
        if not dramatic:
            for number, frac in enumerate((.10,.27,.48,.62,.86)):
                if quiet and number < 2:
                    continue
                pitch = chord[(number+1)%len(chord)] + (12 if number in (1,3) else 0)
                add(start+seconds*frac,3.2,pitch,"zither",.073-.007*number,.64 if number%2 else .32)
            for number,(frac,pitch) in enumerate(zip((.23,.51,.71),line,strict=True)):
                if quiet and number < 2:
                    continue
                add(start+seconds*frac,min(4,seconds*.28),pitch,"flute",.048,.51)
        else:
            effects = {
                "wind": (160,1200,.135), "quake": (31,108,.39), "fire": (140,1200,.067)
            }
            low,high,gain = effects[effect]
            t = np.arange(seconds*RATE) / RATE
            filter_ = signal.butter(2,[low,high],fs=RATE,btype="bandpass",output="sos")
            noise = signal.sosfilt(filter_,rng.normal(size=t.size))
            envelope = np.sin(t*np.pi/seconds)**1.25
            if effect=="quake":
                envelope *= .35+.65*np.sin(t*4.4)**2
            noise *= gain*envelope
            scene = mix[start*RATE:(start+seconds)*RATE]
            scene[:,0] += noise
            scene[:,1] += np.roll(noise,640)*.83
        start += seconds

    for ch in range(2):
        impulse=np.zeros(RATE*2,dtype=np.float32)
        impulse[0]=1
        offsets=rng.integers(1200,len(impulse),1050)
        np.add.at(impulse,offsets,rng.normal(0,.016,offsets.size)*np.exp(-offsets/(RATE*.54)))
        mix[:,ch]=signal.oaconvolve(mix[:,ch],impulse)[:len(mix)]
    mix[:RATE] *= np.linspace(0,1,RATE)[:,None]
    mix[-4*RATE:] *= np.linspace(1,0,4*RATE)[:,None]
    mix *= .76/np.max(np.abs(mix))
    write(output,RATE,np.round(mix*32767).astype(np.int16))
