# Ultrasonic Doppler Gesture Sensing

**[Explore the interactive demo](https://sefo1296.github.io/ultrasonic-doppler-gesture-sensing/)** · **[Download Doppler Studio 1.7.0 for Windows x64](https://github.com/Sefo1296/ultrasonic-doppler-gesture-sensing/releases/download/v1.7.0/Doppler-Studio-Signal-Windows-x64-v1.7.0.zip)** · [Release notes and SHA-256 checksum](https://github.com/Sefo1296/ultrasonic-doppler-gesture-sensing/releases/tag/v1.7.0)

Extract the whole ZIP to a writable folder, then open **Doppler Studio.exe**. No Python installation is required. Choose **Play silent demo** for a device-free first run. An illustrated offline guide is included. The public edition uses signal processing and includes no trained models, recordings, benchmark outputs or personal settings.

**Doppler Studio** is a Windows research application for recognizing LEFT, RIGHT, TOWARD, AWAY and IDLE using two laptop speakers and four microphone channels. It estimates radial-equivalent speed and relative displacement. It uses no camera. The software supports live audio and recorded replay. Physical performance of this release still needs prospective testing.

**[Final engineering report 1.1 · 29 pages](docs/Ultrasonic%20Doppler%20Gesture%20Sensing%20-%20Final%20Report%201.1.pdf)** · [Progress archive v0.8 · 54 pages](docs/Ultrasonic%20Main%20Report%20Version%200.8%20December%202026.pdf) · [All weekly reports](docs/weekly/README.md) · Latest reports [08](docs/weekly/v8%20-%20Reproducing%20the%20classifier%20baseline.pdf) · [09](docs/weekly/v9%20-%20Automatic%20gesture%20recognition.pdf) · [10](docs/weekly/v10%20-%20Slow%20motion%20and%20gesture%20boundaries.pdf) · [11](docs/weekly/v11%20-%20Desktop%20release%20and%20verification.pdf)

[Recognition results (engine 1.1)](docs/REPORT_v1_1.md) · [v1.0 engineering report](docs/FINAL_REPORT_v1.md) · [Model card](docs/MODEL_CARD.md) · [Intake audit](docs/FINAL_DEVELOPMENT_AUDIT.md) · [Research and reproduction](research/README.md) · [Change log](CHANGELOG.md)

![Doppler Studio 1.7 research build in Ember](docs/screens/v1.7/home.png)

For an offline presentation, open [docs/index.html](docs/index.html) in a local checkout. The simulator illustrates the slide controls without using a microphone or camera. The desktop download and external links require internet access.

## Engineering Projects Exhibition

[Print the A0 poster](docs/Doppler%20Studio%20-%20Exhibition%20A0.pdf) · [View the presentation](https://sefo1296.github.io/ultrasonic-doppler-gesture-sensing/Doppler%20Studio%20-%20Pitch.html)

After setting up the source environment, run `./.venv-studio/Scripts/python.exe research/exhibition.py` on Windows. In Devices, select the laptop endpoints, confirm audio access and choose **Check room (12 s)**. Keep hands away from the keyboard. The check looks for unstable tones, clipping, stream gaps and motion while still. It saves no audio. Test the four gestures separately before enabling slide actions.

The public checkout uses signal processing and a synthetic replay. On the research laptop, the local model and recorded swipe are available separately. The [noise experiment](research/exhibition_noise.py) requires the authorized local recordings and classifier. Its [aggregate results](docs/exhibition_noise.json) describe simulated interference on development recordings.

## Offline slide presentation

Open [Doppler Studio – Pitch](docs/Doppler%20Studio%20-%20Pitch.html) from disk in a desktop browser. All 13 slides, illustrations, results and speaker notes are inside the HTML file. The final QR code and link open the public project site.

Use **F** for full screen, arrow keys or Space to present, **P** for a separate presenter window, **N** for notes, **G** to jump to a slide and **M** to toggle motion. On a single projector, notes opened with **N** are visible to the audience. Use an extended display for private notes. The presentation simulates the gestures without accessing audio.

Rebuild with `python research/pitch/build.py` using the included screenshots and aggregate results. With the Studio dependencies installed, `python research/pitch/capture.py` can recreate the screenshots using synthetic replay.

## Desktop layouts in Studio 1.7

The Windows app and source build adapt to the space available after display scaling. On narrow windows, the page selector at the top left replaces the tab strip. **Ctrl+1** through **Ctrl+6** switch pages. Charts, settings, and device controls stack vertically where needed. Scroll within a wide table to see additional columns. Pause and Stop stay in the header.

[Compact monitor](docs/screens/v1.7/compact.png) · [Full-screen presentation](docs/screens/v1.7/fullshow.png)

In **Slide demo**, choose **Present** or press **F11**. Use the arrow keys to navigate manually. For touchless control, start the monitor and enable demo actions before entering full screen. **F11** or **Exit show** restores the workspace. **Esc** also stops the stream and disarms the demo.

## Settings and playback

The Windows download includes all six themes and signal-only gesture recognition. The model selector and benchmark options depend on the files installed locally.

Open **Settings** with **Ctrl+,**. Expand a section or choose **Expand all**. Changes in Settings and the corresponding task page stay in sync. The Validation section appears when local benchmark data are installed.

- **Appearance** offers Cream, Sage, Graphite, Rose, Dusk and Ember. Select **Restore display defaults** for Cream, the chart grid and your system motion preference.
- **Audio and calibration** lets you choose the input, output and tone amplitude. Use **Check and save** for the local profile. Confirm microphone and speaker use separately in Devices.
- **Recognition and playback** includes model and channel choices, 5, 10 or 20 seconds of chart history and replay speeds from 0.25× to 2×. Playback speed changes the viewing pace only. Time, speed and displacement still use the recorded sample rate.
- **Guided study** and **Validation** link to the same protocols, distances, recording sets and methods used on their respective pages.
- **Slide controls** saves the four gesture mappings. Demo actions always start disabled. With actions enabled, **Play slides**, **Pause slides** and **Resume slides** control the demo timer separately from the audio.

Appearance, replay speed, chart window and mappings persist in `.local/display.json`.

![Settings in Ember with six themes and collapsible sections](docs/screens/v1.7/settings.png)

Press **Ctrl+Space** or use **Pause** and **Resume** beside Stop on any page. [Paused replay](docs/screens/v1.7/pause.png) keeps the frame position. Seeking pauses playback. **Replay** starts again at the end.

During live input, **Pause** closes the audio stream, disarms slide actions and discards any unfinished gesture. Completed events and charts remain available. **Resume** reopens the same devices. Hold still until **IDLE** and re-enable slide actions when ready. The time axis excludes time spent paused. **Stop** or **Esc** ends the session and unlocks the device and model choices.

[Dusk monitor](docs/screens/v1.5.1/monitor.png) · [Rose study view](docs/screens/v1.5.1/guided.png) · [Graphite monitor](docs/screens/v1.5/graphite.png) · [Sage study view](docs/screens/v1.5/sage.png)

## Run from source or a private research build

The private build includes locally fitted classifiers and uses the **v1.1 signal engine, model files and results paths**. It opens directly from `dist\v1.7\Doppler Studio\Doppler Studio.exe`. Keep the executable beside its `_internal`, `models` and `results` folders. A standalone installation stores its own device profile, study recordings and exports under this folder. Use a writable local folder and keep it private.

From the repository root in PowerShell, use the command below after [setup](#clean-setup-and-cli). Both launchers start with audio off.

```powershell
.\studio.cmd
```

1. Select **Synthetic replay** to see four generated gestures. Use the timeline to inspect a frame. **Open WAV** accepts four-channel signed PCM or float WAV at 48 kHz, up to 128 MiB. Open a trial from a session folder to compare expected and original results when its CSV is present. **Export** saves a new folder with the trial, event summaries, frame traces and current screen. The export includes the full analysis even while the playhead is paused.
2. In the private research setup, a recorded example is the November 20 V4 trial beginning with `13_RIGHT`. The default event model uses microphones 2 and 3. The mic selector controls the signal gate and speed estimate. A trained classifier keeps its own fixed channel mapping. Select **Signal only** for a pure DSP comparison.
3. **Validation → Open study folder** scores your saved sessions. The private edition also shows benchmark matrices and errors from local runs. The slide demo previews actions. Arm it explicitly to act within these slides. LEFT and RIGHT navigate, TOWARD starts manual presentation on slide 1 and AWAY disarms the demo. Mappings are editable. Esc stops audio and disarms actions. No keystrokes are sent to other applications.

### Slide demo · one command per round trip

Start live in Monitor and wait for IDLE. Open **Slide demo**. Each direction sits above its action menu. Turn on **Enable demo actions**. The slide prompt tells you when the deck can accept a command. The monitor continues to report every event.

1. At **READY**, swipe right from the middle toward the right speaker. Stop briefly for the slide to advance.
2. At **RETURN TO CENTER**, move back along the same path. The return appears in the event log but cannot turn the slide back.
3. At **HOLD STILL**, pause at center while the green bar fills. Moving again restarts the count. Wait for **READY**, then swipe right again. From slide 1 the sequence is 2, 2, 3. The same rule works in reverse.

![Returning after a right swipe in the silent demo](docs/screens/v1.5/slides.png)

The app infers a return from the opposite direction in either the final label or the signal direction. It then requires eight consecutive quiet frames (256 ms). Waiting at the edge alone does not release the lock. The laptop cannot locate your palm. If it misses a return or combines both strokes, return to center, hold still and select **I’m centered**. To deliberately reverse direction, first finish the return and wait for READY.

TOWARD resets the presentation to slide 1 without autoplay. Its AWAY return is ignored. A separate AWAY command when ready exits gesture control but leaves the audio stream running. Esc closes audio and disarms gestures. Play and Pause remain optional assignments. The return rule applies to physical directions even after remapping. It never changes the model votes or the validation scores.

### Automatic recognition

In the public edition, select **Signal only / DSP** and **All inputs**. This uses the signal detector to identify movement without a fitted model. In a private installation with models, choose **Random Forest / 2+3 · event** to enable the classifier. Four synchronized inputs feed the motion detector and speed estimate. The trained forest classifies completed motion using microphones 2 and 3. Strong sustained phase evidence can take precedence below the model’s frequency band. Keep horizontal swipes between the two speakers. A lateral swipe past an edge can look like a depth change on both tones. The app cannot localize an untracked hand.

![Native event monitor](docs/screens/v1.5/monitor.png)

After **Stop**, choose **Review** or double-click an event to inspect its model vote, signal decision, signed shifts and speed. Press **Ctrl+F** or choose **Search** in Review. Try `right` across the result, model vote, decision and DSP columns, or `#02` for a specific event. Combine terms to narrow the list. Esc closes search and restores all rows. Filtering leaves the export intact.

![Searching the synthetic event log for right](docs/screens/v1.5/review.png)

**Export** before starting another run. Live review retains the last 1,000 event summaries and up to 20 minutes of derived frames in memory. Export writes CSVs and a monitor image under `results/studio/v1.1/exports`. Live mode never saves a WAV. Guided study does.

## Guided study readings

The prompt shows the **target**. The results strip shows the **detected** gesture, mean and peak radial speed in m/s, active seconds and signed radial displacement in cm. Positive displacement indicates a shortening acoustic path. These estimates describe a projection of hand motion. A dash indicates an unavailable estimate, for example after several events or an audio interruption.

| Study | When values appear |
| --- | --- |
| 5-trial smoke test | After STOP and analysis |
| 8-trial edge and slow-motion checks | After STOP and analysis |
| 50-trial balanced study | After saving Accept, Repeat or Skip to protect the decision from prediction bias |

Accept correctly performed movements even if misclassified. Repeat only execution errors. Leave the optional external measurements empty unless you measured distance and time independently. Never copy a target or a Studio estimate into those fields.

**Attempt history** lists saved attempts, including repeats and skips. With no session active, select the folder containing `attempts.csv` from an older installation. Peak speed and duration require the associated per-attempt JSON file. **Validation → Open study folder** scores the original accepted predictions without retraining. It writes local reports under `results/studio/v1.1`. Guided study never retrains a model automatically.

![Guided study with separate target and result fields](docs/screens/v1.5/guided.png)

## First physical check

Use the built-in speakers at a low system volume. The 18.5 and 19 kHz tones may be audible. Avoid headphones, Bluetooth and communications mode. The app never changes Windows gains or enhancements.

- In **Devices**, choose the Realtek WASAPI microphone array and speakers. Hardware IDs can change. Verify the names after every hardware change. Select **Check & save**, confirm access, then test left and right at low level. Stop if the routing is wrong or sound is uncomfortable.
- Start live and stay still until IDLE. Calibration is followed by a 256 ms quiet check. In Devices, inspect SNR, observed centers and clipping. If reception is weak, verify 48 kHz, microphone permission, four input channels and Windows microphone enhancements. Check that no other app is using the device. Recalibrate after moving the laptop. Avoid increasing volume to force a reading.
- In Monitor, make one gesture and hold. The gesture is relative to your view of the laptop. TOWARD shortens distance to the laptop. ACTIVE is provisional. The final arrow is in Last event. Blank speed means unavailable. Contrast is an acoustic sign score, not a probability. Stop closes the stream. Live mode does not write audio to disk.
- For the **first recorded check**, choose Guided study, five trials, enter the measured middle-to-speaker distances, start a new session and choose the hand each time. Mark depths 10 and 30 cm from the edge. Hold the hand vertically with palm facing right. Follow the countdown, move once at GO and hold to STOP. Repeat only execution errors. Clipping and audio warnings are retained. Do not alter past results. Recordings stay under `captures/studio`.

## Clean setup and CLI

For another checkout, use Python 3.13 x64 from the repository root. The original `.venv` and requirements.txt belong to the legacy experiments.

```powershell
py -3.13 -m venv .venv-studio
.\.venv-studio\Scripts\python.exe -m pip install -r requirements-studio.txt
.\studio.cmd replay
.\studio.cmd devices
.\studio.cmd
```

Studio runs in DSP mode if no models exist. For the approved experiments, place the original `gesture_dataset_50_samples.zip` and `speed_direction_validation.zip` in the root. Do not upload the files. The archives are read in memory. The exact V2 rerun checks the digest of the [preserved V4 script](experiments/guided_speed_direction_test_v4.py). Without it the CSV result remains available as **recorded**.

```powershell
.\studio.cmd train
.\studio.cmd benchmark
.\.venv-studio\Scripts\python.exe -m pytest -q tests
.\studio.cmd replay ".\path\to\your-trial.wav" --model event_weak68_RF --export results\studio\example
```

Substitute the path to a local four-channel WAV in the last command. Choose a new export folder each time. Training regenerates local numeric JSON models under `models/local/v1.1` and outputs in `results/studio/v1.1/fit`. Benchmarking writes `results/studio/v1.1/guided`. Archive a run before rerunning if its timing metadata must be retained. Training and inference never consume the unrelated November training experiments. Reopen the desktop after fitting. See the [research ledger](research/README.md) for the Colab compatibility check, notebook parity, stress test and optional transfer experiment.

### Resume the edge investigation

Select **Guided study → 8 / Edge + slow motion → New session** after device setup. Choose the hand, then **Begin attempt**. Each attempt records locally. The first movement starts 10 cm above the left speaker. Move 15 cm outward to the left in 1.5 s at GO, hold until STOP, and review execution. The return movement is a separate take. The protocol includes 3-second vertical movements on both sides, with the palm facing down. Mark heights 10 and 25 cm above each speaker. These are diagnostic trials separate from the balanced study. Use **Session results** for the accepted trials or **Leave** to pause. CLI equivalent uses `--trials 8`.

### Guided CLI and prospective study

After checking the current device names, use this PowerShell alternative to the five-trial GUI study.

```powershell
.\studio.cmd collect --input 9 --output 8 --model event_weak68_RF --trials 5
```

The command requests distances and readiness before opening audio. Each attempt has a hand prompt, countdown, GO and STOP. Use Enter or Y to accept, R for execution errors and S to skip. Q between takes pauses the session. Resume with the same settings and `--resume "captures\studio\SESSION"`. A separate **50-trial** study uses `--trials 50 --seed 117`. Ten randomized blocks contain all five labels once per block. Keep the smoke test separate. Use a new seed, day or participant for each prospective session. Get consent before recording other people.

```powershell
.\studio.cmd score "captures\studio\SESSION"
```

Replace SESSION with the generated folder. The score uses the original accepted decisions. Missing references stay unscored. For independently measured speed, enter actual travel cm and seconds in the GUI or add an optional session `references.csv` with columns `file,path_mps,radial_speed_mps,radial_displacement_m`. Use matched geometry and time intervals for radial references. Leave unavailable fields empty. A supplied reference row supersedes the GUI reference for that file. Path speed and radial-equivalent speed generally differ. Timed prompts are never reference measurements.

## Evidence and scope

| Experiment | Strict result |
|---|---|
| November 6 session holdout, legacy RF / SVM with sklearn 1.6.1 | 49/50 and 47/50 |
| Same feature contract, sklearn 1.9.1 | 47/50 and 47/50 |
| November 6 event RF, microphones 2 and 3 | 48/50 |
| November 20 guided development, V2 / current DSP / event RF | 12/27, 20/27 and 24/27 |
| November 20 without a GO cue, public DSP / private event RF | 18/27 and 22/27 |
| Private event RF without GO, before / after the quiet check | 17/27 and 22/27 |
| November 20, four-channel RF given a fixed trial window, multi136 / motion80 | 25/27 and 26/27 |

[Paired replay results](docs/final_replay.json) · [24 model comparisons](docs/final_comparison.json) · [Report and reproduction instructions](docs/weekly/README.md#final-engineering-report)

One participant, development-stage selection, no independent live accuracy or physical speed validation. The 27 trials include every miss, rejection and duplicate. The built-in demo is a local interaction example. No external control or safety certification.

## Preserved project history

- [Original live Doppler](src/live_doppler.py) and [direction detector](src/live_direction_detector.py), plus manual H/V and zoned trackers in [experiments](experiments/). Historical scripts may assume fixed device IDs and older amplitude settings.
- [October progress](docs/PROGRESS_UPDATE_2026-10-30.md) · [v0.5](docs/Ultrasonic_Doppler_Gesture_Sensing_Progress_Report_v05.pdf) · [November weekly report](docs/Ultrasonic%20Weekly%20Report%20RF%20SVM%2014%202026.pdf) · [Weekly Word](docs/Ultrasonic%20Weekly%20Report%20RF%20SVM%2014%202026.docx)
- [Main report v0.7 PDF](docs/Ultrasonic%20Main%20Report%20Version%200.7%20November%202026.pdf) · [Main Word](docs/Ultrasonic%20Doppler%20Main%20Progress%20Report%20-%20Version%200.7%20-%2014%20November%202026.docx)
- [Approved Colab comparison](Ultrasonic_SVM_vs_Random_Forest_Colab.ipynb) · [AI handover](Ultrasonic_Doppler_AI_Full_Handover.md)

Saif Eldin Hany · Amr Mohamed · Mohamed Alaa
Electronics and Communication Engineering
