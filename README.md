# CS2Guard

[English](README.md) | [Français](README.fr.md) | [简体中文](README.zh-CN.md)


**Machine Learning-Based Behavioral Cheat Detection for Counter-Strike 2**

CS2Guard is an experimental machine learning project designed to detect suspicious player behavior in Counter-Strike 2.

The project starts with **offline analysis of CS2 demo files** to extract gameplay data, engineer behavioral features, build datasets, and train detection models.

The long-term goal is to evolve the project into a **real-time server-side anti-cheat** capable of continuously analyzing player behavior during matches without relying on intrusive client-side monitoring.

> **Status:** 🚧 In Development
> **Development:** 🤖 AI-Assisted

## Quick Start

From the repository root, install with Python 3.11 or newer and run the tests (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[dev]'
.\.venv\Scripts\python.exe -m pytest -q
```

To analyze a demo with the validated fused M8 model, provide a `.dem` file and adapt the input path:

```powershell
.\.venv\Scripts\cs2guard.exe analyze '.\demo_analyzer\data\raw\train_sources\demo\test.dem' --model '.\demo_analyzer\models\awareness\transformer_v1.pt' --visibility-check telemetry --output '.\demo_analyzer\data\processed\manual_analysis'
```

Open `demo_analyzer/data/processed/manual_analysis/report.md` for rankings and PNG links; `report.json` contains all scored windows. Without `--output`, reports go to `<demo stem>_analysis/` in the working directory.

A fresh clone includes the validated M8 bundle and metadata, but no demos: `.dem` files are ignored by Git. Inference never trains a model; see [model prerequisites](docs/demo_analyzer_memory.md#m8-reproducibility) for the separate reproducibility procedure and dataset requirement.

## Contents

* [Project Goals](#-project-goals)
* [Project Approach](#-project-approach)
* [Quick Start](#quick-start)
* [Roadmap](#roadmap)
* [Project Architecture](#project-architecture)
* [Tech Stack](#tech-stack)
* [Detection Strategy](#-detection-strategy)
* [Research Challenges](#research-challenges)
* [Documentation / Technical Memory](#documentation--technical-memory)

---

## 🤖 AI-Assisted Development

AI tools assist with code, tests, documentation and research. Architecture, experiments and integration remain under human review and validation.

---

## 🎯 Project Goals

Investigate whether server-observable gameplay can reveal suspicious behavior without intrusive client-side monitoring:

* Aim movement, crosshair placement and target tracking
* Reaction time, angular velocity and acceleration
* Shooting, player movement, enemy awareness and prefire patterns

Development starts with offline demo research and model training, then targets live server-side detection.

---

## 🧠 Project Approach

### Stage 1 - Offline Demo Analysis

The offline analyzer parses recorded matches, extracts behavioral features and evaluates ML models without real-time constraints.

```text
CS2 Demo
    │
    ▼
Demo Parser
    │
    ▼
Normalized Game Data
    │
    ▼
Feature Extraction
    │
    ▼
ML Detection
    │
    ▼
Suspicion Score
```

### Stage 2 - Real-Time Server-Side Detection

The planned server-side system adapts the offline pipeline to live telemetry, reusing features and models where possible.

```text
CS2 Server
    │
    ▼
Live Game Events
    │
    ▼
Event Buffer
    │
    ▼
Feature Extraction
    │
    ▼
ML Inference
    │
    ▼
Risk Aggregation
    │
    ▼
Player Suspicion Score
```

## Documentation / Technical Memory

* [Demo Analyzer Project Memory](docs/demo_analyzer_memory.md): implementation, experiments, metrics and validation protocols.
* [Server-Side Project Memory](docs/server_anticheat_memory.md): future real-time architecture and research.

---

<a id="roadmap"></a>
# 🗺️ Roadmap

## M1 - Demo Parsing

Build the foundation for extracting structured gameplay data from CS2 demo files.

* [x] Set up the Python project structure
* [x] Integrate a CS2 demo parser
* [x] Load and parse `.dem` files
* [x] Extract match metadata
* [x] Extract players and teams
* [x] Extract rounds
* [x] Extract tick-level player positions
* [x] Extract view angles (yaw / pitch)
* [x] Extract weapon information
* [x] Extract shots, hits, and kills
* [x] Define normalized `Match`, `Player`, `Round`, `Tick`, and `Event` structures
* [x] Add tests for demo parsing

---

## M2 - Aim Feature Engineering

Transform raw gameplay data into measurable aiming behavior.

* [x] Compute crosshair direction
* [x] Compute crosshair-to-target angular distance
* [x] Compute angular velocity
* [x] Compute angular acceleration
* [x] Detect target acquisition
* [x] Measure reaction time
* [x] Measure tracking error
* [x] Measure aim corrections and overshoot
* [x] Detect potential aim snaps
* [x] Associate shots with aiming sequences
* [x] Visualize aim trajectories
* [x] Validate features on selected demo sequences

---

## M3 - Dataset Builder

Create a reproducible pipeline for generating machine-learning-ready datasets from multiple matches.

* [x] Process multiple demo files automatically
* [x] Generate event-level samples
* [x] Generate player-level samples
* [x] Generate temporal windows
* [x] Store extracted features
* [x] Handle missing or invalid data
* [x] Normalize numerical features
* [x] Add support for legitimate / suspicious labels
* [x] Create train / validation / test splits
* [x] Prevent data leakage between matches and players
* [x] Generate dataset statistics
* [x] Define a canonical CS2Guard dataset schema
* [x] Support and normalize external datasets such as CS2CD to the canonical schema

Match-level isolation is enforced for M5 evaluation. Player isolation depends on available identities; CS2CD anonymization prevents guaranteeing disjoint real players across matches.

### External Datasets

The **CS2CD** adapter maps anonymized gameplay and player-level cheat labels to the canonical schema. See [integration details and limitations](docs/datasets/cs2cd.md).

---

## M4 - Anomaly Detection

Build the first ML-based behavioral detector without requiring large amounts of labeled cheating data.

* [x] Establish statistical baselines for legitimate behavior
* [x] Implement Isolation Forest
* [x] Experiment with Local Outlier Factor
* [x] Experiment with One-Class SVM
* [x] Compare anomaly detection approaches
* [x] Generate anomaly scores for individual events
* [x] Generate anomaly scores for players
* [x] Analyze false positives
* [x] Identify the most influential features
* [x] Define an initial suspicion scoring strategy

---

## M5 - Supervised Detection

Train classification models once sufficiently reliable labeled data becomes available.

* [x] Build a labeled dataset
* [x] Establish a baseline classifier
* [x] Train Random Forest models
* [x] Experiment with gradient boosting models
* [x] Tune model hyperparameters
* [x] Measure precision
* [x] Measure recall
* [x] Measure F1-score
* [x] Measure ROC-AUC / PR-AUC
* [x] Analyze the false-positive rate
* [x] Compare supervised and anomaly-detection approaches
* [x] Add model versioning and persistence

On historical CS2CD held-out matches, Random Forest achieves player-match **ROC-AUC 0.7779 / PR-AUC 0.6840**, versus **0.6323 / 0.4624** for LOF. See [M5 results](docs/demo_analyzer_memory.md#result-4) for metrics and threshold trade-offs.

---

## M6 - Demo Analyzer

* [x] Analyze an entire demo from a single command
* [x] Analyze every player in the match, retaining insufficient-data players without a score
* [x] Generate an overall suspicion score per player using the M5 window-score mean
* [x] Generate separate descriptive behavioral indicators with units and availability
* [x] Rank players by suspicion score with deterministic tie ordering
* [x] Identify rounds to inspect from scored windows, retaining unknown round associations
* [x] Identify events to inspect without claiming a validated cheat threshold
* [x] Explain measured features, global importance and signed local RF/tree probability contributions
* [x] Visualize aim sequences selected for inspection
* [x] Generate a JSON and Markdown match analysis report
* [x] Build a CLI for demo analysis

### M6 usage and validation

Use the command in [Quick Start](#quick-start) with a trained M5 bundle. Reports include player rankings, review sequences, JSON/Markdown and aim plots.

**Validation:** M6 produces reports for three technical demo recordings and nine presumed-legitimate external demos. Frozen-RF inference on the **64 historical CS2CD test matches** reproduces M5 player-match **ROC-AUC 0.7779 / Average Precision 0.6840**, with **Hit@1 44/64** and **Hit@3 59/64**. These matches were already evaluated during M5; this is a reproduction, not independent validation.

An additional **478 CS2CD matches with only negative annotations** yield **4,726 scored player-matches from 477 matches**. At the descriptive threshold 0.50, **61/4,726 are flagged (descriptive flag rate 1.29%; 95% match-bootstrap interval 0.91–1.71%)** under those annotations. This cohort cannot measure discrimination or recall; its absence from inspected development artifacts does not prove it was never viewed.

Scores are uncalibrated model outputs. The 0.50 threshold has no operational validation; the annotated flag rate does not estimate a production FPR. CS2CD JSON/Parquet evaluation does not validate native-demo parsing or detection of independently confirmed new cheaters.

See [CS2CD results and protocol](docs/demo_analyzer_memory.md#m6--cs2cd-evaluation-2026-10-15) and [Demo Analyzer implementation](docs/demo_analyzer_memory.md#m6--demo-analyzer) for detailed evidence and limitations.

---

## M7 - Temporal Modeling

Investigate whether sequence-based ML models improve behavioral detection.

Models will analyze consecutive ticks:

```text
Tick t
Tick t+1
Tick t+2
...
Tick t+n
    │
    ▼
Temporal Model
```

* [x] Define fixed-length tick sequences
* [x] Build a temporal dataset
* [x] Implement a simple temporal baseline
* [x] Experiment with 1D CNN models
* [x] Experiment with LSTM / GRU models
* [x] Experiment with Transformer-based models
* [x] Compare temporal and feature-based models
* [x] Measure inference performance
* [x] Analyze which sequences trigger predictions
* [x] Integrate the best model into the Demo Analyzer

**Milestone result:** CS2Guard can analyze player behavior as temporal sequences rather than only aggregated statistics.

### M7 implementation status

The engineering path is implemented: 32-tick sequences become six aim-kinematic channels, normalized from the training split, then consumed by a flattened logistic baseline, CNN, LSTM, GRU, and Transformer. Match-grouped train/validation/test isolation reuses the M5 test split. PyTorch bundles can already be loaded by `cs2guard analyze`, and zero-occlusion reports expose time-step and channel sensitivity.

Build the dataset from the repository root, then retrain only the Transformer in WSL2 with ROCm:

```powershell
.\.venv\Scripts\python.exe demo_analyzer/scripts/build_temporal_dataset.py
cs2guard analyze match.dem --model demo_analyzer/models/temporal/transformer_v1.pt
```

```bash
source ~/.venvs/cs2guard-rocm/bin/activate
export HSA_ENABLE_DXG_DETECTION=1
python demo_analyzer/scripts/train_temporal.py --device cuda --models transformer --epochs 5 --m5-model demo_analyzer/models/supervised/random_forest_v1.joblib
```

The full run contains 397,480 sequences: 242,996 train, 63,315 validation, and 91,169 locked test sequences. The Transformer retrained on the RX 7800 XT with ROCm reached **0.7794** validation player-match PR-AUC and **ROC-AUC 0.8282 / PR-AUC 0.7500** on the M5 held-out matches, versus **0.7779 / 0.6840** for frozen M5. Paired 1,000-draw match bootstrap differences were **+0.0503 ROC-AUC [0.0272, 0.0766]** and **+0.0660 PR-AUC [0.0376, 0.0957]**. Hit@1 remained 44/64 and Hit@3 59/64. Under WSL2 Ubuntu 24.04, PyTorch 2.9.1, and ROCm 7.2, GPU batch-1 inference measured 0.520 ms median / 0.951 ms p95; batch-256 throughput was about 239,474 sequences/s.

These are internal results on the previously used M5 test matches, not independent validation. The 0.50 threshold is not operationally validated, and outputs remain uncalibrated inspection scores rather than cheating probabilities or proof.

---

<a id="m8--awareness-analysis"></a>
## M8 - Awareness Analysis

Extend behavioral detection beyond aim to investigate suspicious enemy awareness.

* [x] Determine enemy visibility at each relevant tick
* [x] Compute crosshair alignment with enemies
* [x] Detect crosshair tracking of non-visible enemies
* [x] Analyze pre-aim behavior
* [x] Analyze prefire timing
* [x] Account for recently visible enemies
* [x] Account for teammate information when possible
* [x] Account for sound-related information when possible
* [x] Build awareness-related features
* [x] Define an Awareness Anomaly Score
* [x] Evaluate false positives on legitimate players
* [x] Integrate awareness signals into the global suspicion score

Interpret awareness in context: sound, teammates, common angles and game sense can explain apparent anticipation.

### M8 implementation and self-test

Engineering support and the frozen non-regression gate are complete. Demo spotting telemetry is primary; optional Awpy raycasts are diagnostic only. The validated fused model is stored in `demo_analyzer/models/awareness/transformer_v1.pt`.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,maps]"
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest_tmp
.\.venv\Scripts\awpy.exe get
.\.venv\Scripts\python.exe demo_analyzer/scripts/build_awareness_dataset.py --workers 4
.\.venv\Scripts\python.exe demo_analyzer/scripts/train_awareness.py --device auto --output demo_analyzer/data/processed/m8_candidate/transformer.pt
.\.venv\Scripts\python.exe demo_analyzer/scripts/evaluate_awareness.py --bootstrap-draws 1000 --m8-model demo_analyzer/data/processed/m8_candidate/transformer.pt --output demo_analyzer/data/processed/m8_candidate/validation.json
cs2guard analyze match.dem --model demo_analyzer/models/awareness/transformer_v1.pt --visibility-check telemetry
```

Use `--visibility-check hybrid` after `awpy get` to add a static-map raycast diagnostic. No map data is downloaded during analysis. Inspect `report.md` and `report.json`; awareness values are contextual inspection signals, not proof of wallhack use.

On the frozen 91,172-window test split, M8 reaches player-match ROC-AUC 0.9366 and PR-AUC 0.8979, versus 0.8282 and 0.7499 for frozen M7. Paired match bootstrap differences are +0.1083 ROC-AUC (95% CI 0.0829–0.1371) and +0.1480 PR-AUC (0.1021–0.1978). At M7's validation recall, test FPR falls from 13.93% to 1.24%. All three gate checks pass. Labels still identify general cheating, not independently confirmed wallhack use.

**Milestone result:** CS2Guard now combines aim-related and enemy-awareness signals in the validated M8 model.

---

## M9 - Real-Time Detection Engine

Adapt the offline machine learning pipeline for streaming gameplay data.

```text
Live Events
    │
    ▼
Sliding Window
    │
    ▼
Feature Engine
    │
    ▼
ML Model
    │
    ▼
Risk Aggregator
    │
    ▼
Suspicion Score
```

* [ ] Define a common data representation for demo and live data
* [ ] Implement a live event buffer
* [ ] Implement sliding temporal windows
* [ ] Convert offline features to incremental features
* [ ] Run ML inference continuously
* [ ] Maintain player state across events
* [ ] Aggregate predictions over time
* [ ] Update player suspicion scores continuously
* [ ] Benchmark feature computation latency
* [ ] Benchmark model inference latency
* [ ] Handle incomplete real-time information
* [ ] Compare offline and online model performance

**Milestone result:** The detection pipeline can operate incrementally on a live stream instead of requiring a complete demo.

---

## M10 - Server-Side Real-Time Anti-Cheat

Integrate the detection engine into a CS2 server-side environment.

```text
             ┌─────────────────┐
             │   CS2 Server    │
             └────────┬────────┘
                      │
                      ▼
             ┌─────────────────┐
             │ Game Telemetry  │
             └────────┬────────┘
                      │
                      ▼
             ┌─────────────────┐
             │ Feature Engine  │
             └────────┬────────┘
                      │
                      ▼
             ┌─────────────────┐
             │  ML Inference   │
             └────────┬────────┘
                      │
                      ▼
             ┌─────────────────┐
             │ Risk Aggregator │
             └────────┬────────┘
                      │
                      ▼
             ┌─────────────────┐
             │ Suspicion Score │
             └─────────────────┘
```

* [ ] Investigate available CS2 server-side telemetry
* [ ] Build the server data ingestion layer
* [ ] Convert server events into CS2Guard's normalized format
* [ ] Connect live telemetry to the streaming feature engine
* [ ] Run ML inference during matches
* [ ] Maintain a live suspicion score for each player
* [ ] Implement configurable detection thresholds
* [ ] Generate server-side alerts
* [ ] Log suspicious events for later review
* [ ] Store evidence for offline analysis
* [ ] Measure end-to-end detection latency
* [ ] Measure server performance impact
* [ ] Test with multiple simultaneous players
* [ ] Compare real-time results with post-match Demo Analyzer results
* [ ] Build an administrator monitoring interface
* [ ] Evaluate the complete system on controlled matches

**Milestone result:** CS2Guard operates as an experimental real-time, server-side ML behavioral anti-cheat for Counter-Strike 2.

---

<a id="project-architecture"></a>
# 🏗️ Project Architecture

```text
CS2Guard/
│
├── demo_analyzer/
│   ├── data/
│   ├── models/
│   │   ├── supervised/
│   │   ├── temporal/
│   │   └── awareness/
│   ├── scripts/
│   ├── src/
│   │   └── cs2guard_demo/
│   │       ├── dataset/
│   │       │   └── adapters/
│   │       ├── detection/
│   │       ├── features/
│   │       ├── models/
│   │       ├── parser/
│   │       ├── supervised/
│   │       ├── utils/
│   │       ├── visualization/
│   │       ├── analysis.py
│   │       ├── awareness.py
│   │       ├── temporal.py
│   │       ├── temporal_models.py
│   │       ├── validation.py
│   │       └── cli.py
│   └── tests/
├── docs/
└── server_side/
```

Demo and future server adapters target a shared game-state representation and analysis pipeline:

```text
Demo Parser ─────┐
                 │
                 ▼
              Game State
                 │
                 ▼
            Feature Engine
                 │
                 ▼
             ML Detector
                 │
                 ▼
           Suspicion Score
                 ▲
                 │
Server Stream ───┘
```

---

<a id="tech-stack"></a>
# 🛠️ Tech Stack

## Currently used

### Core

* Python
* NumPy
* pandas
* demoparser2

### Machine Learning

* scikit-learn
* joblib (model persistence)
* PyTorch and temporal models (M7)

Gradient boosting uses scikit-learn's `HistGradientBoostingClassifier`.

### Data Analysis & Visualization

* Matplotlib
* pytest (development tests)

## Planned / Under Investigation

* Live telemetry ingestion and streaming inference (M9–M10)
* XGBoost / LightGBM and Jupyter remain candidates from the original stack; they are not integrated dependencies.

---

# 📊 Detection Strategy

M6 averages M5 window scores per player. The longer-term strategy combines multiple behavioral signals over time:

```text
Raw Gameplay
     │
     ▼
Behavioral Features
     │
     ▼
Event Anomaly Scores
     │
     ▼
Temporal Aggregation
     │
     ▼
Behavioral Scores
     │
     ▼
Global Suspicion Score
```

M8 already combines aim and awareness in offline demo analysis. Live telemetry ingestion and streaming inference are planned for M9–M10.

---

<a id="research-challenges"></a>
# ⚠️ Research Challenges

* **False positives and skill:** unusual mechanics can be legitimate; compare players across skill levels and aggregate evidence over time.
* **Dataset quality:** reliable labels and independent evaluation populations are difficult to obtain.
* **Gameplay context:** sound, teammate information, previous visibility and expected timings can explain suspicious-looking actions.
* **Offline to online:** live inference must handle incomplete information, player state and concurrent players with low latency and limited server overhead.

```text
Anomaly ≠ Cheater
```

---

# 🔬 Research Questions

1. Which aim and awareness features distinguish suspicious behavior from skill and legitimate context?
2. How do anomaly, supervised and temporal models compare, and which features explain their predictions?
3. How can multiple weak signals be combined while controlling false positives?
4. How much accuracy survives the move to live telemetry, and can inference meet server latency constraints?

---

# 🚀 Long-Term Goal

Investigate whether gameplay telemetry can support an experimental real-time, server-side anti-cheat, progressing through M1–M10 above.

---

# 📌 Disclaimer

CS2Guard is an experimental research and educational project.

A high anomaly or suspicion score does **not** constitute proof that a player is cheating. Legitimate players may exhibit unusual behavior, and any practical anti-cheat system must account for uncertainty and false positives.

CS2Guard is not affiliated with or endorsed by Valve Corporation.
