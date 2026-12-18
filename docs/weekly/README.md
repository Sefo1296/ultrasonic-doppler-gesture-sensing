# Weekly progress reports

[Read the full technical report, version 0.8](../Ultrasonic%20Main%20Report%20Version%200.8%20December%202026.pdf) · [Back to Doppler Studio](../../README.md)

The series follows the project from the first tone sweep to the Windows desktop. Reports 1–7 preserve the original PDFs. Reports 8–11 divide the December work by topic. Their evidence dates distinguish older recordings from the later analysis. The report numbers indicate reading order.

| Report | Focus |
|---|---|
| [01 · Audio setup and ultrasonic feasibility](v1%20-%20Audio%20setup%20and%20ultrasonic%20feasibility.pdf) | Checking the laptop’s usable frequency range |
| [02 · Live Doppler and direction experiments](v2%20-%20Live%20Doppler%20and%20direction%20experiments.pdf) | Finding the sign of a reflected frequency shift |
| [03 · Dual-speaker gesture tracking](v3%20-%20Dual-speaker%20gesture%20tracking.pdf) | Separating left and right with two carriers |
| [04 · Labeled dataset and signal verification](v4%20-%20Labeled%20dataset%20and%20signal%20verification.pdf) | Recording the five classes and checking the labels |
| [05 · Offline machine-learning comparison](v5%20-%20Offline%20machine-learning%20comparison.pdf) | Comparing a Random Forest with a support vector machine |
| [06 · Live hand-speed estimation](v6%20-%20Live%20hand-speed%20estimation.pdf) | Converting frequency shifts into radial speed |
| [07 · Guided validation and channel analysis](v7%20-%20Guided%20validation%20and%20channel%20analysis.pdf) | Separating pilot attempts, retakes and accepted trials |
| [08 · Reproducing the classifier baseline](v8%20-%20Reproducing%20the%20classifier%20baseline.pdf) | Reproducing the original feature values and checking software versions |
| [09 · Automatic gesture recognition](v9%20-%20Automatic%20gesture%20recognition.pdf) | Finding and classifying movement without selecting a direction mode |
| [10 · Slow motion and gesture boundaries](v10%20-%20Slow%20motion%20and%20gesture%20boundaries.pdf) | Measuring small shifts and explaining failures outside the speaker span |
| [11 · Desktop release and verification](v11%20-%20Desktop%20release%20and%20verification.pdf) | Removing the start cue and testing the packaged desktop |

## Rebuild the December PDFs

The [report source](../../research/progress_reports.py) uses the archived v0.7 PDF, Studio screenshots and the published experimental summaries. It never opens a recording or trains a model. Use Windows with Georgia and Calibri installed. Run these commands in a separate checkout from its root. The generator writes the v0.8 report and reports 8–11, leaving the original PDFs unchanged.

```powershell
py -3.13 -m venv .local\report-env
.\.local\report-env\Scripts\python.exe -m pip install reportlab==4.4.10 pypdf==6.21.4 Pillow
.\.local\report-env\Scripts\python.exe research\progress_reports.py
```
