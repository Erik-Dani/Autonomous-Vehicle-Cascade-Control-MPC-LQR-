# Manual de usuario

**Control en cascada MPC + LQR para vehículo autónomo**
Repositorio: <https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR>
Autor: Erik Danilo Chavaco Hurtado · Versión 2.2 · Diciembre de 2026

[Volver al README](../README_es.md) · [Versión PDF](Manual_de_usuario.pdf) · [Manual de la API](MANUAL_API.md)

---

## Contenido

1. [¿Qué es este proyecto?](#1-qué-es-este-proyecto)
2. [Instalación](#2-instalación)
3. [Ver una simulación](#3-ver-una-simulación)
4. [Usar la plataforma web](#4-usar-la-plataforma-web)
5. [Entender los resultados](#5-entender-los-resultados)
6. [Cambiar un parámetro](#6-cambiar-un-parámetro)
7. [Problemas frecuentes](#7-problemas-frecuentes)
8. [Referencia rápida](#8-referencia-rápida)

---

## 1. ¿Qué es este proyecto?

El proyecto simula un **carrito a escala** que debe seguir, por sí solo, un camino en forma de
**ocho**. La simulación se hace en **MuJoCo**, un programa que reproduce el movimiento del carrito
con sus ruedas, motores y servos como si fuera real.

El "cerebro" que decide cómo girar y cuánto acelerar se llama **controlador**. El proyecto incluye
tres:

| Controlador | En pocas palabras |
|---|---|
| **LQR** | Corrige el rumbo y la velocidad según qué tan lejos está el carrito del camino. Es simple y rápido. |
| **MPC** | Mira unos pasos hacia adelante, predice la curva que viene y decide con anticipación. |
| **Cascada MPC + LQR** | Combina los dos: el MPC decide la velocidad y el LQR decide la dirección. Es la versión final del proyecto. |

Con este manual se puede:

* instalar el proyecto en un computador;
* ver el carrito recorriendo el ocho en la ventana 3D de MuJoCo;
* lanzar experimentos desde el navegador, sin escribir código;
* leer los resultados y cambiar parámetros de los controladores.

No hace falta saber programar, solo abrir una terminal y copiar los comandos. Al final del manual
(sección 8) están los enlaces a la documentación técnica para quien quiera profundizar.

## 2. Instalación

Esta sección se hace **una sola vez**. Los comandos se escriben en **PowerShell** (Windows) o en la
**Terminal** (Linux y macOS).

### 2.1 Instalar Python

Descargue Python desde <https://www.python.org/downloads/> (versión 3.10, 3.11 o 3.12). En Windows,
en la primera pantalla del instalador, marque la casilla **"Add python.exe to PATH"** antes de
pulsar *Install Now*.

Para comprobar que quedó instalado, abra PowerShell y escriba:

```bash
python --version
```

Debe aparecer `Python 3.10` o superior.

### 2.2 Descargar el proyecto

En la página del repositorio pulse **Code → Download ZIP** y descomprima el archivo. Si tiene Git
instalado, también puede usar:

```bash
git clone https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR.git
```

Luego entre a la carpeta del proyecto:

```bash
cd AutonomousVehicleCascadeControl-MPC-LQR
```

### 2.3 Crear el entorno de trabajo

El entorno de trabajo (*entorno virtual*) es una carpeta donde se guardan las librerías del
proyecto, separadas del resto del computador.

**Windows:**

```bash
python -m venv .venv
.venv\Scripts\activate
```

**Linux y macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Cuando el entorno está activo, la línea de la terminal empieza con `(.venv)`.

### 2.4 Instalar las librerías

```bash
python -m pip install -r requirements.txt
```

Descarga unos 100 MB y tarda pocos minutos.

### 2.5 Comprobar que todo funciona

```bash
python run.py configs/cascade.yaml --headless --time 5
```

Este comando simula 5 segundos sin abrir ventanas. Si al final aparece `Results written to ...`,
la instalación está lista.

> **Cada vez que abra una terminal nueva** para trabajar con el proyecto, entre a la carpeta
> (`cd ...`) y active el entorno (paso 2.3, segunda línea). No hace falta repetir los demás pasos.

## 3. Ver una simulación

Para ver el carrito en la ventana 3D de MuJoCo, use uno de estos comandos:

| Controlador | Comando |
|---|---|
| LQR | `python src/simulations/lqr_tracking/lqr_tracking.py` |
| MPC | `python src/simulations/mpc_tracking/mpc_tracking.py` |
| Cascada MPC + LQR | `python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py` |

Qué ocurre:

1. Se abre la ventana de MuJoCo con el carrito y el camino marcado con esferas verdes.
2. El carrito arranca solo y recorre el ocho una y otra vez.
3. La terminal muestra cómo va el recorrido y, al completar cada vuelta, qué tan bien la hizo
   (sección 5).
4. Para terminar, cierre la ventana. Aparece una gráfica de la peor vuelta, que también se guarda
   en la carpeta `results/`.

Una vuelta dura cerca de **12 s** con el LQR, **23 s** con el MPC y **31 s** con la cascada. Para
que aparezca la gráfica, deje correr al menos una vuelta completa.

![Simulación de la cascada: a la izquierda, la vista 3D de MuJoCo; a la derecha, el camino visto desde arriba.](figures/visor_mujoco.png)

**Cómo mover la cámara:**

| Acción | Cómo |
|---|---|
| Girar | Arrastrar con el botón izquierdo del ratón |
| Desplazar | Arrastrar con el botón derecho |
| Acercar o alejar | Rueda del ratón |
| Reiniciar la simulación | Tecla Retroceso (*Backspace*) |

**Opciones útiles** (se agregan al final del comando):

| Opción | Para qué |
|---|---|
| `--time 60` | Simular 60 segundos y terminar solo |
| `--headless` | Simular sin ventana, mucho más rápido |
| `--gif results/video.gif` | Grabar un video corto (GIF) del recorrido |

Ejemplo: `python src/simulations/mpc_tracking/mpc_tracking.py --time 40 --gif results/mpc.gif`

## 4. Usar la plataforma web

La plataforma web permite lanzar experimentos desde el navegador, elegir el controlador y cambiar
parámetros sin escribir código.

**1. Encender la plataforma.** En la terminal, con el entorno activo:

```bash
python -m app
```

Cuando aparezca `Uvicorn running on http://127.0.0.1:8000`, está lista. **No cierre esta terminal**
mientras use la plataforma.

**2. Abrir el navegador** en <http://127.0.0.1:8000>. Se abre la portada, que presenta los tres
controladores, las tres pistas y los últimos experimentos. El botón de la luna (o el sol), arriba a
la derecha, cambia entre tema claro y oscuro.

**3. Lanzar un experimento.** Pulse **Lanzar un experimento** (o **Nuevo experimento** en el menú):

1. Haga clic en las tarjetas para elegir el **controlador**, el **escenario**, *Ideal* (sin
   ruido) o *Gemelo digital* (con los sensores y el ruido del carrito real), y la **pista**: el
   *Ocho*, una *Circunferencia* o un *Óvalo con ondas* en zigzag.
2. Escriba el **tiempo simulado** (por ejemplo, 60 s para ver al menos una vuelta).
3. Si quiere, cambie algún parámetro y escriba una **etiqueta** para reconocer el experimento.
   Para ver el carrito en MuJoCo, marque **Grabar video de la simulación** (hasta 60 s).
4. Pulse **Lanzar experimento**.

**4. Ver el resultado.** La página muestra el avance y, al terminar, los indicadores principales
(RMS por vuelta, error máximo, vueltas y velocidad media), la tabla de resultados, las gráficas y
los botones para descargar los datos. El enlace **Historial** reúne todos los
experimentos realizados.

**Ver el carrito en MuJoCo.** Si marcó *Grabar video*, la página de resultados muestra el video
del recorrido en tiempo real: la vista 3D a la izquierda y el camino visto desde arriba a la
derecha. Además, el botón **Abrir en el visor de MuJoCo** repite el experimento en la ventana 3D de
MuJoCo, donde se puede mover la cámara (sección 3). Ese botón solo aparece cuando la plataforma
corre en el mismo computador.

**¿Dudas sobre un parámetro?** El enlace **Ayuda** del menú superior explica qué hace cada opción
y cada parámetro según el controlador elegido, y cómo leer los resultados. En el formulario, basta
con pasar el ratón sobre un parámetro para ver una descripción corta.

![Resultado de un experimento en la plataforma web.](figures/plataforma_resultado.png)

**Liberar espacio.** Cada experimento guarda sus datos, su gráfica y, si se grabó, su video
(varios MB). En el **Historial** se ve cuánto ocupan. El botón de la papelera de cada fila elimina
ese experimento, y **Eliminar todo el historial** borra todos los que ya terminaron. Antes de
borrar se pide confirmación; lo eliminado no se puede recuperar.

**5. Apagar la plataforma.** En la terminal, presione `Ctrl + C`.

La plataforma también se puede usar desde otros programas (Python, PowerShell); eso se explica en
el [manual de la API](MANUAL_API.md).

## 5. Entender los resultados

### 5.1 La medida principal: el error lateral

El **error lateral** es la distancia entre el carrito y el camino que debería seguir. Si el
carrito va justo encima del camino, el error es cero.

Para resumir una vuelta completa en un solo número se usa el **error lateral RMS**, una especie de
promedio del error durante toda la vuelta. **Cuanto más pequeño, mejor sigue el camino.**

Valores de referencia en el escenario ideal (promedio por vuelta):

| Controlador | Error RMS |
|---|---|
| LQR | 0.18 cm |
| MPC | 2.05 cm |
| Cascada MPC + LQR | 1.37 cm |

Los tres controladores no recorren exactamente el mismo escenario (cambian el tamaño del ocho y la
velocidad), así que estos números no son una comparación directa. La discusión completa está en
[los resultados](es/5_resultados.md).

### 5.2 Mensajes de la terminal

Durante la simulación aparece cada medio segundo una línea como esta:

```
[MPC+LQR] t= 12.50s | v=0.24 m/s | steer=  -8.3 deg | torque= 0.0031 N*m | e_lat=  0.85 cm
```

| Dato | Qué significa |
|---|---|
| `t` | Tiempo transcurrido en la simulación |
| `v` | Velocidad del carrito |
| `steer` | Cuánto están giradas las ruedas delanteras |
| `torque` | Fuerza que hacen los motores |
| `e_lat` | Error lateral en ese instante |

Al terminar cada vuelta aparece el resumen:

```
[LAP COMPLETE] #2 | lateral RMS error: 1.437 cm | samples: 15421
```

Es decir: vuelta número 2, error RMS de 1.437 cm.

### 5.3 La gráfica de la peor vuelta

Muestra el camino (línea azul discontinua) y lo que recorrió el carrito en la vuelta con más error
(línea roja). Donde las dos líneas se separan es donde al controlador le cuesta más, normalmente
en las curvas y en el cruce del centro.

![Ejemplo de gráfica de la peor vuelta (cascada MPC + LQR).](figures/worst_lap_mpc_lqr.png)

### 5.4 Archivos de resultados

Cuando se simula sin ventana (`--headless`) o desde la plataforma web, se guardan tres archivos:

| Archivo | Qué contiene | Se abre con |
|---|---|---|
| `timeseries.csv` | Todos los datos del recorrido, cada 2 milisegundos | Excel, MATLAB o Python |
| `summary.json` | El resumen: vueltas, errores y velocidad media | Cualquier editor de texto |
| `config.yaml` | Los parámetros exactos usados, para repetir el experimento | Cualquier editor de texto |

## 6. Cambiar un parámetro

La forma más fácil es la **plataforma web** (sección 4): el formulario muestra los parámetros
principales con sus valores, y basta con escribir uno nuevo. Cada parámetro tiene un **rango
permitido**, que aparece al pasar el ratón sobre él y en la Ayuda: por debajo del mínimo el carrito
deja de seguir el camino, así que la plataforma no acepta esos valores y explica cuál es el límite.

Sin la plataforma, se usan los **archivos de configuración** de la carpeta `configs/`. Son archivos
de texto que describen un experimento. Ejemplo para que la cascada vaya más despacio:

1. Copie `configs/cascade.yaml` con otro nombre, por ejemplo `configs/mi_prueba.yaml`.
2. Ábralo con un editor de texto (Bloc de notas, VS Code) y cambie el valor:

   ```yaml
   v_max_profile: 0.30          # antes: 0.38
   ```

3. Guarde y ejecute:

   ```bash
   python run.py configs/mi_prueba.yaml
   ```

Para simular sin ventana y guardar los resultados como archivos, agregue `--headless`.

Si un nombre está mal escrito, el programa se detiene y muestra la lista de nombres válidos. La
lista completa de parámetros y lo que hace cada uno está en
[ARQUITECTURA.md, sección 6](ARQUITECTURA.md#6-archivos-de-configuración).

## 7. Problemas frecuentes

| Problema | Solución |
|---|---|
| `python` no se reconoce como comando | Reinstale Python marcando **"Add python.exe to PATH"**, o use `py` en lugar de `python`. |
| PowerShell no deja activar el entorno (error de permisos o *execution policy*) | Ejecute una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelva a activarlo. |
| `ModuleNotFoundError: No module named '...'` (por ejemplo `mujoco` o `uvicorn`) | Faltan librerías o el entorno no está activo. Active el entorno (2.3) y ejecute `python -m pip install -r requirements.txt`. |
| `OSError: [WinError 4551] Una directiva de Control de aplicaciones bloqueó este archivo` | Windows (Control inteligente de aplicaciones o una política de la institución) bloqueó un archivo. Desde esta versión el proyecto omite los complementos opcionales de MuJoCo que Windows bloquee, porque no los usa. Si el error menciona otro archivo, revise *Seguridad de Windows → Control de aplicaciones y navegador → Control inteligente de aplicaciones*, o consulte con soporte técnico si el equipo es de la universidad. |
| La ventana de MuJoCo no abre o da un error de gráficos (OpenGL) | Actualice el controlador de la tarjeta de video, o simule sin ventana con `--headless`. |
| Aparece un texto largo sobre "Ipopt" al iniciar el MPC | Es un mensaje informativo normal; no es un error. |
| `No full lap completed - no worst-lap figure` | Cerró la ventana antes de completar una vuelta. Déjela correr más tiempo (sección 3). |
| El MPC va más lento que el tiempo real | Es normal en algunos computadores. Use `--headless` para obtener los resultados más rápido. |
| `unknown key ...` al usar un archivo de configuración | Un nombre está mal escrito. El mensaje muestra los nombres válidos. |
| `simulation became unstable ...` | La simulación se volvió inestable (pasa, por ejemplo, con el LQR en el gemelo digital). Es un resultado del experimento, no una falla del programa. |
| La página `http://127.0.0.1:8000` no abre | La plataforma no está encendida. Ejecute `python -m app` y deje esa terminal abierta. |
| El video aparece como GIF y con un aviso sobre `imageio-ffmpeg` | Falta esa librería. Ejecute `python -m pip install -r requirements.txt` y vuelva a encender la plataforma para obtener videos MP4. |
| "No se pudo grabar el video" en los resultados | El computador no permitió dibujar la escena 3D (por ejemplo, sin tarjeta gráfica o por un controlador desactualizado). El experimento se hizo igual; use el botón del visor o actualice el controlador de video. |
| El LQR se sale del camino en el gemelo digital | Con sus valores originales (torque máximo 0.08 N·m), el LQR puro se vuelve inestable con los sensores reales. La plataforma usa por defecto el ajuste torque máximo 0.01 N·m y velocidad 0.45 m/s; si lo cambió, use *Volver al ajuste recomendado*. Aun así, en el óvalo con ondas y en algunas semillas puede salirse por la deriva de la odometría. Desde la terminal: `python run.py configs/lqr_digital_twin_tuned.yaml`. |

Si el problema continúa, abra un *issue* en la pestaña **Issues** del repositorio con el comando que
ejecutó y el mensaje de error completo.

## 8. Referencia rápida

**Comandos más usados** (desde la carpeta del proyecto, con el entorno activo):

| Tarea | Comando |
|---|---|
| Activar el entorno (Windows) | `.venv\Scripts\activate` |
| Activar el entorno (Linux/macOS) | `source .venv/bin/activate` |
| Ver el LQR | `python src/simulations/lqr_tracking/lqr_tracking.py` |
| Ver el MPC | `python src/simulations/mpc_tracking/mpc_tracking.py` |
| Ver la cascada | `python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py` |
| Simular un archivo de configuración | `python run.py configs/cascade.yaml` |
| Ver el gemelo digital | `python run.py configs/cascade_digital_twin.yaml` |
| Ver la cascada en otra pista | `python run.py configs/cascade_circle.yaml` o `configs/cascade_wavy_oval.yaml` |
| Comparar los tres controladores | `python src/simulations/compare_controllers.py --time 120` |
| Encender la plataforma web | `python -m app` y abrir <http://127.0.0.1:8000> |
| Actualizar el proyecto (con Git) | `git pull` |

**Para saber más:**

| Documento | Contenido |
|---|---|
| [Manual de la API](MANUAL_API.md) | Usar la plataforma desde Python o PowerShell |
| [Arquitectura del software](ARQUITECTURA.md) | Cómo está organizado el código, todos los parámetros, el gemelo digital y las pruebas |
| [Plataforma web](PLATAFORMA_WEB.md) | Cómo funciona la plataforma y cómo publicarla en internet |
| [Cuadernos de Jupyter](../notebooks/README.md) | Explicaciones paso a paso con código y gráficas |
| [Teoría de los controladores](es/1_vehiculo_y_pista.md) | Modelo del vehículo, LQR, MPC, cascada y resultados |
| [Documento técnico (PDF)](LQR_MPC_Cascada_desarrollo_matematico.pdf) | Desarrollo matemático completo |
