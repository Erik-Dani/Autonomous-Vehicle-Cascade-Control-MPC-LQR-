# Plataforma web de experimentación

[Volver al README](../README_es.md) · [Arquitectura](ARQUITECTURA.md) · [Manual de usuario](MANUAL_USUARIO.md)

La plataforma permite lanzar simulaciones de los tres controladores desde el navegador, sin
instalar nada en el equipo del usuario, y consultarlas desde cualquier programa por medio de una
API JSON. Se compone de dos partes que viven en la misma aplicación:

* **Interfaz web** (FastHTML + HTMX): formulario, progreso, resultados, historial y descargas.
* **API** (FastAPI): las mismas operaciones para scripts, cuadernos u otros servicios, con
  documentación interactiva en `/docs`.

Esta es la **versión 0.1**: la más simple que funciona de punta a punta. Cada pieza se puede
reemplazar después sin tocar las demás (sección 7).

## Contenido

1. [Arquitectura](#1-arquitectura)
2. [Ejecución local](#2-ejecución-local)
3. [Uso desde el navegador](#3-uso-desde-el-navegador)
4. [Uso de la API](#4-uso-de-la-api)
5. [Configuración del servidor](#5-configuración-del-servidor)
6. [Publicación en línea con Docker](#6-publicación-en-línea-con-docker)
7. [Límites de esta versión y cómo crecer](#7-límites-de-esta-versión-y-cómo-crecer)

## 1. Arquitectura

```
Navegador ─► Interfaz (FastHTML, /) ─┐
Script    ─► API (FastAPI, /api) ────┴─► validación ─► cola ─► proceso trabajador ─► results/web/<id>/
                                                                (src/api.simulate)
```

| Pieza | Archivo | Función |
|---|---|---|
| Aplicación | `app/main.py` | Une la API y la interfaz en una sola aplicación ASGI |
| API | `app/api.py` | Rutas JSON bajo `/api` |
| Interfaz | `app/ui.py` | Páginas en español; usa la misma cola que la API |
| Aspecto | `app/static/theme.css`, `theme.js` | Sistema de diseño: colores por controlador, tema claro y oscuro, fuente Inter local |
| Ayuda | `app/help.py` | Textos de la página Ayuda y de las descripciones del formulario |
| Rangos | `app/limits.py` | Valores permitidos de cada parámetro (mínimos comprobados y límites físicos) |

El escenario *gemelo digital* parte de `configs/<controlador>_digital_twin.yaml`, salvo el LQR, que
parte de `configs/lqr_digital_twin_tuned.yaml` (el ajuste con el que es estable con los sensores
reales; ver `app/settings.py`).
| Validación | `app/schemas.py` | Modelo de la petición y control de los parámetros |
| Cola | `app/jobs.py` | Crea la carpeta del experimento y lo encola en un grupo de procesos |
| Trabajador | `app/worker.py` | Ejecuta la simulación y escribe el estado y los resultados |
| Gráfica | `app/plots.py` | Trayectoria, error lateral y velocidad (SVG) |
| Ajustes | `app/settings.py` | Valores leídos de variables de entorno |

Principios de diseño:

* **El núcleo no cambia.** La plataforma solo llama a `src/api.py` (`load_config`, `simulate`,
  `summarize`, `save_results`). Un experimento web da el mismo resultado que `run.py` con la misma
  configuración y semilla.
* **Solo se modifican parámetros existentes.** Cada cambio debe corresponder a una clave de la
  configuración base y tener su mismo tipo (número, entero, lista de igual longitud, booleano).
  No se aceptan archivos ni código del usuario.
* **Reproducibilidad.** Cada experimento guarda la petición, la configuración completa usada, la
  semilla y los resultados en su carpeta.
* **Estado en disco.** El servidor no guarda nada en memoria que no pueda reconstruir; el
  historial sobrevive a un reinicio.

Cada experimento queda en `results/web/<id>/`:

| Archivo | Contenido |
|---|---|
| `request.json` | Lo que se pidió (controlador, escenario, tiempo, semilla y cambios) |
| `status.json` | Estado (`queued`, `running`, `done`, `error`), progreso, tiempos y resumen |
| `config.yaml` | Configuración completa usada |
| `timeseries.csv` | Series de tiempo (mismas columnas que `run.py`) |
| `summary.json` | Métricas escalares y RMS de cada vuelta |
| `plot.svg` | Figura del experimento |
| `recorrido.mp4` | Video de la simulación en MuJoCo, en tiempo real (solo si se pidió) |
| `recorrido.gif` | El mismo video como GIF, cuando falta `imageio-ffmpeg` |

## 2. Ejecución local

Con el entorno del proyecto activo (las dependencias ya están en `requirements.txt`):

```bash
python -m app
```

y se abre <http://127.0.0.1:8000>. Para aceptar conexiones de otros equipos de la red:

```bash
python -m app --host 0.0.0.0 --port 8000
```

## 3. Uso desde el navegador

1. **Inicio** (`/`): portada con los tres controladores (con un video corto de cada uno), las
   tres pistas, los resultados principales, cómo funciona la plataforma y los últimos experimentos.
   El botón de la luna o el sol, arriba a la derecha, cambia entre tema claro y oscuro; la elección
   se recuerda en ese navegador.
2. **Nuevo experimento** (`/new`): se elige el controlador, el escenario (ideal o gemelo digital),
   la pista (ocho, circunferencia u óvalo con ondas), el tiempo simulado, la semilla y una etiqueta
   opcional. El formulario muestra los parámetros
   principales con sus valores por defecto; al cambiar de controlador o escenario se actualizan.
3. Al lanzar, la página del experimento muestra la posición en la cola y el progreso.
4. Al terminar aparecen los indicadores principales (RMS por vuelta, error máximo, vueltas y velocidad media), la tabla de métricas, la figura, las descargas (CSV, JSON, YAML) y la
   configuración completa. *Repetir con otros parámetros* abre el formulario con los mismos valores.
5. **Historial** (`/experiments`): todos los experimentos, del más reciente al más antiguo, con
   el número de experimentos y el espacio que ocupan en disco. El botón de la papelera de cada fila
   elimina ese experimento, y *Eliminar todo el historial* borra todos los terminados (los que
   están en cola o simulando se conservan). Ambos piden confirmación y no se pueden deshacer. La
   página de resultados tiene también un botón *Eliminar este experimento*.
6. **Ayuda** (`/help`): qué hace cada opción, cada parámetro (según el controlador elegido), el
   gemelo digital y cada resultado. En el formulario, al pasar el ratón sobre un parámetro aparece
   su descripción, y el enlace *¿Qué significa cada parámetro?* abre la ayuda del controlador elegido.
7. **Ver la simulación en MuJoCo**, de dos maneras:
   * **Video**: con la casilla *Grabar video de la simulación* del formulario (hasta 60 s simulados),
     la página de resultados muestra un video MP4 en tiempo real con la vista 3D de MuJoCo y el
     camino visto desde arriba. Funciona igual en local y en línea. Si falta la librería
     `imageio-ffmpeg`, se guarda como GIF (más pesado, sin controles de reproducción); si el
     computador no puede dibujar la escena 3D, el experimento se hace sin video y la página lo indica.
   * **Visor interactivo**: el botón *Abrir en el visor de MuJoCo* de la página de resultados repite
     el experimento (misma configuración y semilla) en la ventana 3D de MuJoCo, donde se mueve la
     cámara con el ratón. La ventana se abre en el computador que corre la plataforma, por eso el
     botón solo aparece cuando el navegador está en ese mismo computador.

![Portada de la plataforma](figures/plataforma_inicio.png)

| Formulario | Resultado |
|---|---|
| ![](figures/plataforma_formulario.png) | ![](figures/plataforma_resultado.png) |

Los enlaces antiguos al formulario (`/?from=<id>`) se redirigen a `/new?from=<id>`.

Una vuelta completa tarda unos 12 s con el LQR puro, 23 s con el MPC puro y 31 s con la cascada;
las métricas por vuelta solo aparecen si la simulación dura al menos una vuelta.

## 4. Uso de la API

El [manual de la API](MANUAL_API.md) ([PDF](Manual_API.pdf)) explica su uso paso a paso, con
ejemplos. Aquí se resume.

La documentación interactiva está en `/docs` (se pueden probar las rutas desde el navegador).

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/health` | Estado del servidor y límites |
| `GET` | `/api/controllers` | Configuración por defecto de cada controlador y escenario |
| `POST` | `/api/experiments` | Encola un experimento; responde `202` con su `id` |
| `GET` | `/api/experiments` | Lista de experimentos |
| `GET` | `/api/experiments/{id}` | Estado, progreso y resumen |
| `GET` | `/api/experiments/{id}/files/{nombre}` | `timeseries.csv`, `summary.json`, `config.yaml`, `plot.svg` o `recorrido.mp4` |
| `POST` | `/api/experiments/{id}/viewer` | Abre el visor de MuJoCo (solo desde el mismo computador) |
| `DELETE` | `/api/experiments/{id}` | Elimina un experimento terminado y sus archivos |
| `DELETE` | `/api/experiments` | Elimina todos los experimentos terminados |
| `GET` | `/api/storage` | Número de experimentos y espacio que ocupan en disco |

Cuerpo de `POST /api/experiments` (todos los campos son opcionales):

```json
{
  "controller": "cascade",
  "scenario": "digital_twin",
  "track": {"shape": "circle", "radius": 0.6},
  "time": 60,
  "seed": 3,
  "label": "servo a 100 Hz",
  "video": true,
  "params": {"Qi": 80},
  "uncertainty": {"servo": {"update_rate_hz": 100}}
}
```

Las claves válidas de `track`, `params` y `uncertainty` son las que devuelve `GET /api/controllers`.
Una clave desconocida o un valor de otro tipo produce un error `422` con el motivo.

Ejemplo desde Python (cuaderno o script):

```python
import time, io
import httpx, pandas as pd

URL = "http://127.0.0.1:8000"
job = httpx.post(f"{URL}/api/experiments", json={"controller": "mpc", "time": 30}).json()
while (s := httpx.get(f"{URL}/api/experiments/{job['id']}").json())["state"] not in ("done", "error"):
    time.sleep(1)
print(s["summary"])
df = pd.read_csv(io.StringIO(httpx.get(f"{URL}{job['links']['files']['timeseries.csv']}").text))
```

Ejemplo con `curl`:

```bash
curl -X POST http://127.0.0.1:8000/api/experiments \
     -H "Content-Type: application/json" \
     -d '{"controller": "lqr", "time": 20, "params": {"v_target": 0.4}}'
```

## 5. Configuración del servidor

Todo se ajusta con variables de entorno; ninguna es obligatoria.

| Variable | Por defecto | Descripción |
|---|---|---|
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Dirección y puerto |
| `PLATFORM_RESULTS_DIR` | `results/web` | Carpeta de los experimentos |
| `PLATFORM_WORKERS` | `1` | Simulaciones simultáneas (≤ número de núcleos) |
| `PLATFORM_MAX_QUEUE` | `20` | Experimentos en cola o en curso permitidos |
| `PLATFORM_MAX_TIME` | `120` | Tiempo simulado máximo por experimento [s] |
| `PLATFORM_SECRET` | fijo | Clave de las cookies de sesión (cambiarla en producción) |
| `PLATFORM_MAX_VIDEO_TIME` | `60` | Tiempo simulado máximo de un experimento con video [s] |
| `PLATFORM_VIEWER` | `1` | `1` permite abrir el visor de MuJoCo desde el mismo computador; `0` lo desactiva |
| `PLATFORM_ALLOW_DELETE` | `1` | `1` permite eliminar experimentos desde el historial y la API; `0` lo desactiva (útil en un servidor público, para que un visitante no borre los resultados de otros) |
| `MUJOCO_GL` | (sin definir) | En un servidor Linux sin pantalla, `osmesa` o `egl` para poder grabar videos |

El servidor debe correr con **un solo proceso de uvicorn**: las simulaciones ya se ejecutan en
sus propios procesos (`PLATFORM_WORKERS`).

## 6. Publicación en línea con Docker

El `Dockerfile` de la raíz construye una imagen con solo lo necesario para el servidor
(`requirements-web.txt`, `models/`, `configs/`, `src/` y `app/`):

```bash
docker build -t mpc-lqr-platform .
docker run -p 8000:8000 -v mpc_lqr_data:/data mpc-lqr-platform
```

El volumen `/data` conserva los experimentos entre reinicios del contenedor. La misma imagen
sirve para un servidor de la universidad o para un servicio en la nube que ejecute contenedores
(definiendo `PORT` si el servicio lo exige). htmx, Pico CSS, la fuente Inter y los videos de la portada se sirven desde `app/static`, por lo
que la interfaz no depende de servicios externos.

La imagen incluye OSMesa (OpenGL por software) y define `MUJOCO_GL=osmesa`, así que los videos
también se graban en un servidor sin pantalla; sin tarjeta gráfica, grabar 60 s tarda unos 2 a 3
minutos. El visor interactivo queda desactivado (`PLATFORM_VIEWER=0`), porque en un servidor no
hay pantalla donde abrirlo.

Recursos orientativos: con `PLATFORM_WORKERS=1`, 1 núcleo y 1 GB de RAM bastan. Una simulación de
60 s tarda entre 5 y 15 s de cómputo según el controlador.

## 7. Límites de esta versión y cómo crecer

| Aspecto | Versión 0.1 | Siguiente paso posible |
|---|---|---|
| Cola | Grupo de procesos dentro del servidor | Cola dedicada (Redis + RQ o Celery) con trabajadores en otras máquinas |
| Almacenamiento | Carpetas con archivos de texto | Base de datos (SQLite o PostgreSQL) para buscar y filtrar |
| Acceso | Abierto, protegido solo por los límites de tiempo y de cola | Inicio de sesión con cuentas institucionales y cuotas por usuario |
| Funciones | Lanzar, ver, descargar y eliminar | Comparar experimentos, Monte Carlo |
| Limpieza | Desde el historial o la API (uno o todos) | Borrado automático de experimentos antiguos |

Como la API y la interfaz solo usan `JobManager` (`app/jobs.py`), cambiar la cola o el
almacenamiento no afecta a las rutas ni a las páginas.
