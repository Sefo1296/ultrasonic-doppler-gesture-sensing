"""Build the four weekly PDFs and the cumulative v0.8 report from public inputs.

Run with Python on Windows, reportlab 4.4.10, pypdf 6.21.4 and Pillow.
The numeric summaries below transcribe the cited runs. This does not run inference.
"""

import os
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Link
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OLD = DOCS / "Ultrasonic Main Report Version 0.7 November 2026.pdf"
MAIN = DOCS / "Ultrasonic Main Report Version 0.8 December 2026.pdf"
TEAM = "Saif Eldin Hany   •   Amr Mohamed   •   Mohamed Alaa"
DATE = "18 December 2026"
PROJECT = "Ultrasonic Doppler Gesture Sensing"
REPO = "https://github.com/Sefo1296/ultrasonic-doppler-gesture-sensing"
W, H = A4
X, R = 54, W - 54
WIDTH = R - X
INK, FADE, PINE, CLAY = "#322920", "#665d50", "#185e48", "#983d1f"
LINE, PALE, MILK, WHITE = "#d7cbb9", "#f4eddf", "#fbf8f1", "#ffffff"
BODY, BOLD, ITALIC, DISPLAY = "Calibri", "CalibriB", "CalibriI", "GeorgiaB"


def fonts():
    folder = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name, file in [
        (BODY, "calibri"),
        (BOLD, "calibrib"),
        (ITALIC, "calibrii"),
        (DISPLAY, "georgiab"),
    ]:
        pdfmetrics.registerFont(TTFont(name, str(folder / (file + ".ttf"))))


class Page:
    """Top-down coordinates in points. Abort if a text row would overflow."""

    justify = False

    def __init__(self, stream, title):
        self.c = Canvas(stream, pagesize=A4, invariant=1, pageCompression=1)
        self.c.setTitle(title)
        self.c.setAuthor(TEAM.replace("   •   ", ", "))
        self.links = []
        self.y = 0

    def text(self, x, y, value, font=BODY, size=11, color=INK, right=False, limit=None):
        length = pdfmetrics.stringWidth(value, font, size)
        if length > (limit if limit else (x - X if right else R - x)) + 0.2:
            raise ValueError(f"Line too wide ({length:.1f} pt): {value}")
        self.c.setFont(font, size)
        self.c.setFillColor(HexColor(color))
        draw = self.c.drawRightString if right else self.c.drawString
        draw(x, H - y, value)

    def rect(self, x, y, width, height, fill):
        self.c.setFillColor(HexColor(fill))
        self.c.rect(x, H - y - height, width, height, stroke=0, fill=1)

    def rule(self, y):
        self.rect(X, y, WIDTH, 0.75, LINE)

    def header(self, tag, footer):
        self.text(X, 32, PROJECT.upper(), BOLD, 9.2)
        self.text(R, 32, tag, BOLD, 9, CLAY, True)
        self.rule(40)
        self.rule(794)
        self.text(X, 811, DATE, BODY, 9, FADE)
        self.text(R, 811, footer, BOLD, 9, FADE, True)

    def begin(self, n, tag, title, intro):
        self.header(
            "TECHNICAL PROGRESS REPORT     /     0.8",
            f"DOPPLER STUDIO     /     {n:02}",
        )
        self.text(X, 71, tag, BOLD, 10, PINE)
        self.text(X, 103, title, DISPLAY, 22)
        self.y = 117
        self.para(intro, 12.3, 16, FADE, gap=14)

    def h(self, s):
        self.text(X, self.y + 12, s, BOLD, 13.3, PINE)
        self.y += 19

    def para(self, s, size=11.3, lead=15.1, color=INK, font=BODY, gap=10):
        lines = simpleSplit(s, font, size, WIDTH)
        self.paragraph_lines(lines, X, self.y + size, WIDTH, font, size, lead, color)
        self.y += len(lines) * lead + gap

    def paragraph_lines(self, lines, x, y, width, font, size, lead, color):
        for index, line in enumerate(lines):
            baseline = y + index * lead
            if not self.justify or index == len(lines) - 1 or " " not in line:
                self.text(x, baseline, line, font, size, color)
                continue
            remaining = width - pdfmetrics.stringWidth(line, font, size)
            self.c.setFont(font, size)
            self.c.setFillColor(HexColor(color))
            self.c.drawString(x, H - baseline, line, wordSpace=remaining / line.count(" "))

    def note(self, s):
        self.para(s, 9.6, 12.6, FADE, ITALIC, 11)

    def table(self, rows, fractions, height=22, size=10.3):
        assert abs(sum(fractions) - 1) < 0.001
        for i, row in enumerate(rows):
            x = X
            self.rect(
                x, self.y, WIDTH, height, INK if not i else PALE if i % 2 else MILK
            )
            for value, ratio in zip(row, fractions, strict=True):
                self.text(
                    x + 8,
                    self.y + height / 2 + size * 0.34,
                    value,
                    BOLD if not i else BODY,
                    size,
                    WHITE if not i else INK,
                    limit=ratio * WIDTH - 14,
                )
                x += ratio * WIDTH
            self.y += height
        self.y += 10

    def bars(self, rows, total, caption, label=143, height=25):
        x, width = X + label, WIDTH - label - 56
        self.y += 3
        for name, n, color in rows:
            assert 0 <= n <= total
            self.text(X, self.y + 12, name, BODY, 10.6, INK, limit=label - 4)
            self.rect(x, self.y + 3, width, 10, PALE)
            self.rect(x, self.y + 3, width * n / total, 10, color)
            self.text(R, self.y + 12, f"{n}/{total}", BOLD, 10.8, color, True)
            self.y += height
        self.note(caption)

    def panel(self, title, s):
        lines = simpleSplit(s, BODY, 11.2, WIDTH - 32)
        height = 36 + len(lines) * 15
        self.rect(X, self.y, WIDTH, height, PALE)
        self.rect(X, self.y, 3, height, CLAY)
        self.text(X + 16, self.y + 18, title, BOLD, 10, CLAY)
        self.paragraph_lines(lines, X + 16, self.y + 35, WIDTH - 32, BODY, 11.2, 15, INK)
        self.y += height + 13

    def image(self, picture, width, caption):
        im = ImageReader(str(picture) if isinstance(picture, Path) else picture)
        iw, ih = im.getSize()
        height = width * ih / iw
        self.c.drawImage(
            im, (W - width) / 2, H - self.y - height, width=width, height=height
        )
        self.y += height + 6
        self.note(caption)

    def screen(self, name, caption, width=WIDTH):
        self.image(DOCS / "screens/v1.2" / (name + ".png"), width, caption)

    def finish(self, n):
        print(n, "content ends at", round(self.y))
        if self.y > 790:
            raise ValueError(f"Content too tall on {n}")
        self.c.showPage()

    def citation(self, title, url, desc):
        self.text(X, self.y + 11, title, BOLD, 11.6, PINE)
        self.c.linkURL(
            url,
            (
                X,
                H - self.y - 14,
                X + pdfmetrics.stringWidth(title, BOLD, 11.6),
                H - self.y + 2,
            ),
            relative=0,
        )
        self.y += 15
        self.para(desc, 10.8, 14, gap=10)


def week(n, title, dates, objective, work, rows, figure, result, next_step, evidence):
    path = DOCS / "weekly" / f"v{n} - {title}.pdf"
    p = Page(str(path), f"Week {n:02} | {title}")
    p.header(
        "ENGINEERING PROGRESS SERIES",
        f"WEEK {n:02}    /    RETROSPECTIVE PROGRESS RECORD",
    )
    p.text(X, 63, f"WEEK {n:02}     /     DECEMBER 2026", BOLD, 10.6, PINE)
    p.text(X, 92, title, DISPLAY, 20.2)
    p.text(X, 113, TEAM, BODY, 10.8, FADE)
    p.text(X, 129, "Work and evidence dates    " + dates, BODY, 10, FADE)
    p.rule(138)
    p.y = 149
    p.h("Objective")
    p.para(objective)
    p.h("Work completed")
    p.para(work)
    p.table(rows, [0.56, 0.44], 20, 10.2)
    figure(p)
    p.h("Results and limitations")
    p.para(result)
    p.h("Next step")
    p.para(next_step)
    p.note("Evidence    " + evidence)
    p.finish(n)
    p.c.save()


def weekly_reports():
    (DOCS / "weekly").mkdir(exist_ok=True)
    week(
        8,
        "Reproducing the classifier baseline",
        "6 November recordings, 16 December reproduction",
        "Can the team reproduce the original five-class results from the approved recordings and feature code?",
        "We compared the shared extractor with the original notebook on all 50 recordings. Each of four microphone and carrier combinations contributed 17 features. We trained on one complete session and predicted the other, then reversed the split. Each trial contributed one prediction. We repeated the comparison with two scikit-learn releases.",
        [
            ("Reproduction check", "Observation"),
            ("Recordings per session", "25 in each of two sessions"),
            ("Features matching the notebook", "3,400 out of 3,400"),
            ("Random Forest errors under 1.9.1", "Two more LEFT calls became AWAY"),
        ],
        lambda p: p.bars(
            [
                ("Forest, 1.6.1", 49, PINE),
                ("Forest, 1.9.1", 47, CLAY),
                ("RBF-SVM, 1.6.1", 47, PINE),
                ("RBF-SVM, 1.9.1", 47, CLAY),
            ],
            50,
            "Figure 1. Correct whole-recording labels on the same session splits. Each bar starts at zero.",
        ),
        "The Random Forest reproduced the earlier 49 correct labels with version 1.6.1. With 1.9.1, both classifiers matched 47 labels. The feature values were identical. The original Colab environment remains unknown, so this comparison cannot identify the cause of the change. One person supplied both sessions on the same night.",
        "Pin the software versions and compare whole recordings with events whose start and end the detector must find.",
        "Main report v0.8, section 14.2. The executable checks are in research/parity.py and research/baseline.py.",
    )
    week(
        9,
        "Automatic gesture recognition",
        "20 November recordings, 16 and 18 December analysis",
        "Recognize a gesture without asking the operator to choose a horizontal or depth mode.",
        "The detector follows two carriers on four microphones. Once it finds motion, it retains 160 ms of context on each side. A 300-tree Random Forest classifies the event using 68 features from microphones 2 and 3. We compared it with the earlier rules and with a signal-only decision on the same 27 accepted trials. The recorded GO cue opened the detection window.",
        [
            ("Guided replay", "Observed count"),
            ("Movement trials and stationary controls", "24 movements and 3 IDLE"),
            ("Single decisions or correct quiet intervals", "25 of 27"),
            (
                "Errors with the event forest",
                "2 trials with extra events, 1 wrong label",
            ),
        ],
        lambda p: p.bars(
            [
                ("Original V2 rules", 12, FADE),
                ("Signal only", 20, CLAY),
                ("Event Random Forest", 24, PINE),
            ],
            27,
            "Figure 1. Strict matches on the guided development set. A missed, rejected or duplicate event counts as an error.",
        ),
        "The forest matched 24 of 27 trials. It split two TOWARD attempts and called a fast LEFT movement TOWARD. A separate forest matched 26 trials when given an aligned 3.5-second recording. Live gestures lack that timing information. We therefore retained the event model. Repeated inspection of these recordings limits the result to development.",
        "Remove the GO cue in replay and inspect what happens when the user moves during calibration.",
        "Main report v0.8, chapter 15. See docs/MODEL_CARD.md, src/ultrasonic/benchmark.py and docs/REPORT_v1_1.md.",
    )
    week(
        10,
        "Slow motion and gesture boundaries",
        "16 to 18 December observations and signal tests",
        "Find out why a slow approach can produce UNKNOWN and why a swipe past a speaker can resemble a depth change.",
        "Two slow approaches produced UNKNOWN during informal use. At 18.5 kHz, a radial speed of 0.05 m/s produces a shift of about 5.4 Hz. The earlier detector ignored shifts below 7.81 Hz. We added a phase estimate for sustained motion and required agreement across both carriers. We also simulated lateral motion at several positions relative to the speakers.",
        [
            ("Generated signal test", "Correct complete events"),
            ("1 to 3 Hz, revised detector", "0 of 12"),
            ("4 to 8 Hz, revised detector", "24 of 24"),
            ("Higher noise, 3.5% variable-speed echoes", "0 of 12"),
        ],
        lambda p: p.bars(
            [("Before phase tracking", 8, CLAY), ("With phase tracking", 24, PINE)],
            24,
            "Figure 1. Generated 4 to 8 Hz shifts, six magnitudes, two signs and two reflection levels. No hand recordings enter this comparison.",
        ),
        "Phase tracking recovered all 24 cases in the controlled band. Very weak echoes still disappeared. The live lift produced a 23.4 cm radial estimate, but no one measured the actual path. In the geometry simulation, both paths lengthened beyond the right speaker during a rightward swipe. The same sign pair can also mean AWAY.",
        "Mark heights of 10 and 25 cm above each speaker. Record outward and return strokes separately and measure their timing independently.",
        "Main report v0.8, chapter 16. See research/slow_sweep.py, research/challenge.py and research/edge_geometry.py.",
    )
    week(
        11,
        "Desktop release and verification",
        "18 December release checks, 20 November replay files",
        "Make a decision easy to inspect and verify that a replay can start without an operator cue.",
        "The detector now waits for 256 ms of quiet after calibration. We replayed each file from a fresh start without GO. The cream desktop distinguishes the left and right carriers by line pattern and color. Review shows the model vote and the signal decision together. The Windows package runs a four-gesture demo without opening the microphone.",
        [
            ("Check", "Observed result"),
            ("Strict matches without GO, before and after", "17/27 and 22/27"),
            ("Events before the recorded cue", "8 before and 2 after the change"),
            (
                "Automated tests and packaged models",
                "47 tests passed, 24 models loaded",
            ),
        ],
        lambda p: p.screen(
            "review",
            "Figure 1. Event review in Studio 1.2 during silent synthetic replay. The traces show generated Doppler shifts.",
            279,
        ),
        "Four files still produced multiple events and one LEFT became TOWARD. The first replay motivated the quiet check, so the second pass reuses development data. Passing software tests establishes repeatable behavior on the tested inputs. Physical accuracy and long-run false alarms remain open.",
        "Freeze the build and model, run the eight diagnostic movements, then collect a separate randomized 50-trial session with independent timing.",
        "Main report v0.8, chapters 17 and 18. See research/uncued.py, research/windows_entry.py and tests/.",
    )


# Keep original page references valid for the November chapters and the weekly series.
ARCHIVE = [
    (4, "1. Team and project record"),
    (5, "2. Project overview and objectives"),
    (7, "3. Technical background and system architecture"),
    (9, "4. Development environment and hardware setup"),
    (11, "5. Implementation and experimental results"),
    (15, "6. Live Doppler sensing and direction detection"),
    (17, "7. Multichannel and left-right gesture investigation"),
    (25, "8. Labeled dataset acquisition and signal verification"),
    (27, "9. Offline machine learning and model comparison"),
    (30, "10. Summary of results through 14 November"),
    (32, "11. Limitations, uncertainties and risks"),
    (34, "12. Original verification plan"),
    (36, "13. November conclusion"),
    (37, "References for chapters 1 to 13"),
    (38, "Appendices A to D. Code inventory, logs, evidence and revisions"),
]
UPDATE = [
    (44, "14. Recording audit and baseline reproduction"),
    (45, "15. Automatic recognition from four microphones"),
    (46, "15.2  Model comparison and error analysis"),
    (47, "15.3  Transfer from an acoustic digit dataset"),
    (48, "16. Slow motion, speed and displacement"),
    (49, "16.3  Swipes beyond a speaker"),
    (50, "17. Starting without a GO cue"),
    (51, "17.2  The desktop interface"),
    (52, "18. Verification of the Windows build"),
    (53, "18.2  Physical study and conclusions"),
    (54, "Appendix E. Evidence, references and revision history"),
]


def front(p, old):
    p.rect(0, 0, W, H, MILK)
    p.rect(X, 53, 52, 5, CLAY)
    p.text(
        X, 86, "ENGINEERING PROJECT    /    TECHNICAL PROGRESS REPORT", BOLD, 10, PINE
    )
    p.text(R, 86, "VERSION 0.8", BOLD, 10, CLAY, True)
    p.text(X, 154, "Ultrasonic Doppler", DISPLAY, 39)
    p.text(X, 205, "Gesture Sensing", DISPLAY, 39)
    p.y = 228
    p.para(
        "Recognizing hand movements with two laptop speakers and four microphone channels",
        17,
        21,
        FADE,
    )
    p.y = 307
    spec = next(img for img in old.pages[0].images if img.name == "Im12.png")
    p.image(
        BytesIO(spec.data),
        WIDTH,
        "Recorded 19 kHz response during hand movement, 15 October 2026. Original project spectrogram.",
    )
    p.text(X, 545, "PROJECT TEAM", BOLD, 10.5, PINE)
    p.text(X, 571, TEAM, BOLD, 14.3)
    p.rule(602)
    for i, (key, value) in enumerate(
        [
            ("Reporting period", "10 October to 18 December 2026"),
            ("Desktop release", "Doppler Studio 1.2 with the 1.1 recognition engine"),
            (
                "Current findings",
                "Executive summary on page 2, new results from page 44",
            ),
        ]
    ):
        y = 628 + i * 31
        p.text(X, y, key, BOLD, 11.4)
        p.text(X + 132, y, value, BODY, 11.4)
        p.rule(y + 10)
    p.text(X, 773, "ELECTRONICS AND COMMUNICATION ENGINEERING", BOLD, 9.7, FADE)
    p.text(R, 773, DATE, BOLD, 10, FADE, True)
    p.y = 773
    p.finish(1)

    p.begin(
        2,
        "EXECUTIVE SUMMARY    /    DECEMBER 2026",
        "What the laptop can recognize",
        "A hand moving between the speakers changes the frequency of each reflection. Doppler Studio uses both changes to distinguish a swipe from an approach or retreat.",
    )
    p.h("From a controlled recording to a live decision")
    p.para(
        "The original system classified complete recordings. For live use, the software must also find the beginning and end of a movement. An acoustic detector now identifies those intervals and a Random Forest labels ordinary gestures. A separate phase check can resolve sustained slow motion. The interface shows the evidence behind each decision."
    )
    p.h("How timing affects the result")
    p.bars(
        [
            ("Original rules, guided", 12, FADE),
            ("Signal only, guided", 20, FADE),
            ("Event forest, guided", 24, PINE),
            ("Event forest, no cue", 22, CLAY),
            ("Fixed window, known cue", 26, FADE),
        ],
        27,
        "Strict matches on the same 27 accepted recordings from 20 November. The fixed-window system uses a different feature set and receives the trial timing. No row represents a new live study.",
        161,
        26,
    )
    p.panel(
        "WHY THE EVENT MODEL IS THE DEFAULT",
        "The fixed-window model needs the start of a trial in advance. The event model can listen for movement, make one decision and wait for the next gesture.",
    )
    p.h("How far the evidence reaches")
    p.para(
        "The revised detector resolved all 24 generated cases at 4 to 8 Hz. It missed weaker reflections in a separate test. Beyond the laptop edge, an outward swipe can lengthen both acoustic paths and resemble AWAY. The current system cannot resolve every such case from the two signs alone."
    )
    p.para(
        "One participant provided the development recordings. Independent measurements of hand position and timing are still needed to evaluate speed and displacement. The next physical study should keep the software fixed and count every error."
    )
    p.note(
        "Reading guide. Pages 5 to 43 reproduce the November record as published. Its conclusions describe that earlier stage. Chapters 14 to 18 and Appendix E document the subsequent work and current assessment."
    )
    p.finish(2)

    p.header("TECHNICAL PROGRESS REPORT     /     0.8", "DOPPLER STUDIO     /     03")
    p.text(X, 79, "Contents", DISPLAY, 24)
    p.text(R, 78, "Select a title to jump to its page", ITALIC, 10, FADE, True)
    p.y = 98
    for title, entries in [
        ("PROJECT RECORD    /    OCTOBER AND NOVEMBER", ARCHIVE),
        ("DOPPLER STUDIO    /    NOVEMBER AND DECEMBER", UPDATE),
    ]:
        p.h(title)
        for n, desc in entries:
            y = p.y + 12
            p.text(X, y, desc, BODY, 11.2)
            p.text(R, y, str(n), BOLD, 11.2, CLAY, True)
            p.links.append(((X, H - y - 4, R, H - y + 11), n))
            p.rule(y + 5)
            p.y += 21.5
        p.y += 17
    p.finish(3)

    p.begin(
        4,
        "CHAPTER 1    /    PROJECT RECORD",
        "Team and project record",
        "The original brief proposed separate responsibilities for acquisition, signal processing and verification. The record below distinguishes those roles from work supported by the available files.",
    )
    p.h("1.1   Team and responsibilities")
    p.table(
        [
            ("Team member", "Proposed responsibility"),
            ("Saif Eldin Hany", "Hardware feasibility, capture and integration"),
            ("Amr Mohamed", "Signal processing, features and classification"),
            ("Mohamed Alaa", "Controlled tests, validation and documentation"),
        ],
        [0.34, 0.66],
        26,
        11.1,
    )
    p.para(
        "The October experiments and November recording notes document Saif’s acquisition work and the correction of hand metadata. The shared Colab notebook records the classifier comparison. The available files do not establish individual authorship of every notebook step or test."
    )
    p.h("1.2   How to read the evidence")
    p.para(
        "A recording can answer several questions without adding new participants. Each comparison in this report identifies the input, the timing available to the algorithm and the unit of scoring. A generated signal has a known frequency shift. An informal hand movement has no measured speed reference."
    )
    p.table(
        [
            ("Evidence", "Question it can answer"),
            (
                "6 November, 50 recordings",
                "Does a model transfer between the two sessions?",
            ),
            (
                "20 November, 27 accepted trials",
                "Does it find and label a prompted movement?",
            ),
            (
                "Generated waveforms",
                "Which controlled frequency shifts survive the detector?",
            ),
            (
                "Informal live observations",
                "Which failures should the next study target?",
            ),
        ],
        [0.39, 0.61],
        24,
        10.4,
    )
    p.h("1.3   Reproducibility and privacy")
    p.para(
        "The public repository contains code, reports and application screenshots. Waveforms, participant-level outputs and trained parameters stay on the research laptop. The release keeps the recording files unchanged. Technical references and the current revision record appear on page 54."
    )
    p.note(
        "The original v0.7 document remains available separately. This edition preserves its chapter numbering, figures, page references and dates for pages 5 through 43."
    )
    p.finish(4)


def recordings(p):
    p.begin(
        44,
        "CHAPTER 14    /    DATA AND REPRODUCTION",
        "Which recordings count?",
        "The team retained failed attempts for diagnosis. Only accepted trials entered the primary score, and only the approved 6 November sessions supplied local training examples.",
    )
    p.h("14.1   Reconstructing the 20 November archive")
    p.para(
        "The archive contains 46 WAV files. Three are calibration signals. Of the 43 attempts, three belong to the interrupted pilot and 13 are retakes. The scored sequence combines trials 1 to 8 from V3 with trials 9 to 27 from V4. Each movement direction occurs six times. The remaining three trials are stationary controls."
    )
    p.table(
        [
            ("Archive entry", "Count", "Use"),
            ("Calibration", "3", "Estimate stationary acoustic conditions"),
            ("Pilot attempts", "3", "Inspect setup and sequence interruptions"),
            ("Retakes", "13", "Preserve the experimental record"),
            ("Accepted movements", "24", "Score direction and event count"),
            ("Accepted stationary trials", "3", "Check for unwanted events"),
        ],
        [0.36, 0.14, 0.50],
        22,
    )
    p.para(
        "Normalized audio hashes revealed no identical recordings between the two collections. Distinct files can still share a participant, room and device. We kept filenames, expected direction, hand, trial number and target speed out of the feature vectors."
    )
    p.h("14.2   Reproducing the original comparison")
    p.para(
        "The two 6 November sessions each contain five examples per class. We trained on one session and predicted the other, then exchanged the roles. Each classifier generated one held-out prediction per recording. The shared extractor matched all 50 × 68 notebook values exactly."
    )
    p.table(
        [
            ("scikit-learn version", "Random Forest", "RBF support vector machine"),
            ("1.6.1 compatibility run", "49/50", "47/50"),
            ("1.9.1 Studio environment", "47/50", "47/50"),
        ],
        [0.36, 0.25, 0.39],
        23,
    )
    p.panel(
        "INTERPRETATION",
        "The newer forest made two additional LEFT-to-AWAY errors. Matching the original score under 1.6.1 does not identify the version used in Colab or explain which implementation detail changed the outcome.",
    )
    p.note(
        "Sources. Weekly records 4, 5, 7 and 8, the approved notebook, research/parity.py and research/baseline.py."
    )
    p.finish(44)

    p.begin(
        45,
        "CHAPTER 15    /    AUTOMATIC RECOGNITION",
        "From echoes to one gesture",
        "A live recognizer needs to decide when to listen, when to wait and when a movement has ended. An incorrect boundary can turn one valid gesture into two incorrect events.",
    )
    p.h("15.1   Signal path and event classification")
    p.table(
        [
            ("Stage", "Processing decision"),
            ("Transmit", "Left speaker at 18.5 kHz and right speaker at 19.0 kHz"),
            ("Sample", "Four synchronous channels at 48 kHz, eight carrier paths"),
            (
                "Calibrate",
                "Estimate carrier drift, background energy and channel quality",
            ),
            ("Detect", "Update a 256 ms analysis window every 32 ms"),
            ("Classify", "Retain 160 ms on either side of the detected movement"),
            ("Resolve", "Store the classifier vote, signal decision and final label"),
        ],
        [0.23, 0.77],
        24,
        10.8,
    )
    p.h("What enters the model")
    p.para(
        "The signal detector uses all selected microphone paths. The default classifier always takes microphones 2 and 3, indexed from zero. It extracts 17 statistics from each microphone and carrier pair. The 68 features summarize sideband energy, directional balance and how activity changes over time."
    )
    p.para(
        "The analysis uses an 8,192-sample Hann window, a 2,048-sample hop and sidebands from 12 to 150 Hz on either side of each carrier. A balanced Random Forest uses 300 trees, a maximum depth of five, at least two samples per leaf and seed 42. The two selected microphones are highly correlated. Agreement between them alone provides weak evidence."
    )
    p.h("What the operator sees")
    p.para(
        "A quiet interval gives IDLE. During a gesture the display shows ACTIVE. The system resolves a completed movement as LEFT, RIGHT, TOWARD or AWAY. An IDLE vote on detected motion becomes UNKNOWN. Poor signal quality can also prevent a decision. A sustained phase estimate can take precedence in the slow band described on page 48."
    )
    p.panel(
        "A STRICT TRIAL MATCH",
        "One intended movement requires one correct event. A stationary control requires silence from the detector. A missed event, a wrong direction, UNKNOWN or multiple events all count against the score.",
    )
    p.note(
        "Sources. Model card for event_weak68_RF and the detector, feature and model implementations under src/ultrasonic."
    )
    p.finish(45)

    p.begin(
        46,
        "CHAPTER 15    /    AUTOMATIC RECOGNITION",
        "Choosing the live classifier",
        "The strongest whole-recording result needs a known time window. We kept the event forest for live use because it can classify movement intervals found by the detector.",
    )
    p.h("15.2   Model comparison and error analysis")
    p.table(
        [
            ("Input and classifier", "6 Nov / 50", "20 Nov / 27"),
            ("Event RF, 68 features on microphones 2 and 3", "48", "24"),
            ("Event SVM, same 68 features", "47", "24"),
            ("Event RF, 136 features across four microphones", "49", "23"),
            ("Event RF, 80 temporal features", "46", "23"),
            ("Event SVM, 80 temporal features", "45", "24"),
            ("Whole recording RF, original 68 features", "47", "24"),
            ("Whole recording SVM, original 68 features", "47", "18"),
            ("Whole recording RF, 136 features", "50", "25"),
            ("Whole recording RF, 80 temporal features", "49", "26"),
        ],
        [0.61, 0.19, 0.20],
        21.6,
        10.4,
    )
    p.note(
        "Counts of correct trials with scikit-learn 1.9.1. The first column uses held-out sessions. The second uses models fitted to all 50 approved recordings. RF means Random Forest and SVM means support vector machine."
    )
    p.para(
        "In guided replay, GO opens the event gate. The fixed window spans 0.5 seconds before GO through 3.0 seconds afterward. The 80 temporal features describe activity and signed contrast across eight paths, including three time segments. No target direction enters either prediction."
    )
    p.h("Where the default forest failed")
    p.table(
        [
            ("Intended class", "Exact", "Other outcome"),
            ("LEFT", "5/6", "One TOWARD"),
            ("RIGHT", "6/6", "None"),
            ("TOWARD", "4/6", "Two trials with multiple detections"),
            ("AWAY", "6/6", "None"),
            ("IDLE", "3/3", "No unwanted events"),
        ],
        [0.30, 0.17, 0.53],
        19.5,
    )
    p.para(
        "The detector gave an unambiguous outcome on 25 of 27 trials. It matched 24 of those 25, but the strict denominator remains 27. Macro F1 was 0.9273. The three stationary trials contain only 10.4 seconds after GO, far too little to estimate long-run false alarms."
    )
    p.note(
        "Source. Studio 1.1 guided and session metrics. The team inspected these recordings during development."
    )
    p.finish(46)

    p.begin(
        47,
        "CHAPTER 15    /    AUTOMATIC RECOGNITION",
        "Does acoustic pretraining help?",
        "The external dataset contains digit gestures recorded on a tablet. We tested whether its spectrograms could teach a useful representation for the laptop’s five local classes.",
    )
    p.h("15.3   Transfer from an acoustic digit dataset")
    p.para(
        "We converted ISAC-Gesture-Demo spectrograms to grayscale and resized them. A compact convolutional encoder learned from 480 images supplied by eight users. It recognized 83 of 120 digit images from two other users. The external source does not establish a common frequency or time scale with the laptop recordings."
    )
    p.para(
        "For the local task we attached a new five-class output layer and fine-tuned the network. Each recording supplied eight ordered views that stayed together in one fold. We compared two starting points under the same split and seed, random weights and the digit encoder. No digit label became a local direction."
    )
    p.table(
        [
            (
                "Seed",
                "6 Nov, scratch",
                "6 Nov, transfer",
                "20 Nov, scratch",
                "20 Nov, transfer",
            ),
            ("17", "49/50", "50/50", "22/27", "22/27"),
            ("42", "49/50", "50/50", "24/27", "23/27"),
            ("73", "50/50", "50/50", "23/27", "23/27"),
        ],
        [0.11, 0.21, 0.22, 0.22, 0.24],
        25,
        10.4,
    )
    p.note(
        "Scratch means training from random initialization. Seeds reuse the same recordings. The later comparison still has 27 trials."
    )
    p.h("Why the forest remains in the application")
    p.para(
        "On 6 November data, pretraining added one correct prediction for each of two seeds. On the later recordings, it tied training from scratch twice and lost one prediction once. The four-channel whole-recording forest matched 25 of 27 trials. The transfer pilot shows no consistent advantage on the later recordings."
    )
    p.panel(
        "DECISION",
        "Keep the convolutional network as a research comparison. The packaged recognizer uses the event forest. A future transfer experiment should reserve people and days that play no role in model selection.",
    )
    p.note(
        "Sources. ISAC-Gesture-Demo by IPMC, Shenzhen University, CC BY 4.0. Research context, PreGesNet. See the linked sources on page 54 and research/transfer.py for the experiment design."
    )
    p.finish(47)


def motion(p):
    p.begin(
        48,
        "CHAPTER 16    /    MOTION MEASUREMENT",
        "Measuring slow movements",
        "During an informal test, two slow approaches returned UNKNOWN. At 18.5 kHz, a radial speed of 0.05 m/s produces a 5.4 Hz shift. The earlier detector excluded shifts below 7.8125 Hz.",
    )
    p.h("16.1   Phase tracking below the spectral threshold")
    p.para(
        "After subtracting carrier drift, the processor differences successive 16 ms complex averages to suppress stationary leakage. It measures the phase advance of the differences. A wider frequency check rejects faster motion that could masquerade as a low shift after averaging."
    )
    p.para(
        "The phase branch accepts magnitudes from 3.25 Hz to below 12 Hz with coherence of at least 0.90. Both carriers must agree with the integrated direction. A decision requires support on at least 15 active hops and 70% of the event, with directional contrast of at least 0.80. Review retains the original model vote."
    )
    p.table(
        [
            ("Generated test", "Exact events", "Interpretation"),
            ("1 to 3 Hz", "0/12", "Below the supported band"),
            ("4 to 8 Hz, earlier detector", "8/24", "Weak slow-motion sensitivity"),
            ("4 to 8 Hz, revised detector", "24/24", "Controlled shifts recovered"),
            (
                "10 to 125 Hz, revised detector",
                "16/20",
                "Some reflections still missed",
            ),
            (
                "Variable speed, 3.5% echoes, high noise",
                "0/12",
                "All missed in this setting",
            ),
        ],
        [0.435, 0.17, 0.395],
        22,
        10.1,
    )
    p.note(
        "Synthetic regression checks only. None of the 27 accepted guided recordings activated the phase override. Its performance on new slow hand movements remains unknown."
    )
    p.h("16.2   What the speed and displacement numbers mean")
    p.panel(
        "RADIAL-EQUIVALENT VELOCITY",
        "v = 343 × Δf / (2f) m/s, where f is the carrier frequency and Δf is its signed shift in Hz. A positive value indicates a shortening reflection path.",
    )
    p.para(
        "The live display takes the larger valid speed magnitude across the carriers. Displacement integrates signed samples from the carrier with the greatest coverage. At least 60% of active frames must be valid. Gaps remain unfilled. A lateral or vertical trajectory can be longer than its acoustic projection."
    )
    p.para(
        "An informal lift lasted 3.07 seconds and displayed 23.4 cm. The operator estimated 15 to 20 cm without a ruler. These values cannot establish measurement error. No waveform from that lift was available for replay."
    )
    p.finish(48)

    p.begin(
        49,
        "CHAPTER 16    /    MOTION MEASUREMENT",
        "Why an edge swipe looks like depth",
        "The operator reported a rightward movement beyond the right speaker, followed by a return. The earlier system displayed AWAY and TOWARD. Both observations fit the reflection geometry.",
    )
    p.h("16.3   A position-dependent sign ambiguity")
    p.para(
        "A reflector between the speakers can shorten one acoustic path while lengthening the other. Once the reflector moves past the right speaker, a farther rightward motion can increase both path lengths. The same pair of shift signs can therefore describe two physically different gestures."
    )
    p.y += 4
    for i, (start, end, title, left, right) in enumerate(
        [
            (0, 8, "Between speakers", "longer", "shorter"),
            (25, 33, "Beyond the right speaker", "longer", "longer"),
        ]
    ):
        x = X + i * (WIDTH + 10) / 2
        span = (WIDTH - 10) / 2
        p.rect(x, p.y, span, 155, MILK)
        p.text(x + 12, p.y + 20, title, BOLD, 11.6, INK)
        center, scale = x + 85, 3.95
        y0 = H - p.y - 92
        c = p.c
        c.setLineWidth(1.2)
        c.setStrokeColor(HexColor(LINE))
        c.line(center - 15 * scale, y0, center + 15 * scale, y0)
        a, b = center + start * scale, center + end * scale
        for j, name, col in [(-15, "L", PINE), (0, "Mic", FADE), (15, "R", CLAY)]:
            xpos = center + j * scale
            c.setStrokeColor(HexColor(col))
            c.line(xpos, y0, a, y0 + 10 * scale)
            c.setFillColor(HexColor(col))
            c.circle(xpos, y0, 3, fill=1, stroke=0)
            p.text(xpos - (7 if j == 0 else 3), p.y + 108, name, BOLD, 9.4, col)
        c.setStrokeColor(HexColor(INK))
        c.setFillColor(HexColor(INK))
        y = y0 + 10 * scale
        c.circle(a, y, 3.4, fill=1, stroke=0)
        c.setLineWidth(2)
        c.line(a, y, b, y)
        c.line(b - 5, y + 4, b, y)
        c.line(b - 5, y - 4, b, y)
        p.text(
            x + 12,
            p.y + 136,
            f"Left path {left}    /    Right path {right}",
            BOLD,
            10.1,
            PINE,
        )
    p.y += 163
    p.note(
        "Figure 20. Schematic with depth and microphone height omitted. At 0.20 m/s to the right, simulated shifts change from -7.47 and +7.67 Hz at the center to -18.06 and -14.20 Hz at x = +25 cm. The reflector is 10 cm high and the speakers sit at x = ±15 cm. All positions are assumed."
    )
    p.table(
        [
            ("Observed motion", "Displayed class", "Directional contrast"),
            ("Outward on the right", "AWAY", "88%"),
            ("Return toward the speaker", "TOWARD", "98%"),
        ],
        [0.42, 0.27, 0.31],
        23,
    )
    p.para(
        "Contrast measures the balance of acoustic energy on opposite sides of each carrier. High contrast can coexist with an incorrect gesture. A simulation recovered the velocity when supplied with the exact position. The laptop has no independent position measurement in ordinary use."
    )
    p.panel(
        "PRACTICAL LIMIT",
        "Keep ordinary swipes between the speakers. In the diagnostic study, record outward and return movements separately. Automatically reversing a depth label could turn a genuine approach into an incorrect swipe.",
    )
    p.note(
        "Sources. Operator observations for events 9 and 10, docs/REPORT_v1_1.md and research/edge_geometry.py."
    )
    p.finish(49)


def desktop(p):
    p.begin(
        50,
        "CHAPTER 17    /    CONTINUOUS OPERATION",
        "Starting without a GO cue",
        "Everyday use has no countdown. To test the effect of removing the cue, we streamed the same 27 recordings from the beginning and counted all detections after startup.",
    )
    p.h("17.1   A quiet interval before recognition")
    p.para(
        "The processor received 1,536 samples per channel in each 32 ms block. Each file started with a fresh engine. The prediction code could see neither the GO timestamp nor the intended class. After processing, we compared the resulting events with the recorded cue and expected gesture."
    )
    p.bars(
        [("Immediate activation", 17, CLAY), ("After 256 ms of quiet", 22, PINE)],
        27,
        "Figure 21. Strict matches on uncued development replay. Each file appears in both conditions. The first pass informed the change.",
        155,
        28,
    )
    p.table(
        [
            ("Outcome", "Immediate", "Quiet interval"),
            ("Events before GO", "8", "2"),
            ("Trials with one clear outcome", "19/27", "23/27"),
            ("Correct among clear outcomes", "17/19", "22/23"),
            ("Strict matches", "17/27", "22/27"),
        ],
        [0.51, 0.23, 0.26],
        24,
    )
    p.h("What still failed")
    p.para(
        "Four recordings produced multiple events. One fast LEFT was labeled TOWARD. The quiet check reduced early detections, but we have no independent annotation of motion before GO. Some pre-cue events could reflect real hand adjustments."
    )
    p.para(
        "After calibration or carrier loss, recognition waits until activity stays below the continuation threshold for 256 ms. Movement before IDLE can be suppressed. A continuously moving hand can prevent readiness altogether."
    )
    p.panel(
        "WHAT THIS COMPARISON TESTS",
        "The replay tests startup on isolated files from one person. A long session also includes pauses, changes in posture, clutter and unrelated sound. Measuring those effects requires a new recording protocol.",
    )
    p.note(
        "Sources. Paired development replays from research/uncued.py. The quiet check was introduced in commit 34b741d."
    )
    p.finish(50)

    p.begin(
        51,
        "CHAPTER 17    /    CONTINUOUS OPERATION",
        "Inspecting an automatic decision",
        "The desktop separates the current signal from the last completed gesture. A user can pause replay, inspect motion and compare the result with the underlying classifier vote.",
    )
    p.h("17.2   The desktop interface")
    p.screen(
        "monitor",
        "Figure 22. Doppler Studio 1.2 during a generated replay. A solid green line identifies the 18.5 kHz carrier, a dashed terracotta line identifies 19 kHz and the plum trace shows radial-equivalent speed in m/s.",
    )
    p.h("Reading the monitor")
    p.para(
        "At the illustrated instant, the current movement is still active. The last completed movement was TOWARD. This distinction prevents a provisional speed update from appearing to describe the previous event. The timeline follows sample time, even if the display misses a repaint."
    )
    p.h("From the demo to the laboratory")
    p.para(
        "Play silent demo runs four generated gestures with audio off. For a physical check, use Devices to verify input and stereo routing, then calibrate while still. Move once after IDLE and hold for the decision. Esc stops the stream and disarms slide actions."
    )
    p.para(
        "Review exposes the model vote, signal label, time interval and signed displacement. Export before closing or beginning another run. Ordinary live mode retains derived measurements in memory. Guided acquisition writes WAVs locally. The team should keep those recordings private."
    )
    p.note(
        "Release scope. The cream interface uses the existing v1.1 recognition engine. Its palette, control and plot changes have no associated change in classifier performance."
    )
    p.finish(51)

    p.begin(
        52,
        "CHAPTER 18    /    VERIFICATION",
        "Verifying the Windows build",
        "Software checks cover the detector, model loading and interface. They leave the speakers and microphone closed. This lets the team reproduce the demonstration without another hand session.",
    )
    p.h("18.1   Desktop, model and playback checks")
    p.table(
        [
            ("Test", "Result", "Scope"),
            (
                "Python test suite",
                "47 passed",
                "Signal, data, study and interface checks",
            ),
            ("Model loading", "24 loaded", "Numeric model files in the local build"),
            (
                "Synthetic replay",
                "4 directions",
                "LEFT, RIGHT, TOWARD and AWAY in order",
            ),
            (
                "Native windows",
                "5 pages + review",
                "Off-screen rendering and trace access",
            ),
            (
                "Archive verification",
                "976 files",
                "Recomputed file hashes after packaging",
            ),
        ],
        [0.28, 0.23, 0.49],
        24,
        10.2,
    )
    p.para(
        "We repeated the device-free check after extracting the Windows archive. The default classifier matched its saved digest. The application retained the same model and output directories as the previous engine. The public source checkout starts in signal-only mode until local models are available."
    )
    p.h("Paced processing checks from engine 1.1")
    p.table(
        [
            ("Generated stream", "Blocks", "Drops / gaps", "P95 time", "One core"),
            ("Before readiness, 10 min", "18,750", "0 / 0", "2.78 ms", "5.8%"),
            ("Final readiness, 65 s", "2,031", "0 / 0", "2.14 ms", "5.0%"),
        ],
        [0.33, 0.14, 0.20, 0.17, 0.16],
        25,
    )
    p.note(
        "P95 is the 95th percentile of block processing time. Each block spans 32 ms. The two durations and code revisions differ, so these timings do not establish a performance improvement."
    )
    p.para(
        "The engine normally produced a decision 288 ms after the estimated end of a movement. No independent hand-stop timestamp was available. A paced stream can test queues and computation, but cannot establish the real acoustic delay, microphone endurance or room-dependent false alarm rate."
    )
    p.panel(
        "REPRODUCIBILITY",
        "Use the pinned Studio dependencies with Python 3.13 x64. Run the tests from the repository root. The private model set requires the approved training archive. Guided reproduction also requires the original validation archive.",
    )
    p.note(
        "Sources. tests/, research/soak.py, research/build_windows.py, research/windows_entry.py and the local Windows verification receipt."
    )
    p.finish(52)

    p.begin(
        53,
        "CHAPTER 18    /    VERIFICATION",
        "The next physical study",
        "Two distinct experiments remain. The first isolates known failures. The second estimates performance on movements that have played no part in development.",
    )
    p.h("18.2   Eight diagnostic movements")
    p.para(
        "Mark a point 15 cm beyond each speaker and heights of 10 and 25 cm directly above each speaker. Record each outward swipe and each return separately. Then lower and raise a downward-facing palm over each speaker in separate takes. Log the hand, start and end positions, timing and any execution error."
    )
    p.screen(
        "guided",
        "Figure 23. Preview of the first outward swipe. The displayed time and speed are instructions. An independent measurement is required to assess physical error.",
        361,
    )
    p.h("18.3   A separate prospective session")
    p.para(
        "Freeze the code, model digest and decision rules before collecting the 50-trial study. Use ten randomized blocks, each containing the five classes once. Accept every correctly executed trial, even when the prediction is wrong. Retain all retake reasons. Add longer stationary periods, unrelated motion, new participants and another day."
    )
    p.para(
        "Score strict matches, errors by class, coverage and false alarms per stationary minute. Measure distance and time independently. Compare path speed with a path reference and radial displacement with a geometry-matched reference. Leave missing measurements unscored."
    )
    p.panel(
        "CONCLUSION",
        "The laptop can segment and classify gestures in development replay. The remaining questions concern generalization, slow physical motion, ambiguous geometry and measurement error. The proposed study addresses each without reusing the development set as a final test.",
    )
    p.finish(53)

    p.begin(
        54,
        "APPENDIX E    /    EVIDENCE REGISTER",
        "Sources and revision history",
        "The linked records identify the implementations, experiment summaries and external material behind the December update. The November reference list remains on page 37.",
    )
    p.h("E.1   Project records")
    p.citation(
        "Reproduction and model comparisons, 16 December",
        REPO + "/blob/866fde0c41219e5a97398bfe7323b16a1942ea6a/docs/FINAL_REPORT_v1.md",
        "Original feature comparison, fixed-window and event classifiers, and three seeds for the transfer experiment.",
    )
    p.citation(
        "Doppler Studio 1.1 evaluation, 18 December",
        REPO + "/blob/944789c183aff7a5c138e44d6b1f63a0276a02c9/docs/REPORT_v1_1.md",
        "Guided and uncued trials, slow phase checks, geometry simulation, paced replay and limits.",
    )
    p.citation(
        "Event classifier model card",
        REPO + "/blob/944789c183aff7a5c138e44d6b1f63a0276a02c9/docs/MODEL_CARD.md",
        "Classifier settings, input channels, feature definition, checksums and recorded failure modes.",
    )
    p.citation(
        "Studio 1.2 source and desktop verification",
        REPO + "/tree/c97d2c3c4ff8f9ca6f63a03f3e7b59451bd6f838",
        "Theme, screenshots, packaging checks and unit tests. Local weights and recordings remain private.",
    )
    p.h("E.2   External material used in the transfer pilot")
    p.citation(
        "ISAC-Gesture-Demo, IPMC, Shenzhen University",
        "https://github.com/ISAC-GROUP/ISAC-Gesture-Demo",
        "Tablet digit spectrograms. The pilot converted images to grayscale and resized them. Original project and license links follow.",
    )
    p.citation(
        "ISAC-Gesture project",
        "https://github.com/ISAC-GROUP/ISAC-Gesture",
        "Source task and dataset context. Source users were separated for the digit evaluation.",
    )
    p.citation(
        "Creative Commons Attribution 4.0 International",
        "https://creativecommons.org/licenses/by/4.0/",
        "License for the cited source data. The public project does not redistribute the training images.",
    )
    p.citation(
        "PreGesNet, IEEE Transactions on Mobile Computing",
        "https://doi.org/10.1109/TMC.2024.3419556",
        "DOI 10.1109/TMC.2024.3419556. Research context for pretraining across acoustic gesture tasks.",
    )
    p.h("E.3   Revision 0.8")
    p.para(
        "This edition adds the current summary, contents, chapters 14 to 18 and Appendix E. Weekly reports 8 to 11 divide the December work by topic. Their numbers continue the reporting series. The dates printed on each page identify when the underlying work occurred."
    )
    p.note(
        "Document version 0.8   /   Desktop version 1.2   /   Recognition engine 1.1   /   18 December 2026"
    )
    p.finish(54)


def main_report():
    if (
        sha256(OLD.read_bytes()).hexdigest()
        != "7ee2ef6a59c1a63373a772469c931f3d6e627d58a869a79ae7efb277ba5ae92a"
    ):
        raise ValueError("Expected the published November report, version 0.7")
    old = PdfReader(OLD)
    output = BytesIO()
    p = Page(output, PROJECT)
    front(p, old)
    recordings(p)
    motion(p)
    desktop(p)
    p.c.save()
    current = PdfReader(output)
    pdf = PdfWriter()
    pdf.add_metadata(
        {
            "/Title": PROJECT + " | Technical progress report 0.8",
            "/Author": TEAM.replace("   •   ", ", "),
            "/Subject": "Doppler Studio 1.2",
        }
    )
    pdf.append(current, pages=(0, 4), import_outline=False)
    pdf.append(old, pages=(4, 43), import_outline=False)
    pdf.append(current, pages=(4, len(current.pages)), import_outline=False)
    assert len(pdf.pages) == 54
    for n, title in [(2, "Executive summary"), (3, "Contents"), *ARCHIVE, *UPDATE]:
        pdf.add_outline_item(title, n - 1)
    for rect, n in p.links:
        pdf.add_annotation(2, Link(rect=rect, target_page_index=n - 1))
    pdf.write(MAIN)


if __name__ == "__main__":
    fonts()
    weekly_reports()
    main_report()
