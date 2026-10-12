# Manual de usuario

**Control en cascada MPC + LQR para vehículo autónomo**
Repositorio: <https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR>
Autor: Erik Danilo Chavaco Hurtado · Versión 1.0 · Octubre de 2026

[Volver al README](../README_es.md) · [Versión PDF](Manual_de_usuario.pdf)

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
├── src/
│   ├── components/                Componentes reutilizables
│   │   ├── controllers/           LQR, MPC no lineal, MPC de velocidad y LQI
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
├── results/                       Se crea al ejecutar: figuras de cada corrida
└── requirements.txt               Lista de dependencias
```

Para usar el proyecto basta con los programas de `src/simulations/`. Los archivos de
`src/components/` solo se modifican para cambiar el comportamiento de los controladores
(sección 7).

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

Los parámetros principales están al inicio de cada programa, bajo el comentario `# --- parameters`.
Basta con editar el valor, guardar el archivo y volver a ejecutar.

| Programa | Parámetro | Valor | Efecto |
|---|---|---|---|
| `lqr_tracking.py` | `V_TARGET` | 0.5 | Velocidad de referencia constante [m/s] |
| | `LOOKAHEAD` | 0.05 | Distancia de anticipación sobre la trayectoria [m] |
| | `MAX_STEER` | 20° | Límite del ángulo de dirección |
| | `ETA` | 8.0 | Ganancia η del modelo del LQR |
| `mpc_tracking.py` | `HORIZON` | 12 | Pasos del horizonte de predicción |
| | `DECIMATION` | 25 | Cada cuántos pasos de física se resuelve el MPC (25 × 2 ms = 50 ms) |
| | `ETA` | 115.6 | Ganancia η del modelo del MPC |
| | `U_MIN`, `U_MAX` | −0.020, 0.012 | Límites de torque [N·m] |
| | `V_MAX_PROFILE`, `V_MIN_PROFILE` | 0.45, 0.15 | Velocidades máxima y mínima del perfil [m/s] |
| `cascade_mpc_lqr.py` | `HORIZON` | 10 | Pasos del horizonte del MPC de velocidad |
| | `DECIMATION` | 10 | Periodo del MPC de velocidad (10 × 2 ms = 20 ms) |
| | `ETA` | 260.8 | Ganancia η calibrada |
| | `V_MAX_PROFILE`, `V_MIN_PROFILE` | 0.38, 0.20 | Velocidades máxima y mínima del perfil [m/s] |
| | `LOOKAHEAD_STRAIGHT`, `LOOKAHEAD_CURVE` | 0.05, 0.025 | Anticipación en tramos abiertos y en curvas cerradas [m] |

La trayectoria se define en la función `build_path()` de cada programa: `scale` cambia el tamaño
del ocho (en metros) y `num_points` el número de puntos.

### 7.2 Pesos de los controladores

Los pesos $Q$ y $R$ son argumentos de los controladores en `src/components/controllers/`:

| Archivo | Argumentos | Valores por defecto |
|---|---|---|
| `lqr_mimo.py` (LQR puro) | `Q`, `R` | `Q = (12, 35, 15, 1)`, `R = (12, 9)` |
| `mpc_nonlinear.py` (MPC puro) | `Q_pos`, `Q_yaw`, `Q_v`, `R_steer`, `R_accel`, `R_dsteer`, `R_daccel` | 4.5, 2.0, 6.0, 1.0, 0.05, 8.0, 6.0 |
| `lqi_steering.py` (cascada, dirección) | `Q_lat`, `Q_yaw`, `Qi`, `R` | 200, 20, 40, 1 |
| `mpc_speed.py` (cascada, velocidad) | `q_v`, `r_u` | 10, 0.1 |

Se recomienda cambiarlos al construir el controlador en el programa de simulación (por ejemplo,
`LQRController(..., Q=(20, 35, 15, 1))`) y no en el valor por defecto, para no alterar las pruebas
automáticas. Como regla general, aumentar un peso de $Q$ penaliza más ese error y aumentar un peso
de $R$ produce acciones de control más suaves.

### 7.3 Después de modificar

Ejecute `python -m pytest`. Si alguna prueba falla después de un cambio, el mensaje indica cuál y
por qué; las pruebas de lazo cerrado verifican, por ejemplo, que el error lateral se mantenga
acotado y que los actuadores respeten sus límites.

## 8. Pruebas automáticas

La carpeta `tests/` contiene 29 pruebas que verifican:

- los filtros y las utilidades geométricas (longitud de arco, curvatura, error lateral, conteo de vueltas);
- la estabilidad de las ganancias LQR y LQI y el signo correcto de la dirección;
- que la ganancia del LQR coincide con la ecuación (16) del documento técnico;
- que el MPC de velocidad en forma cerrada coincide con la solución numérica;
- simulaciones cortas de los tres controladores en lazo cerrado;
- que la calibración reproduce $\eta \approx 260.8$.

Se ejecutan con `python -m pytest` (agregue `-v` para ver cada prueba). En GitHub se ejecutan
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
| Pruebas | `python -m pytest` |
| Actualizar el proyecto | `git pull` |
