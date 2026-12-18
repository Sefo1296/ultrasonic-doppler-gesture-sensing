"""Guided V4 protocol: resume at a trial number, per-channel quality diagnostics, no forced retakes. Uses unchanged V2 detector.
Run from experiments/. No prior files or trained models are modified.
"""
import argparse
import collections
import time
import numpy as np

FS = 48000
HOP = 2048
WINDOW = 12288
FFT = 32768
CARRIERS = (18500, 19000)
C = 343.0
MIN_SHIFT, MAX_SHIFT = 15, 220  # avoid overlap between the two 500-Hz-spaced carriers
CONTRAST_DB = 7.0
MIN_DBC = -43.0
MIN_RUN = 2
RELEASE = 5
MIN_EVENT_FRAMES = 4
DIRECTION_RATIO = 1.5
MIN_DIRECTION_VOTES = 3
DIRECTION_SHARE = 0.70
WARM_FRAMES = int(1.0 * FS / HOP)
CAL_FRAMES = int(2.5 * FS / HOP)
WIN = np.hanning(WINDOW)
FREQ = np.fft.rfftfreq(FFT, 1/FS)


class SpeedEstimator:
    def __init__(self, contrast_db=CONTRAST_DB, min_dbc=MIN_DBC):
        self.contrast_db = contrast_db
        self.min_dbc = min_dbc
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
                pass  # guided test controls prompts
            return []
        candidates = []
        for j, (fc, center, idx, bg, cp0) in enumerate(self.models):
            cp = p[center].sum()
            q = p[idx] / max(cp, 1e-18)
            contrast = 10*np.log10(np.maximum(q, 1e-12)/bg)
            dbc = 10*np.log10(np.maximum(q, 1e-12))
            good = (contrast >= self.contrast_db) & (dbc >= self.min_dbc)
            # Reject a frame if the carrier has nearly disappeared.
            if cp < cp0 * 0.01 or not np.any(good):
                self.runs[j].clear()
                continue
            score = np.where(good, np.maximum(q-bg, 0), 0.0)
            # A competing opposite sideband makes the sign unreliable; speed
            # may still be useful. Compare excess peak powers, not carrier power.
            pos = float(np.max(score[FREQ[idx] > fc], initial=0.0))
            neg = float(np.max(score[FREQ[idx] < fc], initial=0.0))
            sign_clear = max(pos, neg) >= DIRECTION_RATIO * max(min(pos, neg), 1e-18)
            k = int(np.argmax(score))
            shift = float(FREQ[idx[k]] - fc)
            run = self.runs[j]
            # Require successive peaks with consistent sign and broadly similar shift.
            if run and (shift * run[-1][0] <= 0 or abs(shift-run[-1][0]) > 80):
                run.clear()
            run.append((shift, float(score[k]), sign_clear))
            if len(run) == MIN_RUN:
                df = float(np.median([a[0] for a in run]))
                strength = float(np.median([a[1] for a in run]))
                candidates.append((j, df, C*abs(df)/(2*CARRIERS[j]), strength, all(a[2] for a in run)))
        return candidates


# Empirical sign convention from earlier dual-tone experiments. Not valid
# everywhere in the sensing field. Do not infer direction from one carrier.
DIRECTION_MAP = {(1, 1): 'TOWARD', (-1, -1): 'AWAY',
                 (1, -1): 'LEFT', (-1, 1): 'RIGHT'}


def frame_direction(candidates):
    by_carrier = {a[0]: a for a in candidates}
    if len(by_carrier) != 2 or not all(a[4] for a in by_carrier.values()):
        return 'UNKNOWN'
    signs = tuple(1 if by_carrier[j][1] > 0 else -1 for j in (0, 1))
    return DIRECTION_MAP[signs]


from pathlib import Path
from datetime import datetime
import csv
import json
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
PRE = 3.0
POST = 3.5
TOTAL = PRE + POST
# Each horizontal path stays on one side of the laptop. Depth paths
# stay aligned with the named speaker, rather than crossing the center.
PATHS = [
    ('LEFT', 'LEFT', 'MIDDLE', 'LEFT SPEAKER', 'Move horizontally to your left.'),
    ('RIGHT', 'LEFT', 'LEFT SPEAKER', 'MIDDLE', 'Move horizontally to your right.'),
    ('RIGHT', 'RIGHT', 'MIDDLE', 'RIGHT SPEAKER', 'Move horizontally to your right.'),
    ('LEFT', 'RIGHT', 'RIGHT SPEAKER', 'MIDDLE', 'Move horizontally to your left.'),
    ('TOWARD', 'LEFT', 'FAR LEFT', 'NEAR LEFT', 'Move toward laptop along the left speaker line.'),
    ('AWAY', 'LEFT', 'NEAR LEFT', 'FAR LEFT', 'Move away from laptop along the left speaker line.'),
    ('TOWARD', 'RIGHT', 'FAR RIGHT', 'NEAR RIGHT', 'Move toward laptop along the right speaker line.'),
    ('AWAY', 'RIGHT', 'NEAR RIGHT', 'FAR RIGHT', 'Move away from laptop along the right speaker line.'),
]
SPEEDS = [('SLOW', 1.5), ('NORMAL', 0.75), ('FAST', 0.30)]


def trials():
    result = []
    for speed, timing in SPEEDS:
        result.append(('IDLE', 'CENTER', 'MIDDLE', 'MIDDLE', 'Keep completely still.', 'STILL', 0.0))
        result.extend((*p, speed, timing) for p in PATHS)
    return result


def write_csv(path, fields, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def append_csv(path, row):
    header = not path.exists()
    with path.open('a', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if header:
            w.writeheader()
        w.writerow(row)


def summarize_event(frames):
    vals = np.array([r['selected_speed_mps'] for r in frames])
    votes = collections.Counter(r['direction'] for r in frames if r['direction'] != 'UNKNOWN')
    label = 'UNKNOWN'
    if votes:
        best, n = votes.most_common(1)[0]
        if n >= MIN_DIRECTION_VOTES and n / sum(votes.values()) >= DIRECTION_SHARE:
            label = best
    return dict(direction=label, accepted_frames=len(frames),
                onset_s=round(frames[0]['time_from_go_s'], 4),
                end_s=round(frames[-1]['time_from_go_s'], 4),
                active_time_s=round(len(frames)*HOP/FS, 4),
                span_s=round(frames[-1]['time_from_go_s']-frames[0]['time_from_go_s']+HOP/FS, 4),
                average_mps=round(float(vals.mean()), 4),
                peak_mps=round(float(vals.max()), 4),
                p95_mps=round(float(np.percentile(vals, 95)), 4),
                votes=json.dumps(dict(votes), sort_keys=True))


def analyze(audio, estimator, mic, go_sample):
    # Do not use expected direction or speed in analysis. Same calibrated
    # estimator and release/acceptance settings as V2.
    for run in estimator.runs:
        run.clear()
    frames, events, active = [], [], []
    gap = rejected = 0
    def close_event():
        nonlocal active, gap, rejected
        if len(active) >= MIN_EVENT_FRAMES:
            events.append(summarize_event(active))
        elif active:
            rejected += 1
        active = []
        gap = 0
    for start in range(0, len(audio)-WINDOW+1, HOP):
        t = (start+WINDOW/2-go_sample)/FS
        candidates = estimator.process(audio[start:start+WINDOW, mic])
        chosen = max(candidates, key=lambda a:a[3], default=None)
        by = {a[0]:a for a in candidates}
        row = dict(time_from_go_s=round(t, 5), direction=frame_direction(candidates),
                   selected_speed_mps=chosen[2] if chosen else '',
                   selected_carrier_hz=CARRIERS[chosen[0]] if chosen else '')
        for j,f in enumerate(CARRIERS):
            a = by.get(j)
            row.update({f'shift_{f}_hz':a[1] if a else '',
                        f'speed_{f}_mps':a[2] if a else '',
                        f'excess_power_{f}':a[3] if a else '',
                        f'sign_clear_{f}':int(a[4]) if a else ''})
        frames.append(row)
        # Preserve pre-GO data in the trace, but score only after GO.
        if t < 0:
            continue
        if chosen is not None:
            active.append(row)
            gap = 0
        elif active:
            gap += 1
            if gap >= RELEASE:
                close_event()
    if active:
        close_event()
    return frames, events, rejected


class Recorder:
    def __init__(self, amp):
        self.amp = amp
        self.phase = 0
        self.take = None
        self.warnings = 0

    def callback(self, indata, outdata, frames, time_info, status):
        n = self.phase + np.arange(frames, dtype=np.float64)
        for j, f in enumerate(CARRIERS):
            outdata[:, j] = self.amp*np.sin(2*np.pi*f*n/FS)
        self.phase = (self.phase + frames) % FS
        if status:
            self.warnings += 1
        take = self.take
        if take is not None and take['n'] < take['target']:
            if status:
                take['warnings'].append(str(status))
            take['blocks'].append(indata.copy())
            take['n'] += frames

    def record(self, duration, go_after=None, countdown=False):
        take = dict(n=0, target=round(duration*FS), blocks=[], warnings=[])
        self.take = take
        started = time.monotonic()
        go_sample = None
        cues = collections.deque([(go_after-3, "3..."), (go_after-2, "2..."), (go_after-1, "1...")]) if countdown and go_after is not None else collections.deque()
        try:
            while take['n'] < take['target']:
                while cues and take['n'] >= round(cues[0][0]*FS):
                    print(cues.popleft()[1], flush=True)
                if go_after is not None and go_sample is None and take['n'] >= go_after*FS:
                    go_sample = take['n']
                    print('>>> GO! <<<', flush=True)
                if time.monotonic()-started > duration+6:
                    raise RuntimeError('Audio stopped or is not delivering samples.')
                time.sleep(.005)
        finally:
            self.take = None
        audio = np.concatenate(take['blocks'],axis=0)[:take['target']]
        if go_after is not None and go_sample is None:
            raise RuntimeError('GO prompt was missed. Retry trial.')
        return audio, go_sample, take['warnings']


def main():
    import sounddevice as sd
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=int, default=9)
    p.add_argument('--output', type=int, default=8)
    p.add_argument('--mic', type=int, default=1, choices=range(4))
    p.add_argument('--amplitude', type=float, default=.075, help='Output tone amplitude; half of V3 by default.')
    p.add_argument('--start-trial', type=int, choices=range(1,28), default=1, metavar='1-27', help='Start at this trial in a NEW session with fresh calibration.')
    p.add_argument('--sensitivity', choices=['high','normal','low'], default='high')
    args = p.parse_args()
    if not 0 < args.amplitude <= .5:
        p.error('amplitude must be >0 and <=0.5')
    contrast, dbc = {'normal':(10.,-38.), 'high':(7.,-43.), 'low':(13.,-35.)}[args.sensitivity]
    sd.check_input_settings(device=args.input, channels=4, samplerate=FS, dtype='float32')
    sd.check_output_settings(device=args.output, channels=2, samplerate=FS, dtype='float32')
    session = ROOT/'captures'/'speed_direction_validation_v4'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    session.mkdir(parents=True)
    print('\nGUIDED HAND SPEED & DIRECTION TEST | V4 protocol / V2 detector | 27 trials')
    print('Both tones always ON: left=18.5 kHz, right=19 kHz. Mic index:', args.mic)
    print('Choose LEFT or RIGHT hand separately for EVERY trial; keep it vertical, palm facing RIGHT.')
    print('MIDDLE / LEFT SPEAKER / RIGHT SPEAKER: align horizontally with these points,')
    print('at a fixed height and fixed depth (e.g. 20 cm in front of laptop edge).')
    print('For depth: NEAR=10 cm, FAR=30 cm in front of edge, aligned with named speaker.')
    print('Use the same endpoints each time; never return until STOP. No extra movement.')
    print('After GO, do ONE movement, then stay still until STOP.')
    print('Speed targets specify the entire FROM-to-TO travel time, not a pause or return swipe.')
    print('Targets are instructions only; they are not measured ground truth.')
    print('Use a ruler to mark the endpoints if possible. Depth travel is nominally 20 cm.')
    print('Files saved to:', session)
    print(f'Starting at trial {args.start_trial}/27; earlier sessions are NOT modified.')
    print(f'Tone amplitude: {args.amplitude:g}. Confirmed trials advance even with quality flags.')
    print('Only a manual R repeats a trial. Clipping and warnings are saved separately.')
    distances = {}
    for side in ('LEFT', 'RIGHT'):
        while True:
            val = input(f'Horizontal MIDDLE to {side} SPEAKER distance in cm (Enter = approximate 15 cm): ').strip()
            try:
                cm = float(val) if val else 15.0
                if not 0 < cm <= 100:
                    raise ValueError
                distances[side] = (cm, 'user_entered' if val else 'assumed')
                break
            except ValueError:
                print('Enter a positive distance in cm (up to 100).')
    print('Keep volume fixed at your usual safe setting. No other audio playing.')
    input('Press Enter to start stationary calibration; then keep still... ')
    recorder = Recorder(args.amplitude)
    estimator = SpeedEstimator(contrast, dbc)
    accepted = []
    config = dict(vars(args), sampling_hz=FS, input_channels=4, carriers_hz=CARRIERS,
                  hand='recorded per attempt', orientation='vertical, palm faces RIGHT', pre_s=PRE, post_s=POST,
                  protocol_version=4, horizontal_distances_cm=distances, depth_distance_cm=20.0,
                  target_durations_s=dict(SPEEDS),
                  fft=FFT, window=WINDOW, hop=HOP, contrast_db=contrast, min_dbc=dbc,
                  min_shift_hz=MIN_SHIFT,max_shift_hz=MAX_SHIFT,
                  direction_map={str(k):v for k,v in DIRECTION_MAP.items()},
                  geometry='see printed instructions; endpoints approximate; hand recorded per attempt')
    (session/'config.json').write_text(json.dumps(config,indent=2),encoding='utf-8')
    try:
        with sd.Stream(device=(args.input,args.output), samplerate=FS, blocksize=HOP,
                       channels=(4,2), dtype='float32', callback=recorder.callback):
            # Stream starts before calibration so the audio chain settles.
            time.sleep(.75)
            print('Calibrating: stay still...', flush=True)
            cal, _, warn = recorder.record(4.5)
            wavfile.write(session/'calibration.wav', FS, cal.astype(np.float32))
            cal_clip = np.sum(np.abs(cal)>=.999, axis=0)
            print('Calibration near-full-scale samples by mic:', cal_clip.tolist())
            if warn or cal_clip[args.mic]:
                raise RuntimeError('Calibration warning or clipping on the analysis mic. Lower Windows microphone input level or output amplitude, then restart at the same trial.')
            if np.any(cal_clip):
                print('Warning: other microphone channels reached full scale; analysis mic is clean.')
            for start in range(0,len(cal)-WINDOW+1,HOP):
                estimator.process(cal[start:start+WINDOW,args.mic])
                if estimator.ready:
                    break
            if not estimator.ready:
                raise RuntimeError('Calibration did not complete.')
            print('Calibration complete. Measured carriers:', [round(m[0],2) for m in estimator.models])
            for number, trial in enumerate(trials(),1):
                if number < args.start_trial:
                    continue
                label, side, origin, destination, instruction, speed, timing = trial
                if label == 'IDLE':
                    distance_cm, distance_source = 0.0, 'stationary'
                elif label in ('LEFT', 'RIGHT'):
                    distance_cm, distance_source = distances[side]
                else:
                    distance_cm, distance_source = 20.0, 'nominal_depth'
                target_mps = distance_cm / 100 / timing if timing else 0.0
                attempt = 0
                while True:
                    attempt += 1
                    print(f'\n[{number:02d}/27 | attempt {attempt}] {label} | {side} | {speed}')
                    print(f'  FROM: {origin}  -->  TO: {destination}')
                    print(f'  ACTION: {instruction}')
                    if label == 'IDLE':
                        print(f'  SPEED: STILL (0 m/s) | Hold your hand still for the entire {POST:.1f} s after GO.')
                    else:
                        print(f'  REQUIRED SPEED: {speed} | Complete the full movement in about {timing:.2f} s.')
                        print(f'  TARGET: ~{target_mps:.2f} m/s (path length {distance_cm:g} cm; {distance_source}).')
                        print('  Move once at that speed, then hold your hand at TO until STOP.')
                    while True:
                        h = input('  Which hand will you use for THIS trial? [L=left / R=right / Q=quit]: ').strip().upper()
                        if h == 'Q':
                            raise KeyboardInterrupt
                        if h in ('L', 'LEFT', 'R', 'RIGHT'):
                            hand = 'LEFT' if h in ('L', 'LEFT') else 'RIGHT'
                            break
                        print('  Please enter L or R.')
                    print(f'  HAND: {hand} | Palms face RIGHT; hand vertical.')
                    print(f'  GET READY: {origin} --> {destination} | {speed}')
                    command = input('  Position your hand at FROM. Press Enter to start countdown (q=quit): ').strip().lower()
                    if command == 'q':
                        raise KeyboardInterrupt
                    print('READY... keep still.',flush=True)
                    audio, go, warn = recorder.record(TOTAL, PRE, countdown=True)
                    print('STOP. You can relax now.',flush=True)
                    stem = f'{number:02d}_{label}_{side}_{speed}_a{attempt:02d}'
                    wavfile.write(session/(stem+'.wav'),FS,audio.astype(np.float32))
                    trace, events, rejected = analyze(audio,estimator,args.mic,go)
                    write_csv(session/(stem+'_trace.csv'), list(trace[0]), trace)
                    for k,e in enumerate(events,1):
                        append_csv(session/'events.csv',dict(trial=number,attempt=attempt,file=stem+'.wav',event=k,**e))
                    primary = max(events,key=lambda e:e['accepted_frames'],default={})
                    prediction = ('IDLE' if not events else events[0]['direction'] if len(events)==1 else 'MULTIPLE')
                    clip_by_mic = np.sum(np.abs(audio)>=.999, axis=0)
                    clipping = int(clip_by_mic.sum())
                    mic_clipping = int(clip_by_mic[args.mic])
                    quality = 'AUDIO_WARNING' if warn else 'ANALYSIS_MIC_CLIP' if mic_clipping else 'OTHER_MIC_CLIP' if clipping else 'CLEAN'
                    # Confirm execution before revealing predictions, to avoid biased retakes.
                    answer = input('Did you follow the requested path and speed? Enter=yes, r=redo, q=quit: ').strip().lower()
                    while answer not in ('','y','yes','r','q'):
                        answer=input('Enter/yes, r or q: ').strip().lower()
                    if answer in ('y','yes'):
                        answer = ''
                    print(f'  Requested: {speed} (~{target_mps:.2f} m/s path-speed target) | Hand: {hand}')
                    print(f'  Expected: {label} | Detected: {prediction} | events: {len(events)} | rejected short: {rejected}')
                    if primary:
                        print('  Main event: {direction} | avg={average_mps:.3f} m/s | peak={peak_mps:.3f} m/s | active={active_time_s:.3f}s | votes={votes}'.format(**primary))
                    else:
                        print('  No accepted movement; speed unavailable.')
                    for f in CARRIERS:
                        usable=[r[f'shift_{f}_hz'] for r in trace if r['time_from_go_s']>=0 and r[f'shift_{f}_hz']!='']
                        print(f'  {f} Hz: + frames={sum(x>0 for x in usable)}, - frames={sum(x<0 for x in usable)}')
                    print(f'  Audio warnings={len(warn)}, clipped samples={clipping}')
                    print(f'  Clipped samples by mic: {clip_by_mic.tolist()} | analysis mic {args.mic}: {mic_clipping} | quality: {quality}')
                    valid = answer==''
                    if valid and quality != 'CLEAN':
                        print('  Quality flag saved. Continuing; no forced retake.')
                    row = dict(trial=number,attempt=attempt,file=stem+'.wav',expected=label,side=side,
                               origin=origin,destination=destination,speed_instruction=speed,hand=hand,
                               target_duration_s=timing,target_path_cm=distance_cm,target_path_speed_mps=round(target_mps,4),
                               distance_source=distance_source,
                               go_sample=go,prediction=prediction,primary_direction=primary.get('direction',''),
                               event_count=len(events),rejected_short_events=rejected,
                               average_mps=primary.get('average_mps',''),peak_mps=primary.get('peak_mps',''),
                               p95_mps=primary.get('p95_mps',''),active_time_s=primary.get('active_time_s',''),
                               votes=primary.get('votes',''),audio_warnings=len(warn),clipped_samples=clipping,
                               analysis_mic_clipped_samples=mic_clipping,
                               clipped_by_mic=json.dumps(clip_by_mic.tolist()),quality_flag=quality,
                               analysis_audio_clean=int(not warn and not mic_clipping),
                               all_channels_clean=int(not warn and not clipping),
                               accepted_execution=int(valid),execution_response=answer or 'accept')
                    append_csv(session/'trial_summary.csv',row)
                    if answer=='q':
                        raise KeyboardInterrupt
                    if valid:
                        accepted.append(row)
                        break
                    print('Attempt retained in log; repeating this trial.')
    except KeyboardInterrupt:
        print('\nStopped by user. Completed attempts are saved.')
    finally:
        print('\n=== CONFIRMED EXECUTION SUMMARY (QUALITY FLAGS INCLUDED) ===')
        for r in accepted:
            print(f"{r['trial']:02d} {r['expected']:6} {r['side']:6} {r['speed_instruction']:6} {r['hand']:5} target={r['target_path_speed_mps']:.2f} -> {r['prediction']:8} | avg={r['average_mps']} peak={r['peak_mps']} | events={r['event_count']} | {r['quality_flag']}")
        correct = sum(r['expected']==r['prediction'] for r in accepted)
        moves = [r for r in accepted if r['expected']!='IDLE']
        idle = [r for r in accepted if r['expected']=='IDLE']
        clean = [r for r in accepted if r['analysis_audio_clean']]
        strict = [r for r in accepted if r['all_channels_clean']]
        print(f'Exact trial matches, all confirmed: {correct}/{len(accepted)} (includes quality-flagged trials).')
        print(f"Exact trial matches, clean analysis mic and no warnings: {sum(r['expected']==r['prediction'] for r in clean)}/{len(clean)}")
        print(f"Exact trial matches, all four channels clean and no warnings: {sum(r['expected']==r['prediction'] for r in strict)}/{len(strict)}")
        print('MULTIPLE/UNKNOWN or IDLE on a movement count as errors. Quality-flagged trials remain saved.')
        print(f"Movement trials with accepted events: {sum(r['event_count']>0 for r in moves)}/{len(moves)}")
        print(f"IDLE trials with false events: {sum(r['event_count']>0 for r in idle)}/{len(idle)}")
        print('Total stream warnings:',recorder.warnings)
        print('Saved:',session)
        print('Measured average/peak speeds are radial-equivalent. Target speeds are instructions only, not ground truth.')

if __name__ == '__main__':
    main()
