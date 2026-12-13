# Arquitectura del software y modelo del gemelo digital

[Volver al README](../README_es.md) · [Manual de usuario](MANUAL_USUARIO.md) · [Cuadernos](../notebooks/README.md)

Este documento explica cómo está organizado el código, cómo se consume el modelo físico, cómo
fluyen los datos en cada paso de simulación, qué representa el modelo de incertidumbre y cómo
usar el proyecto desde archivos de texto o desde Python.

## Contenido

1. [Visión general](#1-visión-general)
2. [Mapa de módulos](#2-mapa-de-módulos)
3. [Cómo se consume el modelo físico](#3-cómo-se-consume-el-modelo-físico)
4. [Un paso de simulación](#4-un-paso-de-simulación)
5. [Modelo de incertidumbre (gemelo digital)](#5-modelo-de-incertidumbre-gemelo-digital)
6. [Archivos de configuración](#6-archivos-de-configuración)
7. [Interfaz de Python](#7-interfaz-de-python)
8. [Formatos de salida](#8-formatos-de-salida)
9. [Cómo agregar un controlador](#9-cómo-agregar-un-controlador)
10. [Pruebas](#10-pruebas)

---

## 1. Visión general

El proyecto se puede usar de tres maneras, que comparten el mismo núcleo:

```mermaid
flowchart LR
    subgraph Entrada
      Y[configs/*.yaml<br/>archivo de texto]
      N[notebooks/*.ipynb<br/>cuadernos]
      S[src/simulations/*<br/>scripts]
    end
    Y --> R[run.py]
    R --> API
    N --> API[src/api.py<br/>load_config · simulate · summarize]
    API --> RUN[SimulationRunner]
    S --> RUN
    RUN --> M[(MuJoCo<br/>models/ackermann_car.xml)]
    RUN --> O[results/<br/>timeseries.csv · summary.json · config.yaml]
```

- **Archivos de texto** (`configs/*.yaml` + `run.py`): definen un experimento completo sin tocar
  el código y producen resultados en texto.
- **Funciones de Python** (`src/api.py`): las usan los cuadernos y cualquier script propio.
- **Scripts originales** (`src/simulations/<controlador>/`): ejecutan cada controlador con sus
  valores por defecto y el visor 3D.

## 2. Mapa de módulos

La plataforma web (`app/`) es una capa más sobre `src/api.py`; su arquitectura se describe en
[PLATAFORMA_WEB.md](PLATAFORMA_WEB.md).

```
src/
├── api.py                         interfaz de alto nivel (sección 7)
├── components/                    piezas reutilizables, sin dependencias entre controladores
│   ├── vehicle/
│   │   ├── mujoco_car.py          única puerta de acceso al modelo MuJoCo (sección 3)
│   │   └── kinematic_model.py     modelo de bicicleta simbólico (CasADi) para el MPC
│   ├── course/
│   │   ├── figure_eight.py        lemniscata (el ocho)
│   │   ├── tracks.py              build_track(...): ocho, circunferencia y óvalo con ondas
│   │   └── path_tools.py          longitud de arco, punto más cercano, curvatura, perfil de
│   │                              velocidad, error lateral, conteo de vueltas
│   ├── controllers/
│   │   ├── lqr_mimo.py            LQR puro de 4 estados
│   │   ├── mpc_nonlinear.py       MPC no lineal (CasADi + IPOPT)
│   │   ├── lqi_steering.py        lazo lateral de la cascada (LQI con programación de ganancias)
│   │   └── mpc_speed.py           lazo longitudinal de la cascada (MPC lineal en forma cerrada)
│   ├── uncertainty/               gemelo digital (sección 5)
│   │   ├── sensors.py             encoder AS5600 y giroscopio
│   │   ├── estimators.py          estimador ideal y odometría
│   │   ├── actuators.py           servo SG90 y motores
│   │   └── plant.py               variación de parámetros y perturbaciones
│   ├── filters.py                 filtro paso bajo y limitador de tasa de cambio
│   ├── simulation_runner.py       ciclo de simulación común (sección 4)
│   └── visualization/             grabación de GIF y gráficas
└── simulations/
    ├── lqr_tracking/              agente del LQR puro: DEFAULT_PARAMS, DEFAULT_TRACK, make_runner()
    ├── mpc_tracking/              agente del MPC puro
    ├── cascade_mpc_lqr/           agente de la cascada
    ├── calibrate_eta/             identificación de η
    └── compare_controllers.py     figura y tabla comparativas
```

Cada módulo de `src/simulations/<controlador>/` define un **agente**: una clase que recibe el
estado del vehículo y devuelve los comandos. El agente usa los controladores de
`components/controllers/` y las utilidades de `components/course/`, pero nunca accede a MuJoCo
directamente.

## 3. Cómo se consume el modelo físico

El archivo [`models/ackermann_car.xml`](../models/ackermann_car.xml) se carga con
`mujoco.MjModel.from_xml_path(MODEL_PATH)`. El código solo accede a él a través de
[`mujoco_car.py`](../src/components/vehicle/mujoco_car.py), que fija la correspondencia entre
el XML y las variables del controlador:

| Elemento del XML | Acceso en el código | Uso |
|---|---|---|
| `freejoint root` del cuerpo `chassis` | `data.qpos[0:7]`, `data.qvel[0:2]` | Pose y velocidad del chasis; `rear_axle_pose()` las traslada al eje trasero ($L_r$ = 0.035 m) |
| `position servo_l`, `servo_r` | `data.ctrl[0]`, `data.ctrl[1]` | Ángulo de dirección (±0.52 rad) |
| `motor motor_l`, `motor_r` | `data.ctrl[2]`, `data.ctrl[3]` | Torque de tracción (±0.098 N m) |
| `gyro imu_gyro` | `data.sensordata[3:6]` (`gyro_z()` lee el índice 5) | Tasa de giro para la odometría |
| `jointpos encoder_as5600` | `data.sensordata[6]` (`encoder_angle()`) | Ángulo de la rueda trasera izquierda |
| `accelerometer imu_accel` | `data.sensordata[0:3]` | Disponible; no se usa todavía |
| `option timestep` | `model.opt.timestep` (2 ms) | Paso de la simulación física |

Si se modifica el XML (por ejemplo, otra posición del eje o un sensor nuevo), basta con
actualizar las constantes de `mujoco_car.py`.

## 4. Un paso de simulación

`SimulationRunner._control_step()` se ejecuta cada 2 ms:

```mermaid
sequenceDiagram
    participant M as MuJoCo
    participant R as SimulationRunner
    participant U as Uncertainty (opcional)
    participant A as Agente (controlador)
    R->>M: rear_axle_pose(data): estado real (x, y, ψ, v)
    R->>R: punto más cercano, error lateral, conteo de vueltas (métrica con el estado REAL)
    alt gemelo digital activo
        R->>U: measure(data)
        U-->>R: estado estimado (sensores / odometría)
    end
    R->>A: step(obs): estado (real o estimado), índice, paso, tiempo
    A-->>R: comandos (δ, τ)
    alt gemelo digital activo
        R->>U: actuate(δ, τ): servo SG90 y motor
        R->>U: disturb(data, ψ): fuerza lateral
    end
    R->>M: apply_controls(data, δ, τ) y mj_step
```

Puntos clave:

- **La métrica siempre usa el estado real**, aunque el controlador vea el estimado; así se mide lo
  que haría el vehículo, no lo que cree el controlador.
- Sin gemelo digital, el ciclo es exactamente el nominal: se verificó que reproduce bit a bit
  los scripts originales `_Vm`, y las pruebas comprueban que las configuraciones nominales dan
  los mismos resultados que los scripts del repositorio.
- Si MuJoCo detecta divergencia numérica, la simulación se detiene y se reporta el instante
  (`unstable_at_s`).

## 5. Modelo de incertidumbre (gemelo digital)

El objetivo es que el modelo digital se comporte como el vehículo real, que mide con un encoder
AS5600 y una IMU y actúa con un servo SG90 y dos motores DC. Cada fuente se activa desde el bloque
`uncertainty` de la configuración (sección 6). Con `enabled: false` (valor por defecto) no hay
ningún efecto.

### 5.1 Sensores

**Encoder AS5600** (rueda trasera izquierda). Resolución de 12 bits: el ángulo se cuantiza con
paso $\Delta\theta = 2\pi/4096$. La velocidad lineal de la rueda se obtiene por diferencias sobre
una ventana de $n$ pasos:

$$
v_{\mathrm{rueda},k} = r\,\frac{\theta_k - \theta_{k-n}}{n\,\Delta t},\qquad r = 0.015\ \text{m}
$$

con resolución $r\,\Delta\theta/(n\,\Delta t) \approx 0.0023$ m/s para $n = 5$.

**Giroscopio** (eje z de la IMU). Lectura = tasa real + sesgo constante por corrida + ruido blanco:

$$
\omega_m = \omega + b + w,\qquad w \sim \mathcal{N}(0,\sigma^2),\quad \sigma = N_d\sqrt{B},\qquad b \sim \mathcal{N}(0,\sigma_b^2)
$$

donde $N_d$ es la densidad espectral de ruido y $B$ el ancho de banda del filtro digital.

### 5.2 Estimación del estado

- `ideal`: estado real, opcionalmente con ruido gaussiano en cada componente.
- `odometry`: navegación a estima con los sensores del vehículo real. Como el encoder está en la
  rueda izquierda, a una distancia $h = 0.0375$ m del eje de simetría:

$$
\hat v = v_{\mathrm{rueda}} + \omega_m h,\qquad
\hat\psi_{k+1} = \hat\psi_k + \omega_m\Delta t,\qquad
\hat x_{k+1} = \hat x_k + \hat v\cos\hat\psi\,\Delta t,\qquad
\hat y_{k+1} = \hat y_k + \hat v\sin\hat\psi\,\Delta t
$$

  Sin una referencia absoluta, el sesgo del giroscopio y el deslizamiento de las llantas producen
  una deriva que crece con el tiempo (cuaderno 05).

### 5.3 Actuadores

**Servo SG90.** La señal PWM se refresca cada $1/f_{\mathrm{PWM}}$ (20 ms a 50 Hz): entre
refrescos se mantiene el último comando. Los cambios menores que la banda muerta se ignoran, y el
ángulo enviado al servo de MuJoCo no puede variar más rápido que la velocidad nominal
(0.1 s/60°, es decir, 600 °/s).

**Motores.** Ruido multiplicativo $\tau_m = \tau\,(1 + \epsilon)$, $\epsilon \sim \mathcal{N}(0,\sigma_\tau^2)$,
y un retardo opcional de $d$ pasos.

### 5.4 Planta

Al inicio de cada corrida se sortean factores $f = 1 + \mathcal{N}(0,\sigma^2)$ que multiplican la
masa del chasis, la fricción de las llantas y la ganancia de los motores (esta última modifica el
$\eta$ efectivo). Durante la corrida actúa una fuerza lateral $F_k$ en el marco del vehículo, con
un proceso de Gauss-Markov de primer orden:

$$
F_{k+1} = a\,F_k + \sigma_F\sqrt{1 - a^2}\;\xi_k,\qquad a = e^{-\Delta t/\tau_F},\quad \xi_k \sim \mathcal{N}(0,1)
$$

### 5.5 Valores por defecto y su origen

| Parámetro | Valor | Origen |
|---|---|---|
| Resolución del AS5600 | 12 bits (4096 cuentas por vuelta) | Hoja de datos del AS5600 (ams) |
| Densidad de ruido del giroscopio | 0.005 °/s/√Hz | Hoja de datos del MPU-6050 (InvenSense)\* |
| Ruido RMS del giroscopio | 0.05 °/s con filtro de 100 Hz | Hoja de datos del MPU-6050\* |
| Sesgo residual del giroscopio | 0.05 °/s | Estimado (tras calibración estática) |
| Velocidad del servo | 0.1 s / 60° | Hoja de datos del SG90 (TowerPro) |
| Refresco PWM del servo | 50 Hz | Estándar de servos analógicos |
| Banda muerta del servo | 1° | Estimado a partir de la banda muerta de 10 µs |
| Ruido del motor | 2 % | Estimado |
| Variación de masa, fricción y ganancia | 5 %, 10 %, 5 % | Estimado |
| Fuerza lateral | 0.01 N, τ = 1 s | Estimado |

\* Se asume una IMU MPU-6050; si el vehículo usa otra, deben tomarse los valores de su hoja de
datos. Los valores estimados deben sustituirse por mediciones del vehículo real; el cuaderno 05,
sección 7, describe cómo medir cada uno.

## 6. Archivos de configuración

Un archivo YAML describe un experimento. Solo hace falta escribir las claves que cambian; las
demás toman su valor por defecto, y una clave inexistente produce un error con la lista de claves
válidas.

```yaml
controller: cascade      # lqr | mpc | cascade
sim:     {...}           # duración y semilla
track:   {...}           # pista
params:  {...}           # parámetros del controlador (dependen del controlador)
uncertainty: {...}       # gemelo digital
```

### 6.1 Bloques comunes

| Clave | Tipo | Defecto | Descripción |
|---|---|---|---|
| `controller` | texto | `cascade` | Controlador a simular |
| `sim.time` | número | 60 | Tiempo simulado [s] |
| `sim.seed` | entero | 0 | Semilla de los generadores aleatorios |
| `track.shape` | texto | `figure_eight` | Pista: `figure_eight` (ocho), `circle` (circunferencia) o `wavy_oval` (óvalo con ondas) |
| `track.num_points` | entero | según controlador | Puntos de la pista (mínimo 50) |
| `track.scale` | número | según controlador | Ocho: semieje mayor [m] |
| `track.radius` | número | 0.8 | Circunferencia: radio [m] |
| `track.semi_axis_x`, `track.semi_axis_y` | número | 1.4, 0.9 | Óvalo con ondas: semiejes del óvalo [m] |
| `track.waves` | entero | 8 | Óvalo con ondas: número de ondas en todo el recorrido |
| `track.amplitude` | número | 0.05 | Óvalo con ondas: amplitud de cada onda [m] |
| `track.reverse` | sí/no | según controlador | Invertir el sentido de recorrido |
| `track.mirror_y` | sí/no | según controlador | Reflejar respecto al eje x |
| `track.start_at_max_x` | sí/no | según controlador | Arrancar en el punto más a la derecha |

### 6.2 Bloque `params`

Las claves y sus valores por defecto están en el diccionario `DEFAULT_PARAMS` de cada módulo, con
un comentario por clave:

| Controlador | Archivo | Claves principales |
|---|---|---|
| `lqr` | [`lqr_tracking.py`](../src/simulations/lqr_tracking/lqr_tracking.py) | `dt_control`, `eta`, `v_target`, `max_torque`, `max_steer_deg`, `lookahead`, `heading_lookahead`, `steer_lpf`, `Q`, `R` |
| `mpc` | [`mpc_tracking.py`](../src/simulations/mpc_tracking/mpc_tracking.py) | `eta`, `u_min`, `u_max`, `v_safety_limit`, `decimation`, `horizon`, `v_floor_preview`, `v_max_profile`, `v_min_profile`, `curvature_factor`, `v_max_state`, `steer_lpf`, `steer_slew_deg`, `torque_lpf`, `weights.{Q_pos, Q_yaw, Q_v, R_steer, R_accel, R_dsteer, R_daccel}` |
| `cascade` | [`cascade_mpc_lqr.py`](../src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py) | `eta`, `decimation`, `horizon`, `q_v`, `r_u`, `u_min`, `u_max`, `max_torque`, `mu_s`, `torque_lpf`, `v_max_profile`, `v_min_profile`, `curvature_factor`, `Q_lat`, `Q_yaw`, `Qi`, `R`, `max_slew_deg`, `lpf_alpha`, `max_slew_deg_curve`, `lpf_alpha_curve`, `lookahead_straight`, `lookahead_curve`, `curvature_ref_lookahead`, `heading_lookahead_factor` |

La función `default_config(controlador)` devuelve la configuración completa con todos los valores
por defecto, útil como plantilla.

### 6.3 Bloque `uncertainty`

| Clave | Defecto | Descripción |
|---|---|---|
| `enabled` | `false` | Activa el gemelo digital |
| `estimator` | `ideal` | `ideal` u `odometry` |
| `ideal.pos_std`, `ideal.yaw_std_deg`, `ideal.v_std` | 0 | Ruido gaussiano del estimador ideal [m], [°], [m/s] |
| `encoder.bits` | 12 | Resolución del encoder |
| `encoder.noise_deg` | 0 | Ruido adicional del ángulo [°] |
| `encoder.speed_window` | 5 | Pasos para derivar la velocidad |
| `gyro.noise_density_dps` | 0.005 | Densidad espectral de ruido [°/s/√Hz] |
| `gyro.bandwidth_hz` | 100 | Ancho de banda del filtro digital [Hz] |
| `gyro.bias_std_dps` | 0.05 | Desviación del sesgo residual [°/s] |
| `servo.enabled` | `true` | Usar el modelo del servo (si es `false`, el servo es ideal) |
| `servo.update_rate_hz` | 50 | Refresco del PWM [Hz] (0 = cada paso) |
| `servo.deadband_deg` | 1.0 | Banda muerta [°] |
| `servo.max_speed_dps` | 600 | Velocidad máxima [°/s] |
| `servo.noise_deg` | 0 | Ruido del ángulo [°] |
| `motor.noise_rel` | 0 | Ruido multiplicativo del torque |
| `motor.delay_steps` | 0 | Retardo [pasos] |
| `plant.mass_std`, `plant.friction_std`, `plant.motor_gain_std` | 0 | Variación relativa de masa, fricción y ganancia del motor |
| `plant.lateral_force_std` | 0 | Fuerza lateral [N] |
| `plant.force_tau` | 1.0 | Constante de tiempo de la fuerza [s] |

### 6.4 Archivos incluidos

| Archivo | Escenario |
|---|---|
| `lqr.yaml`, `mpc.yaml`, `cascade.yaml` | Nominal, idéntico a los scripts originales |
| `lqr_digital_twin.yaml`, `mpc_digital_twin.yaml`, `cascade_digital_twin.yaml` | Gemelo completo: odometría, servo SG90, motor, planta y perturbación |
| `cascade_sensors.yaml` | Cascada con odometría y actuadores ideales |
| `cascade_circle.yaml`, `cascade_wavy_oval.yaml` | Cascada en la circunferencia y en el óvalo con ondas |
| `lqr_digital_twin_tuned.yaml` | LQR puro en el gemelo digital con el ajuste que lo estabiliza (torque máximo 0.01 N·m, velocidad 0.45 m/s) |

### 6.5 Parámetros principales y su efecto

Valores por defecto de los parámetros que más se ajustan (bloque `params`):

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

Pesos de los controladores:

| Controlador | Claves | Valores por defecto |
|---|---|---|
| `lqr` | `Q`, `R` | `Q: [12, 35, 15, 1]`, `R: [12, 9]` |
| `mpc` | `weights: {Q_pos, Q_yaw, Q_v, R_steer, R_accel, R_dsteer, R_daccel}` | 4.5, 2.0, 6.0, 1.0, 0.05, 8.0, 6.0 |
| `cascade`, dirección (LQI) | `Q_lat`, `Q_yaw`, `Qi`, `R` | 200, 20, 40, 1 |
| `cascade`, velocidad (MPC) | `q_v`, `r_u` | 10, 0.1 |

Aumentar un peso de $Q$ penaliza más ese error; aumentar un peso de $R$ produce acciones de
control más suaves. La pista se ajusta en el bloque `track` (`scale`: tamaño del ocho en metros;
`num_points`: número de puntos).

### 6.5.1 Rangos permitidos en la plataforma web

La plataforma web y su API solo aceptan valores dentro de un rango, definido en
[`app/limits.py`](../app/limits.py). Para los parámetros del formulario, el mínimo se obtuvo por
simulación: se bajó cada parámetro, uno a la vez y con los demás en su valor por defecto, en el ocho
y en el escenario ideal durante 30 s; el mínimo es el menor valor desde el cual todos los valores
probados hasta el de defecto cumplen que el vehículo no se sale del camino, la simulación es estable,
el error lateral máximo es de 10 cm o menos y la velocidad media es de al menos 0.05 m/s. Además,
cada mínimo se repitió con perturbaciones de una parte en diez millones en los parámetros, que imitan
las diferencias de redondeo entre Linux y Windows o entre versiones de numpy y scipy: solo se
aceptó si todas las repeticiones cumplen y el error máximo queda por debajo de unos 8 cm, para dejar
margen. Cerca de los mínimos el LQR es muy sensible (con η = 0.8 una perturbación así lo vuelve
inestable, y por debajo de 0.005 N·m satura el torque casi todo el tiempo), por eso sus mínimos son
algo mayores que el primer valor que funciona en un solo computador. La prueba
`tests/test_limits.py` repite esa simulación en cada mínimo. Los demás parámetros tienen límites
físicos o matemáticos. `run.py` y `src/api.py` no aplican estos rangos, para permitir explorar
fuera de ellos.

| Controlador | Parámetro | Valores permitidos |
|---|---|---|
| LQR | `v_target` | ≥ 0.1 |
| LQR | `eta` | ≥ 1 |
| LQR | `max_torque` | entre 0.005 y 0.098 |
| LQR | `lookahead` | ≥ 0.045 |
| LQR | `Q` | ≥ [0, 0.7, 0, 0] |
| LQR | `R` | ≥ [0.25, 0.2] |
| MPC | `horizon` | entre 6 y 40 |
| MPC | `eta` | ≥ 2.5 |
| MPC | `v_max_profile` | ≥ 0.1 |
| MPC | `v_min_profile` | ≥ 0.05 |
| MPC | `weights.Q_pos` | ≥ 0 |
| MPC | `weights.Q_yaw` | ≥ 0.5 |
| MPC | `weights.Q_v` | ≥ 0 |
| MPC | `weights.R_steer` | ≥ 0 |
| MPC | `weights.R_accel` | ≥ 0 |
| MPC | `weights.R_dsteer` | ≥ 0 |
| MPC | `weights.R_daccel` | ≥ 0 |
| Cascada | `horizon` | entre 1 y 100 |
| Cascada | `eta` | ≥ 6 |
| Cascada | `q_v` | ≥ 0.2 |
| Cascada | `r_u` | ≥ 0 |
| Cascada | `v_max_profile` | ≥ 0.1 |
| Cascada | `v_min_profile` | ≥ 0.05 |
| Cascada | `Q_lat` | ≥ 0 |
| Cascada | `Q_yaw` | ≥ 0 |
| Cascada | `Qi` | ≥ 0 |
| Cascada | `R` | ≥ 0.02 |
| Cascada | `lookahead_straight` | ≥ 0.0025 |
| Cascada | `lookahead_curve` | ≥ 0 |

### 6.6 Opciones de la línea de comandos

Los tres programas de `src/simulations/` y `run.py` aceptan:

| Opción | Efecto |
|---|---|
| `--headless` | Ejecuta sin visor, más rápido que el tiempo real (60 s por defecto en los programas) |
| `--time T` | Simula `T` segundos y termina |
| `--gif ARCHIVO` | Graba un GIF con la cámara de seguimiento y el mapa en planta (1 s de GIF = 2 s simulados) |
| `--no-plot` | No muestra la gráfica de la peor vuelta (igual se guarda en `results/`) |
| `--quiet` | Reduce los mensajes de la terminal |
| `--seed S` | Solo `run.py`: reemplaza la semilla del ruido (`sim.seed`) |
| `--out CARPETA` | Solo `run.py`: carpeta de resultados (por defecto, `results/<nombre del archivo>/`) |

Otros programas:

| Programa | Qué hace |
|---|---|
| `python src/simulations/compare_controllers.py --time 120` | Ejecuta los tres controladores con la misma métrica y guarda en `doc/figures/` la figura comparativa, las peores vueltas y `results.json` |
| `python src/simulations/calibrate_eta/calibrate_eta.py` | Identifica la ganancia $\eta$ (torque → aceleración); resultado ≈ 261 |

## 7. Interfaz de Python

Todas las funciones están en [`src/api.py`](../src/api.py).

| Función | Entrada | Salida |
|---|---|---|
| `default_config(controlador)` | `"lqr"`, `"mpc"` o `"cascade"` | Diccionario con la configuración completa por defecto |
| `load_config(fuente, overrides=None)` | Ruta a un YAML o diccionario; cambios anidados opcionales | Configuración completa y validada |
| `build_runner(cfg)` | Configuración completa | `SimulationRunner` listo para `run()` (con o sin visor) |
| `simulate(fuente, time=None, seed=None, overrides=None, **kw)` | Ruta o diccionario | Diccionario de resultados: series de tiempo (sección 8), `lap_rms`, `worst_lap`, `plant_factors`, `unstable_time`, `config` |
| `summarize(res)` | Resultados | Métricas escalares (sección 8) |
| `monte_carlo(fuente, seeds, time=None)` | Ruta o diccionario y lista de semillas | Lista de resúmenes, uno por semilla |
| `save_results(res, carpeta)` | Resultados y carpeta | Escribe `timeseries.csv`, `summary.json` y `config.yaml` |
| `load_timeseries(ruta)` | Ruta a un `timeseries.csv` | Diccionario de arreglos por columna |

Ejemplo:

```python
from src.api import simulate, summarize, monte_carlo

res = simulate("configs/cascade.yaml", time=40)
print(summarize(res)["rms_cm"])

# cambiar un parámetro sin editar el archivo
res2 = simulate("configs/cascade.yaml", overrides={"params": {"Qi": 80.0}})

# robustez con cinco realizaciones del ruido
tabla = monte_carlo("configs/cascade_digital_twin.yaml", seeds=range(5), time=40)
```

Para usar el proyecto desde cualquier carpeta, instálelo en modo editable con
`pip install -e .` (opcional).

## 8. Formatos de salida

**`timeseries.csv`**: una fila por paso de simulación (2 ms).

| Columna | Unidad | Descripción |
|---|---|---|
| `t` | s | Tiempo |
| `x`, `y`, `yaw`, `v` | m, m, rad, m/s | Estado real en el eje trasero |
| `x_est`, `y_est`, `yaw_est`, `v_est` | m, m, rad, m/s | Estado que ve el controlador (igual al real sin gemelo) |
| `delta`, `torque` | rad, N m | Comandos calculados por el controlador |
| `delta_applied`, `torque_applied` | rad, N m | Comandos después de los modelos de servo y motor |
| `e_lat` | m | Error lateral con signo respecto al punto más cercano (estado real) |

**`summary.json`**:

| Campo | Descripción |
|---|---|
| `laps` | Vueltas completas |
| `mean_lap_rms_cm`, `worst_lap_rms_cm`, `lap_rms_cm` | RMS del error lateral por vuelta [cm] |
| `rms_cm`, `max_abs_error_cm` | RMS y máximo del error en toda la corrida, sin los primeros 2 s [cm] |
| `mean_speed` | Velocidad media [m/s] |
| `final_estimation_error_cm` | Error entre la posición estimada y la real al final [cm] |
| `lost_track_at_s` | Primer instante con error lateral mayor que 30 cm (o `null`) |
| `unstable_at_s` | Instante de divergencia numérica (o `null`) |
| `plant_factors` | Factores sorteados de masa, fricción y ganancia del motor |

**`config.yaml`**: configuración completa usada; permite repetir el experimento exactamente.

## 9. Cómo agregar un controlador

1. Crear `src/simulations/<nombre>/<nombre>.py` con:
   - `DEFAULT_TRACK` y `DEFAULT_PARAMS` (diccionarios con comentarios),
   - una clase agente con `reset()` y `step(obs) -> (delta, torque)`, donde `obs` contiene
     `x`, `y`, `yaw`, `v`, `idx`, `step` y `t`,
   - `make_runner(params=None, track=None, uncertainty=None)`, igual que en los existentes.
2. Registrar el módulo en el diccionario `CONTROLLERS` de `src/api.py`.
3. Crear `configs/<nombre>.yaml` y, si aplica, `configs/<nombre>_digital_twin.yaml`.
4. Agregar una prueba en `tests/` (por ejemplo, una simulación corta que no diverja).

El controlador nuevo queda disponible automáticamente para `run.py`, `simulate()`, los cuadernos
y el modelo de incertidumbre.

## 10. Pruebas

| Comando | Qué verifica |
|---|---|
| `python -m pytest` | 154 pruebas unitarias y de integración (unos 2 minutos) |
| `python -m pytest --nbmake notebooks/` | Que los seis cuadernos se ejecutan de principio a fin |

Las pruebas verifican:

- los filtros y las utilidades geométricas (longitud de arco, curvatura, error lateral, conteo de vueltas);
- la estabilidad de las ganancias LQR y LQI y el signo correcto de la dirección;
- que la ganancia del LQR coincide con la ecuación (16) del documento técnico;
- que el MPC de velocidad en forma cerrada coincide con la solución numérica;
- simulaciones cortas de los tres controladores en lazo cerrado, y de la cascada en la circunferencia y en el óvalo con ondas;
- que las pistas son cerradas, que su curvatura es posible para el vehículo y que el ocho no cambió;
- que la calibración reproduce $\eta \approx 260.8$;
- que los archivos de configuración son válidos y que los nominales reproducen exactamente los programas;
- los modelos de sensores, actuadores y planta, y que el ruido se repite con la misma semilla;
- la plataforma web: validación de peticiones, rutas de la API, ejecución completa de un experimento, páginas, que la ayuda describe todos los parámetros del formulario, el video (y que el experimento se conserva si el video falla) y que el visor de MuJoCo solo se abre desde el mismo computador;
- que cada parámetro fuera de su rango se rechaza y que el vehículo funciona en el mínimo comprobado de cada parámetro del formulario.

Agregue `-v` para ver cada prueba. GitHub Actions corre ambos comandos en cada cambio subido al
repositorio, en Windows y Ubuntu; el resultado se ve en la pestaña **Actions** y en el indicador
*CI* del README. Conviene ejecutar `python -m pytest` después de modificar un parámetro por
defecto o un controlador.

## Referencias de hojas de datos

- ams AG, *AS5600 – 12-bit programmable contactless potentiometer*, hoja de datos.
- InvenSense, *MPU-6000 and MPU-6050 Product Specification*, rev. 3.4.
- TowerPro, *SG90 Micro Servo*, hoja de datos.
