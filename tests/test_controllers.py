import numpy as np
import pytest
from scipy.optimize import minimize

from src.components.controllers.lqr_mimo import LQRController
from src.components.controllers.lqi_steering import LQISteeringController
from src.components.controllers.mpc_speed import SpeedMPC
from src.components.controllers.mpc_nonlinear import MPCController


# ---------------- pure LQR ----------------
@pytest.mark.parametrize("v_ref", [0.1, 0.3, 0.5, 1.0])
def test_lqr_closed_loop_is_stable(v_ref):
    lqr = LQRController(L=0.07, dt=0.02, eta=8.0)
    A, B = lqr.model(v_ref)
    K = lqr.gain(v_ref)
    eig = np.linalg.eigvals(A - B @ K)
    assert np.all(np.abs(eig) < 1.0)


def test_lqr_steers_towards_reference_on_the_left():
    lqr = LQRController(L=0.07, dt=0.02, eta=8.0)
    delta, torque = lqr.solve(np.array([0, 0, 0, 0.5]), np.array([0.05, 0.02, 0.0, 0.5]))
    assert delta > 0                     # left turn
    _, torque = lqr.solve(np.array([0, 0, 0, 0.2]), np.array([0.0, 0.0, 0.0, 0.5]))
    assert torque > 0                    # too slow -> accelerate


def test_lqr_gain_matches_derivation_document():
    # eq. (22) of doc/LQR_MPC_Cascada_desarrollo_matematico.pdf
    K = LQRController(L=0.07, dt=0.02, eta=8.0).gain(0.5)
    expected = np.array([[0.0, 1.565, 1.135, 0.0], [1.098, 0.0, 0.0, 0.623]])
    assert np.allclose(K, expected, atol=1e-3)


def test_lqr_gain_cache():
    lqr = LQRController()
    K1 = lqr.gain(0.5)
    assert lqr.gain(0.505) is K1
    assert lqr.gain(0.6) is not K1


# ---------------- LQI steering ----------------
def test_lqi_gain_table_is_stabilising():
    c = LQISteeringController(L=0.07, dt=0.002)
    for v, K in zip(c.v_grid, c.K_table):
        A, B = c.model(v)
        assert np.all(np.abs(np.linalg.eigvals(A - B @ K[None, :])) < 1.0)


def test_lqi_feedforward_on_zero_error():
    c = LQISteeringController(L=0.07, dt=0.002)
    kappa = 1.5
    for _ in range(500):    # path straight ahead along +x, car on it -> only feed-forward remains
        delta, e = c.compute_steering(0.0, 0.0, 0.0, 0.3, (0.05, 0.0), (0.15, 0.0), kappa)
    assert e == pytest.approx(0.0)
    assert delta == pytest.approx(np.arctan(0.07 * kappa), abs=1e-6)


def test_lqi_output_respects_limits():
    c = LQISteeringController(L=0.07, dt=0.002, steer_limit=0.52)
    for _ in range(2000):
        delta, _ = c.compute_steering(0.0, 0.0, 0.0, 0.3, (0.05, 1.0), (0.15, 1.0), 0.0)
    assert 0 < delta <= 0.52


# ---------------- speed MPC (closed form) ----------------
def test_speed_mpc_closed_form_matches_numerical_optimum():
    mpc = SpeedMPC(horizon_N=10, dt=0.02, eta=260.8, q_v=10.0, r_u=0.1)
    v0, ref = 0.2, np.linspace(0.25, 0.35, 10)
    b = mpc.eta * mpc.dt

    def cost(U):
        v = v0 + b * np.cumsum(U)
        return mpc.q_v * np.sum((v - ref) ** 2) + mpc.r_u * np.sum(U ** 2)

    U_num = minimize(cost, np.zeros(10), method="BFGS", options={"gtol": 1e-12}).x
    assert np.allclose(mpc.optimal_sequence(v0, ref), U_num, atol=1e-6)


def test_speed_mpc_traction_limit():
    mpc = SpeedMPC(mu_s=0.8, g=9.81)
    v = mpc.traction_limit([1.0, 1.0, 1.0], [0.0, 10.0, 100.0])
    assert v[0] == 1.0
    assert v[1] == pytest.approx(min(1.0, np.sqrt(0.8 * 9.81 / 10)))
    assert v[2] == pytest.approx(np.sqrt(0.8 * 9.81 / 100))


def test_speed_mpc_output_bounds_and_sign():
    mpc = SpeedMPC(horizon_N=10, dt=0.02, eta=260.8, u_min=-0.015, u_max=0.05, lpf_alpha=1.0)
    assert 0 < mpc.compute_torque(0.0, np.full(10, 0.3)) <= 0.05
    mpc.reset()
    assert -0.015 <= mpc.compute_torque(1.0, np.full(10, 0.3)) < 0


# ---------------- nonlinear MPC ----------------
def test_nonlinear_mpc_straight_line():
    mpc = MPCController(horizon=8, dt=0.05, eta=115.6, u_min=-0.02, u_max=0.012, v_max=0.55)
    ref = np.zeros((8, 4))
    ref[:, 0] = np.linspace(0.02, 0.2, 8)
    ref[:, 3] = 0.3
    delta, accel = mpc.compute_control(np.array([0.0, 0.0, 0.0, 0.1]), ref)
    assert abs(delta) < 1e-3
    assert 0 < accel <= 115.6 * 0.012 + 1e-6
