"""
Help texts of the web platform (Spanish).

One entry per option or parameter shown in the form. The keys of ``PARAMS``
and ``TWIN`` are the same paths used by ``app.ui.FIELDS`` / ``TWIN_FIELDS``,
so the help page, the tooltips of the form and the tests use a single source.

Each entry:
    what   what the option is, in plain words
    up     what usually happens when the value is increased
    down   what usually happens when the value is decreased
    tip    optional practical advice
"""

# short presentation of each controller (home page and form)
CONTROLLER_INFO = {
    "cascade": dict(
        tag="Versión final del proyecto",
        short="Dos lazos: un MPC decide la velocidad y un LQI corrige la dirección.",
        long="El MPC de velocidad anticipa las curvas y frena antes de entrar; el LQI de dirección, con "
             "acción integral, elimina el error lateral que queda. Es el diseño pensado para llevar al "
             "carrito real."),
    "lqr": dict(
        tag="Regulador lineal cuadrático",
        short="Una sola ley de control calcula a la vez el giro y el torque.",
        long="Linealiza el modelo del carrito alrededor del camino y obtiene la ganancia óptima que "
             "equilibra el error contra el esfuerzo. Con el estado exacto es el más preciso, pero es "
             "sensible al ruido del encoder."),
    "mpc": dict(
        tag="Control predictivo",
        short="En cada paso resuelve una optimización mirando varios pasos hacia adelante.",
        long="Predice el movimiento del carrito sobre un horizonte, elige la mejor secuencia de giro y "
             "aceleración y respeta los límites del servo y del motor. Es el más tolerante al ruido."),
}
SCENARIO_INFO = {
    "nominal": "El controlador conoce el estado exacto; motores y servo responden al instante.",
    "digital_twin": "Sensores reales (encoder y giroscopio), servo SG90, ruido y variaciones de la planta.",
}

GENERAL = [
    ("Controlador",
     "El \"cerebro\" que decide cómo girar y cuánto acelerar. Cada controlador tiene sus propios "
     "parámetros, que se explican más abajo.",
     "Empiece con la cascada (la versión final del proyecto) y compare después con el LQR y el MPC."),
    ("Escenario",
     "Ideal: el controlador conoce la posición exacta del carrito y los motores y el servo responden "
     "de inmediato. Gemelo digital: se agregan los sensores reales (encoder AS5600 y giroscopio), el "
     "servo SG90, ruido en los motores y pequeñas diferencias en la masa y la fricción, para parecerse "
     "más al carrito real.",
     "Compare el mismo controlador en los dos escenarios para ver cuánto empeora con el ruido."),
    ("Pista",
     "El camino que debe seguir el carrito: el ocho original del proyecto, una circunferencia o un "
     "óvalo con ondas en zigzag. Cada pista pone a prueba algo distinto (ver la sección Pistas).",
     "Los parámetros de los controladores se ajustaron en el ocho: en otras pistas el error puede "
     "aumentar, y eso es justamente lo que vale la pena medir."),
    ("Tiempo simulado",
     "Cuántos segundos dura la simulación (máximo 120 s). En el ocho, una vuelta dura cerca de 12 s "
     "con el LQR, 23 s con el MPC y 31 s con la cascada; en la circunferencia es más corta y en el "
     "óvalo con ondas, un poco más larga.",
     "Para obtener el error por vuelta, simule al menos una vuelta completa (60 s es un buen valor)."),
    ("Semilla",
     "Número que fija el azar de la simulación: el ruido de los sensores y del motor y las variaciones "
     "de masa y fricción. Con la misma semilla el resultado se repite exactamente; con otra semilla "
     "se obtiene una realización distinta del ruido, como si fuera otro día de pruebas con otro "
     "carrito parecido. Solo influye en el gemelo digital; en el escenario ideal no hay azar. Debe "
     "ser un número entero mayor o igual a 0.",
     "Para saber si un resultado es confiable, repita el experimento con varias semillas "
     "(por ejemplo 1, 2 y 3) y compare."),
    ("Video",
     "Graba la simulación en MuJoCo en tiempo real: la vista 3D del carrito y el camino visto desde "
     "arriba. El video aparece en la página de resultados y se puede descargar. Grabar hace que la "
     "simulación tarde más, por eso solo se permite hasta 60 s simulados.",
     "Si la plataforma corre en su propio computador, el botón «Abrir en el visor de MuJoCo» de la "
     "página de resultados abre además la ventana 3D interactiva, donde se puede mover la cámara."),
    ("Etiqueta",
     "Texto libre para reconocer el experimento en el historial, por ejemplo \"Qi = 80\".",
     "Escriba en la etiqueta qué cambió respecto al experimento anterior."),
    ("Repeticiones",
     "Cuántas veces se repite el mismo experimento, cada vez con la semilla siguiente (si la semilla es "
     "3 y las repeticiones 5, se usan las semillas 3 a 7). Con 1 se lanza un solo experimento; con 2 a "
     "10 se lanza un lote y la plataforma resume cuántas corridas fueron válidas y la media y la "
     "desviación de sus resultados.",
     "Tiene sentido en el gemelo digital, donde cada semilla da un ruido distinto. En el escenario ideal "
     "todas las semillas dan el mismo resultado."),
]

PARAMS = {
    # ------------------------------------------------------------------ LQR
    "lqr": {
        "params.v_target": dict(
            what="Velocidad constante a la que el LQR intenta llevar el carrito.",
            up="El carrito va más rápido y las vueltas son más cortas, pero le cuesta más seguir las curvas.",
            down="El carrito va más despacio y sigue el camino con más precisión.",
            tip="La velocidad real se estabiliza cerca de 0.6 m/s con el valor por defecto, porque el "
                "modelo interno del LQR usa η = 8 en lugar del valor calibrado (≈ 261)."),
        "params.eta": dict(
            what="Ganancia η del modelo interno: cuánta aceleración cree el controlador que produce "
                 "cada unidad de torque.",
            up="El controlador cree que el carrito acelera con facilidad y pide menos torque.",
            down="El controlador cree que el carrito acelera poco y pide más torque.",
            tip="Afecta solo lo que el controlador cree, no al carrito simulado."),
        "params.max_torque": dict(
            what="Torque máximo que el controlador puede pedir a los motores traseros.",
            up="Acelera y frena con más fuerza (el límite físico del motor es 0.098 N·m).",
            down="Acelera y frena con más suavidad, pero puede no alcanzar la velocidad deseada."),
        "params.lookahead": dict(
            what="Distancia, medida sobre el camino, a la que está el punto que el carrito intenta "
                 "alcanzar.",
            up="Movimiento más suave, pero el carrito tiende a cortar las curvas.",
            down="Sigue el camino más de cerca, pero la dirección se vuelve más nerviosa."),
        "params.Q": dict(
            what="Cuatro pesos que dicen cuánto importa cada error: avance (e_x), desvío lateral (e_y), "
                 "rumbo (e_ψ) y velocidad (e_v). Se escriben separados por comas.",
            up="Subir un peso hace que el controlador corrija ese error con más fuerza.",
            down="Bajar un peso hace que ese error importe menos.",
            tip="El segundo valor (desvío lateral) es el que más influye en el error lateral."),
        "params.R": dict(
            what="Dos pesos que dicen cuánto \"cuesta\" usar la dirección (δ) y el torque (τ).",
            up="Acciones más suaves y moderadas, con correcciones más lentas.",
            down="Acciones más bruscas y correcciones más rápidas."),
    },
    # ------------------------------------------------------------------ MPC
    "mpc": {
        "params.horizon": dict(
            what="Cuántos pasos hacia adelante predice el MPC. Cada paso dura 50 ms, así que 12 pasos "
                 "equivalen a mirar 0.6 s hacia adelante.",
            up="Anticipa mejor las curvas, pero cada cálculo tarda más y la simulación va más lenta.",
            down="Cálculo más rápido, pero reacciona más tarde a las curvas."),
        "params.eta": dict(
            what="Ganancia η del modelo interno del MPC: convierte la aceleración que planea en el "
                 "torque que envía a los motores y define los límites de aceleración.",
            up="Envía menos torque para la misma aceleración planeada.",
            down="Envía más torque para la misma aceleración planeada.",
            tip="Afecta solo lo que el controlador cree, no al carrito simulado."),
        "params.v_max_profile": dict(
            what="Velocidad de referencia en los tramos más abiertos del camino.",
            up="Recorre más rápido las partes rectas.",
            down="Recorre más despacio las partes rectas."),
        "params.v_min_profile": dict(
            what="Velocidad de referencia en las curvas más cerradas.",
            up="Entra más rápido a las curvas; puede aumentar el error.",
            down="Toma las curvas más despacio y con más precisión."),
        "params.weights.Q_pos": dict(
            what="Peso del error de posición (distancia al camino) dentro de la predicción.",
            up="Prioriza mantenerse sobre el camino.",
            down="Tolera más distancia al camino a cambio de otros objetivos."),
        "params.weights.Q_yaw": dict(
            what="Peso del error de rumbo (hacia dónde apunta el carrito respecto al camino).",
            up="Mantiene mejor la orientación del camino.",
            down="Tolera más diferencia de orientación."),
        "params.weights.Q_v": dict(
            what="Peso del error de velocidad respecto al perfil de velocidad.",
            up="Sigue con más fidelidad la velocidad deseada.",
            down="Permite desviarse de la velocidad deseada para mejorar la trayectoria."),
        "params.weights.R_steer": dict(
            what="Costo de girar la dirección.",
            up="Gira menos y con más suavidad.",
            down="Gira con más libertad."),
        "params.weights.R_accel": dict(
            what="Costo de acelerar o frenar.",
            up="Acelera y frena con más suavidad.",
            down="Acelera y frena con más libertad."),
        "params.weights.R_dsteer": dict(
            what="Costo de cambiar la dirección de un paso al siguiente.",
            up="La dirección cambia de forma más suave y gradual.",
            down="La dirección puede cambiar de golpe; puede aparecer vibración (zigzag)."),
        "params.weights.R_daccel": dict(
            what="Costo de cambiar la aceleración de un paso al siguiente.",
            up="El torque cambia de forma más suave.",
            down="El torque puede cambiar de golpe (acelerar y frenar alternadamente)."),
    },
    # -------------------------------------------------------------- cascade
    "cascade": {
        "params.horizon": dict(
            what="Pasos que predice el MPC de velocidad (lazo externo). Cada paso dura 20 ms, así que "
                 "10 pasos equivalen a mirar 0.2 s hacia adelante.",
            up="Anticipa antes los cambios de velocidad del perfil.",
            down="Reacciona más tarde a los cambios de velocidad."),
        "params.eta": dict(
            what="Ganancia η (torque → aceleración) que usa el MPC de velocidad. 260.8 es el valor "
                 "calibrado del carrito simulado.",
            up="El MPC cree que el carrito acelera con facilidad y pide menos torque.",
            down="El MPC cree que el carrito acelera poco y pide más torque.",
            tip="Si se aleja mucho del valor calibrado, el control de velocidad pierde precisión."),
        "params.q_v": dict(
            what="Peso del error de velocidad en el MPC de velocidad.",
            up="Sigue con más fuerza la velocidad deseada.",
            down="Sigue la velocidad deseada con más holgura."),
        "params.r_u": dict(
            what="Costo de usar torque en el MPC de velocidad.",
            up="Torque más moderado y cambios de velocidad más lentos.",
            down="Torque más agresivo y cambios de velocidad más rápidos."),
        "params.v_max_profile": dict(
            what="Velocidad de referencia en los tramos más abiertos del camino.",
            up="Recorre más rápido las partes rectas.",
            down="Recorre más despacio las partes rectas."),
        "params.v_min_profile": dict(
            what="Velocidad de referencia en las curvas más cerradas.",
            up="Entra más rápido a las curvas; puede aumentar el error.",
            down="Toma las curvas más despacio y con más precisión."),
        "params.Q_lat": dict(
            what="Peso del error lateral en el control de dirección (LQI, lazo interno).",
            up="Corrige con más fuerza la distancia al camino.",
            down="Corrige la distancia al camino con más suavidad."),
        "params.Q_yaw": dict(
            what="Peso del error de rumbo en el control de dirección.",
            up="Mantiene mejor la orientación del camino.",
            down="Tolera más diferencia de orientación."),
        "params.Qi": dict(
            what="Peso de la integral (la suma acumulada) del error lateral. Sirve para eliminar un "
                 "desvío pequeño que se mantiene en el tiempo.",
            up="Elimina antes los desvíos persistentes; si es muy alto, puede producir oscilaciones.",
            down="Respuesta más tranquila, pero puede quedar un pequeño desvío constante."),
        "params.R": dict(
            what="Costo de girar la dirección en el control de dirección.",
            up="Gira con más suavidad y corrige más lento.",
            down="Gira con más decisión y corrige más rápido."),
        "params.lookahead_straight": dict(
            what="Distancia de anticipación en los tramos abiertos del camino.",
            up="Movimiento más suave en las rectas.",
            down="Sigue más de cerca el camino en las rectas."),
        "params.lookahead_curve": dict(
            what="Distancia de anticipación en las curvas cerradas. Entre una recta y una curva, el "
                 "valor pasa de forma gradual de uno al otro.",
            up="Curvas más suaves, pero tiende a cortarlas.",
            down="Sigue más de cerca la curva, con una dirección más nerviosa."),
    },
}

SHAPES = {
    "figure_eight": dict(
        name="Ocho",
        what="La pista original del proyecto (lemniscata de Bernoulli): dos curvas en sentidos "
             "opuestos unidas por un cruce en el centro.",
        tests="Curvas a izquierda y derecha y el cambio de sentido en el cruce. Es la referencia para "
              "comparar con los resultados del proyecto."),
    "circle": dict(
        name="Circunferencia",
        what="Una curva de radio constante, siempre hacia el mismo lado.",
        tests="El error de régimen: si el controlador deja un desvío fijo respecto al camino. Es útil "
              "para ver el efecto de la integral del LQI (Qi) en la cascada."),
    "wavy_oval": dict(
        name="Óvalo con ondas",
        what="Un óvalo al que se le suman ondas en zigzag a lo largo de todo el recorrido.",
        tests="Cambios de sentido rápidos y seguidos. Es donde más se nota la capacidad de anticipar "
              "las curvas (el MPC) y la suavidad de la dirección."),
}

TRACK = {
    "track.scale": dict(
        what="Tamaño del ocho: distancia del centro al extremo de cada lazo.",
        up="Pista más grande y curvas más abiertas (más fáciles).",
        down="Pista más pequeña y curvas más cerradas (más difíciles)."),
    "track.radius": dict(
        what="Radio de la circunferencia.",
        up="Curva más abierta y vuelta más larga.",
        down="Curva más cerrada; por debajo de 15 cm el carrito no puede girar tanto y la plataforma "
             "no acepta el experimento."),
    "track.semi_axis_x": dict(
        what="Medio ancho del óvalo, en la dirección horizontal.",
        up="Óvalo más largo y extremos más cerrados.",
        down="Óvalo más corto."),
    "track.semi_axis_y": dict(
        what="Medio alto del óvalo, en la dirección vertical.",
        up="Óvalo más redondo y extremos más abiertos.",
        down="Óvalo más aplanado y extremos más cerrados."),
    "track.waves": dict(
        what="Cuántas ondas (zigzags) tiene el recorrido completo. Debe ser un número entero.",
        up="Ondas más cortas y seguidas: curvas más cerradas y más difíciles.",
        down="Ondas más largas y suaves; con 0 queda un óvalo liso."),
    "track.amplitude": dict(
        what="Cuánto se aparta cada onda del óvalo, hacia afuera y hacia adentro.",
        up="Zigzag más pronunciado y curvas más cerradas.",
        down="Zigzag más suave; con 0 queda un óvalo liso.",
        tip="Si la curva más cerrada queda por debajo de 15 cm de radio, la plataforma avisa y no "
            "lanza el experimento."),
}

TWIN = {
    "uncertainty.servo.update_rate_hz": dict(
        what="Cuántas veces por segundo el servo de la dirección recibe una orden nueva. Un servo SG90 "
             "analógico funciona a 50 Hz.",
        up="La dirección responde casi sin retardo.",
        down="La dirección recibe las órdenes con retardo; el carrito puede serpentear.",
        tip="Es la fuente de error que más afecta a la cascada: compare 50 Hz con 200 Hz."),
    "uncertainty.servo.deadband_deg": dict(
        what="Banda muerta: cambios de ángulo más pequeños que este valor no mueven el servo.",
        up="Se pierden las correcciones pequeñas de dirección.",
        down="El servo responde también a correcciones pequeñas."),
    "uncertainty.gyro.noise_density_dps": dict(
        what="Ruido del giroscopio de la IMU, que mide qué tan rápido gira el carrito (hoja de datos "
             "del MPU-6050).",
        up="La estimación del rumbo es más ruidosa.",
        down="La estimación del rumbo es más limpia."),
    "uncertainty.gyro.bias_std_dps": dict(
        what="Sesgo del giroscopio: un pequeño error constante en la medición de giro. Su valor "
             "cambia con cada semilla.",
        up="La posición estimada se aleja más rápido de la real (deriva).",
        down="La estimación de posición se mantiene más tiempo cerca de la real."),
    "uncertainty.motor.noise_rel": dict(
        what="Ruido del motor: variación aleatoria del torque entregado (0.02 = 2 %).",
        up="La velocidad varía más.",
        down="El motor entrega el torque pedido con más exactitud."),
    "uncertainty.plant.mass_std": dict(
        what="Variación de la masa del carrito respecto al modelo (0.05 = 5 %). Cada semilla sortea "
             "una masa distinta.",
        up="Las diferencias entre el carrito y el modelo del controlador son mayores.",
        down="El carrito se parece más al modelo."),
    "uncertainty.plant.friction_std": dict(
        what="Variación de la fricción con el suelo (0.10 = 10 %). Cada semilla sortea una fricción "
             "distinta.",
        up="El agarre de las llantas cambia más entre una simulación y otra.",
        down="El agarre es más parecido al del modelo."),
}

RESULTS = [
    ("laps", "Vueltas completas a la pista durante la simulación."),
    ("mean_lap_rms_cm", "Error lateral RMS promedio de las vueltas completas: la medida principal. "
                        "Cuanto más pequeño, mejor sigue el carrito el camino."),
    ("worst_lap_rms_cm", "Error lateral RMS de la peor vuelta."),
    ("rms_cm", "Error lateral RMS de toda la simulación (sin los primeros 2 s). Sirve aunque no haya "
               "vueltas completas."),
    ("max_abs_error_cm", "La mayor distancia entre el carrito y el camino en toda la simulación."),
    ("mean_speed", "Velocidad promedio del carrito."),
    ("final_estimation_error_cm", "Diferencia entre dónde cree el controlador que está el carrito y "
                                  "dónde está de verdad, al final. Es 0 en el escenario ideal."),
    ("lost_track_at_s", "Momento en que el carrito se salió del camino (más de 30 cm de error). "
                        "Aparece \"—\" si no se salió."),
    ("unstable_at_s", "Momento en que la simulación se volvió inestable y se detuvo. Aparece \"—\" "
                      "si todo fue normal."),
]

TOOLS = [
    ("Nuevo experimento", "Formulario para elegir el controlador, el escenario y los parámetros, y "
                          "lanzar la simulación."),
    ("Historial", "Lista de todos los experimentos, con su estado y su error RMS. Un clic en el "
                  "nombre abre los resultados."),
    ("Filtros", "Encima del historial: buscar por etiqueta o id y filtrar por controlador, escenario, "
                "pista, estado o solo los experimentos propios."),
    ("Comparar", "Marque de 2 a 6 experimentos terminados en el historial y pulse «Comparar "
                 "seleccionados»: las gráficas quedan superpuestas y una tabla muestra lado a lado sus "
                 "parámetros y resultados."),
    ("Lotes", "Con «Repeticiones» mayor que 1, el mismo experimento se lanza con varias semillas y su "
              "página resume las corridas válidas, la media y la desviación."),
    ("Eliminar", "La papelera de cada fila del historial borra ese experimento con todos sus archivos, y "
                 "«Eliminar mis experimentos» borra todos los propios ya terminados. Cada persona solo "
                 "puede eliminar los experimentos que lanzó desde su navegador; en el computador que corre "
                 "la plataforma se pueden eliminar todos. Sirve para liberar espacio en el disco (los videos "
                 "son lo que más ocupa). Pide confirmación y no se puede deshacer."),
    ("Repetir con otros parámetros", "Botón en la página de resultados que abre el formulario con los "
                                     "mismos valores, para cambiar solo lo que se quiera comparar."),
    ("Descargas", "timeseries.csv (todos los datos del recorrido, cada 2 ms), summary.json (el "
                  "resumen de resultados) y config.yaml (la configuración exacta, para repetir el "
                  "experimento con run.py)."),
    ("Video y visor de MuJoCo", "En la página de resultados: el video del recorrido (si se marcó «Grabar "
                                "video») y, cuando la plataforma corre en el mismo computador, el botón "
                                "«Abrir en el visor de MuJoCo», que repite el experimento en la ventana 3D "
                                "interactiva (girar con el ratón, acercar con la rueda)."),
    ("API", "Página /docs para usar la plataforma desde otros programas (Python, PowerShell). Se "
            "explica en el manual de la API."),
]

LQR_TWIN = ("El LQR puro, con sus valores originales (torque máximo 0.08 N·m y velocidad 0.5 m/s), se vuelve "
            "inestable en el gemelo digital. Allí la "
            "velocidad que ve el controlador viene del encoder AS5600 de la rueda trasera, con un retardo de unos "
            "10 ms, y su lazo de velocidad no lo tolera: el torque salta de un límite al otro (±0.08 N·m), la "
            "rueda patina, la velocidad medida deja de ser confiable y el carrito pierde el control (cuaderno 05: "
            "0 de 5 corridas válidas). Es un resultado del proyecto, no una falla de la plataforma.")
LQR_TWIN_FIX = ("Por eso la plataforma usa en este escenario el ajuste torque máximo 0.01 N·m y velocidad "
                "objetivo 0.45 m/s: el torque ya no satura, la rueda no patina y el LQR completa la mayoría de "
                "las corridas en el ocho (de 6 a 7 de cada 10 semillas, según el computador) y todas en la "
                "circunferencia. Las que fallan se deben a la deriva "
                "de la odometría, que afecta a todos los controladores; en el óvalo con ondas, que exige más, "
                "el LQR sigue fallando en la mayoría de las semillas.")
COMPARE_BATCH = [
    ("Comparar experimentos",
     "En el historial, marque de 2 a 6 experimentos terminados y pulse «Comparar seleccionados». La "
     "página superpone sus trayectorias, errores laterales y velocidades (cada uno con un color y un tipo "
     "de línea) y muestra una tabla con sus parámetros cambiados y sus resultados lado a lado."),
    ("Lotes de semillas",
     "En el formulario, «Repeticiones» mayor que 1 lanza el mismo experimento con semillas "
     "consecutivas. La página del lote muestra cuántas corridas fueron válidas y la media ± desviación "
     "de sus resultados, y permite compararlas."),
    ("Corrida válida",
     "Una corrida es válida si el carrito no se salió del camino, la simulación fue estable y el error "
     "lateral nunca superó 30 cm (el mismo criterio del cuaderno 05). Las estadísticas de un lote usan "
     "solo las corridas válidas."),
]

LQR_TWIN_PRESET = {"params.max_torque": 0.01, "params.v_target": 0.45}

TIPS = [
    "Cambie un solo parámetro a la vez y anote el cambio en la etiqueta.",
    "Simule al menos una vuelta completa para que aparezca el error por vuelta.",
    "En el gemelo digital, use un lote de varias semillas antes de sacar conclusiones.",
    "Para comparar controladores o ajustes, márquelos en el historial y use «Comparar seleccionados».",
    "Use \"Repetir con otros parámetros\" para partir siempre del mismo experimento base.",
    "Si el carrito se sale del camino o la simulación se vuelve inestable, vuelva a un valor "
    "cercano al original: la plataforma lo registra como resultado, no como falla.",
    "Con sus valores originales, el LQR puro se vuelve inestable en el gemelo digital; con el ajuste "
    "recomendado (torque máximo 0.01 N·m y velocidad objetivo 0.45 m/s) sí completa el recorrido "
    "en la mayoría de las semillas.",
]
