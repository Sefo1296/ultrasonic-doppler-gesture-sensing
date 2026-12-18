"""Experimental radial-equivalent Doppler speed estimator. Read-only WAV input."""
import csv
from datetime import datetime
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import stft
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'captures' / 'ml_dataset'
CARRIERS = (18500, 19000)
MIC = 1  # zero-based: second recorded microphone channel
C = 343.0
WINDOW, HOP, FFT = 8192, 2048, 32768
MIN_SHIFT, MAX_SHIFT = 25, 300
MIN_CONTRAST_DB, MIN_POWER_DBC = 8, -40
MIN_RUN = 3  # consecutive frames; nominal hop 42.7 ms
LABELS = ('LEFT', 'RIGHT', 'TOWARD', 'AWAY', 'IDLE')


def normalize(x):
    if np.issubdtype(x.dtype, np.signedinteger):
        return x.astype(float) / (2 ** (x.dtype.itemsize * 8 - 1))
    if x.dtype == np.uint8:
        return (x.astype(float) - 128) / 128
    return x.astype(float)


def remove_short_runs(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    kept = np.zeros_like(mask)
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a >= MIN_RUN:
            kept[a:b] = True
    return kept


def estimate(x, fs):
    f, t, z = stft(x, fs=fs, window='hann', nperseg=WINDOW,
                   noverlap=WINDOW-HOP, nfft=FFT, boundary=None, padded=False)
    p = np.abs(z)**2
    baseline = t <= 0.4  # before GO at 0.5 s
    if baseline.sum() < 3:
        raise ValueError('Insufficient pre-gesture baseline.')
    results = {}
    for nominal in CARRIERS:
        # Calibrate the stationary carrier peak using the pre-GO frames.
        center_bins = np.flatnonzero(abs(f-nominal) <= 12)
        center = center_bins[np.argmax(np.median(p[center_bins][:, baseline], axis=1))]
        carrier = f[center]
        carrier_power = np.sum(p[abs(f-carrier) <= 12], axis=0)
        idx = np.flatnonzero((abs(f-carrier) >= MIN_SHIFT) & (abs(f-carrier) <= MAX_SHIFT))
        # Relative sideband power; per-bin background from the pre-GO baseline.
        q = p[idx] / np.maximum(carrier_power, 1e-18)
        bg = np.maximum(np.median(q[:, baseline], axis=1), 1e-12)
        contrast = 10 * np.log10(np.maximum(q, 1e-12) / bg[:, None])
        dbc = 10 * np.log10(np.maximum(q, 1e-12))
        # Take the strongest excess-power sideband that passes both gates.
        eligible = (contrast >= MIN_CONTRAST_DB) & (dbc >= MIN_POWER_DBC)
        excess = np.where(eligible, q - bg[:, None], -np.inf)
        peak = np.argmax(excess, axis=0)
        frames = np.arange(t.size)
        active = np.isfinite(excess[peak, frames]) & (t >= 0.5)
        active = remove_short_runs(active)
        shift = f[idx[peak]] - carrier
        velocity = np.where(active, C * shift / (2 * nominal), np.nan)
        results[nominal] = dict(velocity=velocity, active=active,
                                carrier=carrier, shift=np.where(active, shift, np.nan))
    return t, results


def load_records():
    records = []
    for label_file in sorted(DATA.rglob('labels.csv')):
        with label_file.open(encoding='utf-8-sig', newline='') as file:
            reader = csv.DictReader(file)
            rows = list(reader)
        if not rows:
            continue
        names = {k.strip().lower(): k for k in rows[0]}
        label_col = next((names[k] for k in ('gesture','label','class','gesture_label','gesture_type','class_label','direction','movement','action','gesture_name')
                          if k in names and all(str(r[names[k]]).strip().upper() in LABELS for r in rows)), None)
        file_col = next((k for k in rows[0] if any(str(r[k]).strip().lower().endswith('.wav') for r in rows)), None)
        if label_col is None or file_col is None:
            raise ValueError(f'Cannot identify label/WAV columns in {label_file}: {list(names)}')
        wavs = list(label_file.parent.rglob('*.wav'))
        for row in rows:
            name = str(row[file_col]).strip().replace('\\','/').split('/')[-1].lower()
            matched = [p for p in wavs if p.name.lower() == name]
            if len(matched) != 1:
                raise ValueError(f'Cannot uniquely match {name} in {label_file.parent}')
            records.append((label_file.parent.name, row[label_col].strip().upper(), matched[0]))
    if not records:
        raise FileNotFoundError(f'No labeled WAV files found under {DATA}')
    if len({p for _, _, p in records}) != len(records):
        raise ValueError('Duplicate WAV paths in labels.csv')
    return records


def summary(v, active, fs):
    values = abs(v[active])
    return (round(float(np.mean(values)), 3), round(float(np.percentile(values, 95)), 3),
            round(float(np.max(values)), 3), round(float(active.sum()*HOP/fs), 3)) if values.size else (None, None, None, 0.0)


def main():
    records = load_records()
    out = ROOT / 'results' / ('offline_speed_' + datetime.now().strftime('%Y%m%d_%H%M%S'))
    out.mkdir(parents=True, exist_ok=False)
    print(f'Found {len(records)} labeled recordings in {len(set(s for s,_,_ in records))} sessions.')
    print(f'Mic index {MIC}; carriers {CARRIERS}; speed search {MIN_SHIFT}-{MAX_SHIFT} Hz')
    rows, examples = [], {}
    with (out / 'speed_traces.csv').open('w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['session','gesture','wav','carrier_hz','time_s','shift_hz','signed_equivalent_speed_mps','active'])
        for session, label, path in records:
            fs, audio = wavfile.read(path)
            if fs != 48000 or audio.ndim != 2 or audio.shape[1] <= MIC:
                raise ValueError(f'Unexpected WAV format: {path}, {fs}, {audio.shape}')
            t, results = estimate(normalize(audio[:, MIC]), fs)
            for carrier, r in results.items():
                v, a = r['velocity'], r['active']
                avg, p95, peak, duration = summary(v, a, fs)
                rows.append(dict(session=session, gesture=label, wav=path.name, carrier_hz=carrier,
                                 measured_carrier_hz=round(float(r['carrier']), 2), mean_mps=avg,
                                 p95_mps=p95, peak_mps=peak, active_time_s=duration))
                writer.writerows((session,label,path.name,carrier,round(float(tt),4),
                                  round(float(df),3) if ok else '', round(float(vv),4) if ok else '', int(ok))
                                 for tt,df,vv,ok in zip(t,r['shift'],v,a))
            if label not in examples:
                examples[label] = (t, results, path.name)
    with (out / 'speed_summary.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader(); writer.writerows(rows)
    print('\nGesture  Carrier  Detected/Total   Median P95 (m/s)  Median active time (s)')
    for label in LABELS:
        for carrier in CARRIERS:
            group = [r for r in rows if r['gesture']==label and r['carrier_hz']==carrier]
            detected = [r for r in group if r['p95_mps'] is not None]
            med = f"{np.median([r['p95_mps'] for r in detected]):.3f}" if detected else 'n/a'
            dur = f"{np.median([r['active_time_s'] for r in group]):.3f}" if group else 'n/a'
            print(f'{label:8} {carrier:7}  {len(detected):2}/{len(group):2}             {med:>6}              {dur:>6}')
    fig, axes = plt.subplots(len(examples), 1, figsize=(11, 2.6*len(examples)), squeeze=False, sharex=True)
    for ax, label in zip(axes[:,0], (l for l in LABELS if l in examples)):
        t, results, name = examples[label]
        for carrier, r in results.items():
            ax.plot(t, r['velocity'], '.-', label=f'{carrier/1000:g} kHz')
        ax.axhline(0, color='gray', lw=.8); ax.axvline(.5, color='gray', ls='--', lw=.8)
        ax.set_title(f'{label}: {name}'); ax.set_ylabel('Signed equiv.\nspeed (m/s)'); ax.grid(alpha=.25); ax.legend(loc='upper right')
    axes[-1,0].set_xlabel('Time (s)'); fig.tight_layout(); fig.savefig(out/'speed_examples.png', dpi=150); plt.close(fig)
    print(f'\nSaved results: {out}')
    print('Blank speed = no accepted Doppler estimate, not necessarily zero speed.')
    print('These are radial-equivalent speed estimates; no ground-truth speed was recorded.')

if __name__ == '__main__':
    main()
