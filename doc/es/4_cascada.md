# 4. Control en cascada: MPC (velocidad) + LQR (dirección)

[English](../4_cascade.md) · [Volver al README](../../README_es.md)

Código: [`mpc_speed.py`](../../src/components/controllers/mpc_speed.py),
[`lqi_steering.py`](../../src/components/controllers/lqi_steering.py) ·
Simulación: [`cascade_mpc_lqr.py`](../../src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py)

![Cascada MPC + LQR](../gifs/cascade_mpc_lqr.gif)

## 4.1 Arquitectura

El problema de seguimiento se divide en un lazo longitudinal lento y un lazo lateral rápido:

```mermaid
flowchart LR
    P[Ruta de referencia<br/>+ perfil de velocidad] --> MPC
    P --> LQR
    subgraph Lazo externo - 50 Hz
      MPC[MPC de velocidad<br/>forma cerrada]
    end
    subgraph Lazo interno - 500 Hz
      LQR[LQI de dirección<br/>gain scheduling]
    end
    MPC -- torque tau --> CAR[(Carro Ackermann<br/>MuJoCo)]
    LQR -- dirección delta --> CAR
    CAR -- "x, y, psi, v" --> MPC
    CAR -- "x, y, psi, v" --> LQR
```

* **Lazo externo**: un MPC lineal solo sobre la velocidad, resuelto en forma cerrada cada 10 pasos
  de física ($T_s = 20$ ms).
* **Lazo interno**: un LQI (LQR + acción integral) sobre los errores lateral y de rumbo, en cada
  paso de física (2 ms), con la ganancia programada según la velocidad medida.

**Por qué dividir.** Dirección y velocidad no necesitan la misma herramienta. El lazo de dirección
debe correr a la frecuencia más alta posible para mantener la estabilidad y no necesita planificar:
un error de rumbo se corrige con la misma urgencia sin importar lo que venga después. El lazo de
velocidad sí se beneficia de anticipar, porque frenar antes de una curva toma tiempo y distancia, y
su dinámica es casi lineal y de un solo estado. Los dos lazos son independientes desde el
principio, cada uno con su propio vector de estado, referencia, matrices y solución.
Matemáticamente son dos sistemas de control distintos que solo comparten los sensores.

## 4.2 Lazo externo: MPC de velocidad en forma cerrada

Modelo longitudinal: $v_{k+1} = v_k + b\,u_k$, con $b = \eta T_s$ y $\eta = 260.8$.

$$
\min_{U}\ \sum_{k=0}^{N-1} q_v\,(v_{k+1}-v^{ref}_k)^2 + r_u\,u_k^2,\qquad u_{min}\le u_k\le u_{max}
$$

Apilando las predicciones $V = S_x v_0 + S_u U$, con $S_x = \mathbf{1}$ y $S_u$ una matriz
triangular inferior cuyas entradas son todas $b$, el óptimo sin restricciones es

$$
U^* = -\underbrace{(S_u^TQS_u+R)^{-1}S_u^TQ}_{M}\,(S_xv_0 - V^{ref})
$$

$M$ se calcula **una sola vez**, así que cada actualización es un producto matriz–vector, más de
100 veces más rápido que un optimizador iterativo. Los límites ($-0.015 \le u \le 0.050$ N·m) se
aplican saturando, lo que es exacto mientras no haya saturación. Solo se aplica $u_0$ (horizonte
deslizante), después de un filtro paso bajo.

Antes de resolver, la referencia sobre el horizonte se limita por fricción de Coulomb:

$$
v^{ref}_k \leftarrow \min\!\left(v^{ref}_k,\ \sqrt{\mu_s g/\kappa_k}\right),\qquad \mu_s = 0.8
$$

Parámetros: $N = 10$ (0.2 s), $q_v = 10$, $r_u = 0.1$. Los puntos del horizonte se separan
$v\,T_s$ metros de arco, para que la vista espacial corresponda al tiempo que asume el modelo.

Esto es un problema de mínimos cuadrados, no una ecuación de Riccati. Con horizonte finito no hay
un "resto de la eternidad" que deba ser consistente consigo mismo, así que igualar
$\partial J/\partial U = 0$ da $U^*$ directamente, sin una incógnita adicional como $P$.

## 4.3 Lazo interno: LQI de dirección con gain scheduling

El lazo lateral solo decide la dirección, así que $e_x$ y $e_v$ del LQR puro no forman parte de él.
En cambio agrega la **integral** del error lateral. El error se mide respecto a un punto objetivo
$\mathbf{p}_{tgt}$, y el rumbo de la pista sale de un punto $\mathbf{p}_{sig}$ más adelante:

$$
\psi_{pista} = \mathrm{atan2}(y_{sig}-y_{tgt},\ x_{sig}-x_{tgt}),\quad
e_{lat} = -\sin\psi\,dx + \cos\psi\,dy,\quad
e_{yaw} = \mathrm{wrap}(\psi_{pista}-\psi)
$$

Dinámica no lineal del error sobre una pista de curvatura $\kappa$:

$$
\dot e_{lat} = v\sin e_{yaw},\qquad
\dot e_{yaw} = \frac{v}{L}\tan\delta - \kappa v,\qquad
\dot e_{int} = e_{lat}
$$

El término $-\kappa v$ aparece porque el rumbo de referencia también gira, exactamente a $\kappa v$,
mientras el carro avanza: esa es la definición de curvatura. Se trata como una entrada externa
conocida, no como parte de $A$ o $B$. Linealizando en $e_{yaw} = 0$, $\delta = 0$ con la velocidad
**medida** $v$ (no un $v_{ref}$ fijo como en el LQR puro) se obtiene el modelo aumentado:

$$
\mathbf{x} = \begin{bmatrix} e_{lat} & e_\psi & \textstyle\int e_{lat}\,dt \end{bmatrix}^T,\qquad
A=\begin{bmatrix}1&\Delta t\,v&0\\0&1&0\\ \Delta t&0&1\end{bmatrix},\qquad
B=\begin{bmatrix}0\\ \Delta t\,v/L\\ 0\end{bmatrix}
$$

$Q = \operatorname{diag}(200,\,20,\,40)$, $R = 1$, $\Delta t = 2$ ms. La ley de control es

$$
\delta = \operatorname{sat}\Big(K(\hat v)\,\mathbf{x} + \underbrace{\arctan(L\kappa)}_{\text{feed-forward}}\Big)
$$

seguida de la etapa de suavizado que se describe abajo.

**De dónde sale el feed-forward.** $\delta_{ff}$ no viene de Riccati. Es la solución exacta de la
ecuación de $\dot e_{yaw}$ para el caso "curvatura constante, error en cero, quedarse ahí"
($\dot e_{yaw} = 0$, $e_{yaw} = 0$):

$$
0 = \frac{v}{L}\tan\delta_{ff} - \kappa v \ \Longrightarrow\ \delta_{ff} = \arctan(L\kappa)
$$

$K\mathbf{x}$ **corrige** errores que ya ocurrieron, y $\delta_{ff}$ **anticipa** la curva aunque el error
sea exactamente cero.

**Por qué un tercer peso $Q_i$.** Sin $e_{int}$ el controlador es puramente proporcional. Cualquier
efecto persistente que el modelo no capture (deslizamiento de llantas, un pequeño desajuste
geométrico) dejaría un error residual constante. Penalizar $e_{int}$ obliga al controlador a recordar
que lleva rato desviado hacia el mismo lado, como la parte I de un PID, pero dentro del marco óptimo
del LQR.

| Característica | Por qué |
|---|---|
| **Tabla de ganancias offline** $K(v)$, $v \in [0.05, 0.6]$ m/s cada 0.01 m/s, interpolada con la velocidad filtrada $\hat v$ | Resolver la DARE cada 2 ms con una velocidad ruidosa hacía saltar $K$ entre pasos, y esos saltos llegaban a las llantas |
| **Acción integral** con anti-windup (saturación ±0.15) | Elimina el error lateral en estado estacionario causado por desajustes del modelo (deslizamiento, error en $L$…) |
| **Decaimiento del integrador** (×0.25) cuando la curvatura cambia de signo | Evita arrastrar el sesgo de un lóbulo al siguiente, que gira para el otro lado |
| **Feed-forward** $\arctan(L\kappa)$ | Es la dirección de estado estacionario para la curvatura local, así la realimentación solo corrige errores |
| **Limitador de pendiente + filtro paso bajo, programados por $\lvert\kappa\rvert$** | 3° por paso y $\alpha = 0.35$ con curvatura baja, hasta 9° por paso y $\alpha = 0.70$ en curvas cerradas, para no pagar el retraso del filtro justo donde más urge girar |

## 4.4 *Lookahead* adaptativo por curvatura

La distancia de *lookahead* (en metros de arco) se interpola entre 0.05 m con curvatura baja y
0.025 m en curvas cerradas ($\lvert\kappa\rvert \ge 3$ m⁻¹). Un *lookahead* largo en una curva cerrada
apunta a una parte de la ruta que ya se está enderezando, que es el mecanismo clásico de
*corner-cutting*. La referencia de rumbo usa un segundo punto a $3\times$ la distancia de
*lookahead*.

## 4.5 Los dos lazos lado a lado

| Paso | Lazo interno (LQI) | Lazo externo (MPC lineal) |
|---|---|---|
| Estado | $(e_{lat}, e_{yaw}, e_{int})$, 3 componentes | $v$, escalar |
| Referencia | rotación al marco local | resta escalar directa |
| Matrices | $A$ (3×3), $B$ (3×1) | $A = 1$, $B = \eta$ |
| Linealización | necesaria (Jacobiano) | no hace falta, ya es lineal |
| Discretización | Euler | Euler |
| Horizonte del costo | infinito | finito ($N = 10$) |
| Método de solución | ecuación de Riccati | mínimos cuadrados directos |
| Resultado | tabla de ganancias $K(v)$ | matriz $M$ constante |
| Corrección extra | feed-forward $\delta_{ff}$ | límite de tracción |

Los dos lazos resuelven el mismo tipo de problema (un costo cuadrático de error y esfuerzo, sujeto a
una dinámica lineal), con un horizonte distinto. Esa única decisión de diseño es la que obliga a usar
Riccati en uno y mínimos cuadrados directos en el otro. No son dos teorías distintas, sino la misma
teoría de control óptimo lineal-cuadrático aplicada con dos alcances temporales, cada uno elegido
según lo que controla su lazo.

## 4.6 Resumen de tiempos

| Lazo | Periodo | Cómputo por actualización |
|---|---|---|
| Física (MuJoCo) | 2 ms | paso RK4 |
| LQI de dirección | 2 ms | interpolación en tabla + 2 filtros |
| MPC de velocidad | 20 ms | un producto matriz–vector de 10×10 |

Medido en una CPU de escritorio (ver [resultados](5_resultados.md)): cerca de 0.08 ms de cómputo
del controlador por paso de física en la cascada, frente a unos 2.6 ms por cada solución de IPOPT
en el MPC no lineal puro. La cascada solo necesita álgebra lineal de tamaño fijo, sin
optimizador iterativo, así que es la mejor candidata para un sistema embebido.
