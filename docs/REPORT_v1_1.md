# Doppler Studio 1.1

**Automatic acoustic gesture recognition on a Windows laptop**

Saif Eldin Hany, Amr Mohamed and Mohamed Alaa · Electronics and Communication Engineering · 18 December 2026

A stationary hand, a slow approach and a swipe past the edge of the laptop can produce deceptively similar signals. This release addresses two problems seen during hands-on use. It measures sustained slow shifts below the previous spectral limit, and it makes the evidence behind each decision inspectable. An unknown hand position still limits recognition beyond the speakers.

![Doppler Studio with the default event Random Forest selected](screens/v1.1/welcome.png)

## Findings at a glance

- **Automatic recognition** uses a 300-tree Random Forest for ordinary events. The gate handles stationary intervals. It needs no direction or hand selection during free use.
- **22 of 27 trials without a GO cue** matched after the detector waited for a full quiet window. The same replay with immediate activation matched 17. This additional comparison is exploratory.
- **24 of 27 guided trials** matched exactly in development replay, unchanged from 1.0. Two trials had extra detections and one fast LEFT became TOWARD. The recordings come from one participant.
- **24 of 24 generated 4–8 Hz shifts** were classified correctly in a controlled two-level sweep, compared with 8 of 24 before the change. Faint enough echoes still disappear.
- **No prospective accuracy or measured speed error is available.** Neither prompted distances nor the user's estimated travel serve as ground truth. The revised pipeline still needs a fresh physical session.

## From a hand movement to a label

The left speaker emits 18.5 kHz and the right emits 19 kHz. Four synchronized microphone inputs provide eight carrier paths. Each 32 ms block contributes to a 256 ms complex baseband analysis. Startup calibration estimates carrier offset and background noise. Clipping, weak reception, duplicate channels and missing samples affect what the detector trusts.

The ordinary path integrates signed energy, locates a gesture and extracts its audio with 160 ms of context on each side. The classifier uses the approved 68-feature representation on microphone indices 2 and 3. These two channels are strongly correlated, so their agreement alone cannot establish independent evidence. Signal-only mode and alternative classifiers remain available for comparison.

### Why slow lifts were difficult

In the earlier live session, two slow downward motions toward the laptop produced UNKNOWN. One slow upward motion produced AWAY over 3.07 seconds. The user estimated a 15–20 cm lift. The display gave 23.4 cm of radial-equivalent displacement. No reference measurement or raw WAV was saved. Those observations motivated debugging and cannot establish the error of either version.

The old spectrum excluded offsets below 7.8125 Hz. That first bin corresponds to roughly 0.072 m/s at 18.5 kHz. A true 0.05 m/s radial-equivalent shift is only about 5.4 Hz. Treating the first bin as a measured peak can inflate a slow estimate. The model’s conventional sidebands also begin at 12 Hz.

Studio now subtracts the measured carrier drift, differences successive 16 ms complex averages to suppress stationary leakage, and measures the phase advance of those differences. A wideband check rejects fast motion that would alias after averaging. An unresolved edge bin alone no longer supplies a speed.

A sustained low-frequency decision requires both carriers, correlation-adjusted microphone support, coherence of at least 0.90, and a rate magnitude from 3.25 to below 12 Hz. Phase support must agree with the integrated direction on at least 15 active hops and 70% of the event, with directional contrast of at least 0.80. The phase result can then override the forest. The app retains both decisions. This rule uses physical evidence and does not retrain on the user's informal gestures.

![Review of a generated event showing the model vote and signed shifts](screens/v1.1/review.png)

### Speed and displacement

For a carrier frequency f and signed shift Δf, the displayed radial equivalent is 343 × Δf / (2f) in m/s. Positive values mean a shortening acoustic path. The live speed shows the larger valid magnitude across carriers. Displacement integrates signed samples from the single carrier with the most coverage, requires at least 60% active-frame coverage and leaves gaps unfilled. It need not equal mean speed times duration. A horizontal or vertical hand trajectory can differ significantly from its acoustic projection.

### Beyond the edge

The user confirmed two lateral gestures on the right edge in the previous version. Event 9 moved farther right and the system reported AWAY at 88% contrast. Event 10 moved left toward the speaker and it reported TOWARD at 98%. These percentages describe signal polarity, not class probabilities.

A separate finite-difference simulation placed speakers at ±15 cm, a microphone near the center and a reflector 10 cm high. At the middle, a rightward pass produced opposite signs. At x = +25 cm, that same lateral velocity lengthened both paths. The signs reversed on return. Mirroring this example predicted the same ambiguity on the left. A local two-axis solver recovered the simulated velocities given the exact positions. The laptop has no measured hand coordinate at runtime. The software therefore warns about ambiguity rather than flipping depth labels automatically.

## Evidence from approved recordings

The November 6 development corpus contains 50 recordings across two same-night sessions. Each fold trains on one complete session and predicts the other. Each new deployment fit uses the complete approved corpus only after the fold predictions. The November 20 archive has 46 WAVs, including three calibration files. The scored set contains 27 accepted main trials. Three pilot attempts and 13 retakes remain separate. Cross-corpus normalized PCM hashes are disjoint. These recordings were already examined during development.

| Method | Session holdout / 50 | Guided development / 27 |
|---|---:|---:|
| Historical V2 detector | — | 12 |
| Multichannel signal decision | — | 20 |
| **Default event RF, microphones 2 and 3** | **48** | **24** |
| Event SVM, microphones 2 and 3 | 47 | 24 |
| Event RF, all 136 conventional features | 49 | 23 |
| Event RF, 80 temporal features | 46 | 23 |
| Event SVM, 80 temporal features | 45 | 24 |
| Whole trial RF, legacy 68 | 47 | 24 |
| Whole trial SVM, legacy 68 | 47 | 18 |
| Whole trial RF, all 136 conventional features | 50 | 25 |
| Whole trial RF, 80 temporal features | 49 | 26 |

The new 80-feature model describes signed contrast and activity across each of the eight paths, including three temporal segments. Its strongest result required a 3.5-second recording aligned to the recorded GO sample. Free live motion has no such cue. The event model remains the default. The 27-trial comparison used GO only to open the event gate or align the fixed-window comparison. No target labels, trial numbers, hands or intended speeds entered the features.

The default held-out macro F1 was 0.9608. Both errors became AWAY. On the guided set, macro F1 was 0.9273, coverage 25/27 and conditional accuracy 24/25. Strict scoring includes every rejection, miss and duplicate. Trials 15 and 17 were MULTIPLE and trial 23 went from LEFT to TOWARD. None of the three guided IDLE takes triggered an event. They total only 10.4 seconds after GO, too little to estimate sustained false alarms. No main guided event met the new phase override. New hardware data are essential for that branch.

### Starting without a GO cue

Each of the same 27 WAVs was streamed again in 1,536-sample blocks, with a fresh engine and no access to GO or class metadata during prediction. The comparison includes all events after startup. The initial version registered eight events before GO and scored 17/27. Requiring 256 ms below the continuation threshold after calibration or carrier recovery reduced that count to two and produced 22/27 strict, with 23/27 coverage and 22/23 conditional accuracy. Trials 8, 15, 17 and 22 produced multiple events. Trial 23 remained a wrong direction. These include the same three errors as the guided comparison.

The first pass motivated the readiness change. This is a paired development comparison, not a fresh test. The rule uses acoustic stillness only. A user who moves before IDLE may have a movement suppressed, and continuous motion can prevent readiness. The original pre-cue activity has no independent motion annotation. The comparison tests isolated file starts, not a continuous human session.

Legacy notebook parity was exact over 3,400 values. Under scikit-learn 1.9.1 both legacy classifiers scored 47/50. The earlier 1.6.1 compatibility experiment reproduced the historical RF 49/50 and SVM 47/50. This difference underlines the importance of fixed dependencies.

### Transfer learning

The earlier local pilot used a compact encoder trained on 480 digit images from [ISAC-Gesture-Demo](https://github.com/ISAC-GROUP/ISAC-Gesture-Demo), IPMC at Shenzhen University, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The images were converted to grayscale and resized. Two held-out source users scored 83/120. A separate five-class head used local audio views. Across three seeds, transfer scored 50/50 on each local session comparison but 22, 23 and 23 of 27 on guided windows. Training from scratch scored 49, 49 and 50 of 50 and 22, 24 and 23 of 27. The guided results give no consistent advantage. The current release retains the comparison as research and uses the smaller event model. No external gesture was relabeled as a laptop movement.

## Controlled signal checks

The synthetic generator supplies known shifts. It is never a training source. The 4–8 Hz sweep used six shift magnitudes, both signs, and two reflection amplitudes. Results below count complete correct events and include failed detections.

| Test | Result | Interpretation |
|---|---:|---|
| Previous / current 4–8 Hz sweep | 8/24 → 24/24 | More sensitive on controlled tones |
| Current 1–3 Hz sweep | 0/12 | Below the supported range |
| Current 10–125 Hz sweep | 16/20 | Weak reflections can fail classification |
| Variable ±20% speed, 6%, 15%, 32% echoes | 36/36 | Includes cases used to debug fragmentation |
| Higher noise, ±30% speed, 8% and 20% echoes | 24/24 | Additional simulated stress cases |
| Higher noise, 3.5% echoes | 0/12 | All missed |
| Stationary cases across both variable-speed sets | 0 events in 18 trials | Short generated controls only |

A first pass on 6% echoes split all 12 movements as their speed dipped. A 4 dB continuation allowance after phase onset kept those events intact. The onset threshold stayed unchanged. These 12 trials are regression checks, not independent evidence. Only 8 of the 36 variable-speed model votes alone matched the intended directions. The combined result came from the phase branch. Real multipath, hand pose and gain changes remain harder than these fixtures.

## Using the desktop

Start with **Play silent demo**. The generated movements run through the actual detector and classifier. Select **Review** to compare the decision source, raw model vote, signal direction, signed shifts and timing. For live work, select the Realtek WASAPI devices, use low volume without headphones and check stereo routing before confirming microphone and speaker readiness. Stay still through calibration, perform one gesture after IDLE and hold for a decision. Esc stops the stream and disarms local slide actions.

Ordinary live mode retains up to 20 minutes of derived frames and 1,000 completed events in memory. Export before starting another run or closing the app. The export contains numeric CSVs and the monitor view. Guided studies save local WAV files. Store those files privately.

![Separate edge and slow-motion protocol with one movement per take](screens/v1.1/guided.png)

### First physical follow-up

Use **Guided study → 8 / Edge + slow motion**. Choose the hand for every take. The first trial starts above the left speaker and moves 15 cm farther left at a fixed height. The return is a separate recording. Vertical trials use a downward-facing palm and marked heights of 10 and 25 cm. Each attempt has a countdown, GO and STOP. Accept a properly executed movement even when the detector was wrong. Repeat only an execution mistake.

Keep this diagnostic series separate from the randomized 50-trial study. Freeze code and model hashes before a new session. Use independently timed and measured travel for speed validation, and a matched acoustic geometry reference for radial displacement. Include long stationary periods and unrelated motion. More participants and another day are needed to assess generalization.

## Verification and reproducibility

A Windows run passed 45 automated tests. The suite checks signed frequency, slow motion, amplitude changes, clipping, lost paths, aliases, mirrored microphones, chunk boundaries, replay, event exports, scoring and the guided protocol. A deliberately mismatched prompt and signal verified that the classifier follows the signal.

An off-screen Qt replay ran at 31.2 updates/s with a 225 MiB peak working set. This measures local replay, not microphone performance. The paced queue checks used generated audio and no device stream.

| Paced replay | Blocks | Queue drops / gaps | Processing P95 | CPU fraction of one core |
|---|---:|---:|---:|---:|
| 10 minutes before the startup check | 18,750 | 0 / 0 | 2.78 ms | 5.8% |
| 65 seconds with final startup check | 2,031 | 0 / 0 | 2.14 ms | 5.0% |

The routine decision delay was 288 ms from the estimated event end. Physical hand-stop time was unavailable. The device-free check cannot establish microphone stability, acoustic false alarms or real end-to-end latency. Both run logs are included in the source archive, under `results/studio/v1.1/baseline/soak_before_readiness.json` and `results/studio/v1.1/soak.json` respectively.

Run from the repository root after installing the pinned Studio dependencies.

```powershell
.\studio.cmd train
.\studio.cmd benchmark
.\.venv-studio\Scripts\python.exe -m pytest -q tests
.\.venv-studio\Scripts\python.exe research\slow_sweep.py
.\.venv-studio\Scripts\python.exe research\challenge.py
.\.venv-studio\Scripts\python.exe research\edge_geometry.py
.\.venv-studio\Scripts\python.exe research\uncued.py
.\.venv-studio\Scripts\python.exe research\soak.py
.\studio.cmd
```

The source package includes the versioned JSON models and local experiment tables. The repository tracks the code and documentation. Raw samples are excluded. Training requires the two approved November sessions. Benchmarking additionally requires the original validation archive. The historical V2 rerun requires the checksum-matched local V4 script. Without that file, use the archived recorded predictions for the historical comparison.

Models and guided evaluation were frozen at `c966d9f`. Live readiness and packaging were added at `34b741d`. The latter changes the initial state for long uncued streams. The short training and GO-gated protocols retain their original behavior. Model metadata, class order, numeric parameters, source hashes and split identities are in `models/local/v1.1/manifest.json` and `results/studio/v1.1/fit`. All 24 classical exports matched their scikit-learn predictions and repeated fits produced identical model file hashes. The default file is `event_weak68_RF.json` with SHA-256 `e1e62d1c6fd8c2c3169a1f5db309e116e89a064adfbff5c2682d10c7116bd87a`.

**Release boundary** — local research application. No demonstrated population accuracy, absolute position, guaranteed edge classification, measured real-world speed accuracy or live hardware endurance claim.
