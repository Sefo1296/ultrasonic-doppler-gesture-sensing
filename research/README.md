# Acoustic research ledger

Inspected 16 December 2026. Source labels remain in a distinct task. No external executable models or project recordings were transferred to a service.

## Reproducible transfer pilot

**Attribution** — [ISAC-Gesture](https://github.com/ISAC-GROUP/ISAC-Gesture) and [the sample repository](https://github.com/ISAC-GROUP/ISAC-Gesture-Demo/tree/a7dbbffa7856ecb862eb669839988d631df058cd) by the IPMC group, Shenzhen University. The README names Yongpan Zou, Yunshu Wang and Yanbo He. Data licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [PreGesNet, Zou et al.](https://doi.org/10.1109/TMC.2024.3419556). This project implements its own small image-transfer experiment. It does not reproduce the paper's architecture or use its checkpoint. The main repository points to a Drive code folder. No independently licensed weights were verified.

- The main listing describes 86,752 spectrograms and a subsequent 3,263-sample update. It includes digits, letters and eight custom gestures. The demo has a smaller tree. Its first inspected tablet digit image was RGBA 224 × 224 without calibrated time/frequency coordinates. Example SHA256 7790a3c54bb0591cd2e86aa8fb7ebe347f4ee8570a26a5bd0b7d1956f145c14b. Device code sss corresponds to the Galaxy Tab S2 example.
- Fixed demo commit a7dbbffa7856ecb862eb669839988d631df058cd. First six sorted sss images per user and digit, 600 PNGs. Verify Git object IDs on download and SHA256 on training. Manifest in `.local/isac/manifest.json`, SHA256 ec7c31bddc44a61f8cfefa7764b24bc3e6101d8f032aa9525c0f0d52868a36a5. Allocation by filename participant ID, p1–8 for learning, p9–10 for the 120-image check. No cross-device inference. Transform source images to grayscale and resize and standardize each image. No conversion from color to physical units.
- Source head learns digits. Three convolutions and pooled 40 × 40 inputs, 20 fixed epochs, AdamW. Transfer only the shared encoder. Target views use signed ±180 Hz magnitude STFT patches, row-median background subtraction and clipping, resampled to the same shape. The eight views retain their order within one training example. Replace the head and fine-tune all layers for 25 fixed epochs. Compare matched fresh weights with identical seeds, optimization, target sessions and a later guided comparison on the same GO-relative crop. A fixed schedule avoids using the test group for early stopping. This sample cannot support tuning a reliable deep model.
- Local-only outputs include source and six final numeric NPZ state dictionaries, hashes, timing, per-record predictions, confusion matrices and separate guided scores. See `results/studio/transfer/`. They are whole-trial research artifacts. The desktop intentionally exposes only event and fixed-window classical models with validated numeric export.

From the repository root, after installing Studio, use the following optional CPU workflow.

```powershell
$py = '.\.venv-studio\Scripts\python.exe'
& $py -m pip install --index-url https://download.pytorch.org/whl/cpu -r requirements-transfer.txt
& $py research\source.py
& $py research\transfer.py
```

## Other leads and design choices

| Evidence | Decision |
|---|---|
| [UltrasonicGS paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC9966078/) and [repository at 2d322ac](https://github.com/yuejiaowang/database/tree/2d322ac6c62085a4db203567408b92240a101231) | The paper uses a single 20 kHz tone on ASDP and 12 volunteers for isolated gestures. A read-only header check of ContinuousGesture/wavs/Around_Left and Around_Right/2022.12.31.21_30_02.wav showed stereo 16-bit PCM, 44.1 kHz. No clear dataset license found. No training or redistribution. |
| [DuG](https://www.sciencedirect.com/science/article/pii/S0020025519306048), [SoundWave](https://ubicomplab.cs.washington.edu/publications/soundwave/), [AudioGest](https://digital.library.adelaide.edu.au/items/1685fa47-7af0-4aa9-9ee7-3b418251b146) | Dual-frequency separation, temporal gating and commodity-device interaction are relevant. We retain physical speed estimates separately from classification. No directly compatible checkpoints identified. |
| [SonicGest](https://doi.org/10.1155/2023/6813911), [UltraWX](https://www.nature.com/articles/s41598-025-93837-1) | Investigated image enhancement and continuous segmentation. A GAN risks memorizing the one-participant sample. No access to an independently licensed UltraWX training corpus was established. |
| [LLAP](https://github.com/Samsonsjarkal/LLAP), [MilliSonic](https://homes.cs.washington.edu/~gshyam/Papers/millisonic.pdf), [ReflecTrack](https://pi.cs.tsinghua.edu.cn/wp-content/uploads/2021/11/ReflecTrack.pdf) | Phase, range and multiple propagation paths motivate coherent demodulation and geometry checks. Absolute position would need further observability, calibration and validation. No ranging or 3D claim. |

## Additional reproduction commands

```powershell
$py = '.\.venv-studio\Scripts\python.exe'
& $py research\parity.py
& $py research\sidebands.py
& $py research\soak.py
& $py research\screens.py
& $py -m pip install --target .local\tools psutil==7.2.2
$env:PYTHONPATH = '.local\tools'
& $py research\runtime.py
& $py -m pip install --no-deps --target .local\sk16 scikit-learn==1.6.1
$env:PYTHONPATH = '.local\sk16'
& $py research\baseline.py
Remove-Item Env:PYTHONPATH
```

Parity requires the original expanded approved folders and hash-pinned notebook feature prefix. The compatibility script uses a separate import directory to avoid replacing the studio installation. The historical Colab environment version is unknown. Run these commands from a fresh PowerShell session. Runtime profiling uses psutil only for process memory. Screenshots require native Windows Qt fonts.

## Studio 1.1 reproduction

Run the training and benchmark commands in the main README first. New run data go under `results/studio/v1.1`. The earlier transfer pilot remains under `results/studio/transfer`. These additional offline checks transmit no sound.

```powershell
$py = '.\.venv-studio\Scripts\python.exe'
& $py research\slow_sweep.py
& $py research\challenge.py
& $py research\edge_geometry.py
& $py research\uncued.py
```

For the earlier slow sweep, run the same sweep script from a separate 866fde0 checkout with its own training output. Place the script inside that checkout's research folder so it imports that version of the package. Pass `--output results/studio/baseline`. Avoid switching the active working tree. Both sweeps use identical generated inputs.

### Local Windows folder build

Use the pinned Python 3.13 environment. The public build needs no fitted models or training data. Install build tools separately to keep the runtime unchanged. Use a new output folder on each build.

```powershell
$py = '.\.venv-studio\Scripts\python.exe'
& $py -m pip install --target .local\bundler pyinstaller==6.22.3 pyinstaller-hooks-contrib==2026.11
$env:PYTHONPATH = '.local\bundler;src'
& $py research\build_windows.py dist\v1.7-public --signal-only
Remove-Item Env:PYTHONPATH
```

For a private local installation with already fitted models and benchmarks, omit the flag and use a separate output folder such as `dist\v1.7`. Keep its models, settings, attempts and results private. Only package a fresh verified signal-only build for public distribution. Include runtime licenses and verify the extracted download. Choose a new destination if the output folder already exists. The build verifies locally fitted model contracts, four synthetic labels, six desktop pages at four window sizes, six themes, collapsible settings, replay resume, slide autoplay, the return stroke and hold cue, review filtering and plotting, score calculation and the source files needed for session hashing. It writes a local verification receipt. A fresh verification uses the executable with `--verify` followed by a new path to a JSON file. The source checkout remains the training environment.
