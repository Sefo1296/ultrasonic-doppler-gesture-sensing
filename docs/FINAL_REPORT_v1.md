# Doppler Studio · Engineering report v1.0

**16 December 2026 · Electronics and Communication Engineering**
Saif Eldin Hany · Amr Mohamed · Mohamed Alaa

## Release assessment

The application is ready for a supervised laptop trial. The default combines automatic motion detection on four inputs with an event Random Forest using microphone indices 2 and 3. It correctly resolved **24 of 27** accepted November 20 trials, including three stationary trials. The old detector resolved 12. The new system still generated two extra events and confused one fast LEFT with TOWARD.

**This is a development replay from one participant.** The recordings helped identify failure modes, select the gate and compare models. There is no fresh independent test, measured velocity reference or verified live recognition rate. The fixed-window four-channel forest achieved 25/27 with information about trial boundaries unavailable in free-running use.

![Doppler Studio running on Windows with the built-in synthetic sequence](screens/monitor.png)

## What was evaluated

| Corpus | Treatment |
|---|---|
| November 6, sessions 015202 and 021610 | 50 approved, 25 per session, five per class per session. Active labels only. First-session hands remain UNKNOWN. Train on each session and predict the other. |
| November 20, V3 192328 and V4 200543 | Eight and nineteen accepted main trials, respectively. Score all 27. Each has 312,000 samples at 48 kHz. GO sample 145,408 leaves 3.4707 s after GO. The amplitude changed from 0.15 to 0.075. |
| Other archive contents | Three pilot takes and 13 retakes scored separately. Three additional WAVs were calibration captures. All 46 files reconciled. |
| Earlier exploratory files | Two NPZ sessions, early LR WAVs, incomplete labeled folders and the early 18:56 pilot were excluded from supervised work. |

The reader normalizes Windows ZIP paths and reads members directly. It rejects oversized, duplicate and unsafe names, checks local copies where present and hashes normalized PCM. No identical PCM was found within or across the two corpora. All windows and views belong to one recording. Session, hand, expected direction, path and filename are excluded from feature vectors. Guided event scoring starts at the recorded cue. Whole-trial comparisons use GO minus 0.5 s through GO plus 3.0 s. The 50 original examples use the entire file for whole-trial models. Normalization learned by SVM and logistic regression is fitted only on each training fold.

## Signal chain and architecture

```text
48 kHz stereo table  →  full-duplex callback  →  bounded audio queue
                                                        ↓
File replay or generated fixture  ───────────→  common stream engine
                                                        ↓
                                      coherent IQ for 4 mics × 2 tones
                                                        ↓
                              quality masks, signed shifts, event state
                                         ↙              ↓              ↘
                         radial estimates       DSP sign evidence      ML event crop
                                         ↘              ↓              ↙
                                       event record and GUI signals
                                                        ↓
                              monitor, guided log, replay, local slides
```

The callback plays phase-continuous 18.5 and 19.0 kHz tables with ramps and copies 1,536-sample blocks to a 16-block queue. No FFT, inference or file writes run in the callback. The worker stops on stale input and resets on discontinuities. Lost intervals never contribute to displacement. Live recording is off. The desktop requires explicit audio readiness. Replay opens no stream.

The channelizer mixes each path to complex baseband with a 4 ms Hann low-pass kernel, advancing 1 ms per complex sample. The estimator removes weighted complex DC, measures a residual center from phase increments and analyzes 256 ms Hann windows with a 32 ms hop. The 512-point FFT has 1.953 Hz spacing. Its denser grid helps peak interpolation. The actual time aperture still limits resolution. Search bins are 7.8125–218.75 Hz in magnitude and do not overlap the neighboring carrier. Very small projected motion remains hard to separate from clutter.

Noise and carrier references come from stationary calibration, normally 1.6 s, shortened to about 0.4 s for legacy trials. The background adapts only in quiet frames. Carrier loss, low SNR, excessive clipping and weak sideband evidence suppress paths. Highly correlated inputs share gate weight. Candidate activation uses a raised near-carrier floor, with a lower continuation threshold. Seven accepted hops are required. Six missing hops end an established event, with shorter rejection for isolated starts, a two-hop cooldown and a four-second limit. A direction uses time-integrated upper/lower powers or a separate classifier on the event plus 160 ms on each side. Invalid context or inadequate quality can yield UNKNOWN.

The first permissive event gate produced many long tails and duplicates. Its weak-channel RF resolved only 27/50. Raising the onset and continuation requirements by 10 dB relative to that version improved segmentation. This adjustment used diagnostic recordings, which limits the independence of the resulting fold scores. No fresh evaluation set was used. The implementation keeps separated events separate even where merging would raise the reported score.

## Primary comparison

Strict scores include every accepted trial. Coverage is the fraction returning one of the five classes. Conditional accuracy considers only those five-class outputs. A no-event movement is a miss. A trial containing more than one event is MULTIPLE, even when one is correct.

| System | Exact | Strict | Coverage | Conditional | Macro F1 |
|---|---:|---:|---:|---:|---:|
| Historical single-mic V2 | 12/27 | 44.4% | 44.4% | 100% | 0.608 |
| Current integrated DSP | 20/27 | 74.1% | 92.6% | 80% | 0.788 |
| **Event RF, mics 2 and 3** | **24/27** | **88.9%** | **92.6%** | **96%** | **0.927** |
| Whole 3.5 s RF, four mics | 25/27 | 92.6% | 100% | 92.6% | 0.931 |

The historical source and calibration files reproduced every original prediction across all 43 attempts. The recorded V2 main trial outcomes include eight UNKNOWN and seven MULTIPLE. Its movement-only exact count is 9/24. The default event RF improves that to 21/24. For scale, a simple Wilson 95% interval for 24/27 is 71.9–96.1% if trials were independent. Repeated measures of one participant and development selection make this unsuitable as a population interval.

![Measured development results shown by the Validation screen](screens/validation.png)

**Errors.** Trials 15 and 17, both normal TOWARD, each contained a second event. The late burst on 15 extends to EOF. On 17 the second interval has weak sign contrast. Their physical causes cannot be inferred reliably from the WAVs. Trial 23, fast right speaker to middle, was classified TOWARD. By contrast, trial 13 was originally MULTIPLE and the new sign rule said AWAY. The default classifier recognized RIGHT there.

| Breakdown | Correct / attempted |
|---|---|
| Direction | LEFT 5/6, RIGHT 6/6, TOWARD 4/6, AWAY 6/6, IDLE 3/3 |
| Instructed tier | Slow 8/8, normal 6/8, fast 7/8, still 3/3 |
| Hand | Left hand 12/13, right hand 12/14 |
| Lateral paths | Right speaker → middle 2/3. Each of the other three paths 3/3. |
| Depth paths | Each far → near path 2/3. Each near → far path 3/3. |
| Guided version | V3 main 8/8, V4 main 16/19, V4 excluding clips 13/16 |
| Diagnostic only | Pilot 1/3, retakes 10/13. These attempts are related to other trials and excluded from the primary denominator. |

Movement produced at least one event on 24/24 trials. Two trials produced extras. The three IDLE windows contained zero false events in only **10.412 seconds** after GO. The empirical rate of zero over that exposure cannot substantiate a target below one per minute. Main files logged zero audio warnings. Near-full-scale sample counts on microphones 0–3 were [0,3,0,0] on trial 16, [4,1,0,0] on 25 and [0,1,0,0] on 27. All were retained. More conservative input guards rejected some models relying on the stronger channels.

## Channel, window and classifier comparisons

**Channel correlation matters.** The raw correlation between mics 2 and 3 ranged from 0.99962 to 0.99996 across the 27 trials. They are nearly redundant. This observation does not establish physical microphone routing. Their weaker raw carrier levels still preserved useful directional features.

Using the same boundaries with one microphone's directional evidence at a time gave 15, 19, 21 and 21 correct out of 27 for inputs 0–3. Grouping 0/1 yielded 16 and 2/3 yielded 21. Using all paths yielded 20. With 128, 192 and 256 ms IQ windows, the DSP classified 21, 21 and 20 of 27. The longer default retains access to the lowest shifts and matches the event training pipeline. It did not maximize standalone direction hits.

A separate whole-post-GO STFT analysis assumes movement is known. With a 12,288-sample Hann window, 2,048 hop, upper cutoff 220 Hz and no zero padding, compare summed positive vs negative power independently per tone. Excluding offsets through 12 or 15 Hz gave **21, 21, 22, 22 of 24** across the four microphones. At 8 Hz this fell to 18, 19, 21, 21. The prior weaker-channel result was reproduced under these explicit masks. The earlier 19/24 for both stronger inputs was not exactly replicated with the same mask. At 12 Hz, each individual carrier sign on mic 2 matched the ideal sign on 23/24 movements. One sign cannot distinguish four labels.

**Model grid.** Each entry is correct out of 50 on November 6 followed by correct out of 27 on November 20. The latter uses separate all-50 fits. All entries below use scikit-learn 1.9.1. LR denotes scaled, regularized logistic regression.

| Window and mics | RF | RBF-SVM | LR |
|---|---:|---:|---:|
| Whole, 0/1 | 47 · 24 | 47 · 18 | 50 · 23 |
| Whole, 2/3 | 50 · 22 | 41 · 7 | 48 · 19 |
| Whole, all | 50 · 25 | 46 · 8 | 50 · 23 |
| Event, 0/1 | 46 · 20 | 45 · 20 | 42 · 21 |
| Event, 2/3 | 48 · 24 | 47 · 24 | 48 · 22 |
| Event, all | 47 · 21 | 47 · 20 | 47 · 20 |

The approved notebook and shared extractor agreed exactly on all 3,400 values in order. With scikit-learn 1.6.1, the approved RF reproduced 49/50 and macro F1 0.9799. SVM reproduced 47/50 and 0.9407. With 1.9.1 the RF changed to 47/50, adding two LEFT → AWAY errors in the first session. The historical Colab environment is unknown. Version sensitivity is demonstrated here without attributing the difference to a particular internal change.

## Transfer experiment

We pretrained a compact convolutional encoder on 480 tablet digit spectrograms from eight users of [ISAC-Gesture-Demo](https://github.com/ISAC-GROUP/ISAC-Gesture-Demo) and held out two users, scoring 83/120 on digits. See [ISAC-Gesture](https://github.com/ISAC-GROUP/ISAC-Gesture) by IPMC, Shenzhen University, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and [PreGesNet](https://doi.org/10.1109/TMC.2024.3419556). We converted images to grayscale and resized them. Unknown physical axes restrict this to image representation transfer. A fresh local five-class head consumes eight ordered views of one recording. All weights were fine-tuned on local training folds. No source gesture was relabeled as a local direction.

| Seed | Scratch, November 6 | Transfer, November 6 | Scratch, November 20 | Transfer, November 20 |
|---|---:|---:|---:|---:|
| 17 | 49/50 | 50/50 | 22/27 | 22/27 |
| 42 | 49/50 | 50/50 | 24/27 | 23/27 |
| 73 | 50/50 | 50/50 | 23/27 | 23/27 |

These seeds reuse the same recordings. Multiplying the sample count by three would overstate the evidence. The small original-fold gains do not carry over consistently. The comparable four-channel whole-window forest classified 25/27. The CNN remains a research artifact. Additional references including [DuG](https://www.sciencedirect.com/science/article/pii/S0020025519306048), [UltrasonicGS](https://pmc.ncbi.nlm.nih.gov/articles/PMC9966078/) and [MilliSonic](https://homes.cs.washington.edu/~gshyam/Papers/millisonic.pdf) informed the focus on dual paths, domain compatibility and limits of uncalibrated ranging.

## Speed, displacement and observability

For a moving reflector, a positive frequency shift indicates decreasing total transmitter–hand–receiver path length. Using c = 343 m/s, the signed radial-equivalent velocity is c × Δf / (2 f₀). At 19 kHz a 100 Hz shift gives approximately 0.903 m/s. The live speed is the larger absolute valid carrier projection after robust channel selection and short median smoothing. Its sign is retained separately in the shift traces.

The event integral uses one carrier chosen by valid-hop coverage. Sum signed projection × 0.032 s for relative displacement, or its magnitude × 0.032 s for projected path length. No bridging contribution is assumed. Insufficient support, an interrupted event or bad context suppresses the integral. Active time counts accepted hops. Event span includes bridged gaps. The chosen carrier can differ from the source of the largest displayed speed. These values cannot reconstruct full hand travel.

| Instructed tier | Median of first-event mean speeds | Median of first-event peaks |
|---|---:|---:|
| Slow | 0.098 m/s | 0.148 m/s |
| Normal | 0.173 m/s | 0.325 m/s |
| Fast | 0.314 m/s | 0.833 m/s |

Eight first events per tier, including the first event of both duplicate trials. This is descriptive ordering, with no measured ground truth. A synthetic 11–12 Hz pair demonstrated low-shift operation under clean conditions. Smaller horizontal projections, multipath and drift can still hide slow gestures. Speed MAE, RMSE, bias, percentile error and displacement error remain unmeasured.

The experimental solver forms weighted bistatic rows −(f₀/c)(uₛ+uₘ) using measured three-dimensional transducer and reference hand positions. It solves only local horizontal and depth velocity. It rejects deficient rank, condition numbers above 15 and weighted residuals above 5 Hz. Synthetic recovery and rejection tests passed. No trustworthy measured geometry exists here, so the desktop does not offer an absolute position or vector readout.

## Verification and next physical test

- **Passed** — 32 automated tests on Windows Python 3.13.16, including synthetic signs, stationary/clipped/lost carriers, slow and rapid motion, adjacent carrier suppression, chunk invariance, gaps, close gestures, EOF, numeric feature checks, model tamper rejection, archive checks, guided decisions, measured-reference separation, default 27-trial rerun and native Qt interaction. Compilation, focused Ruff checks and dependency checks passed.
- **Paced software test** — 18,750 blocks in 599.97 s, zero queue drops or gaps and maximum observed queue depth one. Median processing 1.47 ms, P95 2.83 ms, maximum 56.60 ms for a 32 ms hop. Process time averaged 6.2% of one CPU core. This development run used a repeated generated fixture before the later replay-display and input-quality refinements. It excludes PortAudio, physical acoustics and continuous desktop drawing.
- **Latency** — a 256 ms centered window adds 128 ms of look-ahead relative to its center. The six-hop release produced 288 ms from the detected event end to decision in the paced test, both median and P95. Physical end delay also depends on the unknown true boundaries, hardware, buffering and computation.
- **Desktop test** — native Qt with hidden window, 1210 × 660 on a 1280 × 720 Windows desktop. Elapsed-time scheduling reduced synthetic trace playback from 14.16 s to 10.76 s for 336 hops. About 30.6 updates/s, P95 interval 40.95 ms, peak process working set 222.7 MiB and 27.4% of one core. Drawing on a visible laptop during audio remains untested.
- **Open** — two separate 48 kHz WASAPI format checks passed. No sound was emitted, live microphone data acquired or OS settings changed by the agent. Confirm left/right routing and reception, run the guided five-trial smoke test, then freeze a fresh 50-trial session before any additional changes. Include idle minutes and unrelated motion. Collect with consent across days and participants. Measure true start/end times and positions with synchronized video or a motion fixture. Preserve misses, duplicates and invalid measurements. Report reference coverage alongside errors.

The ≥90% independent accuracy goal, low false alarms per minute, sustained live operation and validated physical speed are **open acceptance items**. The next evidence must come from new measurements. All raw files remain local. Reproduction details, machine-readable outputs and hashes are described in the repository README, model card and research ledger.
