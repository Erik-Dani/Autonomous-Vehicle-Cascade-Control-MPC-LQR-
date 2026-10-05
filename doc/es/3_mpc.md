# 3. MPC no lineal puro

[English](../3_mpc.md) · [Volver al README](../../README_es.md)

Código: [`mpc_nonlinear.py`](../../src/components/controllers/mpc_nonlinear.py) ·
Simulación: [`mpc_tracking.py`](../../src/simulations/mpc_tracking/mpc_tracking.py)

![MPC puro](../gifs/mpc_tracking.gif)

Este ejemplo se construyó para entender cómo se comporta un MPC completo que controla a la vez
la dirección y la aceleración, con restricciones explícitas.

## 3.1 Problema de control óptimo

Modelo de predicción: la bicicleta cinemática no lineal (sección 1.2), discretizada por Euler,
$\mathbf{x}_{k+1} = \mathbf{x}_k + T_s f(\mathbf{x}_k,\mathbf{u}_k)$, con $\mathbf{x}=[x,y,\psi,v]$ y $\mathbf{u}=[\delta,a]$.

$$
\begin{aligned}
\min_{\mathbf{X},\mathbf{U}}\ \sum_{k=0}^{N-1}\ & Q_{p}\big[(x_k-x^{ref}_k)^2+(y_k-y^{ref}_k)^2\big]
 + Q_\psi\,\mathrm{wrap}(\psi_k-\psi^{ref}_k)^2 + Q_v (v_k-v^{ref}_k)^2 \\
 & + R_\delta\,\delta_k^2 + R_a\,a_k^2
 + R_{\Delta\delta}(\delta_k-\delta_{k-1})^2 + R_{\Delta a}(a_k-a_{k-1})^2 \\
\text{s.a.}\quad & \mathbf{x}_0 = \mathbf{x}(t),\quad \mathbf{x}_{k+1} = \mathbf{x}_k + T_s f(\mathbf{x}_k,\mathbf{u}_k) \\
& |\delta_k| \le 0.52,\quad \eta\,\tau_{min} \le a_k \le \eta\,\tau_{max},\quad 0 \le v_k \le 0.55
\end{aligned}
$$

| Parámetro | Valor |
|---|---|
| Horizonte $N$ / paso $T_s$ | 12 / 50 ms (0.6 s de predicción) |
| $Q_p,\ Q_\psi,\ Q_v$ | 4.5, 2.0, 6.0 |
| $R_\delta,\ R_a$ | 1.0, 0.05 |
| $R_{\Delta\delta},\ R_{\Delta a}$ | 8.0, 6.0 |
| $\tau_{min},\ \tau_{max}$ | −0.020, 0.012 N·m ($\eta = 115.6$) |

Para $k=0$, $\mathbf{u}_{k-1}$ es la entrada que realmente se aplicó en la solución anterior.

El problema se construye simbólicamente con **CasADi** y se resuelve con **IPOPT**.

### Jacobianas locales

A diferencia del LQR, aquí no existen matrices $A, B$ fijas. Sí existen matrices locales, válidas
alrededor del punto de operación de cada uno de los $N$ pasos:

$$
A_c(\mathbf{x},\mathbf{u})=\frac{\partial f}{\partial \mathbf{x}}=
\begin{bmatrix}0&0&-v\sin\psi&\cos\psi\\0&0&v\cos\psi&\sin\psi\\0&0&0&\tan\delta/L\\0&0&0&0\end{bmatrix},\qquad
B_c(\mathbf{x},\mathbf{u})=\frac{\partial f}{\partial \mathbf{u}}=
\begin{bmatrix}0&0\\0&0\\ v\sec^2\delta/L&0\\0&1\end{bmatrix}
$$

CasADi las calcula (junto con las Hessianas) de forma exacta por diferenciación algorítmica cada vez
que IPOPT las necesita.

### Variables de decisión, parámetros y restricciones

* **Vector de decisión**: $\mathbf{z} = [\mathrm{vec}(X);\ \mathrm{vec}(U)] \in \mathbb{R}^{4(N+1)+2N}$, es decir $\mathbb{R}^{76}$ con
  $N = 12$. CasADi apila por columnas (*column-major*), así que la solución se reconstruye con
  `numpy.reshape(..., order='F')`. El orden por defecto de NumPy (*row-major*) mezclaría los datos
  sin dar ningún error.
* **Parámetros** (fijos en cada solución): $P = [x_0, y_0, \psi_0, v_0;\ \delta_{prev}, a_{prev};\ \mathbf{r}_0 \dots \mathbf{r}_{N-1}] \in \mathbb{R}^{54}$.
  El control anterior es un parámetro porque el primer término de tasa compara $\mathbf{u}_0$ con un
  control que ya se aplicó y no puede cambiar. La estructura del problema no cambia entre
  soluciones, así que CasADi lo construye una sola vez y solo cambia $P$.
* ***Multiple shooting***: $X$ y $U$ son ambas variables libres, y la dinámica se impone como
  $4(N+1) = 52$ restricciones de igualdad $g(\mathbf{z}; P) = 0$. Con *single shooting* los estados se
  sustituirían recursivamente en el costo, lo que da derivadas mal condicionadas cuando el modelo es
  muy no lineal.
* **Cotas de caja** sobre las 76 componentes: $0 \le v \le v_{max}$, $|\delta| \le 0.52$,
  $\eta\tau_{min} \le a \le \eta\tau_{max}$. El MPC nunca planea algo que el motor no pueda entregar.

En forma compacta, con $\bar Q = I_N \otimes Q$, $\bar R = I_N \otimes R$ y $D$ la matriz de diferencias
bidiagonal por bloques ($\Delta U = D\bar{\mathbf{u}}$, $\bar{\mathbf{u}} = [\mathbf{u}_{prev}; \mathbf{u}_0; \dots]$):

$$
J(\mathbf{z}) = (\bar{\mathbf{x}}-\bar{\mathbf{r}})^T\bar Q(\bar{\mathbf{x}}-\bar{\mathbf{r}}) + \bar{\mathbf{u}}^T\bar R\,\bar{\mathbf{u}} + (D\bar{\mathbf{u}})^T\bar R_\Delta(D\bar{\mathbf{u}})
$$

Con un modelo lineal esto sería un QP con solución cerrada, que es justo lo que aprovecha el MPC de
velocidad de la cascada. Aquí el modelo es no lineal, así que es un NLP **no convexo**. Solo se
garantiza un óptimo local, que en la práctica basta gracias al *warm start*.

### IPOPT

IPOPT es un método de punto interior. Incorpora las cotas al costo con una barrera logarítmica,
$J_\mu(\mathbf{z}) = J(\mathbf{z}) - \mu\sum_j[\ln(z_j - z_{j,min}) + \ln(z_{j,max} - z_j)]$, y reduce $\mu$
progresivamente. En cada iteración linealiza las condiciones KKT y resuelve un sistema de Newton
de tamaño $(76+52)\times(76+52) = 128 \times 128$.

## 3.2 Detalles de implementación

* **Penalización de tasa.** Sin los términos $\Delta u$, planes como "acelerar ahora y frenar
  después" y el contrario tienen casi el mismo costo, y el optimizador salta de uno a otro en
  cada llamada (*chattering* tipo bang-bang en el torque).
* **Warm start desplazado.** La solución anterior se corre un paso (se descarta $k=0$ y se repite
  el último) antes de usarla como punto inicial.
* **Decimación + retención de orden cero.** IPOPT no puede correr a 500 Hz, así que el MPC se
  resuelve cada 25 pasos de física ($T_s = 50$ ms) y el comando se mantiene entre soluciones.
* **Espaciado del horizonte.** Los puntos de referencia se separan $\max(v, 0.30)\,T_s$ metros de
  arco. Si se usara solo la velocidad medida, el horizonte se encogería justo cuando el carro
  frena para una curva cerrada.
* **Conversión a torque y seguridad.** $\tau = a/\eta$, seguido de un filtro paso bajo. La dirección
  pasa por un limitador de pendiente (3° por solución) y un filtro paso bajo. Un *watchdog* frena a
  fondo por encima de 0.70 m/s, sin depender del modelo.

## 3.3 Lo que aprendimos

* El MPC aprovecha bien el perfil de velocidad: frena antes de los lóbulos cerrados y acelera en
  los tramos más abiertos, siempre dentro de los límites de los actuadores.
* El error lateral es mayor y periódico (RMS de la peor vuelta ≈ 2.1 cm). El carro se abre un poco
  respecto a la referencia en cada lóbulo, lo que concuerda con el desajuste entre modelo y planta:
  el modelo es cinemático y la planta tiene un servo de rigidez finita y dinámica de contacto en
  las llantas.
* Resolver un problema no lineal en cada paso de control es costoso: unos 5.4 ms por solución en
  la máquina de prueba original y unos 2.6 ms en la máquina usada para los [resultados](5_resultados.md).
  Solo es viable porque corre a 20 Hz y no a los 500 Hz de la física de contacto. Eso motiva dividir
  el problema.
