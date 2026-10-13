# Manual de usuario

**Control en cascada MPC + LQR para vehículo autónomo**
Repositorio: <https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR>
Autor: Erik Danilo Chavaco Hurtado · Versión 1.1 · Octubre de 2026

[Volver al README](../README_es.md) · [Versión PDF](Manual_de_usuario.pdf) · [Arquitectura del software](ARQUITECTURA.md)

---

## Contenido

1. [Introducción](#1-introducción)
2. [Requisitos](#2-requisitos)
3. [Instalación](#3-instalación)
4. [Estructura del repositorio](#4-estructura-del-repositorio)
5. [Ejecución de las simulaciones](#5-ejecución-de-las-simulaciones)
6. [Interpretación de los resultados](#6-interpretación-de-los-resultados)
7. [Modificación de parámetros](#7-modificación-de-parámetros)
8. [Pruebas automáticas](#8-pruebas-automáticas)
9. [Solución de problemas](#9-solución-de-problemas)
10. [Referencia rápida de comandos](#10-referencia-rápida-de-comandos)

---

## 1. Introducción

Este manual explica cómo instalar, ejecutar y modificar el software del proyecto. El repositorio
contiene la simulación en MuJoCo de un vehículo a escala con geometría Ackermann que sigue una
trayectoria en forma de ocho, con tres controladores:

| Controlador | Descripción breve |
|---|---|
| **LQR puro** | Un regulador lineal cuadrático de cuatro estados que calcula la dirección y el torque. |
| **MPC puro** | Un control predictivo no lineal (CasADi + IPOPT) que calcula la dirección y la aceleración. |
| **Cascada MPC + LQR** | Un MPC lineal para la velocidad (lazo externo) y un LQI para la dirección (lazo interno). |

Además del escenario ideal, el proyecto incluye un **gemelo digital** que incorpora los sensores
reales del vehículo (encoder AS5600 e IMU), el servo SG90, ruido en los motores y variación de los
parámetros físicos. Los experimentos se pueden definir en **archivos de texto** (`configs/*.yaml`)
y explorar en **cuadernos de Jupyter** (`notebooks/`).

El manual está dirigido a cualquier persona que quiera reproducir los resultados o experimentar con
los controladores: no requiere conocer el código, pero sí saber abrir una terminal. El desarrollo
matemático de los controladores se encuentra en el
[documento técnico](LQR_MPC_Cascada_desarrollo_matematico.pdf) y en las páginas de teoría de
`doc/es/`.

## 2. Requisitos

**Hardware.** Cualquier computador de escritorio o portátil reciente. El visor 3D de MuJoCo
necesita una tarjeta gráfica con soporte de OpenGL, que tienen prácticamente todos los equipos
actuales. No se requiere GPU dedicada.

**Software.**

| Componente | Versión | Observación |
|---|---|---|
| Sistema operativo | Windows 10/11, Linux o macOS | Probado en Windows y Ubuntu |
| Python | 3.10, 3.11 o 3.12 | Las pruebas automáticas usan 3.10 y 3.12 |
| Git | cualquiera reciente | Opcional: también se puede descargar el proyecto como ZIP |

Las bibliotecas de Python (MuJoCo, NumPy, SciPy, CasADi, Matplotlib, Pillow y pytest) se instalan
automáticamente en el paso 3.4.

## 3. Instalación

Los comandos de esta sección se escriben en una terminal: **PowerShell** en Windows o **Terminal**
en Linux y macOS.

### 3.1 Instalar Python

- **Windows:** descargue el instalador desde <https://www.python.org/downloads/> y, en la primera
  pantalla, marque la casilla **"Add python.exe to PATH"** antes de pulsar *Install Now*.
- **Linux:** normalmente ya está instalado. En Ubuntu, instale además el módulo de entornos
  virtuales con `sudo apt install python3-venv`.
- **macOS:** descargue el instalador desde la misma página o use `brew install python`.

Compruebe la instalación:

```bash
python --version
```

Debe mostrar `Python 3.10` o superior. En Linux y macOS el comando puede llamarse `python3`.

### 3.2 Descargar el proyecto

Con Git:

```bash
git clone https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR.git
cd AutonomousVehicleCascadeControl-MPC-LQR
```

Sin Git: en la página del repositorio pulse **Code → Download ZIP**, descomprima el archivo y abra
la terminal dentro de la carpeta descomprimida.

### 3.3 Crear y activar un entorno virtual

Un entorno virtual mantiene las bibliotecas del proyecto separadas del resto del sistema.

| Sistema | Crear | Activar |
|---|---|---|
| Windows (PowerShell) | `python -m venv .venv` | `.venv\Scripts\activate` |
| Linux / macOS | `python3 -m venv .venv` | `source .venv/bin/activate` |

Cuando el entorno está activo, la línea de la terminal comienza con `(.venv)`. Debe activarse cada
vez que se abra una terminal nueva para trabajar con el proyecto.

### 3.4 Instalar las dependencias

```bash
pip install -r requirements.txt
```

La instalación descarga algo más de 100 MB y tarda pocos minutos.

### 3.5 Verificar la instalación

```bash
python -m pytest
```

Si al final aparece un mensaje como `29 passed`, la instalación es correcta.

## 4. Estructura del repositorio

```
AutonomousVehicleCascadeControl-MPC-LQR/
├── models/ackermann_car.xml       Modelo del vehículo en MuJoCo
├── configs/                       Experimentos definidos en archivos de texto (sección 5.5)
├── run.py                         Ejecuta un archivo de configuración
├── notebooks/                     Cuadernos de Jupyter 01 a 06 (sección 5.6)
├── src/
│   ├── api.py                     Funciones de alto nivel (sección 5.7)
│   ├── components/                Componentes reutilizables
│   │   ├── controllers/           LQR, MPC no lineal, MPC de velocidad y LQI
│   │   ├── uncertainty/           Gemelo digital: sensores, actuadores y planta (sección 7.3)
│   │   ├── course/                Trayectoria en ocho y utilidades geométricas
│   │   ├── vehicle/               Modelo cinemático e interfaz con MuJoCo
│   │   ├── visualization/         Grabación de GIF y gráficas
│   │   ├── filters.py             Filtro paso bajo y limitador de tasa de cambio
│   │   └── simulation_runner.py   Ciclo de simulación común
│   └── simulations/               Programas que se ejecutan (sección 5)
│       ├── lqr_tracking/
│       ├── mpc_tracking/
│       ├── cascade_mpc_lqr/
│       ├── calibrate_eta/
│       └── compare_controllers.py
├── doc/                           Documentación, figuras y GIF
├── tests/                         Pruebas automáticas
├── results/                       Se crea al ejecutar: resultados de cada corrida
└── requirements.txt               Lista de dependencias
```

Para usar el proyecto basta con los archivos de `configs/`, los programas de `src/simulations/`
y los cuadernos. Los archivos de `src/components/` solo se modifican para cambiar el
comportamiento de los controladores. La organización interna se describe en
[ARQUITECTURA.md](ARQUITECTURA.md).

## 5. Ejecución de las simulaciones

Todos los comandos se ejecutan desde la carpeta raíz del repositorio, con el entorno virtual
activo.

### 5.1 Ejecutar un controlador con el visor 3D

```bash
python src/simulations/lqr_tracking/lqr_tracking.py
python src/simulations/mpc_tracking/mpc_tracking.py
python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py
```

Al ejecutar cualquiera de ellos:

1. Se abre la ventana de MuJoCo con el vehículo y la trayectoria marcada con esferas.
2. El vehículo arranca y recorre el ocho de forma continua.
3. La terminal muestra el estado del vehículo cada 0.5 s de simulación y un resumen al completar
   cada vuelta (sección 6.1).
4. La simulación continúa hasta que se cierra la ventana. Al cerrarla aparece la gráfica de la
   vuelta con mayor error, que también se guarda en `results/`.

Para obtener la gráfica es necesario completar al menos una vuelta. Una vuelta dura cerca de 12 s
con el LQR puro, 23 s con el MPC puro y 31 s con la cascada.

**Controles del visor:**

| Acción | Control |
|---|---|
| Girar la cámara | Arrastrar con el botón izquierdo |
| Desplazar la cámara | Arrastrar con el botón derecho |
| Acercar o alejar | Rueda del ratón |
| Reiniciar la simulación | Tecla Retroceso (*Backspace*) |
| Ocultar o mostrar los paneles laterales | Tecla Tab |

Al reiniciar, el programa reubica el vehículo en el punto de partida y reinicia el conteo de vueltas.

### 5.2 Opciones de ejecución

Los tres programas aceptan las mismas opciones, que se agregan al final del comando:

| Opción | Efecto |
|---|---|
| `--headless` | Ejecuta sin visor, más rápido que el tiempo real. Por defecto simula 60 s. |
| `--time T` | Simula `T` segundos y termina. |
| `--gif ARCHIVO` | Graba una animación GIF con la cámara de seguimiento y el mapa en planta. |
| `--no-plot` | No muestra la gráfica de la peor vuelta (igual se guarda en `results/`). |
| `--quiet` | Reduce los mensajes de la terminal. |

Ejemplos:

```bash
# cascada durante 90 s sin visor
python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py --headless --time 90

# GIF de 40 s del MPC puro
python src/simulations/mpc_tracking/mpc_tracking.py --time 40 --gif results/mpc.gif
```

En la grabación de GIF, cada segundo del archivo corresponde a dos segundos de simulación.

### 5.3 Comparar los tres controladores

```bash
python src/simulations/compare_controllers.py --time 120
```

Ejecuta los tres controladores sin visor durante el tiempo indicado, con la misma métrica de error,
y guarda en `doc/figures/` la figura comparativa, las tres peores vueltas y un archivo
`results.json`. Además imprime una tabla resumen en la terminal. Con 120 s por controlador tarda
algunos minutos.

### 5.4 Calibrar la ganancia η

```bash
python src/simulations/calibrate_eta/calibrate_eta.py
```

Identifica la ganancia entre torque y aceleración ($a = \eta\,\tau$) en el rango real de operación
del vehículo. Imprime una prueba de desaceleración libre y una tabla de puntos de medición, y
termina con el valor estimado (aproximadamente 261) y su dispersión. El procedimiento se explica
en la sección 1.2 de la documentación teórica.

### 5.5 Experimentos desde archivos de texto

Cada archivo de `configs/` describe un experimento completo (controlador, pista, parámetros y
gemelo digital) en texto plano. Se ejecuta con `run.py`:

```bash
python run.py configs/cascade.yaml                         # con visor
python run.py configs/cascade.yaml --headless --time 30    # sin visor
python run.py configs/cascade_digital_twin.yaml --headless --seed 3
```

| Opción | Efecto |
|---|---|
| `--headless` | Ejecuta sin visor |
| `--time T` | Reemplaza la duración del archivo (`sim.time`) |
| `--seed S` | Reemplaza la semilla del ruido (`sim.seed`) |
| `--out CARPETA` | Carpeta de resultados (por defecto, `results/<nombre del archivo>/`) |
| `--gif ARCHIVO`, `--no-plot`, `--quiet` | Igual que en la sección 5.2 |

Archivos incluidos:

| Archivo | Escenario |
|---|---|
| `lqr.yaml`, `mpc.yaml`, `cascade.yaml` | Nominal (igual a los programas de la sección 5.1) |
| `*_digital_twin.yaml` | Gemelo digital completo (sección 7.3) |
| `cascade_sensors.yaml` | Cascada con los sensores reales y actuadores ideales |

Para un experimento nuevo, copie uno de estos archivos con otro nombre y cambie solo las claves
necesarias; las demás toman su valor por defecto. Si una clave está mal escrita, el programa se
detiene e indica cuáles son las válidas. La lista completa de claves está en
[ARQUITECTURA.md, sección 6](ARQUITECTURA.md#6-archivos-de-configuración).

Cada corrida escribe en la carpeta de resultados tres archivos de texto:

| Archivo | Contenido |
|---|---|
| `timeseries.csv` | Una fila cada 2 ms: tiempo, estado real, estado estimado, comandos y error lateral. Se abre con Excel, MATLAB o Python |
| `summary.json` | Métricas: vueltas, RMS por vuelta, error máximo, velocidad media, estabilidad |
| `config.yaml` | Configuración exacta usada, para repetir el experimento |

### 5.6 Cuadernos de Jupyter

La carpeta `notebooks/` contiene seis cuadernos que usan las funciones del proyecto para explicar
y probar cada parte, con texto, ecuaciones y gráficas:

| Cuaderno | Contenido |
|---|---|
| `01_modelo_vehiculo` | Modelo MuJoCo, interfaz con el vehículo, validación del modelo de bicicleta, calibración de η, pista |
| `02_lqr` | Ganancia de Riccati, estabilidad, simulación, sensibilidad al retardo |
| `03_mpc` | Problema de optimización, horizonte predicho, simulación, costo computacional |
| `04_cascada` | Tabla de ganancias del LQI, MPC de velocidad en forma cerrada, simulación |
| `05_ruido_y_robustez` | Gemelo digital y análisis de Monte Carlo de los tres controladores |
| `06_comparacion` | Comparación, resultados en texto y uso de la línea de comandos |

Para abrirlos:

```bash
jupyter lab notebooks/
```

En JupyterLab, abra un cuaderno y ejecute *Run → Run All Cells*. También se pueden ver con sus
resultados directamente en GitHub, sin instalar nada, o abrirse en Visual Studio Code.

### 5.7 Desde Python

Las funciones de `src/api.py` permiten usar el proyecto desde cualquier script o cuaderno:

```python
from src.api import simulate, summarize, save_results

res = simulate("configs/cascade.yaml", time=40)                     # simulación sin visor
print(summarize(res))                                               # métricas
res2 = simulate("configs/cascade.yaml", overrides={"params": {"Qi": 80.0}})   # cambiar un parámetro
save_results(res2, "results/prueba_Qi")                              # guardar como texto
```

La referencia completa de funciones está en [ARQUITECTURA.md, sección 7](ARQUITECTURA.md#7-interfaz-de-python).

## 6. Interpretación de los resultados

### 6.1 Mensajes de la terminal

Durante la simulación aparece una línea como esta cada 0.5 s:

```
[MPC+LQR] t= 12.50s | v=0.24 m/s | steer=  -8.3 deg | torque= 0.0031 N*m | e_lat=  0.85 cm
```

| Campo | Significado |
|---|---|
| `t` | Tiempo de simulación |
| `v` | Velocidad del vehículo |
| `steer` | Ángulo de dirección aplicado a los servos |
| `torque` | Torque aplicado a cada motor trasero |
| `e_lat` | Error lateral respecto al punto más cercano de la trayectoria (positivo: la trayectoria está a la izquierda) |

Al completar cada vuelta:

```
[LAP COMPLETE] #2 | lateral RMS error: 1.437 cm | samples: 15421
```

El **error lateral RMS** es la raíz del promedio de los errores al cuadrado durante la vuelta. Es la
métrica principal del proyecto: cuanto menor, mejor sigue el vehículo la trayectoria.

### 6.2 Gráfica de la peor vuelta

Muestra la trayectoria de referencia (línea discontinua azul) y la recorrida por el vehículo en la
vuelta con mayor error RMS (línea roja), con el inicio y el fin de la vuelta marcados. Las zonas
donde las dos líneas se separan indican dónde el controlador tiene más dificultad, típicamente en
los lóbulos y en el cruce central.

### 6.3 Figura comparativa y `results.json`

La figura `doc/figures/comparison.png` muestra, arriba, la peor vuelta de cada controlador y, abajo,
la evolución del error lateral y de la velocidad en el tiempo. El archivo `results.json` contiene,
para cada controlador, el número de vueltas, el RMS medio y el de la peor vuelta, el error máximo
y la velocidad media.

Las tres simulaciones no usan exactamente el mismo escenario (tamaño de la pista, perfil de
velocidad y límites de torque). Antes de comparar los números, consulte la discusión en
[`doc/es/5_resultados.md`](es/5_resultados.md).

## 7. Modificación de parámetros

### 7.1 Parámetros de cada simulación

La forma recomendada de cambiar parámetros es el bloque `params` de un archivo de configuración
(sección 5.5): no requiere tocar el código y deja registro del experimento. Por ejemplo, para la
cascada con un horizonte más largo y un perfil de velocidad más rápido:

```yaml
controller: cascade
params:
  horizon: 20
  v_max_profile: 0.45
```

Parámetros principales (los valores por defecto están en el diccionario `DEFAULT_PARAMS` al inicio
de cada programa de `src/simulations/`, con un comentario por parámetro):

| Controlador | Parámetro | Valor | Efecto |
|---|---|---|---|
| `lqr` | `v_target` | 0.5 | Velocidad de referencia constante [m/s] |
| | `lookahead` | 0.05 | Distancia de anticipación sobre la trayectoria [m] |
| | `max_steer_deg` | 20 | Límite del ángulo de dirección [°] |
| | `eta` | 8.0 | Ganancia η del modelo del LQR |
| `mpc` | `horizon` | 12 | Pasos del horizonte de predicción |
| | `decimation` | 25 | Cada cuántos pasos de física se resuelve el MPC (25 × 2 ms = 50 ms) |
| | `eta` | 115.6 | Ganancia η del modelo del MPC |
| | `u_min`, `u_max` | −0.020, 0.012 | Límites de torque [N·m] |
| | `v_max_profile`, `v_min_profile` | 0.45, 0.15 | Velocidades máxima y mínima del perfil [m/s] |
| `cascade` | `horizon` | 10 | Pasos del horizonte del MPC de velocidad |
| | `decimation` | 10 | Periodo del MPC de velocidad (10 × 2 ms = 20 ms) |
| | `eta` | 260.8 | Ganancia η calibrada |
| | `v_max_profile`, `v_min_profile` | 0.38, 0.20 | Velocidades máxima y mínima del perfil [m/s] |
| | `lookahead_straight`, `lookahead_curve` | 0.05, 0.025 | Anticipación en tramos abiertos y en curvas cerradas [m] |

La trayectoria se define en el bloque `track`: `scale` cambia el tamaño del ocho (en metros) y
`num_points` el número de puntos.

### 7.2 Pesos de los controladores

Los pesos $Q$ y $R$ también se configuran en el bloque `params`:

| Controlador | Claves | Valores por defecto |
|---|---|---|
| `lqr` (LQR puro) | `Q`, `R` | `Q: [12, 35, 15, 1]`, `R: [12, 9]` |
| `mpc` (MPC puro) | `weights: {Q_pos, Q_yaw, Q_v, R_steer, R_accel, R_dsteer, R_daccel}` | 4.5, 2.0, 6.0, 1.0, 0.05, 8.0, 6.0 |
| `cascade`, dirección (LQI) | `Q_lat`, `Q_yaw`, `Qi`, `R` | 200, 20, 40, 1 |
| `cascade`, velocidad (MPC) | `q_v`, `r_u` | 10, 0.1 |

Como regla general, aumentar un peso de $Q$ penaliza más ese error y aumentar un peso de $R$
produce acciones de control más suaves. El cuaderno 02 muestra un ejemplo.

### 7.3 Gemelo digital: ruido e incertidumbre

El bloque `uncertainty` de un archivo de configuración acerca la simulación al vehículo real.
Con `enabled: false` (valor por defecto) la simulación es ideal; con `enabled: true` se activan:

| Efecto | Claves | Qué representa |
|---|---|---|
| Estimación del estado | `estimator: odometry` | El controlador no ve la posición real, sino la que estima integrando el giroscopio y el encoder AS5600 |
| Encoder | `encoder.bits`, `encoder.speed_window` | Resolución de 12 bits y derivación de la velocidad |
| Giroscopio | `gyro.noise_density_dps`, `gyro.bandwidth_hz`, `gyro.bias_std_dps` | Ruido y sesgo de la IMU |
| Servo SG90 | `servo.update_rate_hz`, `servo.deadband_deg`, `servo.max_speed_dps` | Refresco PWM de 50 Hz, banda muerta y velocidad máxima |
| Motores | `motor.noise_rel`, `motor.delay_steps` | Ruido y retardo del torque |
| Planta | `plant.mass_std`, `plant.friction_std`, `plant.motor_gain_std`, `plant.lateral_force_std` | Variación de masa, fricción y ganancia; fuerza lateral aleatoria |

Los valores por defecto provienen de hojas de datos o son estimaciones (ver
[ARQUITECTURA.md, sección 5](ARQUITECTURA.md#5-modelo-de-incertidumbre-gemelo-digital)); deben
reemplazarse por mediciones del vehículo real cuando estén disponibles. La semilla `sim.seed`
define la realización del ruido: con la misma semilla el resultado se repite exactamente, y con
otra se obtiene una realización distinta. El cuaderno 05 analiza el efecto de cada fuente.

Con el gemelo activo, `timeseries.csv` incluye también el estado estimado (`x_est`, `y_est`,
`yaw_est`, `v_est`) y los comandos realmente aplicados (`delta_applied`, `torque_applied`), y
`summary.json` indica si el vehículo se salió de la pista (`lost_track_at_s`) o si la simulación
divergió (`unstable_at_s`).

### 7.4 Después de modificar

Ejecute `python -m pytest`. Si alguna prueba falla después de un cambio, el mensaje indica cuál y
por qué; las pruebas de lazo cerrado verifican, por ejemplo, que el error lateral se mantenga
acotado y que los actuadores respeten sus límites.

## 8. Pruebas automáticas

La carpeta `tests/` contiene 51 pruebas que verifican:

- los filtros y las utilidades geométricas (longitud de arco, curvatura, error lateral, conteo de vueltas);
- la estabilidad de las ganancias LQR y LQI y el signo correcto de la dirección;
- que la ganancia del LQR coincide con la ecuación (16) del documento técnico;
- que el MPC de velocidad en forma cerrada coincide con la solución numérica;
- simulaciones cortas de los tres controladores en lazo cerrado;
- que la calibración reproduce $\eta \approx 260.8$;
- que todos los archivos de configuración son válidos y que los nominales reproducen exactamente los programas;
- los modelos de sensores, actuadores y planta, y que el ruido se repite con la misma semilla.

Se ejecutan con `python -m pytest` (agregue `-v` para ver cada prueba). Los cuadernos se ejecutan
de principio a fin con `python -m pytest --nbmake notebooks/`. En GitHub ambos se ejecutan
automáticamente con cada cambio subido al repositorio, en Windows y Ubuntu; el resultado se ve en la
pestaña **Actions** y en el indicador *CI* del README.

## 9. Solución de problemas

| Problema | Causa probable | Solución |
|---|---|---|
| `python` no se reconoce como comando | Python no está en el PATH | Reinstale Python marcando "Add python.exe to PATH", o use `py` en lugar de `python` |
| PowerShell no permite ejecutar `activate` | Política de ejecución de scripts de Windows | Ejecute una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelva a activar |
| `ModuleNotFoundError: No module named 'mujoco'` (u otra biblioteca) | El entorno virtual no está activo o faltan dependencias | Active el entorno (sección 3.3) y ejecute `pip install -r requirements.txt` |
| La ventana del visor no abre o se cierra con un error de OpenGL | Controlador de video desactualizado o sesión remota sin gráficos | Actualice el controlador de video o use `--headless` |
| Error al grabar GIF en un Linux sin pantalla | No hay contexto gráfico | Ejecute antes `export MUJOCO_GL=osmesa` (o `egl`) |
| Aparece un recuadro de texto sobre "Ipopt" al iniciar el MPC | Mensaje informativo del optimizador | Es normal; no indica un error |
| "No full lap completed - no worst-lap figure" | La simulación se cerró antes de completar una vuelta | Deje correr la simulación más tiempo (sección 5.1) |
| El MPC puro va más lento que el tiempo real | El optimizador no alcanza el ritmo en ese equipo | Es esperable en equipos modestos; use `--headless` para obtener los resultados |
| `KeyError: unknown key ...` al ejecutar un archivo de configuración | Una clave está mal escrita | El mensaje muestra la lista de claves válidas; corrija el nombre |
| "simulation became unstable at t = ... s - stopped" | La simulación divergió (por ejemplo, el LQR puro con el gemelo digital) | Es un resultado del experimento, no un error del programa; queda registrado en `summary.json` |
| `jupyter` no se reconoce como comando | Dependencias instaladas antes de esta versión | Ejecute de nuevo `pip install -r requirements.txt` |
| Los valores de RMS difieren ligeramente de los del documento | Versión de MuJoCo o duración de la corrida distintas | Las diferencias de pocas centésimas de centímetro son normales |

Si el problema persiste, abra un *issue* en la pestaña **Issues** del repositorio con el comando
ejecutado y el mensaje de error completo.

## 10. Referencia rápida de comandos

| Tarea | Comando |
|---|---|
| Activar el entorno (Windows) | `.venv\Scripts\activate` |
| Activar el entorno (Linux/macOS) | `source .venv/bin/activate` |
| LQR puro | `python src/simulations/lqr_tracking/lqr_tracking.py` |
| MPC puro | `python src/simulations/mpc_tracking/mpc_tracking.py` |
| Cascada MPC + LQR | `python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py` |
| Sin visor, 60 s | agregar `--headless` |
| Grabar GIF | agregar `--gif results/nombre.gif --time 40` |
| Comparar controladores | `python src/simulations/compare_controllers.py --time 120` |
| Calibrar η | `python src/simulations/calibrate_eta/calibrate_eta.py` |
| Experimento desde archivo de texto | `python run.py configs/cascade.yaml --headless` |
| Gemelo digital | `python run.py configs/cascade_digital_twin.yaml --headless` |
| Cuadernos | `jupyter lab notebooks/` |
| Pruebas | `python -m pytest` |
| Ejecutar todos los cuadernos | `python -m pytest --nbmake notebooks/` |
| Actualizar el proyecto | `git pull` |
