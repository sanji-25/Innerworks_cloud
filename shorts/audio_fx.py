"""Multi-voice local Piper TTS + original procedural sound design and mastering."""
from pathlib import Path
import hashlib
import json
import math
import re
import shutil
import subprocess
import urllib.request
import wave
import numpy as np

VOICES = {
    'ljspeech': {
        'label': 'Piper LJ Speech (medium)',
        'rel': 'en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx',
        'sha256': '6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22',
        'json_sha256': '141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860',
    },
    'lessac': {
        'label': 'Piper Lessac (medium)',
        'rel': 'en/en_US/lessac/medium/en_US-lessac-medium.onnx',
        'sha256': '5efe09e69902187827af646e1a6e9d269dee769f9877d17b16b1b46eeaaf019f',
        'json_sha256': 'efe19c417bed055f2d69908248c6ba650fa135bc868b0e6abb3da181dab690a0',
    },
    'ryan': {
        'label': 'Piper Ryan (medium)',
        'rel': 'en/en_US/ryan/medium/en_US-ryan-medium.onnx',
        'sha256': '33b53106e049f68a51f014e4fa10bf5a04e0f7d6668692dc05228cc4554c1d71',
        'json_sha256': 'd29061675e660113d51f81650e922134d94cab750271f9ce2bcb05121f925a60',
    },
}

SR = 44100
PIPER_SR = 22050


def ensure_voice(name: str, cache: Path) -> Path:
    if name not in VOICES:
        raise ValueError(f'Unknown voice model: {name}')
    spec = VOICES[name]
    onnx = cache / f'{name}.onnx'
    for ext, digest in [('', spec['sha256']), ('.json', spec['json_sha256'])]:
        dest = cache / f'{name}.onnx{ext}'
        if not dest.exists():
            url = f"https://huggingface.co/rhasspy/piper-voices/resolve/main/{spec['rel']}{ext}"
            tmp = dest.with_suffix(dest.suffix + '.tmp')
            with urllib.request.urlopen(url, timeout=120) as src, tmp.open('wb') as f:
                shutil.copyfileobj(src, f)
            tmp.replace(dest)
        if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
            dest.unlink(missing_ok=True)
            raise ValueError(f'Unexpected checksum for voice download: {name}{ext}')
    return onnx


def parse_dialogue_segments(line: str, narrator_voice: str, character_voice: str) -> list[tuple[str, str]]:
    """Split a beat into (text, voice_name) segments, routing double-quoted speech to character_voice."""
    parts = re.split(r'("[^"]+")', line)
    segs = []
    for part in parts:
        clean = part.strip()
        if not clean:
            continue
        if clean.startswith('"') and clean.endswith('"'):
            spoken = clean[1:-1].strip()
            if spoken:
                segs.append((spoken, character_voice))
        else:
            spoken = re.sub(r'^[\s,:;—-]+|[\s,;—-]+$', '', clean)
            if re.search(r'[A-Za-z0-9]', spoken):
                segs.append((spoken, narrator_voice))
    return segs or [(line, narrator_voice)]


def _resample(x: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    if src_sr == dst_sr or len(x) == 0:
        return x.astype(np.float32)
    out = subprocess.check_output(
        ['ffmpeg', '-loglevel', 'error', '-f', 'f32le', '-ar', str(src_sr), '-ac', '1', '-i', '-',
         '-ar', str(dst_sr), '-f', 'f32le', '-'],
        input=x.astype('<f4').tobytes(),
    )
    return np.frombuffer(out, dtype='<f4').copy()


def _atempo(x: np.ndarray, sr: int, tempo: float) -> np.ndarray:
    tempo = float(np.clip(tempo, 0.5, 2.0))
    if abs(tempo - 1.0) < 0.01:
        return x.astype(np.float32)
    out = subprocess.check_output(
        ['ffmpeg', '-loglevel', 'error', '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', '-',
         '-af', f'atempo={tempo:.4f}', '-f', 'f32le', '-'],
        input=x.astype('<f4').tobytes(),
    )
    return np.frombuffer(out, dtype='<f4').copy()


def _trim_silence(raw: np.ndarray, threshold: float = 0.010, pre: int = 1200, post: int = 2400) -> np.ndarray:
    active = np.flatnonzero(np.abs(raw) > threshold)
    if not len(active):
        raise ValueError('Silent voice clip')
    return raw[max(0, int(active[0]) - pre):min(len(raw), int(active[-1]) + post)]


def _env_lowpass(noise: np.ndarray, cutoff_hz: float, sr: int) -> np.ndarray:
    """Fast FFT soft low-pass filter for organic wind/water/whoosh textures."""
    freqs = np.fft.rfftfreq(len(noise), d=1.0 / sr)
    spec = np.fft.rfft(noise)
    gain = 1.0 / np.sqrt(1.0 + (freqs / max(cutoff_hz, 20.0)) ** 4)
    return np.fft.irfft(spec * gain, n=len(noise)).astype(np.float32)


def _env_bandpass(noise: np.ndarray, low_hz: float, high_hz: float, sr: int) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(noise), d=1.0 / sr)
    spec = np.fft.rfft(noise)
    hp = 1.0 / np.sqrt(1.0 + (low_hz / np.maximum(freqs, 1.0)) ** 4)
    lp = 1.0 / np.sqrt(1.0 + (freqs / max(high_hz, low_hz + 50.0)) ** 4)
    return np.fft.irfft(spec * hp * lp, n=len(noise)).astype(np.float32)


def _add_stereo(buf: np.ndarray, start_s: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0):
    i0 = max(0, int(round(start_s * SR)))
    if i0 >= buf.shape[0] or len(sig) == 0:
        return
    n = min(len(sig), buf.shape[0] - i0)
    ang = (np.clip(pan, -1.0, 1.0) + 1.0) * (math.pi / 4.0)
    gl = gain * math.cos(ang)
    gr = gain * math.sin(ang)
    buf[i0:i0 + n, 0] += sig[:n] * gl
    buf[i0:i0 + n, 1] += sig[:n] * gr


def build_ambience_and_music(duration_s: float = 30.0, mood: str = 'twilight', seed: int = 17) -> np.ndarray:
    """Original procedural twilight harbor ambience + subtle pentatonic lantern score (stereo)."""
    n = int(round(duration_s * SR))
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(seed)

    # Gentle harbor breeze / canal air bed
    wind_l = _env_bandpass(rng.standard_normal(n).astype(np.float32), 90.0, 520.0, SR)
    wind_r = _env_bandpass(rng.standard_normal(n).astype(np.float32), 95.0, 540.0, SR)
    swell = 0.55 + 0.45 * np.sin(2 * math.pi * 0.11 * t + 0.4)
    bed = np.stack([wind_l * swell, wind_r * swell], axis=1) * 0.020

    # Warm evolving pad chords (D minor -> Bbmaj7 -> F -> Csus2 loop across 30s)
    chords = [
        (0.0, 7.5, [146.83, 220.00, 261.63, 349.23]),   # Dm7
        (7.5, 15.0, [116.54, 174.61, 220.00, 293.66]),  # Bbmaj7
        (15.0, 22.5, [174.61, 261.63, 329.63, 392.00]), # Fadd9
        (22.5, 30.0, [130.81, 196.00, 293.66, 329.63]), # Csus2 -> loop home
    ]
    if mood == 'tension':
        chords[1] = (7.5, 15.0, [110.00, 164.81, 220.00, 246.94])
    for s0, s1, freqs in chords:
        i0, i1 = int(s0 * SR), min(n, int(s1 * SR))
        lt = np.arange(i1 - i0, dtype=np.float32) / SR
        dur = max(0.5, s1 - s0)
        env = np.minimum(lt / 1.1, 1.0) * np.minimum((dur - lt) / 1.1, 1.0)
        env = np.clip(env, 0.0, 1.0) ** 1.3
        chord_l = np.zeros(i1 - i0, dtype=np.float32)
        chord_r = np.zeros(i1 - i0, dtype=np.float32)
        for k, f in enumerate(freqs):
            det = 1.0 + 0.0018 * (k - 1.5)
            vib = 1.0 + 0.002 * np.sin(2 * math.pi * (0.28 + 0.07 * k) * lt)
            sig = np.sin(2 * math.pi * f * vib * lt) + 0.16 * np.sin(2 * math.pi * f * 2 * det * lt)
            w = 0.25 if k == 0 else 0.16
            chord_l += sig * w * (0.9 if k % 2 else 1.1)
            chord_r += sig * w * (1.1 if k % 2 else 0.9)
        bed[i0:i1, 0] += chord_l * env * 0.045
        bed[i0:i1, 1] += chord_r * env * 0.045

    # Soft lantern-celesta arpeggio notes synced loosely every 1.25s
    arp_notes = [
        587.33, 659.25, 880.00, 698.46,
        523.25, 659.25, 783.99, 587.33,
        440.00, 523.25, 698.46, 880.00,
        587.33, 523.25, 659.25, 440.00,
        698.46, 783.99, 1046.50, 880.00,
        587.33, 659.25, 783.99, 587.33,
    ]
    for idx, freq in enumerate(arp_notes):
        at = 0.18 + idx * 1.22
        if at >= duration_s - 0.3:
            break
        nt = np.arange(int(1.8 * SR), dtype=np.float32) / SR
        env = np.minimum(nt / 0.012, 1.0) * np.exp(-3.1 * nt)
        bell = (np.sin(2 * math.pi * freq * nt)
                + 0.22 * np.sin(2 * math.pi * freq * 2.002 * nt) * np.exp(-5.0 * nt)
                + 0.08 * np.sin(2 * math.pi * freq * 3.01 * nt) * np.exp(-7.0 * nt))
        pan = -0.35 if idx % 2 == 0 else 0.35
        # Soft swell during action/payoff (13-26s)
        vol = 0.016 if at < 12.0 else (0.021 if at < 25.5 else 0.018)
        _add_stereo(bed, at, bell * env, gain=vol, pan=pan)

    return bed


def sfx_whoosh(dur: float = 0.42, low: float = 180.0, high: float = 1600.0, seed: int = 1) -> np.ndarray:
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    env = np.maximum(0.0, np.sin(math.pi * t)) ** 1.7
    noise = _env_bandpass(rng.standard_normal(n).astype(np.float32), low, high, SR)
    noise /= max(float(np.abs(noise).max()), 1e-6)
    return noise * env


def sfx_impact(dur: float = 0.55, f0: float = 138.0, f1: float = 36.0, seed: int = 2) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    phase = 2 * math.pi * (f1 * t + (f0 - f1) * (1.0 - np.exp(-14.0 * t)) / 14.0)
    sub = np.sin(phase) * np.exp(-7.5 * t)
    rng = np.random.default_rng(seed)
    thump = _env_lowpass(rng.standard_normal(n).astype(np.float32), 700.0, SR) * np.exp(-18.0 * t)
    thump /= max(float(np.abs(thump).max()), 1e-6)
    return (0.72 * sub + 0.38 * thump).astype(np.float32)


def sfx_metallic_clang(dur: float = 0.65, base: float = 520.0, seed: int = 3) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    ratios = [1.0, 1.47, 2.09, 2.91, 4.18]
    sig = np.zeros(n, dtype=np.float32)
    for k, r in enumerate(ratios):
        sig += (0.55 / (k + 1)) * np.sin(2 * math.pi * base * r * t) * np.exp(-(5.5 + 3.0 * k) * t)
    rng = np.random.default_rng(seed)
    burst = _env_bandpass(rng.standard_normal(n).astype(np.float32), 1800.0, 6200.0, SR) * np.exp(-42.0 * t)
    burst /= max(float(np.abs(burst).max()), 1e-6)
    return (0.70 * sig + 0.25 * burst).astype(np.float32)


def sfx_glass_shatter(dur: float = 0.85, seed: int = 4) -> np.ndarray:
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    sig = np.zeros(n, dtype=np.float32)
    for k in range(18):
        at = int(rng.uniform(0.0, 0.22) * SR)
        ln = min(n - at, int(rng.uniform(0.08, 0.45) * SR))
        if ln <= 10:
            continue
        t = np.arange(ln, dtype=np.float32) / SR
        f = float(rng.uniform(1900.0, 6400.0))
        grain = np.sin(2 * math.pi * f * t) * np.exp(-rng.uniform(9.0, 22.0) * t)
        sig[at:at + ln] += grain * rng.uniform(0.10, 0.28)
    crackle = _env_bandpass(rng.standard_normal(n).astype(np.float32), 2400.0, 9000.0, SR) * np.exp(-13.0 * (np.arange(n) / SR))
    crackle /= max(float(np.abs(crackle).max()), 1e-6)
    return (0.65 * sig + 0.25 * crackle).astype(np.float32)


def sfx_lantern_chime(freq: float = 880.0, dur: float = 1.1) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    env = np.minimum(t / 0.008, 1.0) * np.exp(-3.4 * t)
    sig = (np.sin(2 * math.pi * freq * t)
           + 0.35 * np.sin(2 * math.pi * freq * 2.0 * t) * np.exp(-5.0 * t)
           + 0.14 * np.sin(2 * math.pi * freq * 3.01 * t) * np.exp(-8.0 * t))
    return (sig * env * 0.55).astype(np.float32)


def sfx_lantern_swarm(dur: float = 2.6, seed: int = 5) -> np.ndarray:
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    sig = np.zeros(n, dtype=np.float32)
    scale = [587.33, 659.25, 698.46, 880.00, 1046.50, 1174.66, 1318.51]
    for k in range(22):
        at = int(rng.uniform(0.0, dur - 0.8) * SR)
        f = scale[int(rng.integers(0, len(scale)))]
        ch = sfx_lantern_chime(f, dur=0.75) * float(rng.uniform(0.10, 0.22))
        ln = min(len(ch), n - at)
        sig[at:at + ln] += ch[:ln]
    return sig


def sfx_stone_lock(dur: float = 0.55) -> np.ndarray:
    return (0.65 * sfx_impact(dur, 115.0, 46.0, seed=11) + 0.22 * sfx_metallic_clang(dur, 310.0, seed=12)).astype(np.float32)


def sfx_brass_clink(dur: float = 0.5) -> np.ndarray:
    a = 0.55 * sfx_lantern_chime(1480.0, dur)
    b = 0.35 * sfx_lantern_chime(2217.0, dur)
    return (a + b).astype(np.float32)


def _write_wav_i16(path: Path, data: np.ndarray, sr: int = SR):
    clipped = np.clip(data, -1.0, 1.0)
    channels = 1 if clipped.ndim == 1 else clipped.shape[1]
    with wave.open(str(path), 'wb') as f:
        f.setparams((channels, 2, sr, 0, 'NONE', 'NONE'))
        f.writeframes((clipped * 32767.0).astype('<i2').tobytes())


def _loudnorm_master(raw_stereo: np.ndarray, sr: int = SR, target_i: float = -15.5, target_tp: float = -2.0) -> np.ndarray:
    """Two-pass FFmpeg loudnorm keeping vocal dynamics clean with zero clipping and safe true-peak headroom."""
    # Prevent pre-loudnorm clipping on transients before feeding FFmpeg
    in_peak = float(np.max(np.abs(raw_stereo))) + 1e-8
    pre_scaled = raw_stereo * min(1.0, 0.85 / in_peak)
    pcm_in = pre_scaled.astype('<f4').tobytes()
    p1 = subprocess.run(
        ['ffmpeg', '-hide_banner', '-f', 'f32le', '-ar', str(sr), '-ac', '2', '-i', '-',
         '-af', f'loudnorm=I={target_i}:TP={target_tp}:LRA=8:print_format=json', '-f', 'null', '-'],
        input=pcm_in, capture_output=True, check=True,
    )
    text = p1.stderr.decode('utf-8', errors='replace')
    m = re.search(r'\{[\s\S]*?"input_i"[\s\S]*?\}', text)
    if not m:
        return (pre_scaled * 0.90).astype(np.float32)
    stats = json.loads(m.group(0))
    filt = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA=8:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true:print_format=summary,"
        f"alimiter=limit=0.79:attack=5:release=60:level=false"
    )
    p2 = subprocess.run(
        ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-f', 'f32le', '-ar', str(sr), '-ac', '2', '-i', '-',
         '-af', filt, '-ar', str(sr), '-ac', '2', '-f', 'f32le', '-'],
        input=pcm_in, capture_output=True, check=True,
    )
    out = np.frombuffer(p2.stdout, dtype='<f4').reshape(-1, 2).copy()
    peak = float(np.max(np.abs(out)))
    if peak > 0.80:
        out *= 0.80 / peak
    return out


def compute_word_timings(line: str, seg_start: float, seg_dur: float, signal: np.ndarray, sr: int = SR) -> list[dict]:
    """Estimate word start/end timings guided by speech energy envelope within a beat."""
    words = [w for w in line.split() if w.strip()]
    if not words:
        return []
    # Base syllable-like length weights
    weights = np.array([max(2.2, len(re.sub(r'\W', '', w)) ** 0.78 + (1.6 if re.search(r'[.,;:!?]$', w) else 0.0)) for w in words])
    weights = weights / weights.sum()
    cum = np.concatenate([[0.0], np.cumsum(weights)])

    # Gentle snapping to actual energy dips so captions feel locked to speech
    if len(signal) > sr // 4:
        win = max(1, int(0.02 * sr))
        hop = max(1, int(0.01 * sr))
        n_frames = max(1, (len(signal) - win) // hop)
        rms = np.array([float(np.sqrt(np.mean(signal[k * hop:k * hop + win] ** 2))) for k in range(n_frames)])
        snapped = cum.copy()
        for idx in range(1, len(words)):
            est_f = int(cum[idx] * (n_frames - 1))
            lo = max(1, est_f - 7)
            hi = min(n_frames - 2, est_f + 7)
            if hi > lo:
                dip = lo + int(np.argmin(rms[lo:hi]))
                snapped[idx] = dip / (n_frames - 1)
        snapped = np.maximum.accumulate(snapped)
        snapped[-1] = 1.0
        # Ensure minimum duration per word
        for idx in range(1, len(snapped)):
            if snapped[idx] - snapped[idx - 1] < 0.025:
                snapped[idx] = min(1.0, snapped[idx - 1] + 0.025)
        snapped[-1] = 1.0
        cum = snapped

    items = []
    for idx, w in enumerate(words):
        items.append({
            'word': w,
            'start': round(seg_start + float(cum[idx]) * seg_dur, 4),
            'end': round(seg_start + float(cum[idx + 1]) * seg_dur, 4),
        })
    return items


def synthesize_episode_audio(ep: dict, cache: Path, out: Path) -> dict:
    """Render multi-voice narration, original score, ambience, and synced SFX for 30.0s exact."""
    from piper import PiperVoice

    narrator_name = ep.get('voice', 'lessac')
    char_name = ep.get('character_voice', 'ryan')
    voices_loaded = {}
    for vn in {narrator_name, char_name}:
        path = ensure_voice(vn, cache)
        voices_loaded[vn] = PiperVoice.load(path)

    shots = ep['shots']
    lines = [s for _, s in shots]
    key = hashlib.sha256(json.dumps({'lines': lines, 'v': narrator_name, 'cv': char_name}).encode()).hexdigest()
    takes = cache / 'takes' / key
    takes.mkdir(parents=True, exist_ok=True)

    beat_raw = []
    beat_segs_meta = []
    for idx, line in enumerate(lines):
        segs = parse_dialogue_segments(line, narrator_name, char_name)
        clips = []
        used_voices = []
        for sidx, (text, vname) in enumerate(segs):
            wpath = takes / f'{idx}_{sidx}_{vname}.wav'
            if not wpath.exists():
                tmp = wpath.with_suffix('.tmp')
                with wave.open(str(tmp), 'wb') as f:
                    voices_loaded[vname].synthesize_wav(text, f)
                tmp.replace(wpath)
            with wave.open(str(wpath), 'rb') as f:
                pcm = np.frombuffer(f.readframes(f.getnframes()), dtype='<i2').astype(np.float32) / 32768.0
            clip = _trim_silence(pcm)
            clip_44 = _resample(clip, PIPER_SR, SR)
            # Subtle warmth difference for character dialogue so it stands out naturally
            if vname == char_name and vname != narrator_name:
                clip_44 = clip_44 * 1.04
            clips.append(clip_44)
            used_voices.append(vname)
            if sidx < len(segs) - 1:
                clips.append(np.zeros(int(0.11 * SR), dtype=np.float32))
        joined = np.concatenate(clips)
        beat_raw.append(joined)
        beat_segs_meta.append(used_voices)

    # Target ~26.2s total spoken time + crisp breathing gaps = 27.6s active story + 2.4s loop card
    n_gaps = len(shots)
    gap_s = 0.20
    speech_budget_s = 26.2
    raw_total_s = sum(len(c) for c in beat_raw) / SR
    speed = raw_total_s / speech_budget_s
    if not 0.78 <= speed <= 1.32:
        wcount = len(' '.join(lines).split())
        raise ValueError(f'Narration speed {speed:.2f} outside range (0.78–1.32). Adjust word count toward {round(wcount / speed)}.')

    # Apply gentle atempo toward budget; leave small natural breath gaps between beats
    dry_len = int(round(30.0 * SR))
    dry = np.zeros(dry_len, dtype=np.float32)
    original_chunks = []
    starts = []
    speech_durs = []
    word_timings = []
    cur_s = 0.14  # Tiny lead-in so word 1 never clips on frame 0
    for idx, ((kind, line), raw) in enumerate(zip(shots, beat_raw)):
        original_chunks.append(raw)
        original_chunks.append(np.zeros(int(gap_s * SR), dtype=np.float32))
        stretched = _atempo(raw, SR, speed)
        # Soft fade in/out to prevent clicks
        fade = min(220, len(stretched) // 6)
        if fade > 0:
            stretched[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
            stretched[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        starts.append(cur_s)
        dur_s = len(stretched) / SR
        speech_durs.append(dur_s)
        i0 = int(round(cur_s * SR))
        i1 = min(dry_len, i0 + len(stretched))
        dry[i0:i1] += stretched[:i1 - i0]
        word_timings.append(compute_word_timings(line, cur_s, (i1 - i0) / SR, stretched[:i1 - i0], SR))
        cur_s += dur_s + gap_s

    # Ensure total speech ends with clean runway before 30.0s loop
    if cur_s > 28.4:
        scale_down = (28.1 - 0.14) / max(cur_s - 0.14, 1e-6)
        # Re-run slightly faster inside bounds
        speed2 = min(1.32, speed / scale_down)
        dry[:] = 0.0
        starts.clear(); speech_durs.clear(); word_timings.clear()
        cur_s = 0.14
        for (kind, line), raw in zip(shots, beat_raw):
            stretched = _atempo(raw, SR, speed2)
            fade = min(220, len(stretched) // 6)
            if fade > 0:
                stretched[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
                stretched[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
            starts.append(cur_s)
            dur_s = len(stretched) / SR
            speech_durs.append(dur_s)
            i0 = int(round(cur_s * SR))
            i1 = min(dry_len, i0 + len(stretched))
            dry[i0:i1] += stretched[:i1 - i0]
            word_timings.append(compute_word_timings(line, cur_s, (i1 - i0) / SR, stretched[:i1 - i0], SR))
            cur_s += dur_s + gap_s
        speed = speed2

    # Build stereo original bed + dynamic ducking envelope under speech
    music = build_ambience_and_music(30.0, mood=ep.get('mood', 'twilight'), seed=int(ep.get('seed', 17)))
    # Smooth speech activity envelope (duck bed by ~6 dB when talking)
    hop = int(0.02 * SR)
    env_frames = int(np.ceil(dry_len / hop))
    speech_rms = np.array([
        float(np.sqrt(np.mean(dry[k * hop:min(dry_len, (k + 1) * hop)] ** 2)))
        for k in range(env_frames)
    ], dtype=np.float32)
    duck_f = np.where(speech_rms > 0.015, 0.58, 1.0).astype(np.float32)
    # Smooth attack/release
    kernel = np.hanning(25); kernel /= kernel.sum()
    duck_f = np.convolve(duck_f, kernel, mode='same')
    duck = np.interp(np.arange(dry_len), np.arange(env_frames) * hop, duck_f).astype(np.float32)
    music *= duck[:, None]

    # Story-synced SFX bus (stereo)
    sfx = np.zeros((dry_len, 2), dtype=np.float32)
    scene_durs = list(np.diff(starts + [min(28.3, cur_s), 30.0]))
    for idx, (kind, _) in enumerate(shots):
        s0 = starts[idx]
        sd = scene_durs[idx]
        if kind == 'rule_hook':
            _add_stereo(sfx, s0 + 0.08, sfx_lantern_chime(659.25, 0.9), gain=0.20, pan=0.1)
            _add_stereo(sfx, s0 + sd * 0.48, sfx_stone_lock(0.55), gain=0.26, pan=-0.15)
        elif kind == 'world_hero':
            _add_stereo(sfx, s0 + sd * 0.28, sfx_lantern_chime(880.0, 1.1), gain=0.14, pan=0.22)
        elif kind == 'conflict':
            _add_stereo(sfx, s0 + 0.12, sfx_whoosh(0.52, 110, 820, seed=21), gain=0.24, pan=0.35)
            _add_stereo(sfx, s0 + sd * 0.65, sfx_metallic_clang(0.58, 360.0, seed=22), gain=0.18, pan=0.3)
        elif kind == 'action_clash':
            _add_stereo(sfx, s0 + sd * 0.16, sfx_whoosh(0.32, 220, 2100, seed=31), gain=0.30, pan=0.25)
            _add_stereo(sfx, s0 + sd * 0.34, sfx_metallic_clang(0.62, 680.0, seed=32), gain=0.34, pan=-0.05)
            _add_stereo(sfx, s0 + sd * 0.56, sfx_glass_shatter(0.85, seed=33), gain=0.36, pan=0.0)
            _add_stereo(sfx, s0 + sd * 0.56, sfx_impact(0.50, 145.0, 38.0, seed=34), gain=0.34, pan=0.0)
        elif kind == 'swarm_reveal':
            _add_stereo(sfx, s0 + 0.05, sfx_lantern_swarm(min(2.8, sd + 0.4), seed=41), gain=0.34, pan=0.0)
            _add_stereo(sfx, s0 + sd * 0.22, sfx_whoosh(0.55, 420, 2400, seed=42), gain=0.16, pan=-0.2)
        elif kind == 'payoff':
            _add_stereo(sfx, s0 + sd * 0.25, sfx_lantern_chime(587.33, 1.4), gain=0.22, pan=-0.25)
            _add_stereo(sfx, s0 + sd * 0.45, sfx_lantern_chime(880.00, 1.3), gain=0.20, pan=0.20)
            _add_stereo(sfx, s0 + sd * 0.72, sfx_whoosh(0.38, 300, 1400, seed=51), gain=0.14, pan=0.0)
        elif kind == 'twist_tag':
            _add_stereo(sfx, s0 + sd * 0.20, sfx_brass_clink(0.55), gain=0.28, pan=0.05)
            _add_stereo(sfx, s0 + sd * 0.55, sfx_impact(0.60, 92.0, 34.0, seed=61), gain=0.26, pan=0.0)
            _add_stereo(sfx, s0 + sd * 0.72, sfx_lantern_chime(523.25, 1.6), gain=0.20, pan=0.0)

    # Gentle loop resolve shimmer at outro
    _add_stereo(sfx, 28.45, sfx_lantern_chime(587.33, 1.3), gain=0.16, pan=0.0)

    # Light high-pass on voice (removes sub rumble) while keeping natural warmth
    voice_pcm = dry.astype(np.float32)
    voice_stereo = np.stack([voice_pcm, voice_pcm], axis=1)
    # Linear pre-mix; loudnorm handles final broadcast leveling safely
    raw_mix = voice_stereo * 0.92 + music + sfx
    mastered = _loudnorm_master(raw_mix, SR, target_i=-16.2, target_tp=-2.5)
    if mastered.shape[0] < dry_len:
        pad = np.zeros((dry_len - mastered.shape[0], 2), dtype=np.float32)
        mastered = np.concatenate([mastered, pad], axis=0)
    else:
        mastered = mastered[:dry_len]

    original = np.concatenate(original_chunks)
    original_peak = float(np.max(np.abs(original))) + 1e-8
    original_safe = original * min(1.0, 0.88 / original_peak)

    # Also store processed voice-only track scaled to same RMS ballpark for fair compare
    voice_only = _loudnorm_master(voice_stereo * 0.92, SR, target_i=-16.2, target_tp=-2.5)

    _write_wav_i16(out / 'original.wav', original_safe, SR)
    _write_wav_i16(out / 'voice.wav', voice_only[:, 0], SR)
    _write_wav_i16(out / 'mix.wav', mastered, SR)

    # Build timings dict preserving compatibility with inspect_video/compare/publisher
    # Note: scene list maps beat index -> integer ID, ending with outro card index 7
    ep_out = dict(ep)
    ep_out['voice_tempo'] = float(speed)
    ep_out['audio_sample_rate'] = SR
    ep_out['audio_channels'] = 2
    ep_out['voices_used'] = {
        'narrator': VOICES[narrator_name]['label'],
        'character': VOICES[char_name]['label'],
        'beats': beat_segs_meta,
    }
    ep_out['lines'] = lines + ['']
    ep_out['scene'] = list(range(len(shots))) + [len(shots)]
    # Make durations sum to exact 30.0 with beat 0 starting at 0.0
    durations = []
    anchors = [0.0] + starts[1:] + [min(28.3, cur_s), 30.0]
    for a, b in zip(anchors, anchors[1:]):
        durations.append(round(float(b - a), 6))
    durations[-1] += round(30.0 - sum(durations), 6)
    ep_out['durations'] = durations
    ep_out['word_timings'] = word_timings
    (out / 'timings.json').write_text(json.dumps(ep_out, indent=2))
    print('Audio ready:', {'tempo': round(speed, 3), 'narrator': narrator_name, 'character': char_name, 'durations': [round(d, 2) for d in durations]})
    return ep_out
