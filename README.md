# Autonomous Vehicle Cascade Control: MPC + LQR

[![CI](https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR/actions/workflows/ci.yml/badge.svg)](https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![MuJoCo](https://img.shields.io/badge/MuJoCo-3.x-orange)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**[Español](README_es.md)** · **[User manual](doc/MANUAL_USUARIO.md)**

Path tracking of a small Ackermann car on a figure-eight, simulated in **MuJoCo**, with three
controllers written in Python:

1. **Pure LQR** – a 4-state MIMO LQR for steering and torque.
2. **Pure MPC** – a nonlinear MPC (CasADi + IPOPT) on the kinematic bicycle model.
3. **Cascade MPC + LQR** – a closed-form speed MPC (outer loop) with a gain-scheduled LQI steering
   controller (inner loop).

The two pure controllers were developed to understand how each technique behaves on its own.
The cascade is the final architecture.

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
* Unit and closed-loop tests with `pytest`, run on every push with GitHub Actions
  (Ubuntu and Windows).

## Requirements

* Python 3.10+
* [MuJoCo](https://github.com/google-deepmind/mujoco) 3.x
* NumPy, SciPy, [CasADi](https://web.casadi.org/) (with IPOPT, included in the pip wheel), Matplotlib, Pillow

```bash
git clone https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR.git
cd AutonomousVehicleCascadeControl-MPC-LQR
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## How to use

Run any example from the repository root:

```bash
python src/simulations/lqr_tracking/lqr_tracking.py
python src/simulations/mpc_tracking/mpc_tracking.py
python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py
```

The MuJoCo viewer opens and the car starts tracking the figure-eight. Every completed lap prints
its RMS lateral error. When you close the viewer, a plot of the worst lap is shown and saved in `results/`.

Common options:

| Option | Description |
|---|---|
| `--headless` | run without the viewer (60 s by default) |
| `--time T` | simulated time in seconds |
| `--gif FILE` | record an animated GIF (chase camera + top-down map) |
| `--no-plot` | do not show the worst-lap figure |
| `--quiet` | less console output |

```bash
# 40 s headless run of the cascade and a GIF of it
python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py --time 40 --gif results/cascade.gif

# compare the three controllers (figures and table in doc/figures/)
python src/simulations/compare_controllers.py --time 120

# identify the torque-to-acceleration gain eta (section 1.2 of the docs)
python src/simulations/calibrate_eta/calibrate_eta.py

# tests
python -m pytest -v
```

> On a headless Linux machine, set `MUJOCO_GL=osmesa` (or `egl`) to record GIFs.

## Project structure

```
├── models/
│   └── ackermann_car.xml          # MuJoCo model
├── src/
│   ├── components/
│   │   ├── controllers/
│   │   │   ├── lqr_mimo.py        # pure LQR (4 states, steering + torque)
│   │   │   ├── mpc_nonlinear.py   # pure nonlinear MPC (CasADi / IPOPT)
│   │   │   ├── mpc_speed.py       # cascade outer loop: closed-form speed MPC
│   │   │   └── lqi_steering.py    # cascade inner loop: gain-scheduled LQI
│   │   ├── course/                # figure-eight + path utilities
│   │   ├── vehicle/               # kinematic bicycle model + MuJoCo interface
│   │   ├── visualization/         # GIF recorder and plots
│   │   ├── filters.py             # low-pass filter, slew-rate limiter
│   │   └── simulation_runner.py   # shared simulation loop
│   └── simulations/
│       ├── lqr_tracking/
│       ├── mpc_tracking/
│       ├── cascade_mpc_lqr/
│       ├── calibrate_eta/         # identification of eta
│       └── compare_controllers.py
├── doc/                           # theory, figures and GIFs
├── tests/
└── .github/workflows/ci.yml
```

## Documentation

| # | Topic |
|---|---|
| 1 | [Vehicle model and reference course](doc/1_vehicle_and_course.md) |
| 2 | [Pure LQR](doc/2_lqr.md) |
| 3 | [Pure nonlinear MPC](doc/3_mpc.md) |
| 4 | [Cascade MPC + LQR](doc/4_cascade.md) |
| 5 | [Results](doc/5_results.md) |
| PDF | [Full step-by-step mathematical derivation (PDF, Spanish)](doc/LQR_MPC_Cascada_desarrollo_matematico.pdf) |
| Manual | [User manual (Spanish): installation, usage, parameters, troubleshooting](doc/MANUAL_USUARIO.md) · [PDF](doc/Manual_de_usuario.pdf) |

## Results

![Comparison](doc/figures/comparison.png)

| Controller | Mean lap RMS [cm] | Worst lap RMS [cm] | Mean speed [m/s] |
|---|---|---|---|
| Pure LQR | 0.181 | 0.210 | 0.606 |
| Pure MPC | 2.050 | 2.146 | 0.298 |
| Cascade MPC + LQR | 1.370 | 1.437 | 0.222 |

The scenarios differ (course size, speed profile, torque limits), so read the
[results discussion](doc/5_results.md) before comparing the numbers.

## License

[MIT](LICENSE)

## Author

Erik Danilo Chavaco Hurtado – Universidad de Antioquia
