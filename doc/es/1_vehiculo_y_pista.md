# 1. Modelo del vehículo y pista de referencia

[English](../1_vehicle_and_course.md) · [Volver al README](../../README_es.md)

## 1.1 Planta en MuJoCo

La planta es un carro Ackermann pequeño descrito en [`models/ackermann_car.xml`](../../models/ackermann_car.xml),
simulado en MuJoCo (integrador RK4, $\Delta t_{sim} = 2$ ms, es decir 500 Hz).

| Elemento | Valor |
|---|---|
| Chasis | caja de 90 x 50 x 10 mm, 0.32 kg |
| Distancia entre ejes $L$ | 0.070 m (ejes a $\pm 0.035$ m del origen del chasis) |
| Ruedas | radio 15 mm, fricción 0.8 |
| Dirección | 2 servos de posición (tipo SG90), $kp = 0.6$, rango $\pm 0.52$ rad ($\pm 30°$) |
| Tracción | 2 motores de torque en las ruedas traseras, rango $\pm 0.098$ N·m |
| Sensores | IMU (acelerómetro + giroscopio), encoder en rueda trasera (tipo AS5600) |

Vector de control que se envía en cada paso de física:

```
ctrl = [delta_izq, delta_der, tau_izq, tau_der]   # mismo delta en ambos servos, mismo tau en ambos motores
```

## 1.2 Modelo cinemático de bicicleta

El vehículo real tiene geometría Ackermann: las dos ruedas delanteras giran en ángulos
ligeramente distintos para que las cuatro ruedas rueden alrededor del mismo centro instantáneo de
giro. Modelar las cuatro ruedas de forma explícita obligaría a manejar dos ángulos de dirección y
complicaría bastante la linealización que necesitan el LQR y el LQI. A las velocidades de este
proyecto (por debajo de 1 m/s) tampoco mejoraría la precisión de forma notable. Por eso las dos
ruedas delanteras se colapsan en una sola rueda virtual con un único ángulo $\delta$. Los servos
reciben el mismo $\delta$ en ambas ruedas, sin corrección Ackermann diferencial, lo que es consistente
con esta simplificación.

Todos los controladores usan el modelo cinemático de bicicleta referido al **eje trasero**:

$$
\dot x = v\cos\psi,\qquad
\dot y = v\sin\psi,\qquad
\dot\psi = \frac{v}{L}\tan\delta,\qquad
\dot v = a
$$

El *freejoint* de MuJoCo entrega la pose del origen del chasis, que está en el punto medio
entre ejes. Por eso se traslada al eje trasero antes de pasarla a cualquier controlador
([`mujoco_car.rear_axle_pose`](../../src/components/vehicle/mujoco_car.py)):

$$
x_r = x_{cg} - l_r\cos\psi,\qquad y_r = y_{cg} - l_r\sin\psi,\qquad l_r = 0.035\ \text{m}
$$

De dónde sale la ecuación de la tasa de giro: con $\delta$ constante, la rueda virtual traza un círculo
de radio $R = L/\tan\delta$ alrededor del centro instantáneo de giro, así que
$\dot\psi = v/R = (v/L)\tan\delta$. El modelo es válido mientras no haya deslizamiento lateral
significativo, algo razonable a estas velocidades y radios de curvatura.

### Ganancia torque → aceleración $\eta$

El actuador es un motor de torque, pero los modelos están escritos en términos de aceleración
longitudinal. Las une una sola ganancia empírica:

$$
a = \eta\,\tau
$$

$\eta$ se identificó aplicando torque al modelo de MuJoCo y midiendo la aceleración resultante.
Su historia explica por qué los ejemplos usan valores distintos:

1. **$\eta = 8.0$**: valor de diseño heredado, nunca verificado contra la física.
2. **$\eta \approx 115.6$**: primera calibración. Llevaba el carro a 9–13 m/s con torque sostenido,
   entre 15 y 20 veces por encima del rango real de operación. En ese régimen el modelo de contacto
   de MuJoCo deja de disipar energía correctamente: al cortar el torque la velocidad medida *seguía
   subiendo*, lo que daba un coeficiente de arrastre negativo, físicamente imposible.
3. **$\eta \approx 260.8$**: recalibración dentro del rango real (0.05–0.6 m/s), con torques pequeños y
   ventanas de medición cortas. La dispersión entre mediciones es menor al 0.2 % y no hace falta un
   término de arrastre: una prueba de *coast-down* en ese rango mostró la velocidad prácticamente
   constante al cortar el torque.

El procedimiento del paso 3 está implementado en
[`calibrate_eta.py`](../../src/simulations/calibrate_eta/calibrate_eta.py), que da
$\eta \approx 261.2$ con una dispersión de 0.18 % (a menos de 0.2 % del valor reportado, 260.8).

| Ejemplo | $\eta$ en el código |
|---|---|
| LQR puro | 8.0 (sin recalibrar) |
| MPC puro | 115.6 |
| Cascada | 260.8 |

> **Nota.** El MPC puro no se recalibró: el script final `main_simulation_MPC_Vm.py`, que este
> repositorio reproduce exactamente, usa `ETA = 115.6`. Solo la cascada usa el valor recalibrado.
> El valor se puede cambiar en
> [`mpc_tracking.py`](../../src/simulations/mpc_tracking/mpc_tracking.py).

## 1.3 Pista de referencia: el ocho

La trayectoria es una lemniscata de Bernoulli ([`figure_eight.py`](../../src/components/course/figure_eight.py)):

$$
x(t) = \frac{a\cos t}{1+\sin^2 t},\qquad
y(t) = \frac{a\sin t\cos t}{1+\sin^2 t},\qquad t\in[0,2\pi]
$$

No tiene tramos realmente rectos, la curvatura cambia de signo en el cruce central y el
cruce es una trampa para una búsqueda ingenua del punto más cercano.

| Ejemplo | Puntos | Escala $a$ | Sentido |
|---|---|---|---|
| LQR puro | 400 | 1.4 | invertido |
| MPC puro | 400 | 1.3 | reflejado en $y$ |
| Cascada | 900 | 1.3 | invertido, arrancando en el punto más a la derecha |

### Otras pistas

Además del ocho, [`tracks.py`](../../src/components/course/tracks.py) genera dos circuitos
cerrados más, que se eligen con `track.shape`:

* **Circunferencia** (`circle`) de radio $R$: curvatura constante $\kappa = 1/R$. Muestra el error
  de régimen (un desvío que no desaparece) y el efecto de la integral del LQI.
* **Óvalo con ondas** (`wavy_oval`): una elipse de semiejes $a_x, a_y$ a la que se suma una onda
  senoidal a lo largo de su normal $\hat{n}(s)$, distribuida de manera uniforme en la longitud de
  arco $s \in [0, P)$:

$$
\mathbf{p}(s) = \mathbf{e}(s) + A \sin\!\left(\frac{2\pi n s}{P}\right)\hat{n}(s),
$$

  con $n$ ondas (entero, para que el circuito cierre) de amplitud $A$. Produce cambios de sentido
  rápidos y seguidos.

Todas las pistas se remuestrean con puntos equidistantes, y se rechaza cualquier pista cuya curva
más cerrada tenga un radio menor que 15 cm: el radio mínimo de giro del vehículo es
$L/\tan\delta_{\max} = 0.07/\tan(0.52) \approx 0.12$ m. Con los valores por defecto ($R = 0.8$ m;
$a_x = 1.4$ m, $a_y = 0.9$ m, $n = 8$, $A = 0.05$ m), el radio mínimo es de 0.80 m en la
circunferencia, 0.29 m en el óvalo con ondas y 0.43 m en el ocho de la cascada. Los parámetros de
los controladores se sintonizaron en el ocho.

## 1.4 Utilidades de trayectoria

Todas están en [`path_tools.py`](../../src/components/course/path_tools.py).

**Longitud de arco y *lookahead* por distancia.** Los puntos de la lemniscata están
equiespaciados en el parámetro $t$, no a lo largo de la curva, así que "$n$ puntos adelante"
no siempre corresponde a la misma distancia física. Por eso todo *lookahead* se mide en metros
de arco: $s_i = \sum_{j<i}\lVert p_{j+1}-p_j\rVert$ y el objetivo es el primer índice con
$s \ge s_{cercano} + d$ (dando la vuelta en la pista cerrada).

**Punto más cercano con ventana.** El índice más cercano se busca solo dentro de $\pm 15$ puntos
del anterior, así el vehículo nunca "salta" a la otra rama en el cruce.

**Curvatura.** Curvatura sin signo a partir del circuncírculo de los puntos $(i-2, i, i+2)$:

$$
\kappa_i = \frac{4A}{abc + 10^{-6}}
$$

donde $A$ es el área del triángulo y $a,b,c$ sus lados.

> **Limitación conocida.** Con muestreo denso (900 puntos) el producto $abc$ es del orden de
> $10^{-6}$, así que el término de regularización deja de ser despreciable. En la pista de la cascada
> la curvatura pico se subestima en cerca de 18 % (2.13 vs. 2.31 m⁻¹). Los controladores se
> sintonizaron con esta estimación, por eso se conserva tal cual para que los resultados sean
> reproducibles. Una prueba unitaria la documenta
> (`test_curvature_regularisation_bias_on_dense_paths`).

**Perfil de velocidad.** Velocidad de referencia que disminuye con la curvatura:

$$
v_{ref,i} = \operatorname{clip}\!\left(\frac{v_{max}}{1 + c\,\kappa_i},\ v_{min},\ v_{max}\right)
$$

(cascada: $v_{max}=0.38$, $v_{min}=0.20$, $c=0.9$; MPC puro: $0.45$, $0.15$, $0.4$; el LQR puro
usa una referencia constante de 0.5 m/s).

## 1.5 Métrica de error común

Para que los tres ejemplos sean comparables, todos reportan el mismo error transversal con signo,
medido en el eje trasero respecto al punto **más cercano** de la ruta y proyectado sobre el eje
lateral del vehículo:

$$
e_{lat} = -\sin\psi\,(x_{p}-x_r) + \cos\psi\,(y_{p}-y_r)
$$

(positivo cuando la ruta queda a la izquierda del carro). Las vueltas se cuentan con un
*odómetro* de longitud de arco: una vuelta cuenta solo cuando el carro recorrió realmente el
largo de la pista. Se calcula el RMS de $e_{lat}$ por vuelta y se grafica la peor
([`LapTracker`](../../src/components/course/path_tools.py)).
