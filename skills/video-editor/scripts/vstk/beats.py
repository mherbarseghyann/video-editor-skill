"""Music analysis for cutting on the beat: tempo, the first beat, loud moments (drops, hits), silences.

The numbers are measurements, not taste: confirm the drop and the final hit by looking at the loudness curve
(and by ear, if a person can listen). Claude cannot hear the track.
"""
import numpy as np

from .common import ff

SR = 22050
HOP = 256


def _load(path):
    raw = ff(['-i', path, '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-']).stdout
    return np.frombuffer(raw, np.float32).copy()


def analyse(path, bpm_range=(70, 180)):
    x = _load(path)
    if len(x) < SR:
        raise ValueError('the track is shorter than one second')
    n = 1024
    frames = np.lib.stride_tricks.sliding_window_view(x, n)[::HOP] * np.hanning(n)
    spec = np.log1p(np.abs(np.fft.rfft(frames, axis=1)) * 10)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    dflux = np.maximum(0, np.diff(spec, axis=0))
    flux = np.concatenate([[0], dflux.sum(1)])
    low = np.concatenate([[0], dflux[:, (freqs >= 30) & (freqs < 160)].sum(1)])  # kicks: where the beat usually is
    fps = SR / HOP; t = (np.arange(len(flux)) * HOP + n / 2) / SR  # a frame's time is its centre, not its start
    # 1. tempo, coarse: autocorrelation of the onset curve inside the range
    f = flux - flux.mean(); ac = np.correlate(f, f, 'full')[len(f) - 1:]
    lags = np.arange(len(ac)) / fps
    m = (lags >= 60.0 / bpm_range[1]) & (lags <= 60.0 / bpm_range[0])
    beat = float(lags[m][np.argmax(ac[m])])
    # 2. tempo, fine: fit the 16th-note grid. Off-beat hats sit half a beat from the kicks and would cancel a beat-level fit;
    #    on the 16th grid every onset agrees (the method from our reference study).
    peaks = [i for i in range(2, len(flux) - 2) if flux[i] == flux[i - 2:i + 3].max() and flux[i] > np.percentile(flux, 85)]
    pt = t[peaks]
    best = (0, beat, 0.0)
    for p in np.linspace(beat * 0.97, beat * 1.03, 301):
        z = np.exp(2j * np.pi * pt / (p / 4)).mean()
        if abs(z) > best[0]:
            best = (abs(z), p, (np.angle(z) / (2 * np.pi)) * (p / 4) % (p / 4))
    coherence, beat, ph16 = best
    bpm = 60.0 / beat
    # 3. which of the four 16ths is the beat: the one where the kicks are
    def kick_at(times):
        idx = np.clip(np.round((np.asarray(times) - n / 2 / SR) * fps).astype(int), 0, len(low) - 1)
        return float(sum(low[max(0, i - 2):i + 3].max() for i in idx))
    span = np.arange(0, len(x) / SR, beat)
    phase = max((ph16 + j * beat / 4 for j in range(4)), key=lambda q: kick_at(q + span))
    first = t[next((i for i in range(len(low)) if low[i] > np.percentile(low, 90)), 0)]
    beat0 = phase + np.ceil((first - phase) / beat - 0.25) * beat
    # loudness per 100 ms, drops (largest rise after quieter), silences (below -45 dB for 0.25 s or more)
    blk = int(0.1 * SR); nb = len(x) // blk
    db = np.array([20 * np.log10(np.sqrt(np.mean(x[i * blk:(i + 1) * blk] ** 2)) + 1e-9) for i in range(nb)])
    rise = np.array([db[i:i + 3].mean() - db[max(0, i - 8):i].mean() if i >= 8 else 0 for i in range(nb)])
    order = np.argsort(rise)[::-1]; drops = []
    for i in order:
        if rise[i] < 6 or len(drops) >= 5:
            break
        if all(abs(i - j) > 40 for j, _ in drops):
            drops.append((i, rise[i]))
    silences = []; run_start = None
    for i, v in enumerate(db):
        if v < -45 and run_start is None:
            run_start = i
        if (v >= -45 or i == nb - 1) and run_start is not None:
            if i - run_start >= 2:
                silences.append([round(run_start * 0.1, 2), round(i * 0.1, 2)])
            run_start = None
    # the final hit: the last strong onset before the tail fades
    strong = [p for p in pt if p < len(x) / SR - 0.2]
    final_hit = float(strong[-1]) if strong else None
    snap = lambda s: round(beat0 + round((s - beat0) / beat) * beat, 3)
    return {
        'file': path, 'duration': round(len(x) / SR, 3), 'bpm': round(bpm, 2), 'beat': round(beat, 4), 'beat0': round(float(beat0), 3),
        'coherence': round(float(coherence), 3),
        'note': 'coherence (16th-note grid fit) above 0.5 means a steady grid; below 0.3, set bpm and beat0 by hand and check them on the loudness curve',
        'drops': [{'t': round(i * 0.1, 2), 'onBeat': snap(i * 0.1), 'rise_dB': round(float(r), 1)} for i, r in drops],
        'silences': silences, 'finalHit': round(final_hit, 3) if final_hit else None,
        'loudness_dB_per_second': [round(float(db[i:i + 10].mean()), 1) for i in range(0, nb, 10)],
    }
