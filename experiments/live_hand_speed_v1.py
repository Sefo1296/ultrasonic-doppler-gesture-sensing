"""Live dual-carrier Doppler radial-equivalent speedometer (experimental)."""
import argparse
import collections
import queue
import time
import numpy as np

FS = 48000
HOP = 2048
WINDOW = 8192
FFT = 32768
CARRIERS = (18500, 19000)
C = 343.0
MIN_SHIFT, MAX_SHIFT = 25, 220  # avoid overlap between the two 500-Hz-spaced carriers
CONTRAST_DB = 10.0
MIN_DBC = -38.0
MIN_RUN = 3
RELEASE = 5
WARM_FRAMES = int(1.0 * FS / HOP)
CAL_FRAMES = int(2.5 * FS / HOP)
WIN = np.hanning(WINDOW)
FREQ = np.fft.rfftfreq(FFT, 1/FS)


class SpeedEstimator:
    def __init__(self):
        self.reset()

    def reset(self):
        self.frames = 0
        self.cal = []
        self.models = []
        self.runs = [collections.deque(maxlen=MIN_RUN) for _ in CARRIERS]

    @property
    def ready(self):
        return len(self.models) == len(CARRIERS)

    def process(self, samples):
        self.frames += 1
        p = np.abs(np.fft.rfft(samples * WIN, n=FFT))**2
        if self.frames <= WARM_FRAMES:
            return []
        if not self.ready:
            self.cal.append(p)
            if len(self.cal) >= CAL_FRAMES:
                base = np.stack(self.cal)
                for nominal in CARRIERS:
                    centers = np.flatnonzero(abs(FREQ - nominal) <= 12)
                    fc = FREQ[centers[np.argmax(np.median(base[:, centers], axis=0))]]
                    center = np.flatnonzero(abs(FREQ-fc) <= 12)
                    idx = np.flatnonzero((abs(FREQ-fc) >= MIN_SHIFT) & (abs(FREQ-fc) <= MAX_SHIFT))
                    cp = base[:, center].sum(axis=1)
                    q = base[:, idx] / np.maximum(cp[:, None], 1e-18)
                    bg = np.maximum(np.percentile(q, 90, axis=0), 1e-12)
                    self.models.append((fc, center, idx, bg, max(float(np.median(cp)), 1e-18)))
                self.cal.clear()
                print('Calibration complete. Swipe your hand now.', flush=True)
            return []
        candidates = []
        for j, (fc, center, idx, bg, cp0) in enumerate(self.models):
            cp = p[center].sum()
            q = p[idx] / max(cp, 1e-18)
            contrast = 10*np.log10(np.maximum(q, 1e-12)/bg)
            dbc = 10*np.log10(np.maximum(q, 1e-12))
            good = (contrast >= CONTRAST_DB) & (dbc >= MIN_DBC)
            # Reject a frame if the carrier has nearly disappeared.
            if cp < cp0 * 0.01 or not np.any(good):
                self.runs[j].clear()
                continue
            score = np.where(good, q-bg, -np.inf)
            k = int(np.argmax(score))
            shift = float(FREQ[idx[k]] - fc)
            run = self.runs[j]
            # Require successive peaks with consistent sign and broadly similar shift.
            if run and (shift * run[-1][0] <= 0 or abs(shift-run[-1][0]) > 80):
                run.clear()
            run.append((shift, float(score[k])))
            if len(run) == MIN_RUN:
                df = float(np.median([a for a, _ in run]))
                strength = float(np.median([b for _, b in run]))
                candidates.append((j, df, C*abs(df)/(2*CARRIERS[j]), strength))
        return candidates


class GestureStats:
    def __init__(self):
        self.reset()

    def reset(self):
        self.values = []
        self.gap = 0
        self.last = None
        self.count = 0

    def update(self, candidate):
        if candidate is not None:
            self.values.append(candidate[2])
            self.gap = 0
        elif self.values:
            self.gap += 1
            if self.gap >= RELEASE:
                self.last = self.summary()
                self.count += 1
                avg, peak, duration = self.last
                print(f'Swipe {self.count:03d}: average={avg:.2f} m/s | peak={peak:.2f} m/s | accepted time={duration:.2f} s', flush=True)
                self.values.clear()
                self.gap = 0

    def summary(self):
        if self.values:
            return (float(np.mean(self.values)), float(np.max(self.values)), len(self.values)*HOP/FS)
        return self.last


def main():
    import sounddevice as sd
    import matplotlib.pyplot as plt
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=int, default=9)
    parser.add_argument('--output', type=int, default=8)
    parser.add_argument('--mic', type=int, default=1, choices=range(4))
    parser.add_argument('--amplitude', type=float, default=0.15, help='Digital amplitude per speaker (0 to 0.5)')
    args = parser.parse_args()
    if not 0 < args.amplitude <= 0.5:
        parser.error('amplitude must be >0 and <=0.5')
    print(f'Input {args.input}, output {args.output}, mic index {args.mic}; {FS} Hz')
    print('Left speaker 18.5 kHz, right speaker 19 kHz. Keep hand still during calibration.')
    print('Press R or click Recalibrate if the setup changes. Close window to stop audio.')
    sd.check_input_settings(device=args.input, channels=4, samplerate=FS, dtype='float32')
    sd.check_output_settings(device=args.output, channels=2, samplerate=FS, dtype='float32')
    inbox = queue.Queue(maxsize=128)
    phase = 0
    warnings = 0
    dropped = 0
    def callback(indata, outdata, frames, time_info, status):
        nonlocal phase, warnings, dropped
        n = phase + np.arange(frames, dtype=np.float64)
        outdata[:, 0] = args.amplitude * np.sin(2*np.pi*CARRIERS[0]*n/FS)
        outdata[:, 1] = args.amplitude * np.sin(2*np.pi*CARRIERS[1]*n/FS)
        phase = (phase+frames) % FS  # both tones are integer-Hz, continuous at wrap
        if status:
            warnings += 1
        try:
            inbox.put_nowait((indata[:, args.mic].copy(), bool(status)))
        except queue.Full:
            dropped += 1

    estimator = SpeedEstimator()
    stats = GestureStats()
    buffer = np.empty(0)
    history_len = int(8*FS/HOP)
    history = collections.deque([np.nan]*history_len, maxlen=history_len)
    xx = np.arange(-history_len+1, 1)*HOP/FS
    current = None
    seen_dropped = 0
    fig, ax = plt.subplots(figsize=(10, 6))
    fig.subplots_adjust(left=.10,right=.96,bottom=.14,top=.55)
    fig.canvas.manager.set_window_title('Ultrasonic live hand speed')
    fig.text(.5,.96,'LIVE HAND SPEED',ha='center',fontsize=18,weight='bold')
    big = fig.text(.5,.84,'CALIBRATING',ha='center',fontsize=27,weight='bold')
    label = fig.text(.5,.77,'Keep hand still',ha='center',fontsize=11)
    readings = fig.text(.5,.69,'',ha='center',fontsize=11)
    summary = fig.text(.5,.62,'',ha='center',fontsize=12)
    (line,) = ax.plot(xx, list(history), lw=2)
    ax.set(xlim=(xx[0],0),ylim=(0,2.2),xlabel='Seconds before now',ylabel='Radial-equivalent speed (m/s)')
    ax.grid(alpha=.25)
    footer = fig.text(.10,.045,'',fontsize=9)
    from matplotlib.widgets import Button
    button = Button(fig.add_axes([.76,.02,.20,.06]),'Recalibrate (R)')

    def recalibrate(_=None):
        nonlocal buffer, current
        estimator.reset(); stats.reset(); buffer=np.empty(0); current=None
        history.clear(); history.extend([np.nan]*history_len)
        while True:
            try: inbox.get_nowait()
            except queue.Empty: break
        print('Recalibrating. Keep hand still.', flush=True)
    button.on_clicked(recalibrate)
    fig.canvas.mpl_connect('key_press_event',lambda e: recalibrate() if e.key and e.key.lower()=='r' else None)

    def refresh():
        nonlocal buffer, current, seen_dropped
        if dropped != seen_dropped:
            seen_dropped = dropped
            recalibrate()
        latest_candidates = []
        processed = False
        # Limit work per GUI tick so the window remains responsive.
        for _ in range(24):
            try: block, bad = inbox.get_nowait()
            except queue.Empty: break
            if bad:
                buffer = np.empty(0)
                for run in estimator.runs: run.clear()
                stats.update(None); current=None
                history.append(np.nan)
                continue
            buffer = np.concatenate((buffer, block))
            while len(buffer) >= WINDOW:
                latest_candidates = estimator.process(buffer[:WINDOW])
                buffer = buffer[HOP:]
                processed = True
                current = max(latest_candidates,key=lambda a:a[3],default=None)
                if estimator.ready:
                    stats.update(current)
                    history.append(current[2] if current else np.nan)
        if not estimator.ready:
            big.set_text('CALIBRATING')
            label.set_text(f'Keep still: {min(100,100*estimator.frames/(WARM_FRAMES+CAL_FRAMES)):.0f}%')
            readings.set_text('')
        elif current is None:
            big.set_text('-- m/s')
            label.set_text('No reliable motion detected')
            readings.set_text('')
        else:
            j, df, speed, _ = current
            big.set_text(f'{speed:.2f} m/s')
            label.set_text(f'{CARRIERS[j]/1000:g} kHz carrier | Doppler shift {df:+.1f} Hz')
            if processed:
                vals={a[0]:a[2] for a in latest_candidates}
                read=lambda k: f'{vals[k]:.2f} m/s' if k in vals else '--'
                readings.set_text(f'18.5 kHz: {read(0)}     |     19 kHz: {read(1)}')
        s = stats.summary()
        summary.set_text(('Current' if stats.values else 'Last swipe')+f': avg {s[0]:.2f} | peak {s[1]:.2f} m/s | active {s[2]:.2f} s' if s else 'Swipe statistics will appear here')
        line.set_ydata(list(history))
        footer.set_text(f'Audio warnings: {warnings} | dropped blocks: {dropped} | 25–220 Hz search')
        fig.canvas.draw_idle()
    timer = fig.canvas.new_timer(interval=50)
    timer.add_callback(refresh)
    try:
        with sd.Stream(device=(args.input,args.output),samplerate=FS,blocksize=HOP,
                       channels=(4,2),dtype='float32',callback=callback):
            timer.start()
            plt.show()
    finally:
        timer.stop()
        print(f'Stopped. Audio warnings: {warnings}; dropped blocks: {dropped}.',flush=True)


if __name__ == '__main__':
    main()
