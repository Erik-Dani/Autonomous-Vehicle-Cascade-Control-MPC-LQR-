# 5. Resultados

[English](../5_results.md) · [Volver al README](../../README_es.md)

Se generan con

```bash
python src/simulations/compare_controllers.py --time 120
```

Los tres controladores se evalúan con la **misma métrica**: el error transversal con signo en el
eje trasero respecto al punto más cercano de la ruta, RMS por vuelta (ver sección 1.5). Son 120 s
de tiempo simulado por controlador, con MuJoCo 3.x y paso de física de 2 ms.

![Comparación](../figures/comparison.png)

| Controlador | Vueltas en 120 s | RMS medio por vuelta [cm] | RMS peor vuelta [cm] | Máx \|e_lat\| [cm] | Velocidad media [m/s] |
|---|---|---|---|---|---|
| LQR puro | 9 | 0.181 | 0.210 | 0.590 | 0.606 |
| MPC puro | 5 | 2.050 | 2.146 | 3.152 | 0.298 |
| Cascada MPC + LQR | 3 | 1.370 | 1.437 | 3.194 | 0.222 |

(Los números crudos están en [`figures/results.json`](../figures/results.json).)

Tiempo de cómputo del controlador, medido durante 20 s de simulación en una CPU de escritorio:

| Controlador | Tiempo medio por paso de física | Notas |
|---|---|---|
| LQR puro | 0.04 ms | ganancia en caché, la DARE solo se resuelve cuando cambia $v_{ref}$ |
| MPC puro | 0.10 ms (≈ 2.6 ms por solución de IPOPT, 1 cada 25 pasos) | problema no lineal |
| Cascada MPC + LQR | 0.08 ms | interpolación en tabla + un producto de 10×10 cada 10 pasos |

## Peores vueltas

| LQR puro | MPC puro | Cascada MPC + LQR |
|---|---|---|
| ![](../figures/worst_lap_lqr.png) | ![](../figures/worst_lap_mpc.png) | ![](../figures/worst_lap_mpc_lqr.png) |

## Efecto de las correcciones

La primera corrida mostró al LQR puro muy por delante de los otros dos controladores. Antes de
aceptar esa conclusión se investigó la diferencia. Los problemas encontrados llevaron a un conjunto
de correcciones, la mayoría en el módulo compartido `Lcontrollers.py` (ahora `mpc_speed.py` y
`lqi_steering.py`):

* $\eta \approx 260.8$ recalibrado (sección 1.2);
* *lookahead* adaptativo por curvatura;
* filtros de suavizado programados por curvatura;
* decaimiento del integrador en los puntos de inflexión;
* pista más densa (de 400 a 900 puntos).

RMS de la peor vuelta reportado en el [documento de desarrollo](../LQR_MPC_Cascada_desarrollo_matematico.pdf),
tabla 3:

| | LQR puro | MPC puro | Cascada |
|---|---|---|---|
| Antes de las correcciones [cm] | 0.180 | 2.087 | 2.355 |
| Después de las correcciones [cm] | 0.180 (sin cambio) | 1.856 | 1.455 |
| Mejora relativa | – | 11.1 % | 38.2 % |

Los valores después de las correcciones coinciden con los de este repositorio en las primeras
vueltas: 0.168 cm (vuelta 1) / 0.180 (vuelta 2) para el LQR, 1.856 cm para el MPC y 1.349–1.437 cm
para la cascada. Las pequeñas diferencias en la cascada vienen de la duración de la corrida y de la
versión de MuJoCo.

## Los tres controladores lado a lado

| | LQR puro | MPC puro | Cascada |
|---|---|---|---|
| Estados | 4 $(e_x, e_y, e_\psi, e_v)$ | 4 $(x, y, \psi, v)$ | LQI: 3 / MPC de velocidad: 1 |
| Horizonte | infinito | finito ($N = 12$) | LQI: infinito / MPC: $N = 10$ |
| Linealización | sí (una vez, punto fijo) | no (modelo no lineal completo) | LQI: sí, con la $v$ medida / MPC: no hace falta |
| Restricciones físicas | no de forma nativa | sí, explícitas | sí (recortes + límite de tracción) |
| Método de solución | Riccati | NLP (IPOPT) | Riccati (LQI) + mínimos cuadrados (MPC) |
| Costo por paso | muy bajo | alto | muy bajo |
| Anticipa curvas | no de forma nativa | sí, de forma nativa | sí (solo en velocidad) |
| Suavidad garantizada | no (filtros externos) | sí (penalización de tasa) | sí (gain scheduling + filtros / recorte por tracción) |

## Cómo leer los resultados

* **Los escenarios no son idénticos.** El LQR puro corre en una lemniscata más grande ($a = 1.4$)
  con referencia de velocidad constante. El MPC y la cascada corren en $a = 1.3$ con perfiles de
  velocidad según la curvatura y límites de torque más estrictos. La tabla compara los
  controladores *tal como se sintonizaron en cada experimento*, no bajo un mismo escenario.
* **El LQR puro** da el menor error lateral, pero no maneja restricciones ni perfil de velocidad.
  Su velocidad se estabiliza en unos 0.6 m/s en lugar de 0.5 m/s por el desajuste en $\eta$
  (sección 2.4).
* **El MPC puro** maneja de forma explícita las restricciones y el perfil de velocidad. Su error es
  el mayor y sigue un patrón periódico, una desviación por lóbulo.
* **La cascada** reduce cerca de 33 % el error RMS del MPC puro y el costo de cómputo por paso en
  un orden de magnitud frente a una solución no lineal. Su señal de velocidad tiene componentes de
  alta frecuencia alrededor del piso de 0.2 m/s del perfil (gráfica inferior derecha). Es el punto
  principal a mejorar (ver abajo).

**Conclusión.** Las ventajas teóricas del MPC (anticipación y restricciones) son reales. Esta
implementación y esta prueba muestran, sin embargo, que factores de calibración e implementación
explican buena parte de la brecha observada, independientemente de qué arquitectura sea mejor en
principio: el $\eta$ que falta corregir en el LQR y el ajuste independiente de $Q, R$ en cada
controlador. La conclusión práctica no es "el LQR puro es mejor". Una comparación de rendimiento
solo es confiable cuando los controladores están calibrados bajo un criterio común.

## Gemelo digital

Los resultados anteriores corresponden al escenario ideal: el controlador conoce el estado exacto
y los actuadores responden al instante. El cuaderno
[05_ruido_y_robustez](../../notebooks/05_ruido_y_robustez.ipynb) repite la evaluación con el
gemelo digital (odometría con encoder AS5600 y giroscopio, servo SG90 con refresco PWM de 50 Hz,
ruido de motor y variación de la planta; [modelo](../ARQUITECTURA.md#5-modelo-de-incertidumbre-gemelo-digital)).
Con 40 s y cinco semillas por controlador:

| Controlador | RMS nominal [cm] | RMS en el gemelo [cm] | Corridas válidas |
|---|---|---|---|
| LQR puro | 0.17 | – | 0/5 |
| MPC puro | 2.06 | 2.87 ± 0.52 | 5/5 |
| Cascada MPC + LQR | 1.29 | 8.9 ± 1.4 | 2/5 |

* El canal de velocidad del LQR puro se vuelve inestable con unos 10 ms de retardo en la medición
  de velocidad, que es lo que introduce derivar el ángulo del encoder (cuaderno 02, sección 5).
* La cascada es sensible a la frecuencia de actualización del servo: por debajo de unos 200 Hz el
  vehículo serpentea, y un SG90 analógico funciona a 50 Hz. Sumado a la deriva de la odometría,
  el vehículo se sale de la pista en varias semillas.
* El MPC puro, que ya opera a 20 Hz y penaliza la variación de las entradas, es el más robusto.

**Ajuste del LQR para el gemelo digital.** Al separar las fuentes de error se ve que el LQR falla por
el estimador (con el estado exacto completa todas las corridas) y que intervienen dos efectos: el
lazo de velocidad satura el torque (±0.08 N·m) y la rueda, donde está el encoder, patina; y la
odometría acumula deriva de posición. Con un torque máximo de 0.01 N·m y una velocidad objetivo de
0.45 m/s ([`configs/lqr_digital_twin_tuned.yaml`](../../configs/lqr_digital_twin_tuned.yaml)) el
torque deja de saturar y el LQR completa 4 de 5 corridas en el ocho (RMS por vuelta de 1.5 a 2.7 cm
en las válidas) y 5 de 5 en la circunferencia, con 60 s y semillas 0 a 4. En el escenario ideal, el
mismo ajuste da 0.30 cm en el ocho (frente a 0.18 cm con los valores originales). Las corridas que
todavía fallan se deben a la deriva de la odometría, que solo se corrige con una medición absoluta
de la posición. Qué semillas fallan depende del computador: una diferencia en el último decimal
(otra versión de numpy o scipy, otro sistema operativo) cambia el ruido acumulado, y en una
comprobación con 10 semillas y 40 s se obtuvieron entre 6 y 7 corridas válidas según la versión.
En el óvalo con ondas el ajuste no basta (1 de 4 corridas válidas); ninguna de las
variantes probadas de torque, velocidad y anticipación lo resolvió sin empeorar el ocho. La
plataforma web usa este ajuste por defecto para el LQR en el gemelo digital.

Estos resultados dependen de valores en parte estimados y señalan qué conviene medir y atender
antes de pasar al vehículo real: el refresco del servo (o un rediseño del lazo lateral que tenga
en cuenta ese retardo) y una corrección absoluta de la posición.

## Posibles siguientes pasos

* Recalibrar $\eta$ en el LQR puro (y revisar el valor que usa el MPC puro, sección 1.2) para saber si
  su ventaja se sostiene con un modelo interno igual de fiel que el de los otros.
* Comparar el error promedio de **todas** las vueltas, no solo la peor (`compare_controllers.py` ya
  reporta ambos).
* Repetir la prueba en una pista de curvatura más agresiva, donde la anticipación del MPC debería
  pesar más.
* Comparar los tres controladores en la misma pista, con el mismo perfil de velocidad y los mismos
  límites de torque.
* Suavizar más el lazo de velocidad de la cascada: una penalización de tasa $\Delta u$ en el MPC de
  velocidad, o un filtro sobre la velocidad medida.
* Corregir la regularización de la curvatura (sección 1.4) y volver a sintonizar.
* *Hardware-in-the-loop* con el carro real (servo SG90, encoder AS5600, IMU).
