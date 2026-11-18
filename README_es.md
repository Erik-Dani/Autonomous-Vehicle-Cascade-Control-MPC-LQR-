# Control en cascada MPC + LQR para vehículo autónomo

[![CI](https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR/actions/workflows/ci.yml/badge.svg)](https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![MuJoCo](https://img.shields.io/badge/MuJoCo-3.x-orange)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**[English](README.md)** · **[Manual de usuario](doc/MANUAL_USUARIO.md)** · **[Arquitectura](doc/ARQUITECTURA.md)** · **[Cuadernos](notebooks/README.md)** · **[Plataforma web](doc/PLATAFORMA_WEB.md)**

Seguimiento de trayectoria de un carro Ackermann pequeño sobre una pista en forma de ocho,
simulado en **MuJoCo**, con tres controladores escritos en Python:

1. **LQR puro**: un LQR MIMO de 4 estados para dirección y torque.
2. **MPC puro**: un MPC no lineal (CasADi + IPOPT) sobre el modelo cinemático de bicicleta.
3. **Cascada MPC + LQR**: un MPC de velocidad en forma cerrada (lazo externo) con un controlador de
   dirección LQI con *gain scheduling* (lazo interno).

Los dos controladores puros se desarrollaron para entender cómo se comporta cada técnica por sí sola.
La cascada es la arquitectura final. Además del escenario ideal, el repositorio incluye un
**gemelo digital** que agrega los sensores reales del vehículo (encoder AS5600 e IMU), el servo
SG90, ruido en los motores y variación de los parámetros físicos.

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
* **Ver la simulación en MuJoCo desde la plataforma web**: video en tiempo real de cada experimento y un
  botón que abre el visor interactivo de MuJoCo cuando la plataforma corre en el mismo computador.
* **Tres pistas cerradas**: el ocho original, una circunferencia y un óvalo con ondas en zigzag.
* **Experimentos definidos en archivos de texto** (`configs/*.yaml`) que se ejecutan con
  `run.py` y producen resultados en texto (CSV, JSON, YAML).
* **Gemelo digital configurable**: odometría con encoder y giroscopio, servo con refresco PWM,
  banda muerta y velocidad máxima, ruido de motor, variación de masa, fricción y ganancia, y
  perturbaciones externas ([modelo](doc/ARQUITECTURA.md#5-modelo-de-incertidumbre-gemelo-digital)).
* **Seis cuadernos de Jupyter** que usan las funciones del proyecto para explicar y probar cada
  parte, incluido un análisis de robustez con Monte Carlo.
* **Plataforma web de experimentación** (FastHTML + FastAPI): formulario, cola de simulaciones,
  resultados descargables, historial y API JSON, lista para publicarse con Docker.
* 150 pruebas con `pytest` y ejecución automática de los cuadernos, que GitHub Actions corre en
  cada push (Ubuntu y Windows).

## Requisitos

* Python 3.10+
* [MuJoCo](https://github.com/google-deepmind/mujoco) 3.x
* NumPy, SciPy, [CasADi](https://web.casadi.org/) (con IPOPT, incluido en el paquete de pip), Matplotlib, Pillow, PyYAML y JupyterLab

```bash
git clone https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR.git
cd AutonomousVehicleCascadeControl-MPC-LQR
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

El proyecto se puede usar de cinco maneras, todas desde la raíz del repositorio.

**1. Scripts con visor 3D** (valores por defecto de cada controlador):

```bash
python src/simulations/lqr_tracking/lqr_tracking.py
python src/simulations/mpc_tracking/mpc_tracking.py
python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py
```

Se abre el visor de MuJoCo y el carro empieza a seguir el ocho. Al completar cada vuelta se imprime
su error lateral RMS. Al cerrar el visor se muestra la gráfica de la peor vuelta, que también se guarda en `results/`.
Opciones: `--headless` (sin visor, 60 s por defecto), `--time T`, `--gif ARCHIVO`, `--no-plot`, `--quiet`.

**2. Archivos de configuración** (experimentos en texto, sin tocar el código):

```bash
python run.py configs/cascade.yaml                               # con visor
python run.py configs/cascade_digital_twin.yaml --headless       # gemelo digital, resultados en results/
python run.py configs/mpc.yaml --headless --time 30 --out results/prueba
```

Cada corrida escribe `timeseries.csv`, `summary.json` y `config.yaml`. Para un experimento nuevo,
copie un archivo de `configs/` y cambie solo las claves necesarias ([referencia de claves](doc/ARQUITECTURA.md#6-archivos-de-configuración)).

**3. Cuadernos de Jupyter**:

```bash
jupyter lab notebooks/
```

**4. Desde Python** ([interfaz](doc/ARQUITECTURA.md#7-interfaz-de-python)):

```python
from src.api import simulate, summarize
res = simulate("configs/cascade.yaml", time=40, overrides={"params": {"Qi": 80.0}})
print(summarize(res))
```

**5. Plataforma web** ([guía](doc/PLATAFORMA_WEB.md), [manual de la API](doc/MANUAL_API.md)): interfaz en el navegador y API JSON
(FastHTML + FastAPI) para lanzar experimentos sin escribir código.

```bash
python -m app                      # http://127.0.0.1:8000  (API: /docs)
```

Otros comandos:

```bash
python src/simulations/compare_controllers.py --time 120     # figura y tabla comparativas
python src/simulations/calibrate_eta/calibrate_eta.py        # identificación de eta
python run.py configs/cascade_wavy_oval.yaml                 # otra pista (también cascade_circle.yaml)
python -m pytest                                             # pruebas
python -m pytest --nbmake notebooks/                         # ejecutar todos los cuadernos
```

> En un Linux sin pantalla, define `MUJOCO_GL=osmesa` (o `egl`) para grabar GIFs.

## Estructura del proyecto

```
├── models/ackermann_car.xml       # modelo MuJoCo
├── configs/                       # experimentos en texto (YAML)
├── run.py                         # ejecuta un archivo de configuración
├── app/                           # plataforma web (FastAPI + FastHTML)
├── notebooks/                     # cuadernos de Jupyter 01-06
├── src/
│   ├── api.py                     # interfaz de alto nivel: load_config, simulate, summarize...
│   ├── components/
│   │   ├── controllers/           # LQR, MPC no lineal, MPC de velocidad y LQI
│   │   ├── uncertainty/           # gemelo digital: sensores, estimación, actuadores, planta
│   │   ├── course/                # pista en ocho y utilidades de trayectoria
│   │   ├── vehicle/               # modelo cinemático e interfaz con MuJoCo
│   │   ├── visualization/         # GIF y gráficas
│   │   ├── filters.py             # filtro paso bajo, limitador de pendiente
│   │   └── simulation_runner.py   # ciclo de simulación común
│   └── simulations/               # un módulo por controlador + calibración + comparación
├── doc/                           # teoría, arquitectura, manual, figuras y GIF
├── tests/                         # pruebas con pytest
└── .github/workflows/ci.yml       # pruebas y cuadernos en cada push
```

## Documentación

| # | Tema |
|---|---|
| 1 | [Modelo del vehículo y pista de referencia](doc/es/1_vehiculo_y_pista.md) |
| 2 | [LQR puro](doc/es/2_lqr.md) |
| 3 | [MPC no lineal puro](doc/es/3_mpc.md) |
| 4 | [Cascada MPC + LQR](doc/es/4_cascada.md) |
| 5 | [Resultados](doc/es/5_resultados.md) |
| Arquitectura | [Organización del código, flujo de datos, gemelo digital, configuraciones e interfaz de Python](doc/ARQUITECTURA.md) |
| Cuadernos | [Índice de los cuadernos de Jupyter](notebooks/README.md) |
| PDF | [Desarrollo matemático completo, paso a paso (PDF)](doc/LQR_MPC_Cascada_desarrollo_matematico.pdf) |
| Plataforma web | [Arquitectura, uso, API y publicación con Docker](doc/PLATAFORMA_WEB.md) |
| Manual de la API | [Cómo usar la API paso a paso](doc/MANUAL_API.md) · [PDF](doc/Manual_API.pdf) |
| Manual | [Manual de usuario: instalación, ver una simulación, plataforma web, resultados y problemas frecuentes](doc/MANUAL_USUARIO.md) · [PDF](doc/Manual_de_usuario.pdf) |

## Resultados

![Comparación](doc/figures/comparison.png)

| Controlador | RMS medio por vuelta [cm] | RMS peor vuelta [cm] | Velocidad media [m/s] |
|---|---|---|---|
| LQR puro | 0.181 | 0.210 | 0.606 |
| MPC puro | 2.050 | 2.146 | 0.298 |
| Cascada MPC + LQR | 1.370 | 1.437 | 0.222 |

Los escenarios no son idénticos (tamaño de pista, perfil de velocidad, límites de torque). Lee la
[discusión de resultados](doc/es/5_resultados.md) antes de comparar los números.

**Gemelo digital** (cuaderno [05](notebooks/05_ruido_y_robustez.ipynb): 40 s, cinco semillas por
controlador; una corrida es válida si no diverge ni supera 30 cm de error lateral):

| Controlador | RMS nominal [cm] | RMS en el gemelo [cm] | Corridas válidas |
|---|---|---|---|
| LQR puro | 0.17 | – | 0/5 (canal de velocidad inestable con la medición del encoder; 4/5 con el [ajuste](doc/es/5_resultados.md#gemelo-digital)) |
| MPC puro | 2.06 | 2.87 ± 0.52 | 5/5 |
| Cascada MPC + LQR | 1.29 | 8.9 ± 1.4 | 2/5 (deriva de la odometría y servo de 50 Hz) |

El gemelo usa valores de hojas de datos y estimaciones; sirve para identificar qué conviene medir
y atender antes de pasar al vehículo real ([conclusiones](notebooks/05_ruido_y_robustez.ipynb)).

## Licencia

[MIT](LICENSE)

## Autor

Erik Danilo Chavaco Hurtado – Universidad de Antioquia
