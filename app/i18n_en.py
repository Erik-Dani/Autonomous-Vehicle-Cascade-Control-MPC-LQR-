"""English translation of every text of the web interface (key: the Spanish text in app/ui.py)."""

EN = {
    # ---------------------------------------------------------------- general
    "Plataforma MPC + LQR": "MPC + LQR Platform",
    "Experimentos de control en MuJoCo": "Control experiments in MuJoCo",
    "Inicio: Plataforma MPC + LQR": "Home: MPC + LQR Platform",
    "Saltar al contenido": "Skip to content",
    "Menú principal": "Main menu",
    "Inicio": "Home",
    "Nuevo experimento": "New experiment",
    "Historial": "History",
    "Ayuda": "Help",
    "API": "API",
    "Cambiar tema": "Change theme",
    "Cambiar a tema claro": "Switch to light theme",
    "Cambiar a tema oscuro": "Switch to dark theme",
    "Universidad de Antioquia · Simulación en MuJoCo": "Universidad de Antioquia · Simulation in MuJoCo",
    "Repositorio": "Repository",
    "Documentación de la API": "API documentation",
    "Página no encontrada": "Page not found",
    "La dirección no existe o cambió.": "The address does not exist or has changed.",
    "Volver al inicio": "Back to home",
    "Volver al historial": "Back to history",
    "Atención: ": "Note: ",
    "Descargar": "Download",
    "Experimento": "Experiment",
    "Resultados": "Results",
    "por defecto": "default",
    "Sí": "Yes",
    "No": "No",
    "Todos": "All",

    # ---------------------------------------------------------------- names
    "Cascada MPC + LQR": "MPC + LQR cascade",
    "LQR puro": "Pure LQR",
    "MPC puro": "Pure MPC",
    "Ideal (estado exacto)": "Ideal (exact state)",
    "Gemelo digital (sensores, servo y ruido)": "Digital twin (sensors, servo and noise)",
    "Ocho": "Figure eight",
    "Circunferencia": "Circle",
    "Óvalo con ondas": "Wavy oval",
    "En cola": "Queued",
    "Simulando": "Running",
    "Terminado": "Done",
    "Error": "Error",
    "mínimo comprobado en simulación": "minimum verified in simulation",
    "límite físico o matemático": "physical or mathematical limit",
    "Controlador": "Controller",
    "Escenario": "Scenario",
    "Pista": "Track",
    "Estado": "State",
    "Semilla": "Seed",
    "Gemelo digital": "Digital twin",

    # ---------------------------------------------------------------- parameters
    "Velocidad objetivo [m/s]": "Target speed [m/s]",
    "η, ganancia torque → aceleración": "η, torque → acceleration gain",
    "Torque máximo [N·m]": "Maximum torque [N·m]",
    "Anticipación [m]": "Look-ahead [m]",
    "Q: pesos de e_x, e_y, e_ψ, e_v": "Q: weights of e_x, e_y, e_ψ, e_v",
    "R: pesos de δ y τ": "R: weights of δ and τ",
    "Horizonte N [pasos]": "Horizon N [steps]",
    "Perfil: velocidad máxima [m/s]": "Profile: maximum speed [m/s]",
    "Perfil: velocidad mínima [m/s]": "Profile: minimum speed [m/s]",
    "Peso de la posición": "Position weight",
    "Peso del rumbo": "Heading weight",
    "Peso de la velocidad": "Speed weight",
    "Peso de la dirección": "Steering weight",
    "Peso de la aceleración": "Acceleration weight",
    "Peso de la variación de dirección": "Steering rate weight",
    "Peso de la variación de aceleración": "Acceleration rate weight",
    "MPC de velocidad: horizonte N": "Speed MPC: horizon N",
    "MPC: peso del error de velocidad": "MPC: speed error weight",
    "MPC: peso del torque": "MPC: torque weight",
    "LQI: peso del error lateral": "LQI: lateral error weight",
    "LQI: peso del error de rumbo": "LQI: heading error weight",
    "LQI: peso de la integral": "LQI: integral weight",
    "LQI: peso de la dirección": "LQI: steering weight",
    "Anticipación en recta [m]": "Look-ahead on straights [m]",
    "Anticipación en curva [m]": "Look-ahead on curves [m]",
    "Tamaño del ocho: semieje mayor [m]": "Size of the figure eight: semi-major axis [m]",
    "Radio de la circunferencia [m]": "Radius of the circle [m]",
    "Semieje horizontal del óvalo [m]": "Horizontal semi-axis of the oval [m]",
    "Semieje vertical del óvalo [m]": "Vertical semi-axis of the oval [m]",
    "Número de ondas": "Number of waves",
    "Amplitud de las ondas [m]": "Wave amplitude [m]",
    "Servo: frecuencia de actualización [Hz]": "Servo: update rate [Hz]",
    "Servo: banda muerta [°]": "Servo: dead band [°]",
    "Giroscopio: densidad de ruido [°/s/√Hz]": "Gyroscope: noise density [°/s/√Hz]",
    "Giroscopio: sesgo (σ) [°/s]": "Gyroscope: bias (σ) [°/s]",
    "Motor: ruido relativo": "Motor: relative noise",
    "Planta: variación de masa (σ relativa)": "Plant: mass variation (relative σ)",
    "Planta: variación de fricción (σ relativa)": "Plant: friction variation (relative σ)",

    # ---------------------------------------------------------------- results
    "Vueltas completas": "Full laps",
    "RMS medio por vuelta [cm]": "Mean RMS per lap [cm]",
    "RMS de la peor vuelta [cm]": "RMS of the worst lap [cm]",
    "RMS de toda la corrida [cm]": "RMS of the whole run [cm]",
    "Error lateral máximo [cm]": "Maximum lateral error [cm]",
    "Velocidad media [m/s]": "Mean speed [m/s]",
    "Error final de la estimación de posición [cm]": "Final position estimation error [cm]",
    "Se salió de la pista en t [s]": "Left the track at t [s]",
    "Inestabilidad numérica en t [s]": "Numerical instability at t [s]",
    "RMS medio por vuelta": "Mean RMS per lap",
    "Error lateral típico; menor es mejor": "Typical lateral error; lower is better",
    "RMS de toda la corrida": "RMS of the whole run",
    "No se completó una vuelta; menor es mejor": "No full lap was completed; lower is better",
    "Error lateral máximo": "Maximum lateral error",
    "El peor instante de la corrida": "The worst moment of the run",
    "Vueltas usadas para el RMS": "Laps used for the RMS",
    "Velocidad media": "Mean speed",
    "Promedio de toda la corrida": "Average of the whole run",

    # ---------------------------------------------------------------- home
    "Universidad de Antioquia · Control de vehículos autónomos":
        "Universidad de Antioquia · Autonomous vehicle control",
    "Experimente con ": "Experiment with ",
    "LQR, MPC y la cascada": "LQR, MPC and the cascade",
    " en un carrito autónomo": " on an autonomous car",
    "Una plataforma para lanzar simulaciones en MuJoCo desde el navegador: elija un controlador, una pista y un "
    "escenario, cambie sus parámetros y compare el error de seguimiento, la velocidad y el video de cada corrida.":
        "A platform to launch MuJoCo simulations from the browser: choose a controller, a track and a scenario, "
        "change their parameters and compare the tracking error, the speed and the video of each run.",
    "Lanzar un experimento": "Launch an experiment",
    "Cómo funciona": "How it works",
    "Pista en forma de ocho con los tres controladores recorriéndola":
        "Figure-eight track with the three controllers driving on it",
    "Controladores": "Controllers",
    "LQR, MPC y cascada MPC + LQR": "LQR, MPC and MPC + LQR cascade",
    "Pistas": "Tracks",
    "Ocho, circunferencia y óvalo con ondas": "Figure eight, circle and wavy oval",
    "Escenarios": "Scenarios",
    "Ideal y gemelo digital con sensores reales": "Ideal and digital twin with real sensors",
    "Mejor RMS por vuelta": "Best RMS per lap",
    "LQR en el escenario ideal": "LQR in the ideal scenario",
    "Tres controladores": "Three controllers",
    "Los tres siguen el mismo camino con el mismo carrito simulado. Cada uno tiene su propia configuración, así "
    "que conviene leer la ":
        "All three follow the same path with the same simulated car. Each one has its own configuration, so it is "
        "worth reading the ",
    "discusión de resultados": "discussion of results",
    " antes de comparar los números.": " before comparing the numbers.",
    "Simulación en MuJoCo del controlador {name}": "MuJoCo simulation of the {name} controller",
    "RMS por vuelta, escenario ideal": "RMS per lap, ideal scenario",
    "Probar este controlador": "Try this controller",
    "Tres pistas": "Three tracks",
    "Todas son circuitos cerrados, así que en todas se mide el error por vuelta. El punto naranja marca la salida "
    "y la dirección de recorrido.":
        "All of them are closed circuits, so the error per lap is measured on every one. The orange dot marks the "
        "start and the direction of travel.",
    "Ver los parámetros de las pistas": "See the track parameters",
    "Pone a prueba: ": "It tests: ",
    "Del formulario al resultado en cuatro pasos; no hace falta instalar nada en el navegador.":
        "From the form to the result in four steps; nothing needs to be installed in the browser.",
    "Elija": "Choose",
    "Controlador, escenario (ideal o gemelo digital) y pista.": "Controller, scenario (ideal or digital twin) and track.",
    "Ajuste": "Adjust",
    "Cambie los parámetros que quiera comparar; los rangos permitidos se comprueban antes de lanzar.":
        "Change the parameters you want to compare; the allowed ranges are checked before launching.",
    "Lance": "Launch",
    "Un experimento o un lote de semillas entra a una cola y la página muestra el avance de la simulación.":
        "An experiment or a batch of seeds enters a queue and the page shows the progress of the simulation.",
    "Analice": "Analyze",
    "Error por vuelta, gráficas, video de MuJoCo, comparación lado a lado y los datos en CSV para seguir "
    "trabajando.":
        "Error per lap, plots, MuJoCo video, side-by-side comparison and the data in CSV to keep working.",
    "Experimentos recientes": "Recent experiments",
    "Ver todo el historial": "See the whole history",
    "Todavía no hay experimentos. El primero tarda menos de un minuto con los valores por defecto.":
        "There are no experiments yet. The first one takes less than a minute with the default values.",
    "Lanzar el primero": "Launch the first one",
    "¿Listo para probar?": "Ready to try?",
    "La cascada con el escenario ideal es un buen punto de partida; después cambie un parámetro a la vez y "
    "compare en el historial.":
        "The cascade in the ideal scenario is a good starting point; then change one parameter at a time and "
        "compare in the history.",
    "Leer la ayuda": "Read the help",

    # ---------------------------------------------------------------- form
    "Elija el controlador y la pista, ajuste los parámetros y lance la simulación. El resultado queda guardado en "
    "el historial con todos sus archivos.":
        "Choose the controller and the track, adjust the parameters and launch the simulation. The result is saved "
        "in the history with all its files.",
    "Copia del experimento ": "Copy of experiment ",
    ": cambie lo que quiera comparar y vuelva a lanzarlo.": ": change what you want to compare and launch it again.",
    "No se pudo lanzar. ": "Could not launch. ",
    "Controlador, escenario y pista": "Controller, scenario and track",
    "¿Cuál elegir?": "Which one to choose?",
    "Duración y repetición": "Duration and repetition",
    "Tiempo simulado [s]": "Simulated time [s]",
    "Máximo {max} s. Una vuelta tarda de 8 a 35 s según la pista.":
        "At most {max} s. A lap takes 8 to 35 s depending on the track.",
    "Solo influye en el gemelo digital.": "Only matters in the digital twin.",
    "Repeticiones (semillas)": "Repetitions (seeds)",
    "1 = un experimento. De 2 a {max}: un lote con semillas consecutivas y su estadística (sin video).":
        "1 = one experiment. From 2 to {max}: a batch with consecutive seeds and its statistics (no video).",
    "Repite el mismo experimento con las semillas siguientes y resume media, desviación y corridas válidas.":
        "Repeats the same experiment with the following seeds and summarizes mean, standard deviation and valid "
        "runs.",
    "Etiqueta (opcional)": "Label (optional)",
    "p. ej. Qi = 80": "e.g. Qi = 80",
    "Para reconocerlo en el historial.": "To recognize it in the history.",
    "Grabar video de la simulación en MuJoCo (tarda más; máximo {max} s simulados)":
        "Record a video of the MuJoCo simulation (takes longer; at most {max} s simulated)",
    "Parámetros": "Parameters",
    "Pase el ratón sobre un parámetro para ver qué hace y qué valores se permiten. La ":
        "Hover over a parameter to see what it does and which values are allowed. The ",
    " lo explica con más detalle.": " explains it in more detail.",
    "El experimento entra a la cola y la página muestra el avance.":
        "The experiment enters the queue and the page shows its progress.",
    "Lanzar experimento": "Launch experiment",
    "¿Qué significa cada parámetro?": "What does each parameter mean?",
    "Valores permitidos: {range}.": "Allowed values: {range}.",
    "Ajuste aplicado.": "Setting applied.",
    "Volver al ajuste recomendado": "Back to the recommended setting",
    "Pista: {name}": "Track: {name}",
    "¿Qué pista elegir?": "Which track to choose?",
    "Parámetros del controlador ({name})": "Controller parameters ({name})",
    "Los valores mostrados son los de la configuración base ": "The values shown are those of the base configuration ",
    ". Los demás parámetros (y cualquier otro por medio de la API) conservan su valor por defecto.":
        ". The other parameters (and any other one through the API) keep their default value.",
    " ({n} números separados por coma)": " ({n} numbers separated by commas)",
    "valor no válido en «{label}»": "invalid value in «{label}»",
    "controlador, escenario o pista no válidos": "invalid controller, scenario or track",
    "tiempo, semilla o repeticiones no válidos": "invalid time, seed or repetitions",
    " (valor {i})": " (value {i})",
    "la velocidad mínima del perfil no puede ser mayor que la máxima":
        "the minimum speed of the profile cannot be greater than the maximum",
    "«{name}» debe estar {range} (se escribió {value})": "«{name}» must be {range} ({value} was written)",
    "«{name}» debe ser {range} (se escribió {value})": "«{name}» must be {range} ({value} was written)",
    "la curva más cerrada de la pista tiene un radio de {r} cm y el carrito necesita al menos {min} cm; use un "
    "tamaño mayor, menos ondas o una amplitud menor":
        "the tightest curve of the track has a radius of {r} cm and the car needs at least {min} cm; use a larger "
        "size, fewer waves or a smaller amplitude",
    "con video, el tiempo simulado debe ser de {max} s o menos": "with video, the simulated time must be {max} s or less",
    "las repeticiones deben estar entre 1 y {max}": "the repetitions must be between 1 and {max}",
    "un lote de varias semillas no graba video; deje 1 repetición para grabarlo":
        "a batch of several seeds does not record video; leave 1 repetition to record it",

    # ---------------------------------------------------------------- experiment page
    "Experimento {id}": "Experiment {id}",
    "Experimento no encontrado": "Experiment not found",
    "Puede que se haya borrado o que el enlace esté incompleto.": "It may have been deleted or the link is incomplete.",
    "{t} s simulados": "{t} s simulated",
    "Semilla {seed}": "Seed {seed}",
    "Esperando turno (hay {n} antes)": "Waiting for its turn ({n} ahead)",
    "Esperando turno": "Waiting for its turn",
    "Guardando el video...": "Saving the video...",
    "{pct} % del tiempo simulado": "{pct} % of the simulated time",
    " (grabando el video)": " (recording the video)",
    "Avance de la simulación": "Simulation progress",
    "error desconocido": "unknown error",
    "Volver a intentarlo con estos parámetros": "Try again with these parameters",
    "la simulación se volvió inestable a los {t} s": "the simulation became unstable at {t} s",
    "el carrito se salió del camino a los {t} s": "the car left the path at {t} s",
    "Los parámetros elegidos no permiten seguir el camino; pruebe valores más cercanos a los originales o una "
    "pista más suave. Es un resultado del experimento, no una falla.":
        "The chosen parameters do not allow following the path; try values closer to the original ones or a "
        "smoother track. It is a result of the experiment, not a failure.",
    "En este experimento {what}. ": "In this experiment {what}. ",
    "{t} s de cómputo": "{t} s of computation",
    "Ver el lote de semillas": "See the batch of seeds",
    "Simulación en MuJoCo": "MuJoCo simulation",
    "Todos los resultados": "All results",
    "¿Cómo leer estos resultados?": "How to read these results?",
    "Gráficas": "Plots",
    "Trayectoria, error lateral y velocidad": "Trajectory, lateral error and speed",
    "Descargas y siguiente paso": "Downloads and next step",
    "Repetir con otros parámetros": "Repeat with other parameters",
    "Ver el historial": "See the history",
    "Configuración completa usada": "Complete configuration used",
    "Animación de la simulación en MuJoCo": "Animation of the MuJoCo simulation",
    "Video en tiempo real: vista 3D de MuJoCo a la izquierda y el camino visto desde arriba a la derecha. ":
        "Real-time video: MuJoCo 3D view on the left and the path seen from above on the right. ",
    "Se guardó como GIF porque falta la librería imageio-ffmpeg. Para obtener un video MP4 (más liviano y con "
    "controles de reproducción), ejecute ":
        "It was saved as a GIF because the imageio-ffmpeg library is missing. To get an MP4 video (lighter and "
        "with playback controls), run ",
    " y vuelva a encender la plataforma.": " and start the platform again.",
    "No se pudo grabar el video en este computador (": "The video could not be recorded on this computer (",
    "). El experimento se hizo sin video; el botón del visor sigue disponible.":
        "). The experiment ran without video; the viewer button is still available.",
    "Este experimento se lanzó sin video. Para verlo, use ": "This experiment was launched without video. To see it, use ",
    " y marque «Grabar video».": " and tick «Record video».",
    "Abrir en el visor de MuJoCo": "Open in the MuJoCo viewer",
    "El visor de MuJoCo solo se puede abrir desde el computador donde corre la plataforma.":
        "The MuJoCo viewer can only be opened from the computer that runs the platform.",
    "No se pudo abrir el visor: {error}": "The viewer could not be opened: {error}",
    "Se abrió la ventana de MuJoCo en este computador. Muestra el mismo experimento en tiempo real y se cierra sola "
    "a los {t} s; también puede cerrarla antes.":
        "The MuJoCo window opened on this computer. It shows the same experiment in real time and closes by itself "
        "after {t} s; you can also close it earlier.",

    # ---------------------------------------------------------------- deleting
    "Eliminar": "Delete",
    "Eliminar este experimento": "Delete this experiment",
    "Eliminar «{label}»": "Delete «{label}»",
    "Eliminar el experimento {label}": "Delete the experiment {label}",
    "¿Eliminar el experimento «{label}» y todos sus archivos? No se puede deshacer.":
        "Delete the experiment «{label}» and all its files? This cannot be undone.",
    "No se puede eliminar mientras está en cola o simulando": "It cannot be deleted while queued or running",
    "Eliminar todo el historial": "Delete the whole history",
    "Eliminar mis experimentos": "Delete my experiments",
    "¿Eliminar TODOS los experimentos terminados y sus archivos (videos, datos y gráficas)? Los que están en cola o "
    "simulando se conservan. No se puede deshacer.":
        "Delete ALL finished experiments and their files (videos, data and plots)? Queued and running ones are "
        "kept. This cannot be undone.",
    "¿Eliminar todos SUS experimentos terminados y sus archivos? Los de otras personas y los que están en cola o "
    "simulando se conservan. No se puede deshacer.":
        "Delete all YOUR finished experiments and their files? Those of other people and the queued or running ones "
        "are kept. This cannot be undone.",
    "Eliminar está desactivado en este servidor.": "Deleting is disabled on this server.",
    "Eliminar experimentos está desactivado en este servidor.": "Deleting experiments is disabled on this server.",
    "Solo quien lanzó este experimento puede eliminarlo.": "Only whoever launched this experiment can delete it.",
    "Ese experimento ya no existe.": "That experiment no longer exists.",
    "No se puede eliminar un experimento que está en cola o simulando; espere a que termine.":
        "An experiment that is queued or running cannot be deleted; wait until it finishes.",
    "No se pudieron borrar todos los archivos: puede que uno esté abierto en otro programa (por ejemplo el video). "
    "Ciérrelo e intente de nuevo.":
        "Not every file could be deleted: one may be open in another program (for example the video). Close it "
        "and try again.",
    "Se eliminó {n} experimento": "{n} experiment was deleted",
    "Se eliminaron {n} experimentos": "{n} experiments were deleted",
    "y se liberaron {size}.": "and {size} were freed.",
    "{n} en cola o simulando se conservaron.": "{n} queued or running were kept.",
    "{n} no se pudieron borrar (¿hay un archivo abierto en otro programa?).":
        "{n} could not be deleted (is a file open in another program?).",
    "{n} experimento": "{n} experiment",
    "{n} experimentos": "{n} experiments",
    "{size} en disco": "{size} on disk",

    # ---------------------------------------------------------------- history
    "Historial de experimentos": "Experiment history",
    "Todos los experimentos lanzados desde esta página o por medio de la API, del más reciente al más antiguo. "
    "Marque varios para compararlos. Cada persona solo puede eliminar los suyos.":
        "Every experiment launched from this page or through the API, newest first. Tick several to compare them. "
        "Each person can only delete their own.",
    "Todos los experimentos lanzados desde esta página o por medio de la API, del más reciente al más antiguo. "
    "Marque varios para compararlos.":
        "Every experiment launched from this page or through the API, newest first. Tick several to compare them.",
    "Filtros del historial": "History filters",
    "Buscar": "Search",
    "etiqueta o id": "label or id",
    "Filtrar": "Filter",
    "Quitar filtros": "Clear filters",
    "Solo mis experimentos": "Only my experiments",
    "{n} experimento mostrado": "{n} experiment shown",
    "{n} experimentos mostrados": "{n} experiments shown",
    "de {total}": "of {total}",
    "Ningún experimento coincide con los filtros.": "No experiment matches the filters.",
    "Comparar seleccionados": "Compare selected",
    "Marque de 2 a {n} experimentos terminados.": "Tick 2 to {n} finished experiments.",
    "Seleccionar «{label}» para comparar": "Select «{label}» to compare",
    "Seleccionar": "Select",
    "Solo se pueden comparar experimentos terminados": "Only finished experiments can be compared",
    "lote": "batch",
    "Parte de un lote de semillas": "Part of a batch of seeds",
    "Todavía no hay experimentos": "There are no experiments yet",
    "Lance el primero: tarda menos de un minuto con los valores por defecto.":
        "Launch the first one: it takes less than a minute with the default values.",
    "t [s]": "t [s]",
    "RMS [cm]": "RMS [cm]",
    "Creado": "Created",
    "Acciones": "Actions",

    # ---------------------------------------------------------------- batches
    "Lote": "Batch",
    "Lote de {n} semillas": "Batch of {n} seeds",
    "Lote no encontrado": "Batch not found",
    "Puede que se hayan borrado sus corridas.": "Its runs may have been deleted.",
    "Semillas {a} a {b}": "Seeds {a} to {b}",
    "Simulando el lote": "Running the batch",
    "Corridas terminadas": "Finished runs",
    "{done} de {total} corridas terminadas": "{done} of {total} runs finished",
    "Corridas válidas": "Valid runs",
    "Sin salirse, estable y error máximo ≤ {cm} cm": "Stayed on the path, stable and maximum error ≤ {cm} cm",
    "Media ± desviación de las válidas": "Mean ± standard deviation of the valid runs",
    "Corridas": "Runs",
    "Corrida": "Run",
    "Resultado": "Result",
    "Error máx. [cm]": "Max. error [cm]",
    "Velocidad [m/s]": "Speed [m/s]",
    "Se salió en": "Left at",
    "Válida": "Valid",
    "No válida": "Not valid",
    "t = {t} s": "t = {t} s",
    "Comparar las corridas": "Compare the runs",
    "Comparar las primeras {n} corridas": "Compare the first {n} runs",
    "Repetir el lote con otros parámetros": "Repeat the batch with other parameters",
    "Las estadísticas usan solo las corridas válidas (criterio del cuaderno 05). En el escenario ideal no hay "
    "azar, así que todas las semillas dan el mismo resultado.":
        "The statistics use only the valid runs (criterion of notebook 05). The ideal scenario has no randomness, "
        "so every seed gives the same result.",

    # ---------------------------------------------------------------- comparison
    "Comparar experimentos": "Compare experiments",
    "Las mismas gráficas y medidas, lado a lado. Cada experimento tiene un color y un tipo de línea; la tabla dice "
    "cuál es cuál.":
        "The same plots and measures, side by side. Each experiment has a color and a line style; the table says "
        "which is which.",
    "{id} no existe": "{id} does not exist",
    "{id} todavía no ha terminado": "{id} has not finished yet",
    "se muestran solo los primeros {n}": "only the first {n} are shown",
    "Elija al menos dos experimentos terminados en el historial (casillas de la izquierda) y pulse «Comparar "
    "seleccionados».":
        "Choose at least two finished experiments in the history (boxes on the left) and press «Compare selected».",
    "Ir al historial": "Go to the history",
    "Medida": "Measure",
    "Corrida válida": "Valid run",
    "Parámetros cambiados respecto a la configuración base": "Parameters changed from the base configuration",
    "Tabla comparativa": "Comparison table",
    "Trayectorias, error lateral y velocidad de los experimentos comparados":
        "Trajectories, lateral error and speed of the compared experiments",
    "El camino de referencia aparece en gris discontinuo. ": "The reference path is drawn in dashed gray. ",
    "Descargar la figura (SVG)": "Download the figure (SVG)",
    "Datos en JSON: ": "Data in JSON: ",

    # ---------------------------------------------------------------- help
    "Qué hace cada opción del simulador y cada parámetro de los controladores. Los parámetros cambian según el "
    "controlador elegido.":
        "What each option of the simulator and each parameter of the controllers does. The parameters change with "
        "the chosen controller.",
    "Guía": "Guide",
    "Secciones de la ayuda": "Help sections",
    "Cómo empezar": "Getting started",
    "Opciones del experimento": "Experiment options",
    "Parámetros del controlador": "Controller parameters",
    "Comparar y lotes": "Comparing and batches",
    "Herramientas": "Tools",
    "Consejos": "Tips",
    "En ": "In ",
    ", elija el controlador y el escenario.": ", choose the controller and the scenario.",
    "Escriba el tiempo simulado (60 s permite ver al menos una vuelta) y, si quiere, cambie algún parámetro.":
        "Write the simulated time (60 s shows at least one lap) and, if you want, change a parameter.",
    "Pulse ": "Press ",
    " y espere a que termine.": " and wait until it finishes.",
    "Revise los resultados y las gráficas; compare con otros experimentos en el ":
        "Check the results and the plots; compare with other experiments in the ",
    "Consejo: ": "Tip: ",
    "Las tres pistas son circuitos cerrados, así que en todas se mide el error por vuelta. El punto naranja marca "
    "la salida y la dirección de recorrido con ":
        "The three tracks are closed circuits, so the error per lap is measured on all of them. The orange dot marks "
        "the start and the direction of travel with ",
    "Qué pone a prueba: ": "What it tests: ",
    "Parámetros de las pistas": "Track parameters",
    "Aparecen en el formulario según la pista elegida. Una pista con curvas más cerradas que 15 cm de radio no se "
    "acepta, porque el carrito no puede girar tanto.":
        "They appear in the form depending on the chosen track. A track with curves tighter than a 15 cm radius is "
        "not accepted, because the car cannot turn that much.",
    "Elija el controlador para ver sus parámetros:": "Choose the controller to see its parameters:",
    "Parámetros de ": "Parameters of ",
    " que se pueden cambiar en el formulario. Los efectos descritos son la tendencia habitual; conviene cambiar un "
    "parámetro a la vez y comparar con el historial. Cada parámetro tiene un rango permitido: el mínimo comprobado "
    "se obtuvo bajando el parámetro en simulación hasta que el carrito dejaba de seguir el ocho, con margen para "
    "que el resultado no dependa del computador; valores fuera del rango no se aceptan.":
        " that can be changed in the form. The effects described are the usual trend; it is best to change one "
        "parameter at a time and compare with the history. Each parameter has an allowed range: the verified "
        "minimum was found by lowering the parameter in simulation until the car stopped following the figure "
        "eight, with a margin so that the result does not depend on the computer; values out of range are not "
        "accepted.",
    "Estos parámetros aparecen solo con el escenario ": "These parameters only appear with the scenario ",
    ". Describen las imperfecciones del carrito real: sensores, servo, motor y diferencias físicas. Poner un valor "
    "en 0 elimina esa fuente de error, lo que permite ver cuánto influye cada una.":
        ". They describe the imperfections of the real car: sensors, servo, motor and physical differences. Setting "
        "a value to 0 removes that source of error, which shows how much each one matters.",
    "El ": "The ",
    "error lateral": "lateral error",
    " es la distancia entre el carrito y el camino. El ": " is the distance between the car and the path. The ",
    " resume ese error en un solo número, como un promedio: cuanto más pequeño, mejor.":
        " summarizes that error in a single number, like an average: the smaller, the better.",
    "Qué significa": "What it means",
    "Valores permitidos: ": "Allowed values: ",
    "por defecto: ": "default: ",
    "Si se aumenta: ": "If increased: ",
    "Si se disminuye: ": "If decreased: ",
}
