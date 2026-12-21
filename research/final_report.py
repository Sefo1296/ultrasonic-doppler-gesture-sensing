"""Build the final engineering report using only public, versioned inputs.

Run on Windows as documented in docs/weekly/README.md. Historical experiment
tables are transcribed from the project records cited on pages 27 and 28.
The four paired outcomes and confusion matrices come from final_replay.json.
"""

import json
from hashlib import sha256
from io import BytesIO

from pypdf import PdfReader
from reportlab.lib.utils import ImageReader

from progress_reports import (
    BOLD, BODY, CLAY, DISPLAY, DOCS, FADE, H, INK, LINE, MAIN, MILK, PALE,
    PINE, PROJECT, Page, R, REPO, TEAM, W, WHITE, WIDTH, X, fonts,
)

OUT = DOCS / "Ultrasonic Doppler Gesture Sensing - Final Report 1.1.pdf"
DATA = json.loads((DOCS / "final_replay.json").read_text())
TAG = REPO + "/blob/v1.5.0/"
TREE = REPO + "/tree/v1.5.0/"
DATE = "21 December 2026"
PAGES = 29
DEEP = "#123F35"
MINT = "#DBEDE2"
RUST = "#F8E0CE"
ART = {12, 578, 635, 753, 810, 915, 922}


def figures():
    if sha256(MAIN.read_bytes()).hexdigest() != "da98729ac6e2e585e3be1f59884e5e37638333cd9992a49042c13f08cd4178b9":
        raise ValueError("Expected the published v0.8 archive")
    out = {}
    for im in PdfReader(MAIN).pages[4].images:
        key = int(im.name.split(".")[0][2:])
        if key in ART:
            data = BytesIO()
            im.image.convert("RGB").save(data, format="PNG")
            data.seek(0)
            out[key] = data
    assert set(out) == ART
    return out


class Report(Page):
    justify = True

    def __init__(self, stream):
        super().__init__(stream, PROJECT + " | Final engineering report 1.1")
        self.c.setSubject("Doppler Studio 1.5.1 | Signal processing, recognition and development evaluation")
        self.c.setCreator("Doppler Studio research team")
        self.c.setViewerPreference("DisplayDocTitle", "true")
        self.c.setDateFormatter(lambda *_: "D:20261221")
        self.c.showOutline()
        self.art = figures()
        self.n = 0

    def go(self, page, top, bottom, left=X, right=R):
        self.c.linkRect("", f"p{page}", (left, H-bottom, right, H-top), relative=0, thickness=0)

    def new(self, title):
        if self.n:
            self.finish(self.n)
        self.n += 1
        key = f"p{self.n}"
        self.c.bookmarkPage(key)
        self.c.addOutlineEntry(f"{self.n:02}   {title}", key)

    def start(self, section, title, intro):
        self.new(title)
        self.text(X, 33, PROJECT.upper(), BOLD, 9, INK)
        self.text(R, 33, "FINAL REPORT     /     1.1", BOLD, 9, CLAY, True)
        self.rule(42)
        self.rect(X, 61, 15, 3, CLAY)
        self.text(X+22, 66, section.upper(), BOLD, 10, PINE)
        self.text(X, 101, title, DISPLAY, 21)
        self.rule(795)
        self.text(X, 812, "DOPPLER STUDIO 1.5.1     /     " + DATE.upper(), BODY, 9, FADE)
        self.text(R-64, 812, "CONTENTS", BOLD, 9, PINE, True)
        self.go(3, 799, 818, R-123, R-61)
        self.text(R, 812, f"{self.n:02}    /    {PAGES}", BOLD, 9, INK, True)
        self.y = 119
        self.para(intro, 12.6, 16.5, FADE, gap=16)

    def screen(self, name, caption, width=WIDTH):
        self.image(DOCS/"screens/v1.5"/(name+".png"), width, caption)

    def metrics(self, values):
        step = (WIDTH+6)/len(values)
        for i, (value, caption) in enumerate(values):
            x = X+i*step
            self.rect(x, self.y, step-6, 65, MINT if i == 0 else PALE)
            self.text(x+12, self.y+31, value, DISPLAY, 19, DEEP, limit=step-20)
            self.text(x+12, self.y+51, caption, BOLD, 10, INK, limit=step-20)
        self.y += 81

    def eq(self, label, formula):
        self.rect(X, self.y, WIDTH, 39, DEEP)
        self.text(X+13, self.y+23, label.upper(), BOLD, 9.6, MINT, limit=136)
        self.text(X+151, self.y+25, formula, BOLD, 14, WHITE, limit=WIDTH-159)
        self.y += 51

    def matrix(self, mode, key, title):
        group = DATA[mode][key]
        self.h(title)
        names = ["Target", "Left", "Right", "Toward", "Away", "Idle", "Unk.", "Multi.", "Miss"]
        assert group["columns"] == ["LEFT", "RIGHT", "TOWARD", "AWAY", "IDLE", "UNKNOWN", "MULTIPLE", "MISS"]
        assert [sum(r) for r in group["matrix"]] == [6, 6, 6, 6, 3]
        assert sum(row[i] for i, row in enumerate(group["matrix"])) == group["correct"]
        widths = [79]+[(WIDTH-79)/8]*8
        for r, row in enumerate([names]+[[names[i+1]]+v for i, v in enumerate(group["matrix"])]):
            x = X
            for j, (v, width) in enumerate(zip(row, widths, strict=True)):
                fill = INK if not r else PALE if not j else MILK if not v else MINT if r == j else RUST
                self.rect(x, self.y, width-1, 21, fill)
                color = WHITE if not r else INK if not j else FADE if not v else DEEP if r == j else CLAY
                self.text(x+8, self.y+14, str(v) if v else "–", BOLD if v else BODY, 10, color, limit=width-10)
                x += width
            self.y += 22
        self.y += 10


def opening(p):
    p.new("Title page")
    p.rect(0, 0, W, H, MILK)
    p.rect(X, 48, 24, 4, CLAY)
    p.text(X+34, 54, "ELECTRONICS AND COMMUNICATION ENGINEERING", BOLD, 10, PINE)
    p.text(R, 54, "FINAL REPORT    /    1.1", BOLD, 10, CLAY, True)
    p.text(X, 135, "Ultrasonic Doppler", DISPLAY, 39, DEEP)
    p.text(X, 182, "Gesture Sensing", DISPLAY, 39, DEEP)
    p.y = 213
    p.para("Hand gesture recognition with laptop speakers and microphones", 16, 20, INK, gap=42)
    p.image(p.art[12], WIDTH, "Hand motion around a 19 kHz carrier. Recorded on the project laptop, 15 October 2026.")
    p.y = 505
    p.rect(X, p.y, WIDTH, 93, DEEP)
    p.text(X+17, p.y+24, "DOPPLER STUDIO 1.5.1     /     RECOGNITION ENGINE 1.1", BOLD, 10, MINT)
    p.text(X+17, p.y+51, "Without a start cue, the signal detector matched 18 of 27 trials.", BOLD, 12.7, WHITE)
    p.text(X+17, p.y+71, "The private classifier matched 22 on the same recordings.", BOLD, 12.7, WHITE)
    p.text(X, 628, "EEC5508    Selected Topics in Applied Signal Processing", BOLD, 16, DEEP)
    p.text(X, 650, "Arab Academy for Science, Technology and Maritime Transport", BODY, 11.6, INK)
    p.text(X, 679, "PROJECT TEAM", BOLD, 10, CLAY)
    p.text(X, 699, TEAM, BOLD, 13.7, INK)
    p.text(X, 728, "Supervised by Dr. Hesham Fahmy and Eng. Eyad Osama", BOLD, 12.3, PINE)
    p.rule(752)
    p.text(X, 775, "10 OCTOBER – 21 DECEMBER 2026", BOLD, 10, FADE)
    p.text(R, 775, "READ THE REPORT   ›", BOLD, 10, PINE, True)
    p.go(2, 754, 789, R-134, R)
    p.y = 778

    p.start("Overview", "Abstract and principal findings",
            "A laptop can distinguish four types of hand motion from reflected sound. In this study, the hardest parts were deciding when a gesture began and separating lateral movement from a change in depth.")
    p.para("We built a Windows application that transmits a different tone from each speaker and tracks the reflected frequencies on four microphone inputs. The public build uses digital signal processing (DSP). A private research build adds a Random Forest (RF) to classify completed events. Both estimate the component of movement along the acoustic paths.")
    p.h("How many recorded trials matched exactly?")
    p.table([["Start information", "Signal only", "With RF", "Recording set"]] + [
        [label] + [f"{DATA[mode][m]['correct']}/27   ({DATA[mode][m]['strict']:.1%})" for m in ("signal", "assisted")] + ["20 November"]
        for mode, label in [("guided", "Known GO time"), ("uncued", "No GO time")]
    ], [.29, .24, .23, .24], 27, 11)
    p.note("Each row uses the same 24 prompted movements and three stationary trials from one participant. Every wrong direction, missed gesture, rejection and extra event counts against the score.")
    p.h("What the comparison shows")
    p.para("The forest recovered four lateral trials in each condition. With the start cue withheld, both systems produced multiple detections on four recordings. A classifier that receives an already segmented event cannot undo an extra detection.")
    p.para("A different forest matched 26 of 27 trials when given a fixed window aligned to the cue. That result depends on timing information unavailable in ordinary use. We therefore retained the event classifier for the private application.")
    p.h("What remains uncertain")
    p.para("The phase estimator resolved all 24 generated cases between 4 and 8 Hz in one controlled sweep. It did not override any of the 27 guided recordings. The study has no independent reference for physical speed or displacement.")
    p.panel("SCOPE OF THE FINDINGS", "The recordings informed design and model selection. These results describe development replay on one laptop. Recognition on new users, false commands during extended use and physical measurement error remain open questions.")

    p.start("Navigation", "Contents",
            "Select a row to open a section. The Contents link at the foot of each page returns here. The document outline also links to individual pages.")
    for section, rows in [
        ("01    /    ACOUSTIC DESIGN", [(4, "Research questions and development history", 4), (5, "Hardware, carrier response and the Doppler effect", 6), (7, "Microphone evidence and two-speaker geometry", 8)]),
        ("02    /    RECOGNITION AND MEASUREMENT", [(9, "From the audio stream to an event", 9), (10, "Recording cohorts, scoring and model design", 11), (12, "Slow movement, speed and displacement", 13), (14, "Why direction changes at the edge", 14)]),
        ("03    /    EXPERIMENTAL RESULTS", [(15, "Baseline reproduction and 24 model comparisons", 16), (17, "Guided and uncued confusion matrices", 18), (19, "Transfer learning and generated stress tests", 20)]),
        ("04    /    APPLICATION AND CONCLUSIONS", [(21, "Workspace, guided readings and slide commands", 23), (24, "Software verification and release contents", 24), (25, "Limitations, independent testing and conclusions", 26), (27, "Reproduction, evidence and references", 28), (29, "Exhibition setup and simulated interference", 29)]),
    ]:
        p.text(X, p.y+13, section, BOLD, 10, PINE)
        p.y += 23
        for page, label, end in rows:
            p.rule(p.y)
            p.text(X, p.y+18, label, BODY, 11.8)
            p.text(R, p.y+18, str(page) if end == page else f"{page}–{end}", BOLD, 11.5, CLAY, True)
            p.go(page, p.y, p.y+26)
            p.y += 27
        p.y += 11
    p.note("Report 1.1 covers Studio 1.5.1. The 54-page progress report and all eleven weekly reports remain available as historical records through the links on page 28.")


def acoustics(p):
    p.start("01    /    Research design", "What can a laptop hear?",
            "The design brief was to recognize a hand gesture using only the laptop’s own audio hardware. The application must also know when the evidence is too weak to issue a command.")
    p.h("Three engineering questions")
    p.table([
        ["Question", "Test", "Decision"],
        ["Can the hand be heard?", "Tone sweep and still capture", "Check both carriers first"],
        ["Which way did it travel?", "Opposite swipes and depth", "Combine two shift signs"],
        ["When should a slide move?", "Outward and return stroke", "Separate labels from actions"],
    ], [.305,.35,.345], 27, 10.4)
    p.para("SoundWave [1] demonstrated that motion can be sensed through frequency changes in reflected laptop audio. We investigated a harder distinction. A swipe and a change in depth can both bring a hand closer to one speaker. Two independently identifiable speakers provide a second view of that motion.")
    p.h("Development record")
    p.table([
        ["Period in 2026", "Work completed", "Evidence used here"],
        ["10–16 October", "Audio setup and one-tone tests", "Scans and spectrograms"],
        ["29–30 October", "Two-tone swipe experiments", "Channel and timing checks"],
        ["6 November", "Two labeled recording sessions", "50 clips for model fitting"],
        ["20 November", "Prompted validation recordings", "27 accepted main trials"],
        ["16–18 December", "Baseline, transfer and slow motion", "Saved comparisons and sweeps"],
        ["19 December", "Studio 1.5 release", "Desktop and package tests"],
        ["20 December", "Paired replay for this report", "Four matched conditions"],
    ], [.225,.399,.376], 24, 10.35)
    p.h("Outputs and intended use")
    p.para("The monitor estimates direction and radial-equivalent speed. Review shows the evidence for each event. Guided study records consented trials. The slide demonstration exercises a separate command rule inside the application.")
    p.panel("OPERATING REGION", "The intended gesture starts between the two speakers, with one moving hand and a stationary background. LEFT and RIGHT refer to the user’s view of the keyboard. TOWARD shortens the acoustic paths and AWAY lengthens them.")

    p.start("01    /    Acquisition", "Recovering the carrier",
            "The first obstacle was the laptop’s audio processing. A successful audio stream gave almost no response at 19 kHz until the team changed the device settings.")
    p.metrics([("48 kHz", "Sample rate"), ("4 in / 2 out", "WASAPI stream"), ("19 kHz", "Initial test tone")])
    p.image(p.art[578], WIDTH, "Figure 1. Six-tone response on the HP EliteBook 845 G8, 15 October. The logarithmic plot uses a floor for printed zeros. The original table appears on page 12 of the progress archive [A].")
    p.h("A working stream was only the first check")
    p.para("The Realtek endpoint rejected a single input with error −9998. Four inputs and two outputs opened at 48 kHz. A separate 800 Hz check identified output 0 as the left speaker and output 1 as the right.")
    p.para("Two early scans gave 19 kHz FFT magnitudes of 0.000000016 and 0.000000010. After disabling enhancements, the reading rose to 0.021680810. Gain was uncontrolled, so the change cannot isolate a particular effect or establish acoustic sound pressure.")
    p.panel("INPUT HEADROOM", "Early motion captures exceeded full scale, with one peak near 1.99 before integer conversion. Lowering input gain produced a peak near 0.0383. We excluded the clipped examples from quantitative interpretation.")

    p.start("01    /    Doppler principle", "Reading the reflected frequency",
            "A stationary surface returns energy at the carrier frequency. Motion changes the length of the reflected path and shifts part of that energy above or below the carrier.")
    p.image(p.art[635], 393, "Figure 2. Recorded channel 0 spectrograms from the initial campaign [A, p. 14]. Time runs left to right. The lower trace shows additional energy during hand movement.")
    p.h("A path through the moving hand")
    p.para("Let L be the distance from a speaker to the hand plus the distance from the hand to a microphone. For motion slow relative to sound, a carrier of frequency f acquires the following first-order shift. We take the speed of sound c as 343 m/s.")
    p.eq("Frequency shift", "Δf  ≈  −(f / c) × dL/dt")
    p.para("A shortening path has a negative rate of change, so the reflected component moves above the tone. A lengthening path produces a negative shift. The horizontal carrier line also contains direct sound and stationary reflections.")
    p.panel("WHY ONE TONE IS AMBIGUOUS", "The microphone measures one projected rate for each path. Moving sideways toward a speaker and moving down toward the keyboard can both raise the reflected frequency. The second speaker changes the geometry.")

    p.start("01    /    Multichannel evidence", "Why a level ratio failed",
            "The first lateral detector compared reflected power between microphone inputs. Its apparent separation in two examples disappeared when the team repeated the swipes.")
    p.image(p.art[753], 357, "Figure 3. The same four-channel recording plotted on a common scale [A, p. 18]. Inputs 0 and 1 show stronger sidebands around 19 kHz than inputs 2 and 3.")
    p.para("Two initial windows gave channel ratios of −0.54 dB and −2.61 dB in opposite directions. A threshold between them would have separated those examples. Two batches of five swipes each way revealed substantial overlap.")
    p.image(p.art[810], 363, "Figure 4. Channel power ratios for 20 swipes [A, p. 19]. Each point is one trial. The horizontal lines mark pooled means. Both directions span a similar range.")
    p.h("Why four inputs do not give four independent votes")
    p.para("In the November development trials, raw correlation between inputs 2 and 3 ranged from 0.99962 to 0.99996. The detector downweights highly correlated inputs. Their weaker carrier response still contains useful directional features. The endpoint alone cannot establish the physical microphone layout.")

    p.start("01    /    Stereo geometry", "Two tones identify two paths",
            "A separate carrier for each speaker lets the detector compare the signs of the shifts even when the absolute microphone levels change.")
    p.image(p.art[915], 396, "Figure 5. Keyboard regions used for the two-tone tests [A, p. 21]. The left speaker emits 18.5 kHz and the right emits 19 kHz. Positions are schematic.")
    p.table([
        ["Left shift", "Right shift", "Interpretation near center", "Label"],
        ["Positive", "Negative", "Left path shortens, right lengthens", "LEFT"],
        ["Negative", "Positive", "Left path lengthens, right shortens", "RIGHT"],
        ["Positive", "Positive", "Both paths shorten", "TOWARD"],
        ["Negative", "Negative", "Both paths lengthen", "AWAY"],
    ], [.175,.18,.445,.20], 23, 10.6)
    p.image(p.art[922], 399, "Figure 6. Opposite swipe recordings at 19 kHz on input 1, 29 October [A, p. 21]. The short bursts occupy only part of each three-second recording.")
    p.para("A median over the whole recording can hide a brief movement. In one October session the original left-carrier test returned a usable result for only two of five trials in each direction. Studio locates an active interval before combining the evidence.")
    p.note("One October session used the middle and right speaker as endpoints despite older left/right prompts. Those trials illustrate the mechanism and are outside the scored November cohorts.")


def methods(p):
    p.start("02    /    Streaming detector", "From samples to a decision",
            "Each incoming block advances the analysis by 32 ms. The detector uses sample time, so a busy plot cannot determine how many measurements a gesture contributes.")
    p.metrics([("1,536", "Samples per input block"), ("256 ms", "Analysis window"), ("1.6 s", "Initial calibration")])
    p.h("Processing sequence")
    p.table([
        ["Stage", "Operation", "Output"],
        ["01   Capture", "Check order, clipping and missing blocks", "Four time series"],
        ["02   Separate", "Mix each carrier to complex baseband", "Eight acoustic paths"],
        ["03   Calibrate", "Estimate drift, carrier levels and noise", "Path references"],
        ["04   Detect", "Compare cleaned sidebands with the floor", "Candidate interval"],
        ["05   Resolve", "Combine shifts, phase and optional RF vote", "Label and source"],
        ["06   Report", "Retain values, timing and rejection reason", "Reviewable event"],
    ], [.214,.496,.29], 24, 10.5)
    p.h("Frequency and time resolution")
    p.para("A 4 ms Hann filter produces one complex sample per millisecond. A 256 ms window thus covers 12,288 original samples per microphone. The 512-point transform interpolates the baseband spectrum on a 1.953 Hz grid. The observation length still limits the ability to separate nearby frequencies.")
    p.h("Starting and ending an event")
    p.para("The ordinary onset threshold is 10 dB above the detector floor. Motion can continue at 6 dB. The detector weights correlated microphones together, rejects runs shorter than seven supporting frames and normally closes an established event after six quiet hops. A four-second limit guards against prolonged motion.")
    p.para("Free operation requires eight consecutive quiet hops after calibration or carrier loss. Guided replay instead opens the gate at a recorded sample. Missing blocks or unusable carriers can interrupt an event and prevent a direction decision.")
    p.panel("SIGNAL DECISION", "For each path, divide positive minus negative sideband energy by their sum. Combine the ratios across microphones. The smaller absolute carrier contrast must reach 0.075 for the signal rule to return a direction.")

    p.start("02    /    Study design", "Which recordings count?",
            "The unit of evaluation is one attempted gesture or stationary interval. Overlapping analysis windows from a single recording never become separate test examples.")
    p.h("6 November    /    Model development")
    p.para("One participant recorded two sessions on the same night. Each contained five examples of LEFT, RIGHT, TOWARD, AWAY and IDLE. Each clip lasts 3.5 seconds and has four inputs. The two sessions supplied 50 approved recordings.")
    p.para("We trained on one complete session and evaluated the other, then reversed the split. Preprocessing that learns parameters used only the training fold. The deployment fit used all 50 recordings after the fold comparisons. We treated the first session’s hand assignment as unknown.")
    p.h("20 November    /    Later development replay")
    p.table([
        ["Archive component", "WAVs", "Use in the analysis"],
        ["Calibration", "3", "Device reference only"],
        ["Interrupted pilot", "3", "Outside the main protocol"],
        ["Retakes", "13", "Retained separately from accepted attempts"],
        ["Accepted main trials", "27", "Six per movement and three IDLE trials"],
        ["Total", "46", "Only the accepted trials enter the denominator"],
    ], [.287,.126,.587], 23, 10.6)
    p.para("Trials 1–8 used the earlier V3 capture procedure and trials 9–27 used V4. The accepted set was already selected when replay began. Normalized audio hashes showed no exact overlap between the two dates. One participant and repeated inspection still limit independence.")
    p.h("Scoring rules")
    p.para("A correct movement requires exactly one event with the target direction. A stationary trial requires a valid quiet interval. UNKNOWN, MISS and MULTIPLE all count as errors. Multiple detections fail even if one has the right label.")
    p.panel("THREE DENOMINATORS", "Strict match divides correct trials by all trials. Coverage is the fraction assigned one of the five defined classes. Conditional accuracy divides correct trials by covered trials. We always report the strict count first.")

    p.start("02    /    Classifier design", "How the models see a gesture",
            "The private classifier receives audio from a completed event. It never receives a target direction, intended speed, participant hand, trial number or slide action.")
    p.h("Two timing protocols")
    p.para("The whole-window comparison uses the full training clip. On 20 November it takes 0.5 seconds before GO and three seconds after it. The event comparison extracts the detected interval with 160 ms of context on each side. Stationary training examples use the 0.5–1.5 s portion of IDLE clips.")
    p.h("Four feature sets")
    p.table([
        ["Code", "Input indices", "Features per path", "Total"],
        ["legacy68", "0 and 1", "17 conventional summaries", "68"],
        ["weak68", "2 and 3", "17 conventional summaries", "68"],
        ["multi136", "0, 1, 2 and 3", "17 conventional summaries", "136"],
        ["motion80", "0, 1, 2 and 3", "10 temporal summaries", "80"],
    ], [.208,.222,.407,.163], 22.5)
    p.para("An 8,192-sample Hann short-time Fourier transform (STFT) advances by 2,048 samples. Each conventional path compares power 12–150 Hz above and below the carrier with energy in the central ±12 Hz band. Features summarize balance, activity, asymmetry and changes over time. The temporal alternative also describes each third of the interval.")
    p.h("Three learning algorithms")
    p.table([
        ["Method", "Settings used in the comparison"],
        ["Random Forest (RF)", "300 trees, depth 5, minimum leaf 2, balanced classes, seed 42"],
        ["Support vector machine", "Standardized RBF kernel, C = 1, scaled gamma, balanced classes"],
        ["Logistic regression (LR)", "Standardized inputs, C = 1, balanced classes"],
    ], [.316,.684], 24, 10.3)
    p.panel("PRIVATE EVENT MODEL", "The default event_weak68_RF uses microphone indices 2 and 3 for the classifier. All four inputs contribute to detection and speed. A vote of IDLE on an ordinary detected motion yields UNKNOWN. Low-quality inputs can also prevent a decision.")

    p.start("02    /    Low-frequency estimation", "Detecting slow movement",
            "Two slow downward motions produced UNKNOWN in an early live session. A slow upward motion produced AWAY. These observations exposed a gap between the spectral detector and the classifier.")
    p.h("Why the old threshold mattered")
    p.para("At 18.5 kHz, a projected speed of 0.05 m/s shifts the signal by about 5.4 Hz. The ordinary spectrum starts at 7.8125 Hz and the model’s sidebands begin at 12 Hz. Interpreting the first available bin as the true peak would overestimate some slow speeds.")
    p.table([
        ["Shift at 18.5 kHz", "Equivalent speed", "Meaning for the estimator"],
        ["3.25 Hz", "0.030 m/s", "Lower limit of phase-rate acceptance"],
        ["5.40 Hz", "0.050 m/s", "Example below the spectral search band"],
        ["7.8125 Hz", "0.072 m/s", "First ordinary spectral bin"],
        ["12.00 Hz", "0.111 m/s", "Start of the classifier sidebands"],
    ], [.239,.232,.529], 23.5, 10.45)
    p.h("Resolving small shifts from phase")
    p.para("The estimator subtracts measured carrier drift and differences successive 16 ms complex averages. This suppresses a stable reflection. The phase advance of the differences estimates the remaining signed frequency. Stronger high-frequency energy can veto a slow estimate that may be an alias.")
    p.h("When phase can change a label")
    p.para("Both carriers must support the direction with coherence of at least 0.90 and absolute rates from 3.25 Hz up to, but excluding, 12 Hz. The evidence must clear the noise and carrier-relative energy checks.")
    p.para("The phase pair must agree with the integrated signal decision on at least 15 supporting hops and at least 70% of the event. Directional contrast must reach 0.80. When these conditions hold, the phase decision can override the forest. Review preserves the original vote.")
    p.panel("PHYSICAL EVIDENCE", "None of the 27 accepted guided trials triggered the override. The improvement on page 20 comes from controlled generated echoes. These recordings do not establish a minimum detectable hand speed.")

    p.start("02    /    Measurement", "What the speed display means",
            "The app estimates how quickly an acoustic path changes. A hand moving almost across a path can travel a long distance while producing a small measured shift.")
    p.eq("Radial equivalent", "v = 343 × Δf / (2f) = −½ × dL/dt")
    p.para("The factor of two expresses the result as an equivalent one-way speed. The actual speakers and microphones are separated. The quantity equals half the negative rate of change of the complete reflected path. A positive value means that the path shortened.")
    p.h("How readings are assembled")
    p.table([
        ["Readout", "Calculation"],
        ["Live speed", "Larger absolute value across the valid carriers at that hop"],
        ["Mean and peak", "Mean and maximum of the available frame speeds"],
        ["Active seconds", "Number of supporting event frames multiplied by 0.032 s"],
        ["Signed displacement", "Sum of signed speeds on one carrier, each multiplied by 0.032 s"],
        ["Projected path length", "Same sum with absolute values, so reversals do not cancel"],
    ], [.30,.70], 24, 10.5)
    p.para("For both distance estimates, the engine selects the carrier with the most valid event samples. It requires 60% coverage and leaves missing samples out. The live speed may switch carrier. Multiplying its average by elapsed time need not reproduce the signed displacement.")
    p.h("Worked calculation with an assumed constant shift")
    p.eq("19 kHz carrier", "+10 Hz  →  +0.0903 m/s  →  +7.22 cm in 0.80 s")
    p.para("This example assumes 25 valid hops on the same carrier. A reversal would reduce the signed displacement even if the hand kept moving. The numbers illustrate the calculation only.")
    p.panel("THE OBSERVED SLOW LIFT", "The display showed a displacement magnitude of 23.4 cm over 3.07 s. The operator estimated 15–20 cm by eye. No external reference or raw recording was available, so we cannot calculate a measurement error from this observation.")

    p.start("02    /    Failure analysis", "Why a swipe can look like depth",
            "Beyond the right speaker, moving farther right can lengthen both acoustic paths. The same sign pair occurs when the hand moves away from the laptop.")
    p.h("Two observed errors")
    p.table([
        ["Event", "Reported hand movement", "Label", "Contrast"],
        ["9", "Right speaker to beyond the right edge", "AWAY", "88%"],
        ["10", "Return from outside toward the speaker", "TOWARD", "98%"],
    ], [.123,.50,.18,.197], 27, 10.7)
    p.para("The operator confirmed these two paths after the session. A high contrast means the positive and negative sideband energies differ strongly. It cannot distinguish two different trajectories that produce the same pair of signs.")
    p.h("Geometry check at the same rightward speed")
    p.para("We simulated a 0.20 m/s rightward movement with speakers at x = ±15 cm, y = z = 0, a microphone at (0, −10, 15) cm and a reflector at y = 12 cm, z = 10 cm. A centered finite difference of total path length predicts the shifts at each position.")
    p.table([
        ["Assumed position", "18.5 kHz", "19 kHz", "Sign rule", "Condition no."],
        ["Center, x = 0 cm", "−7.47 Hz", "+7.67 Hz", "RIGHT", "2.21"],
        ["Outside, x = +25 cm", "−18.06 Hz", "−14.20 Hz", "AWAY", "6.99"],
    ], [.254,.173,.173,.17,.23], 26, 10.5)
    p.note("Simulation from research/edge_geometry.py [C]. These dimensions describe the model. The operator’s actual hand coordinates were unavailable.")
    p.h("Could two shifts recover two components?")
    p.para("Given exact positions and an assumed plane of motion, a local two-axis solver recovered the simulated velocity. The larger condition number at the edge indicates greater sensitivity to measurement errors. Position is unknown during ordinary laptop operation.")
    p.panel("DESIGN CONSEQUENCE", "The application warns that a depth result near a speaker can also be a lateral swipe. Automatically reversing every such result would introduce errors on genuine depth movements. The recommended interaction area stays between the speakers.")


def results(p):
    counts = json.loads((DOCS / "final_comparison.json").read_text())
    a, b = counts["sessions_50"], counts["guided_27"]
    assert b["DSP"] == DATA["guided"]["signal"]["correct"]
    assert b["event_weak68_RF"] == DATA["guided"]["assisted"]["correct"]
    p.start("03    /    Baseline and ablation", "Reproducing the baseline",
            "The original notebook and the shared extractor agreed on all 3,400 feature values. The Random Forest score still changed with the software environment.")
    p.h("Whole clips from the two November sessions")
    p.table([
        ["Implementation", "Forest", "SVM", "Protocol"],
        ["Earlier notebook result", "49/50", "47/50", "Legacy 68 features"],
        ["scikit-learn 1.6.1 rerun", "49/50", "47/50", "Same two session folds"],
        ["scikit-learn 1.9.1 rerun", "47/50", "47/50", "Same two session folds"],
    ], [.344,.146,.139,.371], 25, 10.8)
    p.para("The 1.9.1 forest added two LEFT-to-AWAY errors. The original notebook environment was incompletely recorded. The comparison demonstrates version sensitivity without identifying a particular library change as its cause. The final model comparison uses 1.9.1 throughout.")
    p.h("Which channels helped the signal decision?")
    p.bars([(label, b[mode], PINE if mode in ("weak", "DSP") else FADE) for label, mode in [
        ("Input 0", "mic0"), ("Input 1", "mic1"), ("Input 2", "mic2"), ("Input 3", "mic3"),
        ("Inputs 0 and 1", "strong"), ("Inputs 2 and 3", "weak"), ("All four inputs", "DSP"),
    ]], 27, "Figure 7. Engine 1.1, guided replay. The detector kept its event boundaries while the direction rule used the listed inputs. These counts replace earlier channel comparisons for the current engine.", label=127, height=23)
    p.para("Inputs 2 and 3 performed similarly alone and together, consistent with their high correlation. A one-trial difference between the pair and all four channels is weak evidence for changing the default.")
    p.panel("WINDOW LENGTH", "At 128, 192 and 256 ms, the signal rule matched 21, 21 and 20 of 27 trials respectively. The 256 ms default preserves access to smaller shifts and matches the event model’s training pipeline.")

    p.start("03    /    Model comparison", "All 24 classifier configurations",
            "Each cell reports two counts in order. The first is correct out of 50 held-out session predictions. The second is correct out of 27 later guided trials using a fit on all 50 clips.")
    for mode, label in (("whole", "Fixed 3.5-second windows"), ("event", "Detected events with context")):
        p.h(label)
        rows = [["Feature set", "RF", "SVM", "LR"]]
        for schema in ("legacy68", "weak68", "multi136", "motion80"):
            keys = [f"{mode}_{schema}_{method}" for method in ("RF", "SVM", "LR")]
            rows.append([schema]+[f"{a[k]}   /   {b[k]}" for k in keys])
        p.table(rows, [.31,.23,.23,.23], 25, 11)
    p.note("Example — event weak68 RF gives 48/50 on the session comparison and 24/27 on guided replay. SVM denotes the support vector machine. LR denotes logistic regression.")
    p.h("Why the deployment choice differs from the highest score")
    p.para("The fixed-window motion80 forest had the largest guided count, 26. Its event counterpart matched 23. The first model needs a cue and a complete window around it. A continuous stream does not supply that boundary.")
    p.para("The event weak68 forest matched 24 of 25 trials in each session fold, with macro F1 of 0.9608. One RIGHT and one LEFT became AWAY. Its guided count tied two event SVM configurations. We retained the existing forest for continuity with the streaming implementation.")
    p.panel("MODEL SELECTION LIMIT", "The same development recordings informed the event gate and the comparison of alternatives. The table describes the candidates on these recordings. A fresh cohort is required to estimate their ranking on new users.")

    p.start("03    /    Guided trial results", "With a known start cue",
            "The GO sample opens the event detector. It supplies timing only. Of the 27 accepted trials, the historical V2 detector matched 12, the signal rule matched 20 and the assisted system matched 24.")
    p.matrix("guided", "signal", "Public signal rule     /     20 of 27 exact matches")
    p.matrix("guided", "assisted", "Private event forest     /     24 of 27 exact matches")
    p.note("Rows are intended gestures. Columns are predictions. Green cells are correct, orange cells are errors and dashes indicate zero. Unk. means UNKNOWN. Multi. means more than one event.")
    p.h("Where the four additional matches came from")
    p.para("The forest recovered two LEFT and two RIGHT trials and retained all 20 signal-only matches. Both systems split TOWARD trials 15 and 17 into multiple events. Both labeled a fast LEFT on trial 23 as TOWARD.")
    p.para("Both covered 25 of 27 trials. The forest matched 24 of these 25, giving 96.0% conditional accuracy, 88.9% strict accuracy and 0.9273 macro F1 across the five intended classes. The signal rule scored 80.0% conditional, 74.1% strict and 0.7878 macro F1.")
    p.panel("STATIONARY EXPOSURE", "All three IDLE trials stayed quiet. Together they contain only 10.4 seconds after GO. That exposure is too short to estimate false commands per minute in a presentation.")

    p.start("03    /    Uncued trial results", "When the start cue is withheld",
            "Each recording started a fresh detector. We streamed all samples in 1,536-sample blocks. The detector received neither GO nor a target. The scoring code used them only after prediction.")
    p.matrix("uncued", "signal", "Public signal rule     /     18 of 27 exact matches")
    p.matrix("uncued", "assisted", "Private event forest     /     22 of 27 exact matches")
    p.note("The same row and column conventions apply as on page 17. Both systems recorded two event starts before the stored cue. The recordings lack independent annotations of the pre-cue motion.")
    p.h("What changed when the gate opened automatically?")
    p.para("Both systems had one more multiple detection on RIGHT and one more on TOWARD. The uncued signal rule also returned UNKNOWN on one LEFT trial. The forest retained all 18 signal matches and recovered four lateral trials.")
    p.table([
        ["System", "Strict", "Coverage", "Conditional", "Macro F1"],
    ]+[[name, f"{d['correct']}/27", f"{sum(sum(row[:5]) for row in d['matrix'])}/27",
         f"{d['conditional']:.1%}", f"{d['macro_f1']:.4f}"]
       for name, d in [("Signal only", DATA["uncued"]["signal"]), ("With forest", DATA["uncued"]["assisted"])]],
        [.23,.16,.19,.22,.20], 22, 10.5)
    p.panel("STARTUP RULE", "The earlier forest replay matched 17/27 with eight starts before GO. Waiting for a quiet window raised this to 22/27. Those files motivated the change. Separate file starts still differ from continuous live use.")

    p.start("03    /    Transfer learning", "Did outside data help?",
            "The transfer experiment tested whether a network trained on acoustic digit images could learn a useful starting representation for laptop gestures.")
    p.h("A separate source task")
    p.para("We used 600 tablet spectrogram images from ISAC-Gesture-Demo [3]. A compact encoder trained on 480 examples from eight users. Its digit classifier matched 83 of 120 images from two held-out users. Source images were converted to grayscale, resized to 40 × 40 and standardized. Their axes lacked calibrated physical units.")
    p.h("Adapting the encoder")
    p.para("We replaced the digit head with a five-class output. Each local recording supplied eight ordered views, one per carrier and input, covering ±180 Hz. All views of a trial stayed together. All layers were fine-tuned for 25 epochs. The comparison network started from fresh weights with the same target schedule and folds.")
    p.table([
        ["Seed", "Scratch / 50", "Transfer / 50", "Scratch / 27", "Transfer / 27"],
        ["17", "49", "50", "22", "22"],
        ["42", "49", "50", "24", "23"],
        ["73", "50", "50", "23", "23"],
    ], [.12,.215,.225,.215,.225], 26, 10.8)
    p.note("The columns marked / 50 are session holdouts. The / 27 columns use whole guided windows. Changing the seed repeats training on the same recordings. It does not increase the number of independent trials.")
    p.h("Interpretation")
    p.para("On the later guided trials the transferred encoder tied the model trained from scratch twice and scored one fewer match once. The whole-window multi136 forest matched 25. None of these comparisons tests automatic event timing.")
    p.panel("DEPLOYMENT DECISION", "The source task has different gestures, a different device and uncertain frequency scaling. We found no consistent advantage on the later laptop trials. The convolutional network remains an experiment. The released desktop does not depend on it.")
    p.note("Credit goes to the IPMC group at Shenzhen University, under CC BY 4.0 [3–4]. The project used its own encoder. PreGesNet [2] informed the question. No source digit was relabeled as a laptop direction.")

    p.start("03    /    Controlled signal tests", "Slow echoes and missed events",
            "Generated signals let us vary shift and echo level separately. These tests exercise the algorithm under known inputs and reveal where the detector stops responding.")
    p.h("The same 4–8 Hz sweep before and after the phase change")
    p.bars([("Earlier detector", 8, CLAY), ("With phase tracking", 24, PINE)], 24,
           "Figure 8. Six shift magnitudes × two signs × two echo levels. A case passes only when the detector returns one correct event.", label=137, height=28)
    p.h("Other generated conditions")
    p.table([
        ["Input condition", "Result", "Observed behavior"],
        ["Shifts from 1 to 3 Hz", "0/12", "Below the accepted phase range"],
        ["Shifts from 10 to 125 Hz", "16/20", "Some weak reflections failed"],
        ["Speed ±20%, echoes 6%, 15%, 32%", "36/36", "All matched with phase support"],
        ["Noisier, speed ±30%, echoes 8%, 20%", "24/24", "All matched"],
        ["Noisier, 3.5% echoes", "0/12", "Every movement missed"],
        ["Stationary controls", "0 events", "18 short generated trials"],
    ], [.425,.143,.432], 25, 10.45)
    p.h("Why the phase rule helped")
    p.para("When a generated movement slowed, the first version split all 12 cases at 6% echo amplitude. Lowering the continuation requirement by 4 dB after phase onset kept the events intact. The onset requirement stayed fixed. These 12 cases helped tune the rule.")
    p.para("Only eight of the 36 variable-speed forest votes alone matched the intended direction. The combined system succeeded because the phase evidence was sustained. The same mechanism had no qualifying override in the guided human recordings.")
    p.panel("LIMIT OF THE SWEEP", "At the lowest echo level in the noisy test, sensitivity collapsed. The generated input does not capture all changes in palm orientation, room reflections and device gain. A physical slow-motion study is still required.")


def application(p):
    p.start("04    /    Doppler Studio 1.5.1", "Reading the desktop",
            "The public Windows edition runs the signal detector with no trained model. The private research edition can add a classifier. Both open with the audio stream off.")
    p.screen("monitor", "Figure 9. Studio 1.5 Monitor during silent synthetic replay. The display shows live activity separately from the last completed event. This screen uses the signal-only decision.")
    p.h("Follow the current event")
    p.para("Play silent demo sends generated samples through the detector without opening the microphone. In Monitor, ACTIVE is provisional. Last event displays the completed direction. A missing speed means that the current evidence cannot support an estimate.")
    p.h("Inspect the decision")
    p.para("Stop the stream and open Review. Search with Ctrl+F for a direction or event number. Compare the final label, decision source, signed shifts and speed. In the research build, the original model vote remains visible even when phase evidence changes the decision.")
    p.h("Set up the display")
    p.para("Settings opens with Ctrl+comma. Studio 1.5.1 offers Cream, Sage, Graphite, Rose and Dusk. Grid visibility and animation preferences are saved locally. These choices leave the acoustic thresholds and the separate audio permissions unchanged.")
    p.note("The public ZIP includes the illustrated Studio Guide.html beside Doppler Studio.exe. See page 27 for package verification and the source workflow.")

    p.start("04    /    Guided study", "Separating targets from readings",
            "The study screen distinguishes what the operator was asked to do from what the detector observed. The timing of feedback depends on the protocol.")
    p.screen("guided", "Figure 10. A guided study before a movement. The target describes the requested path. The empty measurement fields contain no observed values yet.")
    p.table([
        ["Study", "When readings appear", "Purpose"],
        ["5 trials", "After STOP and analysis", "Check the basic setup"],
        ["8 trials", "After STOP and analysis", "Investigate slow and edge motion"],
        ["50 trials", "After Accept, Repeat or Skip", "Record a decision before feedback"],
    ], [.175,.396,.429], 23, 10.5)
    p.para("The result strip shows the detected gesture, mean and peak radial speed in m/s, active time in seconds and signed displacement in cm. Several events, missing samples or an interruption can leave values unavailable. A dash must never be entered as zero.")
    p.h("Preserving the attempt record")
    p.para("Attempt history retains repeats and skips. Score the saved predictions of accepted attempts in Validation. Accept correctly performed trials even when the label is wrong. Reserve Repeat for an execution problem and document the reason. No study action automatically retrains the classifier.")
    p.note("Guided study saves audio locally. Ordinary live monitoring does not write a WAV. Keep personal profiles, recorded trials and exports out of the public distribution.")

    p.start("04    /    Interaction design", "One command per outward swipe",
            "To advance twice, the presenter must move a hand back to the middle. The detector should still record that return. The slide controller decides whether it should change the slide.")
    p.screen("slides", "Figure 11. The built-in presentation after a RIGHT event. Slide 2 remains visible while the controller waits for evidence of a return. The app cannot sense an absolute center position.")
    p.table([
        ["Hand action", "Controller state", "Visible slide"],
        ["Start at center", "READY", "1"],
        ["Swipe right", "RETURN TO CENTER", "2"],
        ["Return left and pause", "HOLD STILL, then READY", "2"],
        ["Swipe right again", "RETURN TO CENTER", "3"],
    ], [.354,.403,.243], 21.5, 10.5)
    p.para("A command needs an enabled mapping, a complete event and at least 0.20 contrast. Once locked, the controller consumes the opposite direction from the label or the signal rule. Eight quiet frames then restore readiness. If it misses the return, move to center, pause and choose I’m centered.")
    p.para("TOWARD starts a manual presentation on slide 1. A separate AWAY when ready disables the controls. Esc stops audio and disarms actions. All commands stay inside the demo.")
    p.note("The sequence above is a software check. A presenter’s success rate and time between repeated swipes have yet to be measured in a continuous session.")

    p.start("04    /    Verification", "What the release checks establish",
            "We tested the application logic and the extracted Windows packages separately. All of these checks can run without a person performing a physical gesture.")
    p.h("Release verification    /    19 December")
    p.table([
        ["Environment", "Outcome", "Scope"],
        ["Local research checkout", "68 passed", "Includes private-data tests"],
        ["Clean public checkout", "64 passed, 4 skipped", "Four need recordings or a model"],
        ["Extracted public package", "Passed, 0 models", "Silent DSP replay and desktop"],
        ["Extracted private package", "Passed, 24 models", "Local fitted models available"],
    ], [.315,.256,.429], 26, 10.3)
    p.para("Both packaged checks exercised six pages, three themes, review search, loading and hold feedback, swipe return and scoring. The generated sequence produced LEFT, RIGHT, TOWARD and AWAY. Audio was off. These checks establish software behavior under known inputs.")
    p.h("Can processing keep up with the input stream?")
    p.table([
        ["Paced generated replay", "Blocks", "Drops / gaps", "P95 time", "CPU"],
        ["10 min before quiet startup", "18,750", "0 / 0", "2.78 ms", "5.8%"],
        ["65 s with quiet startup", "2,031", "0 / 0", "2.14 ms", "5.0%"],
    ], [.357,.14,.186,.174,.143], 25, 10.45)
    p.note("CPU is a fraction of one core. P95 is the 95th percentile of processing time per 32 ms input block. The longer run predates the final startup rule.")
    p.para("The shorter run’s P95 processing time was well below the block duration. A normal decision followed the estimated event end by 288 ms in the paced check. This interval includes the event release logic. The actual hand-stop time was unobserved.")
    p.h("Distribution boundary")
    p.para("The public archive contains the executable, supporting runtime, licenses and illustrated guide. It excludes learned parameters, original recordings, local device settings and trial histories. The research version remains private.")
    p.panel("LIMIT OF VERIFICATION", "Passing a deterministic replay checks the software path. A real presentation also depends on device routing, gain, room reflections, hand position and how clearly the presenter pauses.")

    p.start("04    /    Validity and next experiment", "What still needs a physical test",
            "The highest priority is to measure errors during ordinary use on people and sessions that played no part in development. The following protocol is proposed work.")
    p.table([
        ["Open question", "Independent evidence needed"],
        ["Recognition across users", "New participants and days with one frozen detector"],
        ["False slide commands", "Timed stationary periods and unrelated movements"],
        ["Slow downward motion", "Independent timing, measured heights and recorded pose"],
        ["Speed and displacement", "Synchronized path reference and acoustic geometry"],
        ["Repeated swipes", "Annotated commands, returns, false reversals and delays"],
    ], [.355,.645], 25, 10.6)
    p.h("1    Freeze the system and record the setup")
    p.para("Record the application version, selected decision mode, model digest if used, thresholds, gain settings, room and device mapping before collecting a new session. Complete device checks separately. Keep diagnostic attempts outside the main study.")
    p.h("2    Collect a balanced study without prediction feedback")
    p.para("Use ten randomized blocks of five classes, one of each class in every block. Record hand, palm orientation, starting region and intended speed. Save the execution decision before seeing the prediction. Retain every accepted error and identify all retakes.")
    p.h("3    Measure error at the level of intended use")
    p.para("Report strict counts, coverage and class errors by participant and session. For continuous operation, report unintended actions per minute and the fraction of right–return–right sequences that advance exactly twice. Keep stationary exposure and action counts together.")
    p.para("For physical readings, project an independently timed trajectory onto the same speaker–hand–microphone path. Report signed bias, mean absolute error and missing estimates. Keep total hand travel separate from radial-equivalent displacement.")
    p.panel("AVOIDING A SECOND DEVELOPMENT SET", "If a new result leads to a change in thresholds, model or protocol, document that revision. Reserve a separate session for the next evaluation. The same recordings cannot serve as both the reason for a change and independent confirmation of it.")

    p.start("04    /    Conclusions", "What the project demonstrates",
            "Two distinct tones make it possible to detect motion and estimate its direction using the existing laptop audio hardware. The device works best as a constrained interaction experiment.")
    p.h("The strongest evidence")
    p.bars([("Signal only, no cue", 18, CLAY), ("Private RF, no cue", 22, PINE),
            ("Signal only, guided", 20, CLAY), ("Private RF, guided", 24, PINE)], 27,
           "Figure 12. Exact matches on the same 27 trials. The public download corresponds to the signal-only rows. These four replays reuse the same recordings.", label=144, height=28)
    p.para("The private classifier recovered four lateral trials in each comparison. Four multiple detections remained without the cue. Improving event boundaries would address errors a direction classifier cannot repair after segmentation.")
    p.h("The engineering contribution")
    p.para("The application separates acoustic detection, optional classification, measurement and command handling. The separation lets a presenter return to center without reversing a slide and lets an investigator inspect the return stroke afterwards.")
    p.para("A phase-based estimate extends sensitivity on controlled slow signals. The public release also makes the main limits visible. Weak echoes can disappear, the speaker boundary can change a sign pair and a projected displacement can differ from total travel.")
    p.panel("FINAL ASSESSMENT", "Studio 1.5.1 is ready for a supervised demonstration and further data collection. The evidence supports feasibility on the studied laptop. It does not establish a general live recognition rate or calibrated hand tracking.")
    p.citation("Open the Windows release and illustrated guide package", REPO+"/releases/tag/v1.5.1",
               "Download the signal-only archive. Extract it fully and open Doppler Studio.exe. The silent demo is the recommended first check.")


def references(p):
    p.start("Appendix    /    Reproduction", "Reproducing the evidence",
            "Report 1.1 covers Studio 1.5.1 at tag v1.5.1, commit 55432e6. The paired replay and report scripts accompany this edition on the main branch. The recognition engine remains at 1.1.")
    p.h("Public Windows package")
    p.para("The archive Doppler-Studio-Signal-Windows-x64-v1.5.1.zip contains 103,503,824 bytes. Compare the SHA-256 digest of the downloaded ZIP with the value below. Use a writable directory and keep the executable beside its supporting files.")
    p.para("23ac2f0024f33ef374f941a8a868a6cfe03774ac383b2a9dc301818b7206577c", 10.7, 15, PINE, BOLD)
    p.h("Checks available in a public checkout")
    p.table([
        ["Task", "Command from the repository root"],
        ["Create an environment", r"py -3.13 -m venv .venv-studio"],
        ["Select Python", r"$py = '.\.venv-studio\Scripts\python.exe'"],
        ["Install dependencies", r"& $py -m pip install -r requirements-studio.txt"],
        ["Run the test suite", r"& $py -m pytest -q tests"],
        ["Launch Studio", r".\studio.cmd"],
    ], [.342,.658], 22.5, 10.55)
    p.h("Reproduce the aggregate tables")
    p.para("With authorized access to the original guided archive and the frozen event forest, run research/final_replay.py in the Studio environment. It creates a fresh engine for each file and prints aggregate counts, confusion matrices and paired matches. It performs no fitting.")
    p.para("The --comparison option reads the saved session and guided metrics for the 24 models. The published JSON files contain only aggregate results. Rebuilding this PDF needs neither recordings nor trained parameters.")
    p.citation("Report source and build instructions", REPO+"/blob/main/docs/weekly/README.md",
               "The generator reads the public progress archive, the Studio 1.5 screenshots and the aggregate tables. The document uses Calibri and Georgia on Windows.")
    p.citation("Paired replay script", REPO+"/blob/main/research/final_replay.py",
               "Use the report edition’s source with the unchanged 1.1 engine. The default private classifier is event_weak68_RF. Its deployment digest is recorded in the model card [D].")
    p.note("The silent demonstration and public test suite do not reproduce experiments that require the private datasets. No student recordings or model files accompany the public report.")

    p.start("Appendix    /    Sources", "References and project records",
            "The links below identify the source material, the project’s own experimental records and the versioned implementation. Select a title to open the corresponding record.")
    p.h("Research and source data")
    p.citation("[1]   Gupta, Morris, Patel and Tan. SoundWave. CHI 2012, pp. 1911–1914.",
               "https://doi.org/10.1145/2207676.2208331",
               "Using the Doppler Effect to Sense Gestures. Background for the laptop acoustic sensing approach.")
    p.citation("[2]   Zou et al. PreGesNet. IEEE Transactions on Mobile Computing.",
               "https://doi.org/10.1109/TMC.2024.3419556",
               "Research context for acoustic gesture pretraining. The local pilot used a separate implementation.")
    p.citation("[3]   IPMC, Shenzhen University. ISAC-Gesture-Demo.",
               "https://github.com/ISAC-GROUP/ISAC-Gesture-Demo/tree/a7dbbffa7856ecb862eb669839988d631df058cd",
               "Tablet digit images, source revision a7dbbff. The transfer pilot converted, resized and standardized the images. The project does not redistribute them.")
    p.citation("[4]   Creative Commons Attribution 4.0 International.",
               "https://creativecommons.org/licenses/by/4.0/",
               "Terms for the source data used in the transfer experiment.")
    p.h("Project evidence")
    p.citation("[A]   Cumulative progress archive 0.8, 18 December 2026.",
               TAG+"docs/Ultrasonic%20Main%20Report%20Version%200.8%20December%202026.pdf",
               "Original project measurements and plots on pp. 12–22, historical references on p. 37 and the December engineering appendices. Figures 1–6 and the cover image come from this record.")
    p.citation("[B]   Baseline reproduction and transfer pilot, 16 December.",
               TAG+"docs/FINAL_REPORT_v1.md",
               "Original notebook comparison, feature checks, initial detector experiments and model training.")
    p.citation("[C]   Recognition engine 1.1 evaluation, 18 December.",
               TAG+"docs/REPORT_v1_1.md",
               "Development cohorts, errors, phase checks, edge simulation and paced tests. The final edition adds a direct uncued signal-only comparison on the same cohort.")
    p.citation("[D]   Classifier specification and provenance.",
               TAG+"docs/MODEL_CARD.md",
               "Feature definitions, deployment digest and limitations. Studio 1.5 slide handling follows the return rule on page 23.")
    p.citation("[E]   Studio 1.5 source, screenshots and tests.", TREE,
               "The release contains the desktop implementation and command logic. Figures 9–11 show the project’s own Studio screens.")
    p.citation("[F]   Weekly engineering reports 1–11.", TREE+"docs/weekly",
               "The chronological record from feasibility testing through desktop verification.")


def exhibition(p):
    p.start("Appendix    /    Exhibition", "How noise affects gesture detection",
            "We added synthetic noise to copies of the 27 development recordings and ran the private event classifier without a start cue. The experiment measures sensitivity to interference in recorded signals. The exhibition hall still needs a live test.")
    p.h("Exact matches under simulated interference")
    noise = json.loads((DOCS / "exhibition_noise.json").read_text())
    rows = [["Added noise", "RMS", "Correct", "Changed"]]
    for key, name, level in [
        ("original", "Original audio", "0"),
        ("150-7500 Hz, 0.05 RMS", "150 Hz to 7.5 kHz", "0.05"),
        ("wideband, 0.05 RMS", "Broadband", "0.05"),
        ("18.1-19.4 kHz, 0.05 RMS", "18.1 to 19.4 kHz", "0.05"),
        ("18.1-19.4 kHz, 0.01 RMS throughout", "18.1 to 19.4 kHz throughout", "0.01"),
        ("18.1-19.4 kHz, 0.01 RMS from 2 s onward", "18.1 to 19.4 kHz starting at 2 seconds", "0.01"),
        ("150-7500 Hz, 0.40 RMS and hard clipping", "150 Hz to 7.5 kHz with hard clipping", "0.40"),
    ]:
        row = noise[key]
        assert row["trials"] == 27
        rows.append([name, level, f"{row['correct']}/27", f"{row['changed_from_original']}/27"])
    p.table(rows, [.534, .128, .16, .178], 21, 10.5)
    p.note("RMS denotes the nominal root mean square amplitude of the added noise relative to digital full scale. These levels have no calibrated conversion to room sound pressure. The last column counts predictions that differed from the original replay.")
    p.h("Why the frequency range matters")
    p.para("The detector looks for shifts close to 18.5 and 19 kHz. Adding lower-frequency noise left the total at 22 correct trials, although two predictions changed. Strong broadband noise and interference near the carriers reduced the count to zero. The low-frequency clipping test combined higher noise amplitude with hard limiting, so it cannot isolate the effect of clipping.")
    p.para("When interference began two seconds into the recording, 12 of 27 trials had a detection before the movement cue. This condition shows how a sudden change after calibration can trigger the detector while the hand is still.")
    p.h("Checking the demonstration laptop")
    p.para("Studio 1.5.1 adds two themes and corrects the speed axis. The local suite passed 69 tests. The public Windows build completed a silent replay of four gestures in order. The separate exhibition launcher checks signal quality and unwanted activity for 12 seconds before a demonstration.")
    p.panel("ON SITE", "Keep the keyboard area clear during the room check. If reception is weak or the input clips, move away from loudspeakers and repeat the check. Then try all four gestures. If the room remains unstable, identify the demonstration as a replay and use the recorded example.")
    p.citation("Interference experiment and reproducible settings", REPO+"/blob/main/research/exhibition_noise.py",
               "The script uses a fixed random seed for each recording. Repeating the analysis requires local access to the approved recordings and fitted model.")


def build():
    fonts()
    stream = BytesIO()
    p = Report(stream)
    for chapter in (opening, acoustics, methods, results, application, references, exhibition):
        chapter(p)
    assert p.n == PAGES
    p.finish(p.n)
    p.c.save()
    doc = PdfReader(stream)
    assert len(doc.pages) == len(doc.outline) == PAGES
    for i, (page, entry) in enumerate(zip(doc.pages, doc.outline, strict=True)):
        assert doc.get_destination_page_number(entry) == i
        assert page.extract_text().strip()
    OUT.write_bytes(stream.getvalue())
    print(OUT.name, OUT.stat().st_size, sha256(OUT.read_bytes()).hexdigest())


if __name__ == "__main__":
    build()
