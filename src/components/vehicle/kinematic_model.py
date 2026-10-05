"""
Kinematic bicycle model (rear-axle reference point) as a CasADi function.

    state   x = [px, py, yaw, v]
    control u = [delta, a]

    px'  = v cos(yaw)
    py'  = v sin(yaw)
    yaw' = v / L * tan(delta)
    v'   = a
"""

import casadi as ca


def bicycle_model(wheelbase=0.07):
    """Return ``(f, n_states, n_controls)`` where ``f(x, u)`` is the continuous dynamics."""
    px, py, yaw, v = (ca.MX.sym(n) for n in ("px", "py", "yaw", "v"))
    delta, a = ca.MX.sym("delta"), ca.MX.sym("a")
    states = ca.vertcat(px, py, yaw, v)
    controls = ca.vertcat(delta, a)

    rhs = ca.vertcat(
        v * ca.cos(yaw),
        v * ca.sin(yaw),
        (v / wheelbase) * ca.tan(delta),
        a,
    )
    f = ca.Function("f", [states, controls], [rhs])
    return f, states.size1(), controls.size1()
