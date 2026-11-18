# Autonomous Vehicle Cascade Control: MPC + LQR

[![CI](https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR/actions/workflows/ci.yml/badge.svg)](https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![MuJoCo](https://img.shields.io/badge/MuJoCo-3.x-orange)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**[Español](README_es.md)** · **[User manual](doc/MANUAL_USUARIO.md)** · **[Architecture](doc/ARQUITECTURA.md)** · **[Notebooks](notebooks/README.md)** · **[Web platform](doc/PLATAFORMA_WEB.md)** (in Spanish)

Path tracking of a small Ackermann car on a figure-eight, simulated in **MuJoCo**, with three
controllers written in Python:

1. **Pure LQR** – a 4-state MIMO LQR for steering and torque.
2. **Pure MPC** – a nonlinear MPC (CasADi + IPOPT) on the kinematic bicycle model.
3. **Cascade MPC + LQR** – a closed-form speed MPC (outer loop) with a gain-scheduled LQI steering
   controller (inner loop).

The two pure controllers were developed to understand how each technique behaves on its own.
The cascade is the final architecture. Besides the ideal scenario, the repository includes a
**digital twin** that adds the real vehicle's sensors (AS5600 encoder and IMU), the SG90 servo,
motor noise and variation of the physical parameters.

| Pure LQR | Pure MPC | Cascade MPC + LQR |
|:---:|:---:|:---:|
| ![](doc/gifs/lqr_tracking.gif) | ![](doc/gifs/mpc_tracking.gif) | ![](doc/gifs/cascade_mpc_lqr.gif) |

## Table of contents

- [Features](#features)
- [Requirements](#requirements)
- [How to use](#how-to-use)
- [Project structure](#project-structure)
- [Documentation](#documentation)
- [Results](#results)
- [License](#license)

## Features

* MuJoCo model of an Ackermann car with SG90-like servos, rear torque motors, IMU and encoder
  ([`models/ackermann_car.xml`](models/ackermann_car.xml)).
* Reusable components: controllers, kinematic model, path utilities (look-ahead by arc
  length, curvature, speed profile) and signal filters.
* Interactive viewer **or** headless runs, with GIF recording.
* The **same error metric** in the three examples, so the results are comparable.
* **See the simulation in MuJoCo from the web platform**: a real-time video of each experiment, and a
  button that opens the interactive MuJoCo viewer when the platform runs on the same computer.
* **Three closed courses**: the original figure-eight, a circle and a wavy oval (zig-zag on an oval).
* **Experiments defined in text files** (`configs/*.yaml`), run with `run.py`, with text results
  (CSV, JSON, YAML).
* **Configurable digital twin**: encoder + gyroscope odometry, servo with PWM refresh, dead band
  and rate limit, motor noise, mass/friction/gain variation and external disturbances.
* **Six Jupyter notebooks** (Spanish) that use the project's functions to explain and test each
  part, including a Monte Carlo robustness study.
* **Web experimentation platform** (FastHTML + FastAPI): form, simulation queue, downloadable
  results, history and JSON API, ready to deploy with Docker.
* 149 `pytest` tests plus execution of every notebook, run on every push with GitHub Actions
  (Ubuntu and Windows).

## Requirements

* Python 3.10+
* [MuJoCo](https://github.com/google-deepmind/mujoco) 3.x
* NumPy, SciPy, [CasADi](https://web.casadi.org/) (with IPOPT, included in the pip wheel), Matplotlib, Pillow, PyYAML and JupyterLab

```bash
git clone https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR.git
cd AutonomousVehicleCascadeControl-MPC-LQR
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## How to use

Five ways, all from the repository root.

**1. Scripts with the 3D viewer** (default values of each controller):

```bash
python src/simulations/lqr_tracking/lqr_tracking.py
python src/simulations/mpc_tracking/mpc_tracking.py
python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py
```

Every completed lap prints its RMS lateral error; when you close the viewer the worst lap is plotted
and saved in `results/`. Options: `--headless` (60 s by default), `--time T`, `--gif FILE`, `--no-plot`, `--quiet`.

**2. Configuration files** (experiments as text, no code changes):

```bash
python run.py configs/cascade.yaml                               # viewer
python run.py configs/cascade_digital_twin.yaml --headless       # digital twin, results in results/
python run.py configs/mpc.yaml --headless --time 30 --out results/test
```

Each run writes `timeseries.csv`, `summary.json` and `config.yaml`.

**3. Jupyter notebooks**: `jupyter lab notebooks/`

**4. From Python**:

```python
from src.api import simulate, summarize
res = simulate("configs/cascade.yaml", time=40, overrides={"params": {"Qi": 80.0}})
print(summarize(res))
```

**5. Web platform** ([guide, Spanish](doc/PLATAFORMA_WEB.md)): browser interface and JSON API
(FastHTML + FastAPI) to launch experiments without writing code.

```bash
python -m app                      # http://127.0.0.1:8000  (API: /docs)
```

Other commands:

```bash
python src/simulations/compare_controllers.py --time 120     # comparison figure and table
python src/simulations/calibrate_eta/calibrate_eta.py        # identification of eta
python run.py configs/cascade_wavy_oval.yaml                 # another course (also cascade_circle.yaml)
python -m pytest                                             # tests
python -m pytest --nbmake notebooks/                         # run every notebook
```

> On a headless Linux machine, set `MUJOCO_GL=osmesa` (or `egl`) to record GIFs.

## Project structure

```
├── models/ackermann_car.xml       # MuJoCo model
├── configs/                       # experiments as text (YAML)
├── run.py                         # runs a configuration file
├── app/                           # web platform (FastAPI + FastHTML)
├── notebooks/                     # Jupyter notebooks 01-06
├── src/
│   ├── api.py                     # high-level interface: load_config, simulate, summarize...
│   ├── components/
│   │   ├── controllers/           # LQR, nonlinear MPC, speed MPC and LQI
│   │   ├── uncertainty/           # digital twin: sensors, estimation, actuators, plant
│   │   ├── course/                # figure-eight and path utilities
│   │   ├── vehicle/               # kinematic model and MuJoCo interface
│   │   ├── visualization/         # GIF and plots
│   │   ├── filters.py             # low-pass filter, slew-rate limiter
│   │   └── simulation_runner.py   # shared simulation loop
│   └── simulations/               # one module per controller + calibration + comparison
├── doc/                           # theory, architecture, manual, figures and GIFs
├── tests/                         # pytest tests
└── .github/workflows/ci.yml       # tests and notebooks on every push
```

## Documentation

| # | Topic |
|---|---|
| 1 | [Vehicle model and reference course](doc/1_vehicle_and_course.md) |
| 2 | [Pure LQR](doc/2_lqr.md) |
| 3 | [Pure nonlinear MPC](doc/3_mpc.md) |
| 4 | [Cascade MPC + LQR](doc/4_cascade.md) |
| 5 | [Results](doc/5_results.md) |
| Architecture | [Code organisation, data flow, digital twin, configuration files and Python API (Spanish)](doc/ARQUITECTURA.md) |
| Notebooks | [Index of the Jupyter notebooks (Spanish)](notebooks/README.md) |
| PDF | [Full step-by-step mathematical derivation (PDF, Spanish)](doc/LQR_MPC_Cascada_desarrollo_matematico.pdf) |
| Web platform | [Architecture, usage, API and Docker deployment (Spanish)](doc/PLATAFORMA_WEB.md) |
| API manual | [Step-by-step guide to the API (Spanish)](doc/MANUAL_API.md) · [PDF](doc/Manual_API.pdf) |
| Manual | [User manual (Spanish): installation, running a simulation, web platform, results and troubleshooting](doc/MANUAL_USUARIO.md) · [PDF](doc/Manual_de_usuario.pdf) |

## Results

![Comparison](doc/figures/comparison.png)

| Controller | Mean lap RMS [cm] | Worst lap RMS [cm] | Mean speed [m/s] |
|---|---|---|---|
| Pure LQR | 0.181 | 0.210 | 0.606 |
| Pure MPC | 2.050 | 2.146 | 0.298 |
| Cascade MPC + LQR | 1.370 | 1.437 | 0.222 |

The scenarios differ (course size, speed profile, torque limits), so read the
[results discussion](doc/5_results.md) before comparing the numbers.

**Digital twin** (notebook [05](notebooks/05_ruido_y_robustez.ipynb): 40 s, five seeds per
controller; a run is valid if it neither diverges nor exceeds 30 cm of lateral error):

| Controller | Nominal RMS [cm] | Digital-twin RMS [cm] | Valid runs |
|---|---|---|---|
| Pure LQR | 0.17 | – | 0/5 (speed channel unstable with the encoder speed measurement; 4/5 with the [tuned setting](doc/5_results.md#digital-twin)) |
| Pure MPC | 2.06 | 2.87 ± 0.52 | 5/5 |
| Cascade MPC + LQR | 1.29 | 8.9 ± 1.4 | 2/5 (odometry drift and 50 Hz servo) |

The twin uses datasheet values and estimates; its purpose is to show what should be measured and
addressed before moving to the real vehicle.

## License

[MIT](LICENSE)

## Author

Erik Danilo Chavaco Hurtado – Universidad de Antioquia
