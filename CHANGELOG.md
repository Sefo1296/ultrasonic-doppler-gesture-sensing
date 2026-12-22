# Change log

## 1.7 · Responsive desktop and presentation mode

- Added compact navigation, page shortcuts and layouts that reflow with the available window width. Large windows keep a centered workspace. Scrollable tables retain readable column widths.
- Added F11 presentation mode, manual arrow navigation and a visible exit control. Entering presentation mode leaves audio and demo permissions unchanged.
- Reworked event review, attempt history and saved study dialogs for compact screens. Scrolling over a closed selector no longer changes the device, model or action.
- Added automated checks for window resizing, replay continuity, presentation controls and the signal-only layout. The layout tests do not measure live recognition accuracy.

## 1.6 · Desktop controls and settings

- Added global pause and resume, replay from the end and independent slide autoplay controls. Live resume recalibrates and retains completed events with increasing IDs and active-time timestamps.
- Grouped local settings into collapsible sections. Added the Ember theme, chart duration, replay speed and saved slide mappings.
- Simplified the monitor and exhibition controls so the room check and microphone readings fit on a short laptop screen.
- Verified playback and recovery with generated audio and a simulated duplex device. Physical gesture performance requires a live test. The classifier weights and recognition rules are unchanged.

## 1.5.1 · 21 December 2026 · Desktop palettes and presentation

- Added Rose and Dusk. All five theme previews fit the Settings row at the minimum window width.
- Corrected a chart label error when changing themes. Fractional radial speeds keep their m/s scale. Recognition and speed calculations are unchanged.
- Added an offline HTML slide deck with a separate presenter window, a repeated-swipe animation and interactive examples of Doppler shifts, projected speed and speaker boundaries.

## 1.5 · 19 December 2026 · Guided readings, display settings and Windows download

- Guided study displays the latest detection, mean and peak radial speed, active time and signed radial displacement. The 50-trial protocol reveals the result after the decision. Previous saved attempts can be inspected without replaying the WAV.
- Validation opens a saved study folder and scores accepted decisions. The signal-only edition has a local scoring page without private benchmarks.
- Settings offers Cream, Sage and Graphite, a plot grid toggle and animation preferences. Display choices are saved separately from audio consent.
- Added a signal-only Windows build and verification for the public download. The full local suite passed 68 tests. A clean checkout passed 64 and skipped four requiring private corpora or models. No new human accuracy study or model training was performed.

## 1.4 · 19 December 2026 · Slide controls and event review

- Paired each gesture label with its menu and made the demo switch keyboard accessible. Four diagrams explain the slide content. A hold bar displays the return gate’s existing eight-frame count.
- Added a moving tab highlight, switch feedback and expanding search. Devices has a session override for system motion preferences. Stop and Esc still take effect immediately.
- Added loading placeholders and a busy button for replay. Successful analysis, cancellation and errors clear the pending state.
- Review supports Ctrl+F, combined filters and exact event numbers. Empty results clear the previous trace. Plotting now handles integer samples at gaps.
- The device-free suite passed 60 tests. No new recordings, model training, detector tuning or independent live accuracy measurements were made for this interface release.

## 1.3 · 19 December 2026 · Slide controls

- Slide commands now wait for a return stroke and eight quiet frames. An explicit center button recovers a missed return. Monitor still logs each event.
- Start opens slide 1 in manual mode. Exit disarms slide actions. Play and Pause remain available in the mappings.
- Added device-free tests for late returns, repeated swipes, interrupted holds, replay timing and the live event path. Human testing remains pending.

## 1.2 · 18 December 2026 · Desktop presentation

- Replaced the navy desktop with cream panels, a terracotta primary action, higher-contrast checkboxes and updated application artwork.
- Distinguished the two carriers by line pattern and color in Monitor and Review. Speed axes stay in m/s across the full range.
- Kept the v1.1 signal engine, training protocol, classifier and storage paths. The appearance update introduces no new performance claims.
- Added palette and control tests. The Windows build verifies icon loading, all models, four generated movements and the review window without opening audio.
- Published the [weekly series](docs/weekly/README.md) and a cumulative technical report with linked contents and a separate December evaluation.
- Restored six historical experiment scripts with fixed line endings for checksum-based replay.

## 1.1 · 18 December 2026 · Local research candidate

- Added a quiet-window check before live recognition and after signal loss. Uncued replay improved from 17/27 to 22/27 on the same development files.
- Added low-rate phase tracking with anti-alias and microphone checks. Censored peak bins no longer create artificial minimum speeds.
- Retrained approved models into a separate directory, compared an 80-feature classifier and retained the event Random Forest.
- Added a desktop welcome view, adaptive plots, per-event decisions, live trace export after Stop, and score review for guided studies.
- Added independent prompts for outer edges and slow vertical paths, synthetic challenges, a geometry simulation and a new [evaluation](docs/REPORT_v1_1.md).
- Preserved the 1.0 outputs. Sessions created with older analysis code remain available for replay. Start a new session for acquisition after upgrading.

## 1.0 · 16 December 2026 · Local research candidate

- Added Doppler Studio for Windows with monitored full-duplex audio, device validation, stationary calibration, replay, event history, export, study capture, validation matrices and a local slide demo.
- Added coherent multichannel demodulation, explicit uncertainty and gap handling, projected speed, signed relative displacement and a geometry-checked experimental velocity solver.
- Reproduced the approved legacy feature contract and two library-version baselines. Added event and four-channel experiments, a separate acoustic image-transfer comparison and numeric model export.
- Reconciled the 46-WAV guided archive, reproduced historical decisions and compared new methods with every accepted main trial retained. Documented verification and limits in the [new report](docs/FINAL_REPORT_v1.md).
- Kept original detectors, scripts, recordings, notebooks and earlier reports unchanged. No remote release, hardware validation or claim of independent performance.
