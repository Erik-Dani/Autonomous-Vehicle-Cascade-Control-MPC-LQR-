# 2. LQR puro (MIMO de 4 estados)

[English](../2_lqr.md) · [Volver al README](../../README_es.md)

Código: [`lqr_mimo.py`](../../src/components/controllers/lqr_mimo.py) ·
Simulación: [`lqr_tracking.py`](../../src/simulations/lqr_tracking/lqr_tracking.py)

![LQR puro](../gifs/lqr_tracking.gif)

Este ejemplo se construyó para entender cómo se comporta un solo LQR cuando tiene que manejar
**a la vez** la dirección y la velocidad.

## 2.1 Modelo de error

El estado de error se expresa en el marco del vehículo respecto a un punto de *lookahead* sobre
la ruta:

$$
\mathbf{x} = \begin{bmatrix} e_x & e_y & e_\psi & e_v \end{bmatrix}^T,\qquad
\mathbf{u} = \begin{bmatrix} \delta & \tau \end{bmatrix}^T
$$

**Por qué un estado de error y no el estado absoluto.** El LQR necesita linealizar alrededor de un
punto de equilibrio. El estado absoluto $(x, y, \psi, v)$ nunca está en equilibrio mientras el carro se
mueve, porque $x$ e $y$ siguen creciendo aunque el seguimiento sea perfecto. El error respecto a la
referencia sí tiene un equilibrio natural: vale cero siempre que el carro siga la ruta, sin importar
cuánto haya avanzado.

El error de posición se rota al marco del vehículo:

$$
\begin{pmatrix} e_x \\ e_y \end{pmatrix} =
\begin{pmatrix} \cos\psi & \sin\psi \\ -\sin\psi & \cos\psi \end{pmatrix}
\begin{pmatrix} x_{ref}-x \\ y_{ref}-y \end{pmatrix},\qquad
e_\psi = \mathrm{wrap}(\psi_{ref}-\psi),\qquad e_v = v_{ref}-v
$$

Sin aproximar, y escribiendo $\psi = e_\psi$ y $v = v_{ref} + e_v$ respecto a una referencia recta, la
dinámica del error es

$$
\dot e_x = (v_{ref}+e_v)\cos e_\psi - v_{ref},\qquad
\dot e_y = (v_{ref}+e_v)\sin e_\psi,\qquad
\dot e_\psi = \frac{v_{ref}+e_v}{L}\tan\delta,\qquad
\dot e_v = \eta\,\tau
$$

El Jacobiano en el punto de operación de seguimiento perfecto ($e_\psi = 0$, $e_v = 0$, $\delta = 0$) da:

$$
A_c=\begin{bmatrix}0&0&0&1\\0&0&v_{ref}&0\\0&0&0&0\\0&0&0&0\end{bmatrix},\qquad
B_c=\begin{bmatrix}0&0\\0&0\\ v_{ref}/L&0\\0&\eta\end{bmatrix}
$$

Discretización por Euler hacia adelante con $\Delta t = 0.02$ s: $A_d = I + A_c\Delta t$, $B_d = B_c\Delta t$.

## 2.2 Ganancia óptima

$$
J=\sum_{k=0}^{\infty}\mathbf{x}_k^TQ\mathbf{x}_k+\mathbf{u}_k^TR\mathbf{u}_k,\qquad
Q=\operatorname{diag}(12,\,35,\,15,\,1),\quad R=\operatorname{diag}(12,\,9)
$$

**Derivación en tres pasos.**

1. Se propone un costo óptimo cuadrático, $V(\mathbf{x}) = \mathbf{x}^TP\mathbf{x}$.
2. Se sustituye en la ecuación de Bellman,
   $V(\mathbf{x}_k) = \min_{\mathbf{u}_k}\big[\mathbf{x}_k^TQ\mathbf{x}_k + \mathbf{u}_k^TR\mathbf{u}_k + V(A_d\mathbf{x}_k + B_d\mathbf{u}_k)\big]$,
   y se iguala a cero la derivada respecto a $\mathbf{u}_k$. Así se obtiene $\mathbf{u}_k^* = -K\mathbf{x}_k$, con

$$
K=(R+B_d^TPB_d)^{-1}B_d^TPA_d
$$

3. Se exige consistencia con la forma propuesta. Eso da la ecuación algebraica de Riccati discreta
   (DARE), que se resuelve numéricamente con `scipy.linalg.solve_discrete_are`:

$$
P = Q + A_d^TPA_d - A_d^TPB_d(R+B_d^TPB_d)^{-1}B_d^TPA_d
$$

**Resultado numérico** para $v_{ref} = 0.5$ m/s, $L = 0.07$ m, $\eta = 8$, $\Delta t = 0.02$ s
(lo verifica `test_lqr_gain_matches_derivation_document`):

$$
K = \begin{pmatrix} 0 & 1.565 & 1.135 & 0 \\ 1.098 & 0 & 0 & 0.623 \end{pmatrix}
$$

La estructura está desacoplada: la dirección solo reacciona a $e_y$ y $e_\psi$, y el torque solo a $e_x$ y $e_v$.

La ganancia se guarda en caché y la DARE solo se vuelve a resolver cuando $v_{ref}$ cambia más
de 0.01 m/s.

**Convención de signos.** El estado del regulador es $\mathbf{x} = \text{actual} - \text{referencia}$ y
$\mathbf{u}^* = -K\mathbf{x}$. El código construye $\text{error} = \text{referencia}-\text{actual} = -\mathbf{x}$, así que aplica
$\mathbf{u} = +K\,\text{error}$. La prueba `test_lqr_steers_towards_reference_on_the_left` verifica que una
referencia a la izquierda produzca $\delta > 0$.

## 2.3 Lazo de control

En cada paso de física (2 ms):

1. Pose del eje trasero y punto más cercano (búsqueda con ventana).
2. Punto objetivo 0.05 m de arco adelante, rumbo calculado con un segundo punto 0.02 m más allá.
3. $[\delta, \tau] = K\,\text{error}$.
4. $\delta$ se satura a $\pm 20°$ y pasa por un filtro paso bajo ($\delta_k = 0.65\,\delta_{k-1} + 0.35\,\delta$).
   $\tau$ se satura a $\pm 0.08$ N·m.

Referencia de velocidad constante: 0.5 m/s.

## 2.4 Lo que aprendimos

* Un solo LQR MIMO sigue el ocho muy de cerca a velocidad constante (RMS de la peor vuelta
  ≈ 0.2 cm en 120 s, ver [resultados](5_resultados.md)).
* El canal de velocidad usa $\eta = 8$, lejos del $\approx 260.8$ identificado. Por eso el carro se
  estabiliza en unos 0.6 m/s en lugar de los 0.5 m/s de referencia, un error de velocidad en estado
  estacionario que una ley puramente proporcional no puede eliminar. Aun así, su seguimiento lateral
  es el mejor de los tres. Al menos en esta pista, el seguimiento lateral es menos sensible a un
  $\eta$ mal calibrado de lo que se esperaba.
* No hay forma de imponer límites de los actuadores ni un perfil de velocidad que anticipe las
  curvas. Eso motiva el MPC.
