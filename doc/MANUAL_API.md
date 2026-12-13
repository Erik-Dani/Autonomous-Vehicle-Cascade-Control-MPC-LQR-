# Manual de la API

[Volver al README](../README_es.md) · [Plataforma web](PLATAFORMA_WEB.md) · [Manual de usuario](MANUAL_USUARIO.md) · [PDF](Manual_API.pdf)

Este manual explica, paso a paso, cómo lanzar simulaciones y obtener sus resultados por medio de
la API de la plataforma de experimentación. No se necesita experiencia previa con APIs: basta con
saber ejecutar un programa de Python o escribir un comando en la terminal.

## Contenido

1. [Qué es la API](#1-qué-es-la-api)
2. [Conceptos básicos](#2-conceptos-básicos)
3. [Antes de empezar](#3-antes-de-empezar)
4. [Primer experimento en cuatro pasos](#4-primer-experimento-en-cuatro-pasos)
5. [Qué se puede pedir](#5-qué-se-puede-pedir)
6. [Estados de un experimento](#6-estados-de-un-experimento)
7. [Qué se obtiene](#7-qué-se-obtiene)
8. [Referencia de las rutas](#8-referencia-de-las-rutas)
9. [Errores frecuentes](#9-errores-frecuentes)
10. [Ejemplos prácticos](#10-ejemplos-prácticos)
11. [Preguntas frecuentes](#11-preguntas-frecuentes)
12. [Resumen en una página](#12-resumen-en-una-página)

---

## 1. Qué es la API

La API es una forma de pedirle al servidor que haga una simulación **desde un programa**, sin usar
la página web. Funciona como la ventanilla de un laboratorio:

1. Se entrega una **solicitud** con lo que se quiere simular (controlador, tiempo, parámetros).
2. La ventanilla devuelve un **número de turno**: el identificador del experimento (`id`).
3. Con ese número se pregunta **cómo va** el experimento.
4. Cuando está listo, se **recogen los resultados**.

```
  Programa                           Servidor
     │  1. "simula esto"  ─────────►  pone el experimento en la fila
     │  ◄───────── id = 977ee3fd13c4
     │  2. "¿cómo va 977ee3fd13c4?" ►  "simulando, 40 %"
     │  3. "¿cómo va 977ee3fd13c4?" ►  "terminado" + resumen
     │  4. "dame los datos" ────────►  archivo CSV
```

La página web y la API usan el mismo servidor: un experimento lanzado desde un programa aparece
también en el historial de la página, y al revés.

## 2. Conceptos básicos

| Palabra | Significado |
|---|---|
| **Servidor** | El programa que recibe las solicitudes y ejecuta las simulaciones. En el propio equipo su dirección es `http://127.0.0.1:8000`. |
| **Ruta** | La parte de la dirección que indica qué se pide; por ejemplo, `/api/experiments`. |
| **Petición** | El mensaje que se envía al servidor. |
| **Respuesta** | El mensaje que el servidor devuelve. |
| **JSON** | El formato de texto de las peticiones y respuestas: pares `"nombre": valor` entre llaves, por ejemplo `{"controller": "lqr", "time": 30}`. |

Hay dos tipos de petición:

| Método | Para qué | Ejemplo |
|---|---|---|
| `GET` | **Consultar** algo (no cambia nada) | Ver el estado de un experimento |
| `POST` | **Crear** algo | Lanzar un experimento nuevo |
| `DELETE` | **Eliminar** algo | Borrar un experimento y sus archivos |

Cada respuesta trae un **código** que indica si todo salió bien:

| Código | Significado |
|---|---|
| `200` | Correcto |
| `202` | Aceptado: el experimento quedó en la fila |
| `403` | No permitido en este servidor (por ejemplo, eliminar cuando está desactivado) |
| `404` | No existe (identificador o archivo equivocado) |
| `409` | No se puede ahora: el experimento todavía está en cola o simulando |
| `422` | La petición tiene un dato no válido; el mensaje dice cuál |
| `503` | El servidor está lleno; hay que esperar a que terminen otros experimentos |

## 3. Antes de empezar

**1. Encender el servidor.** En una terminal, desde la carpeta del repositorio y con el entorno
virtual activo:

```bash
python -m app
```

La terminal debe quedar abierta mientras se usa la API. Si el servidor está publicado en otro
equipo, se usa su dirección en lugar de `http://127.0.0.1:8000`.

**2. Comprobar que responde.** Se abre en el navegador <http://127.0.0.1:8000/api/health>. Debe
aparecer:

```json
{"ok": true, "version": "0.1.0", "workers": 1, "active_experiments": 0,
 "max_queue": 20, "max_time_s": 120.0}
```

`max_time_s` es el tiempo simulado máximo que acepta el servidor y `max_queue`, cuántos
experimentos pueden estar en la fila a la vez.

## 4. Primer experimento en cuatro pasos

Se puede usar la API de tres maneras. Las tres hacen lo mismo; se elige la más cómoda.

### 4.1 Desde el navegador (sin programar)

1. Abrir <http://127.0.0.1:8000/docs>. Aparece la lista de rutas de la API. Esta página necesita
   conexión a internet, porque descarga su diseño de un servidor externo.
2. Abrir **POST /api/experiments**, pulsar **Try it out**, escribir la petición en el recuadro:

   ```json
   {"controller": "cascade", "time": 60, "label": "mi primer experimento"}
   ```

   y pulsar **Execute**. En la respuesta aparece el `id`.
3. Abrir **GET /api/experiments/{job_id}**, pulsar **Try it out**, pegar el `id` y pulsar
   **Execute** las veces que haga falta hasta que `state` sea `done`.
4. Abrir **GET /api/experiments/{job_id}/files/{name}**, pegar el `id`, escribir
   `timeseries.csv` en `name` y pulsar **Execute**. Aparece el enlace **Download file**.

### 4.2 Desde Python

Las peticiones se hacen con la librería `httpx`, que ya está en `requirements.txt` (con
`requests` el código es igual).

```python
import time
import httpx

URL = "http://127.0.0.1:8000"

# Paso 1: comprobar que el servidor responde
print(httpx.get(f"{URL}/api/health").json())

# Paso 2: lanzar el experimento
peticion = {"controller": "cascade", "time": 60, "label": "mi primer experimento"}
respuesta = httpx.post(f"{URL}/api/experiments", json=peticion)
experimento = respuesta.json()
id_exp = experimento["id"]
print("Experimento creado:", id_exp)

# Paso 3: esperar a que termine
while True:
    estado = httpx.get(f"{URL}/api/experiments/{id_exp}").json()
    print(estado["state"], estado["progress"])
    if estado["state"] in ("done", "error"):
        break
    time.sleep(2)

# Paso 4: ver el resumen y descargar los datos
print(estado["summary"])
csv = httpx.get(f"{URL}/api/experiments/{id_exp}/files/timeseries.csv")
with open("resultado.csv", "w", encoding="utf-8") as f:
    f.write(csv.text)
```

Salida (el `id` cambia en cada experimento):

```
Experimento creado: 977ee3fd13c4
running 0.0
running 0.39
running 0.78
done 1.0
{'controller': 'cascade', 'laps': 1, 'mean_lap_rms_cm': 1.3487..., 'rms_cm': 1.4161..., ...}
```

### 4.3 Desde la terminal

**Windows (PowerShell):**

```powershell
# Paso 2: lanzar
$peticion = @{ controller = "cascade"; time = 60; label = "mi primer experimento" } | ConvertTo-Json -Depth 5
$exp = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/experiments" -ContentType "application/json" -Body $peticion
$exp.id

# Paso 3: consultar (repetir hasta que state sea done)
Invoke-RestMethod "http://127.0.0.1:8000/api/experiments/$($exp.id)"

# Paso 4: descargar
Invoke-WebRequest "http://127.0.0.1:8000/api/experiments/$($exp.id)/files/timeseries.csv" -OutFile resultado.csv
```

**Linux, macOS o Git Bash (`curl`):**

```bash
# Paso 2: lanzar
curl -X POST http://127.0.0.1:8000/api/experiments \
     -H "Content-Type: application/json" \
     -d '{"controller": "cascade", "time": 60, "label": "mi primer experimento"}'

# Paso 3: consultar (reemplazar ID por el id recibido)
curl http://127.0.0.1:8000/api/experiments/ID

# Paso 4: descargar
curl -o resultado.csv http://127.0.0.1:8000/api/experiments/ID/files/timeseries.csv
```

## 5. Qué se puede pedir

### 5.1 Campos de la petición

Todos los campos son opcionales. Si no se escriben, se usa el valor por defecto.

| Campo | Qué es | Valores | Por defecto |
|---|---|---|---|
| `controller` | Controlador | `"lqr"`, `"mpc"` o `"cascade"` | `"cascade"` |
| `scenario` | Escenario | `"nominal"` (estado exacto) o `"digital_twin"` (sensores, servo y ruido) | `"nominal"` |
| `time` | Tiempo simulado [s] | mayor que 0 y hasta 120 | `30` |
| `seed` | Semilla del ruido; solo influye en el gemelo digital | entero ≥ 0 | `0` |
| `label` | Etiqueta para reconocer el experimento | texto de hasta 80 caracteres | ninguna |
| `video` | Grabar un video MP4 de la simulación en MuJoCo, en tiempo real | `true` o `false` (con `true`, `time` hasta 60) | `false` |
| `track` | Pista y su tamaño | ver 5.4 | el ocho |
| `params` | Cambios en los parámetros del controlador | ver 5.2 | sin cambios |
| `uncertainty` | Cambios en el gemelo digital | ver 5.3 | sin cambios |

En el ocho, una vuelta completa tarda unos 12 s con el LQR, 23 s con el MPC y 31 s con la cascada;
en la circunferencia es más corta y en el óvalo con ondas, un poco más larga.
Para obtener métricas por vuelta, `time` debe ser al menos de una vuelta.

### 5.2 Parámetros del controlador (`params`)

Solo se escriben los parámetros que se quieren cambiar; los demás conservan su valor:

```json
{"controller": "cascade", "params": {"Qi": 80, "v_max_profile": 0.35}}
```

La lista completa de nombres y valores por defecto se obtiene con
<http://127.0.0.1:8000/api/controllers>. Los más usados:

| Controlador | Parámetro | Qué es | Por defecto |
|---|---|---|---|
| `lqr` | `v_target` | Velocidad objetivo [m/s] | 0.5 |
| `lqr` | `Q` | Pesos de los errores $e_x, e_y, e_\psi, e_v$ (lista de 4 números) | [12, 35, 15, 1] |
| `lqr` | `R` | Pesos de la dirección y el torque (lista de 2 números) | [12, 9] |
| `mpc` | `horizon` | Horizonte de predicción [pasos] | 12 |
| `mpc` | `weights` | Pesos del costo: `Q_pos`, `Q_yaw`, `Q_v`, `R_steer`, `R_accel`, `R_dsteer`, `R_daccel` | ver `/api/controllers` |
| `cascade` | `Q_lat`, `Q_yaw`, `Qi`, `R` | Pesos del LQI de dirección | 200, 20, 40, 1 |
| `cascade` | `q_v`, `r_u` | Pesos del MPC de velocidad | 10, 0.1 |
| `cascade` | `v_max_profile`, `v_min_profile` | Velocidad máxima y mínima del perfil [m/s] | 0.38, 0.20 |
| todos | `eta` | Ganancia torque → aceleración | 8.0 / 115.6 / 260.8 |

Los parámetros que son grupos, como `weights` del MPC, se escriben anidados:

```json
{"controller": "mpc", "params": {"weights": {"R_dsteer": 4.0}}}
```

### 5.3 Gemelo digital (`uncertainty`)

Solo tiene efecto con `"scenario": "digital_twin"`. Ejemplo: servo de 200 Hz y sin variación de
masa:

```json
{"controller": "cascade", "scenario": "digital_twin",
 "uncertainty": {"servo": {"update_rate_hz": 200}, "plant": {"mass_std": 0.0}}}
```

| Grupo | Parámetro | Qué es | Por defecto en el gemelo |
|---|---|---|---|
| `servo` | `update_rate_hz` | Frecuencia de actualización del servo [Hz] | 50 |
| `servo` | `deadband_deg` | Banda muerta [°] | 1 |
| `gyro` | `noise_density_dps` | Densidad de ruido del giroscopio [°/s/√Hz] | 0.005 |
| `gyro` | `bias_std_dps` | Sesgo del giroscopio (σ) [°/s] | 0.05 |
| `motor` | `noise_rel` | Ruido relativo del motor | 0.02 |
| `plant` | `mass_std`, `friction_std` | Variación de masa y fricción (σ relativa) | 0.05, 0.10 |

El significado de cada parámetro y el origen de sus valores están en
[ARQUITECTURA.md, sección 5](ARQUITECTURA.md#5-modelo-de-incertidumbre-gemelo-digital).

### 5.4 Pista (`track`)

Por defecto el carrito recorre el ocho. Con `track` se elige otra pista y su tamaño:

```json
{"controller": "cascade", "time": 60, "track": {"shape": "circle", "radius": 0.6}}
```

```json
{"controller": "mpc", "time": 60,
 "track": {"shape": "wavy_oval", "waves": 6, "amplitude": 0.04}}
```

| Pista (`shape`) | Parámetros | Por defecto |
|---|---|---|
| `"figure_eight"`: el ocho original | `scale`: semieje mayor [m] | 1.3 (1.4 en el LQR) |
| `"circle"`: circunferencia | `radius`: radio [m] | 0.8 |
| `"wavy_oval"`: óvalo con ondas en zigzag | `semi_axis_x`, `semi_axis_y`: semiejes del óvalo [m]; `waves`: número de ondas (entero); `amplitude`: amplitud de las ondas [m] | 1.4, 0.9, 8, 0.05 |

Las tres pistas son circuitos cerrados, así que en todas se miden las vueltas. Si la curva más
cerrada de la pista tiene un radio menor que 15 cm, el experimento no se acepta: el carrito no
puede girar tanto.

### 5.5 Reglas de validación

El servidor revisa la petición antes de aceptarla:

* el nombre del parámetro debe existir;
* el valor debe ser del mismo tipo que el original (un número donde hay un número, una lista del
  mismo tamaño donde hay una lista, un entero donde hay un entero);
* `time` no puede superar el máximo del servidor;
* cada parámetro debe estar dentro de su **rango permitido** (tabla siguiente).

Los mínimos de la tabla se obtuvieron por simulación: cada parámetro se bajó, uno a la
vez, en el ocho y en el escenario ideal durante 30 s, y el mínimo es el menor valor con el que el
carrito no se sale del camino, la simulación es estable, el error lateral no pasa de 10 cm y el
carrito sigue avanzando. Los máximos y los límites de los demás parámetros son físicos (torque máximo de 0.098 N·m del motor,
dirección máxima de unos 30° del servo) o matemáticos. La velocidad mínima del perfil no puede ser
mayor que la máxima. La lista completa, con todos los parámetros, está en `GET /api/controllers`
(campo `limits`).

| Controlador | Parámetro | Valores permitidos |
|---|---|---|
| LQR | `v_target` | ≥ 0.1 |
| LQR | `eta` | ≥ 0.8 |
| LQR | `max_torque` | entre 0.002 y 0.098 |
| LQR | `lookahead` | ≥ 0.045 |
| LQR | `Q` | ≥ [0, 0.7, 0, 0] |
| LQR | `R` | ≥ [0.25, 0.2] |
| MPC | `horizon` | entre 6 y 40 |
| MPC | `eta` | ≥ 2.5 |
| MPC | `v_max_profile` | ≥ 0.1 |
| MPC | `v_min_profile` | ≥ 0.05 |
| MPC | `weights.Q_pos` | ≥ 0 |
| MPC | `weights.Q_yaw` | ≥ 0.4 |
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

La semilla (`seed`) debe ser un entero mayor o igual a 0. Los parámetros del gemelo digital solo
tienen límites físicos (por ejemplo, el ruido no puede ser negativo), porque el gemelo debe parecerse
al carrito real aunque con eso algún controlador falle.

Si algo no cumple, el experimento no se crea y la respuesta explica el motivo (sección 9).

## 6. Estados de un experimento

```
queued ──► running ──► done
                  └──► error
```

| Estado | Significado | Qué hacer |
|---|---|---|
| `queued` | En la fila, esperando turno. `queue_position` dice cuántos van antes. | Esperar |
| `running` | Simulando. `progress` va de 0 a 1. | Esperar |
| `done` | Terminado. `summary` trae las métricas y los archivos se pueden descargar. | Recoger resultados |
| `error` | Falló. `error` explica el motivo. | Revisar los parámetros |

Una simulación de 60 s tarda entre 5 y 15 s en ejecutarse, según el controlador y el escenario.

## 7. Qué se obtiene

### 7.1 Resumen (`summary`)

Cuando el estado es `done`, la respuesta de `GET /api/experiments/{id}` incluye:

| Campo | Qué es |
|---|---|
| `laps` | Vueltas completas |
| `mean_lap_rms_cm` | Error lateral RMS promedio por vuelta [cm] (`null` si no completó una vuelta) |
| `worst_lap_rms_cm` | Error lateral RMS de la peor vuelta [cm] |
| `rms_cm` | Error lateral RMS de toda la corrida, sin los primeros 2 s [cm] |
| `max_abs_error_cm` | Error lateral máximo [cm] |
| `mean_speed` | Velocidad media [m/s] |
| `final_estimation_error_cm` | Diferencia entre la posición estimada y la real al final [cm]; 0 en el escenario nominal |
| `lost_track_at_s` | Instante en que el vehículo se salió de la pista (error > 30 cm), o `null` |
| `unstable_at_s` | Instante en que la simulación divergió, o `null` |

Los campos `created`, `started` y `finished` son instantes en segundos desde el 1 de enero de 1970
(formato *Unix*); `duration_s` es el tiempo de cómputo en segundos.

### 7.2 Archivos

Se descargan con `GET /api/experiments/{id}/files/{nombre}`:

| Archivo | Contenido |
|---|---|
| `timeseries.csv` | Una fila cada 2 ms con el estado del vehículo y los comandos |
| `summary.json` | El resumen anterior más el RMS de cada vuelta (`lap_rms_cm`) |
| `config.yaml` | La configuración completa usada; con ella se repite el experimento exactamente |
| `plot.svg` | Figura con la trayectoria, el error lateral y la velocidad |
| `recorrido.mp4` | Video de la simulación en MuJoCo, en tiempo real (solo si se pidió con `"video": true`) |
| `recorrido.gif` | El mismo video en formato GIF, si en el servidor falta `imageio-ffmpeg` |

Columnas de `timeseries.csv`:

| Columna | Unidad | Qué es |
|---|---|---|
| `t` | s | Tiempo |
| `x`, `y`, `yaw`, `v` | m, m, rad, m/s | Posición, rumbo y velocidad reales (eje trasero) |
| `x_est`, `y_est`, `yaw_est`, `v_est` | m, m, rad, m/s | Lo que el controlador cree (igual a lo real en el escenario nominal) |
| `delta`, `torque` | rad, N·m | Comandos calculados por el controlador |
| `delta_applied`, `torque_applied` | rad, N·m | Comandos que realmente aplicaron el servo y el motor |
| `e_lat` | m | Error lateral con signo |

## 8. Referencia de las rutas

### `GET /api/health` — estado del servidor

* **Envía:** nada.
* **Devuelve:** si el servidor funciona, cuántos experimentos están activos y los límites.

### `GET /api/controllers` — parámetros disponibles

* **Envía:** nada.
* **Devuelve:** para cada controlador (`lqr`, `mpc`, `cascade`) y escenario (`nominal`,
  `digital_twin`), la pista (`track`), los parámetros (`params`) y el gemelo digital
  (`uncertainty`) con sus valores por defecto.

### `POST /api/experiments` — lanzar un experimento

* **Envía:** la petición en JSON (sección 5).
* **Devuelve:** código `202` con el `id`, el estado `queued` y los enlaces (`links`) a la consulta
  y a los archivos.

```json
{"id": "977ee3fd13c4", "state": "queued", "progress": 0.0,
 "controller": "cascade", "scenario": "nominal", "time": 60.0, "seed": 0,
 "label": "mi primer experimento",
 "links": {"self": "/api/experiments/977ee3fd13c4",
           "page": "/experiments/977ee3fd13c4",
           "files": {"timeseries.csv": "/api/experiments/977ee3fd13c4/files/timeseries.csv", "...": "..."}}}
```

El enlace `page` abre el mismo experimento en la página web.

### `GET /api/experiments` — lista de experimentos

* **Envía:** opcionalmente `?limit=N` para recibir solo los `N` más recientes (50 por defecto).
* **Devuelve:** una lista con `id`, `state`, `controller`, `scenario`, `time`, `seed`, `label`,
  `created` y `duration_s` de cada experimento, del más reciente al más antiguo.

### `GET /api/experiments/{id}` — estado y resultados

* **Envía:** el `id` en la ruta.
* **Devuelve:** el estado, el progreso y, si terminó, el resumen (`summary`).

### `GET /api/experiments/{id}/files/{nombre}` — descargar un archivo

* **Envía:** el `id` y el nombre del archivo (`timeseries.csv`, `summary.json`, `config.yaml`,
  `plot.svg` o `recorrido.mp4`).
* **Devuelve:** el archivo. Si el experimento no ha terminado, devuelve `404`.

### `POST /api/experiments/{id}/viewer` — abrir el visor de MuJoCo

* **Envía:** el `id` en la ruta.
* **Devuelve:** `{"opened": true, ...}` y abre la ventana 3D de MuJoCo con el mismo experimento.
  La ventana aparece en el computador que corre el servidor, por eso solo se permite cuando la
  petición sale de ese mismo computador; desde otro equipo devuelve `403`.

### `DELETE /api/experiments/{id}` — eliminar un experimento

* **Envía:** el `id` en la ruta.
* **Devuelve:** `{"deleted": "<id>", "freed_bytes": N}`, con el espacio liberado en bytes. Borra la
  carpeta del experimento con todos sus archivos (datos, gráfica y video); no se puede deshacer.
  Si el experimento está en cola o simulando devuelve `409`; si no existe, `404`.

### `DELETE /api/experiments` — eliminar todo el historial

* **Envía:** nada.
* **Devuelve:** `{"deleted": N, "skipped": M, "failed": [...], "freed_bytes": B}`: cuántos se
  borraron, cuántos se conservaron por estar en cola o simulando, cuáles no se pudieron borrar
  (por ejemplo, un archivo abierto en otro programa) y el espacio liberado.

### `GET /api/storage` — espacio ocupado

* **Envía:** nada.
* **Devuelve:** `{"experiments": N, "bytes": B}`: cuántos experimentos hay guardados y cuánto
  ocupan en disco.

Eliminar se puede desactivar en el servidor con `PLATFORM_ALLOW_DELETE=0`; en ese caso las dos
rutas `DELETE` devuelven `403`.

```python
import httpx
URL = "http://127.0.0.1:8000"
print(httpx.get(f"{URL}/api/storage").json())                # cuánto ocupa el historial
print(httpx.delete(f"{URL}/api/experiments/977ee3fd13c4").json())   # uno
print(httpx.delete(f"{URL}/api/experiments").json())         # todos los terminados
```

## 9. Errores frecuentes

Los mensajes del servidor están en inglés. Los más comunes:

| Código | Mensaje | Causa | Solución |
|---|---|---|---|
| — | *Connection refused* / no se puede conectar | El servidor no está encendido o la dirección está mal | Ejecutar `python -m app` y revisar `URL` |
| `422` | `unknown key 'params.Qj'; valid keys: [...]` | El parámetro no existe (error de escritura) | Usar uno de los nombres de la lista que trae el mensaje |
| `422` | `params.Qi must be a finite number` | Se escribió texto donde va un número (`"ochenta"`) | Escribir el número sin comillas: `80` |
| `422` | `params.Q must be a list of 4 numbers` | La lista no tiene el tamaño correcto | Revisar el tamaño en `/api/controllers` |
| `422` | `Input should be 'lqr', 'mpc' or 'cascade'` | Controlador desconocido | Usar uno de los tres nombres |
| `422` | `time must be <= 120 s` | Tiempo mayor que el máximo | Reducir `time` |
| `422` | `params.Qi = -1 is out of range (≥ 0)` | Un parámetro está fuera de su rango permitido | Usar un valor dentro del rango (sección 5.5) |
| `422` | `with video, time must be <= 60 s` | Se pidió video con más de 60 s | Reducir `time` o quitar `video` |
| `403` | `the MuJoCo viewer can only be opened ...` | Se pidió el visor desde otro computador | Usar el video, o abrir el visor en el computador del servidor |
| `422` | `track.shape must be one of [...]` | Pista desconocida | Usar `figure_eight`, `circle` o `wavy_oval` |
| `422` | `the tightest curve of the course has a radius of ...` | La pista tiene una curva más cerrada de lo que el carrito puede girar | Aumentar el tamaño o reducir el número o la amplitud de las ondas |
| `404` | `experiment not found` | El `id` no existe | Copiar el `id` completo de la respuesta del `POST` |
| `404` | `file not found (...)` | El experimento no ha terminado o el nombre del archivo está mal | Esperar a `done` y revisar el nombre |
| `503` | `there are already 20 experiments waiting` | La fila está llena | Esperar y volver a intentar |

Cuando el estado es `error`, el campo `error` del experimento explica qué falló durante la
simulación.

## 10. Ejemplos prácticos

Los ejemplos usan esta función, que lanza un experimento, espera a que termine y devuelve el
resultado. Se copia una vez al comienzo del programa o del cuaderno:

```python
import time
import httpx

URL = "http://127.0.0.1:8000"

def ejecutar(peticion):
    """Lanza un experimento, espera a que termine y devuelve su estado final."""
    r = httpx.post(f"{URL}/api/experiments", json=peticion)
    if r.status_code != 202:
        raise ValueError(r.json()["detail"])
    id_exp = r.json()["id"]
    while True:
        estado = httpx.get(f"{URL}/api/experiments/{id_exp}").json()
        if estado["state"] == "done":
            return estado
        if estado["state"] == "error":
            raise RuntimeError(estado["error"])
        time.sleep(2)
```

### 10.1 Comparar los tres controladores

```python
for c in ["lqr", "mpc", "cascade"]:
    e = ejecutar({"controller": c, "time": 60})
    print(c, round(e["summary"]["rms_cm"], 3), "cm")
```

```
lqr 0.18 cm
mpc 2.039 cm
cascade 1.416 cm
```

### 10.2 Probar varios valores de un parámetro

```python
for qi in [20, 40, 80, 160]:
    e = ejecutar({"controller": "cascade", "time": 60, "params": {"Qi": qi},
                  "label": f"Qi = {qi}"})
    print("Qi =", qi, "->", round(e["summary"]["mean_lap_rms_cm"], 3), "cm")
```

```
Qi = 20 -> 1.743 cm
Qi = 40 -> 1.349 cm
Qi = 80 -> 1.064 cm
Qi = 160 -> 0.914 cm
```

### 10.3 Gemelo digital con varias semillas

Cada semilla produce una realización distinta del ruido. Repetir con varias semillas indica si un
resultado es robusto o fue cuestión de suerte.

```python
for hz in [50, 200]:
    for semilla in [1, 2, 3]:
        e = ejecutar({"controller": "mpc", "scenario": "digital_twin", "time": 40,
                      "seed": semilla, "uncertainty": {"servo": {"update_rate_hz": hz}}})
        s = e["summary"]
        print(hz, "Hz, semilla", semilla, "->", round(s["rms_cm"], 2), "cm,",
              "se salió" if s["lost_track_at_s"] else "completó")
```

```
50 Hz, semilla 1 -> 2.94 cm, completó
50 Hz, semilla 2 -> 3.82 cm, completó
50 Hz, semilla 3 -> 2.33 cm, completó
200 Hz, semilla 1 -> 3.1 cm, completó
200 Hz, semilla 2 -> 3.66 cm, completó
200 Hz, semilla 3 -> 2.38 cm, completó
```

### 10.4 Graficar los datos de un experimento

Requiere `pandas` (`pip install pandas` si no está instalado).

```python
import io
import pandas as pd
import matplotlib.pyplot as plt

e = ejecutar({"controller": "cascade", "time": 60})
texto = httpx.get(f"{URL}/api/experiments/{e['id']}/files/timeseries.csv").text
datos = pd.read_csv(io.StringIO(texto))

plt.plot(datos["t"], datos["e_lat"] * 100)
plt.xlabel("tiempo [s]")
plt.ylabel("error lateral [cm]")
plt.show()
```

## 11. Preguntas frecuentes

**¿La API da los mismos resultados que `run.py` o los cuadernos?**
Sí. Usa las mismas funciones (`src/api.py`). Con la misma configuración y la misma semilla, el
resultado es idéntico.

**¿Puedo ver la simulación en MuJoCo?**
Sí, de dos maneras. Con `"video": true` en la petición, al terminar se descarga el video en
`/api/experiments/{id}/files/recorrido.mp4`. Y si el servidor corre en el mismo computador,
`POST /api/experiments/{id}/viewer` abre la ventana 3D interactiva de MuJoCo con ese experimento.

**¿Cómo repito exactamente un experimento?**
Se envía la misma petición (mismo controlador, escenario, tiempo, semilla y cambios). También se
puede descargar su `config.yaml` y ejecutarlo con `python run.py config.yaml --headless`.

**¿Puedo lanzar varios experimentos seguidos?**
Sí. Quedan en la fila y se ejecutan por turnos; no hace falta esperar a que termine uno para
lanzar el siguiente.

**¿Por qué `mean_lap_rms_cm` sale `null`?**
Porque la simulación no completó ninguna vuelta. Se aumenta `time` (sección 5.1) o se usa
`rms_cm`, que no depende de las vueltas.

**¿Por qué cambiar `seed` no cambia nada?**
En el escenario `nominal` no hay ruido; la semilla solo influye con `"scenario": "digital_twin"`.

**¿Dónde quedan guardados los experimentos?**
En el servidor, en la carpeta `results/web/`, una subcarpeta por experimento.

## 12. Resumen en una página

| Quiero... | Petición |
|---|---|
| Saber si el servidor funciona | `GET /api/health` |
| Ver los parámetros que puedo cambiar | `GET /api/controllers` |
| Lanzar un experimento | `POST /api/experiments` con `{"controller": "...", "time": ..., "params": {...}}` |
| Ver cómo va y su resumen | `GET /api/experiments/{id}` |
| Descargar los datos | `GET /api/experiments/{id}/files/timeseries.csv` |
| Ver todos los experimentos | `GET /api/experiments` |
| Probar la API sin programar | Abrir `/docs` en el navegador |

Petición completa de ejemplo:

```json
{
  "controller": "cascade",
  "scenario": "digital_twin",
  "track": {"shape": "wavy_oval"},
  "time": 60,
  "seed": 3,
  "label": "servo a 100 Hz y Qi = 80",
  "video": true,
  "params": {"Qi": 80},
  "uncertainty": {"servo": {"update_rate_hz": 100}}
}
```
