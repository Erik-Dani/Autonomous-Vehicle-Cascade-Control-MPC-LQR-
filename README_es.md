# Control en cascada MPC + LQR para vehículo autónomo

[![CI](https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR/actions/workflows/ci.yml/badge.svg)](https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![MuJoCo](https://img.shields.io/badge/MuJoCo-3.x-orange)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**[English](README.md)** · **[Manual de usuario](doc/MANUAL_USUARIO.md)**

Seguimiento de trayectoria de un carro Ackermann pequeño sobre una pista en forma de ocho,
simulado en **MuJoCo**, con tres controladores escritos en Python:

1. **LQR puro**: un LQR MIMO de 4 estados para dirección y torque.
2. **MPC puro**: un MPC no lineal (CasADi + IPOPT) sobre el modelo cinemático de bicicleta.
3. **Cascada MPC + LQR**: un MPC de velocidad en forma cerrada (lazo externo) con un controlador de
   dirección LQI con *gain scheduling* (lazo interno).

Los dos controladores puros se desarrollaron para entender cómo se comporta cada técnica por sí sola.
La cascada es la arquitectura final.

| LQR puro | MPC puro | Cascada MPC + LQR |
|:---:|:---:|:---:|
| ![](doc/gifs/lqr_tracking.gif) | ![](doc/gifs/mpc_tracking.gif) | ![](doc/gifs/cascade_mpc_lqr.gif) |

## Contenido

- [Características](#características)
- [Requisitos](#requisitos)
- [Uso](#uso)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Documentación](#documentación)
- [Resultados](#resultados)
- [Licencia](#licencia)

## Características

* Modelo MuJoCo de un carro Ackermann con servos tipo SG90, motores de torque traseros, IMU y encoder
  ([`models/ackermann_car.xml`](models/ackermann_car.xml)).
* Componentes reutilizables: controladores, modelo cinemático, utilidades de trayectoria
  (*lookahead* por longitud de arco, curvatura, perfil de velocidad) y filtros.
* Visor interactivo **o** ejecución sin interfaz gráfica (*headless*), con grabación de GIF.
* La **misma métrica de error** en los tres ejemplos, para que los resultados sean comparables.
* Pruebas unitarias y de lazo cerrado con `pytest`, que GitHub Actions corre en cada push
  (Ubuntu y Windows).

## Requisitos

* Python 3.10+
* [MuJoCo](https://github.com/google-deepmind/mujoco) 3.x
* NumPy, SciPy, [CasADi](https://web.casadi.org/) (con IPOPT, incluido en el paquete de pip), Matplotlib, Pillow

```bash
git clone https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR.git
cd AutonomousVehicleCascadeControl-MPC-LQR
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

Desde la raíz del repositorio:

```bash
python src/simulations/lqr_tracking/lqr_tracking.py
python src/simulations/mpc_tracking/mpc_tracking.py
python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py
```

Se abre el visor de MuJoCo y el carro empieza a seguir el ocho. Al completar cada vuelta se imprime
su error lateral RMS. Al cerrar el visor se muestra la gráfica de la peor vuelta, que también se guarda en `results/`.

Opciones:

| Opción | Descripción |
|---|---|
| `--headless` | correr sin visor (60 s por defecto) |
| `--time T` | tiempo simulado en segundos |
| `--gif ARCHIVO` | grabar un GIF (cámara de persecución + mapa en planta) |
| `--no-plot` | no mostrar la gráfica de la peor vuelta |
| `--quiet` | menos mensajes en consola |

```bash
# 40 s de la cascada y un GIF
python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py --time 40 --gif results/cascada.gif

# comparar los tres controladores (figuras y tabla en doc/figures/)
python src/simulations/compare_controllers.py --time 120

# identificar la ganancia torque-aceleración eta (sección 1.2 de la documentación)
python src/simulations/calibrate_eta/calibrate_eta.py

# pruebas
python -m pytest -v
```

> En un Linux sin pantalla, define `MUJOCO_GL=osmesa` (o `egl`) para grabar GIFs.

## Estructura del proyecto

```
├── models/
│   └── ackermann_car.xml          # modelo MuJoCo
├── src/
│   ├── components/
│   │   ├── controllers/
│   │   │   ├── lqr_mimo.py        # LQR puro (4 estados, dirección + torque)
│   │   │   ├── mpc_nonlinear.py   # MPC no lineal puro (CasADi / IPOPT)
│   │   │   ├── mpc_speed.py       # lazo externo de la cascada: MPC de velocidad en forma cerrada
│   │   │   └── lqi_steering.py    # lazo interno de la cascada: LQI con gain scheduling
│   │   ├── course/                # pista en ocho + utilidades de trayectoria
│   │   ├── vehicle/               # modelo cinemático de bicicleta + interfaz MuJoCo
│   │   ├── visualization/         # grabador de GIF y gráficas
│   │   ├── filters.py             # filtro paso bajo, limitador de pendiente
│   │   └── simulation_runner.py   # lazo de simulación común
│   └── simulations/
│       ├── lqr_tracking/
│       ├── mpc_tracking/
│       ├── cascade_mpc_lqr/
│       ├── calibrate_eta/         # identificación de eta
│       └── compare_controllers.py
├── doc/                           # teoría, figuras y GIFs
├── tests/
└── .github/workflows/ci.yml
```

## Documentación

| # | Tema |
|---|---|
| 1 | [Modelo del vehículo y pista de referencia](doc/es/1_vehiculo_y_pista.md) |
| 2 | [LQR puro](doc/es/2_lqr.md) |
| 3 | [MPC no lineal puro](doc/es/3_mpc.md) |
| 4 | [Cascada MPC + LQR](doc/es/4_cascada.md) |
| 5 | [Resultados](doc/es/5_resultados.md) |
| PDF | [Desarrollo matemático completo, paso a paso (PDF)](doc/LQR_MPC_Cascada_desarrollo_matematico.pdf) |
| Manual | [Manual de usuario: instalación, uso, parámetros y solución de problemas](doc/MANUAL_USUARIO.md) · [PDF](doc/Manual_de_usuario.pdf) |

## Resultados

![Comparación](doc/figures/comparison.png)

| Controlador | RMS medio por vuelta [cm] | RMS peor vuelta [cm] | Velocidad media [m/s] |
|---|---|---|---|
| LQR puro | 0.181 | 0.210 | 0.606 |
| MPC puro | 2.050 | 2.146 | 0.298 |
| Cascada MPC + LQR | 1.370 | 1.437 | 0.222 |

Los escenarios no son idénticos (tamaño de pista, perfil de velocidad, límites de torque). Lee la
[discusión de resultados](doc/es/5_resultados.md) antes de comparar los números.

## Licencia

[MIT](LICENSE)

## Autor

Erik Danilo Chavaco Hurtado – Universidad de Antioquia
