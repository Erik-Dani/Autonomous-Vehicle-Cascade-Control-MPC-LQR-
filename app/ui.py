"""
Web interface (FastHTML + HTMX), in Spanish.

    /                      home page: the project, the controllers, the courses and recent experiments
    /new                   form to launch an experiment (``?from=<id>`` copies a previous one)
    /experiments           history of experiments
    /experiments/{id}      progress and results of one experiment
    /help                  help: what each option and parameter does (``?controller=lqr|mpc|cascade``)

The pages use the same ``JobManager`` as the JSON API, so an experiment launched
from a script appears here and vice versa.

The look comes from ``app/static/theme.css`` (design tokens, light and dark themes) on top of
Pico CSS; ``app/static/theme.js`` remembers the theme chosen with the button in the header.
"""

import json
import os
from urllib.parse import quote
from datetime import datetime

from fasthtml.common import (A, Article, Section, Figure, Figcaption, Source, Button, Code, Details, Div, Fieldset, Footer, Form, H1, H2,
                             H3, H4, Header, Img, Input, Label, Legend, Li, Main, Nav, Ol, Option, P, Pre,
                             Progress, Select, Small, Span, Strong, Style, Summary, Table, Tbody, Td,
                             Th, Thead, Title, Tr, Ul, Video, FastHTML, Link, Meta, NotStr, Script)
from starlette.staticfiles import StaticFiles
from starlette.responses import HTMLResponse, RedirectResponse
from fasthtml.common import to_xml

from app import help as helptext
from app import limits, settings, viewer
from app.jobs import QueueFull
from app.schemas import ExperimentRequest
from src.api import load_config
from src.components.course.tracks import MIN_RADIUS, build_track, min_turn_radius

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
CONTROLLERS = {"cascade": "Cascada MPC + LQR", "lqr": "LQR puro", "mpc": "MPC puro"}
SCENARIOS = {"nominal": "Ideal (estado exacto)", "digital_twin": "Gemelo digital (sensores, servo y ruido)"}
SHAPES = {"figure_eight": "Ocho", "circle": "Circunferencia", "wavy_oval": "Óvalo con ondas"}
TRACK_FIELDS = {
    "figure_eight": [("track.scale", "Tamaño del ocho: semieje mayor [m]")],
    "circle": [("track.radius", "Radio de la circunferencia [m]")],
    "wavy_oval": [("track.semi_axis_x", "Semieje horizontal del óvalo [m]"),
                  ("track.semi_axis_y", "Semieje vertical del óvalo [m]"),
                  ("track.waves", "Número de ondas"),
                  ("track.amplitude", "Amplitud de las ondas [m]")],
}
STATES = {"queued": "En cola", "running": "Simulando", "done": "Terminado", "error": "Error"}

# editable fields shown in the form: (path in the configuration, label)
FIELDS = {
    "lqr": [
        ("params.v_target", "Velocidad objetivo [m/s]"),
        ("params.eta", "η, ganancia torque → aceleración"),
        ("params.max_torque", "Torque máximo [N·m]"),
        ("params.lookahead", "Anticipación [m]"),
        ("params.Q", "Q: pesos de e_x, e_y, e_ψ, e_v"),
        ("params.R", "R: pesos de δ y τ"),
    ],
    "mpc": [
        ("params.horizon", "Horizonte N [pasos]"),
        ("params.eta", "η, ganancia torque → aceleración"),
        ("params.v_max_profile", "Perfil: velocidad máxima [m/s]"),
        ("params.v_min_profile", "Perfil: velocidad mínima [m/s]"),
        ("params.weights.Q_pos", "Peso de la posición"),
        ("params.weights.Q_yaw", "Peso del rumbo"),
        ("params.weights.Q_v", "Peso de la velocidad"),
        ("params.weights.R_steer", "Peso de la dirección"),
        ("params.weights.R_accel", "Peso de la aceleración"),
        ("params.weights.R_dsteer", "Peso de la variación de dirección"),
        ("params.weights.R_daccel", "Peso de la variación de aceleración"),
    ],
    "cascade": [
        ("params.horizon", "MPC de velocidad: horizonte N"),
        ("params.eta", "η, ganancia torque → aceleración"),
        ("params.q_v", "MPC: peso del error de velocidad"),
        ("params.r_u", "MPC: peso del torque"),
        ("params.v_max_profile", "Perfil: velocidad máxima [m/s]"),
        ("params.v_min_profile", "Perfil: velocidad mínima [m/s]"),
        ("params.Q_lat", "LQI: peso del error lateral"),
        ("params.Q_yaw", "LQI: peso del error de rumbo"),
        ("params.Qi", "LQI: peso de la integral"),
        ("params.R", "LQI: peso de la dirección"),
        ("params.lookahead_straight", "Anticipación en recta [m]"),
        ("params.lookahead_curve", "Anticipación en curva [m]"),
    ],
}
TWIN_FIELDS = [
    ("uncertainty.servo.update_rate_hz", "Servo: frecuencia de actualización [Hz]"),
    ("uncertainty.servo.deadband_deg", "Servo: banda muerta [°]"),
    ("uncertainty.gyro.noise_density_dps", "Giroscopio: densidad de ruido [°/s/√Hz]"),
    ("uncertainty.gyro.bias_std_dps", "Giroscopio: sesgo (σ) [°/s]"),
    ("uncertainty.motor.noise_rel", "Motor: ruido relativo"),
    ("uncertainty.plant.mass_std", "Planta: variación de masa (σ relativa)"),
    ("uncertainty.plant.friction_std", "Planta: variación de fricción (σ relativa)"),
]
SUMMARY = [
    ("laps", "Vueltas completas", "{:d}"),
    ("mean_lap_rms_cm", "RMS medio por vuelta [cm]", "{:.3f}"),
    ("worst_lap_rms_cm", "RMS de la peor vuelta [cm]", "{:.3f}"),
    ("rms_cm", "RMS de toda la corrida [cm]", "{:.3f}"),
    ("max_abs_error_cm", "Error lateral máximo [cm]", "{:.3f}"),
    ("mean_speed", "Velocidad media [m/s]", "{:.3f}"),
    ("final_estimation_error_cm", "Error final de la estimación de posición [cm]", "{:.2f}"),
    ("lost_track_at_s", "Se salió de la pista en t [s]", "{:.2f}"),
    ("unstable_at_s", "Inestabilidad numérica en t [s]", "{:.2f}"),
]

# ------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------
def Grid(*children, **kw):
    """Pico CSS grid (equal columns that stack on narrow screens)."""
    return Div(*children, cls="grid", **kw)


def _get(cfg, path):
    for k in path.split("."):
        cfg = cfg[k]
    return cfg


def _set(d, path, value):
    *head, last = path.split(".")
    for k in head:
        d = d.setdefault(k, {})
    d[last] = value


def _fmt(v):
    if isinstance(v, list):
        return ", ".join(f"{x:g}" for x in v)
    return f"{v:g}" if isinstance(v, float) else str(v)


def _parse(text, ref, label):
    text = (text or "").strip()
    try:
        if isinstance(ref, list):
            vals = [float(x) for x in text.replace(";", ",").split(",") if x.strip()]
            if len(vals) != len(ref):
                raise ValueError
            return vals
        if isinstance(ref, int) and not isinstance(ref, bool):
            return int(float(text))
        return float(text)
    except ValueError:
        n = f" ({len(ref)} números separados por coma)" if isinstance(ref, list) else ""
        raise ValueError(f"valor no válido en «{label}»{n}")


def _pill(state):
    """Colored label of the state of an experiment (the text always says the state)."""
    return Span(STATES.get(state, state), cls=f"pill pill-{state}")


TRASH = NotStr('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
               'stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14M10 11v6M14 11v6"/>'
               '</svg>')


def _size(n):
    """Bytes in a readable unit."""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def _usage(jobs, oob=False):
    """Number of experiments and disk space; updated in place after a deletion."""
    u = jobs.usage()
    return Span(f"{u['experiments']} experimento{'s' if u['experiments'] != 1 else ''} · {_size(u['bytes'])} en disco",
                id="usage", cls="chip", hx_swap_oob="true" if oob else None)


def _delete_button(job_id, state, label, row=False):
    """Button that deletes one experiment (asks for confirmation first)."""
    if state in ("queued", "running"):
        return Button(TRASH, Span("Eliminar", cls="visually-hidden" if row else None), type="button", disabled=True,
                      cls="btn btn-ghost btn-sm btn-danger" + (" btn-icon" if row else ""),
                      title="No se puede eliminar mientras está en cola o simulando")
    return Button(TRASH, Span("Eliminar" if row else "Eliminar este experimento",
                              cls="visually-hidden" if row else None),
                  type="button", cls="btn btn-ghost btn-sm btn-danger" + (" btn-icon" if row else ""),
                  title=f"Eliminar «{label}»" if row else None, aria_label=f"Eliminar el experimento {label}",
                  hx_post=f"/experiments/{job_id}/delete" + ("?row=1" if row else ""),
                  hx_confirm=f"¿Eliminar el experimento «{label}» y todos sus archivos? No se puede deshacer.",
                  **({"hx_target": "closest tr", "hx_swap": "outerHTML swap:250ms"} if row else {}))


def _when(ts):
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else ""


REPO = "https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR"
NAV = [("home", "Inicio", "/"), ("new", "Nuevo experimento", "/new"), ("history", "Historial", "/experiments"),
       ("help", "Ayuda", "/help"), ("api", "API", "/docs")]
LOGO = NotStr(
    '<svg viewBox="0 0 76 44" aria-hidden="true" focusable="false"><defs><linearGradient id="lg" x1="0" x2="1">'
    '<stop offset="0" stop-color="var(--color-lqr)"/><stop offset=".55" stop-color="var(--color-cascade)"/>'
    '<stop offset="1" stop-color="var(--color-mpc)"/></linearGradient></defs>'
    '<path d="M38 22C30 8 6 6 6 22s24 14 32 0 32-16 32 0-24 14-32 0z" fill="none" stroke="url(#lg)" '
    'stroke-width="7" stroke-linecap="round"/></svg>')
THEME_ICONS = NotStr(
    '<svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'
    '<svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4'
    'M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>')


def _page(title, *content, active=None):
    """Whole page: header with the menu and the theme button, content and footer."""
    links = [A(text, href=href, aria_current="page" if key == active else None) for key, text, href in NAV]
    return (Title(f"{title} · Plataforma MPC + LQR"),
            A("Saltar al contenido", href="#contenido", cls="skip-link"),
            Header(Div(A(LOGO, Span("Plataforma MPC + LQR", Small("Experimentos de control en MuJoCo")),
                         href="/", cls="brand", aria_label="Inicio: Plataforma MPC + LQR"),
                       Nav(*links, cls="nav-links", aria_label="Menú principal"),
                       Button(THEME_ICONS, id="theme-toggle", type="button", cls="theme-toggle",
                              aria_label="Cambiar tema", aria_pressed="false"),
                       cls="bar"),
                   cls="site-header"),
            Main(*content, id="contenido", cls="page", tabindex="-1"),
            Footer(Div(Span("Universidad de Antioquia · Simulación en MuJoCo · ", f"v{settings.VERSION}"),
                       Span(A("Repositorio", href=REPO), " · ", A("Documentación de la API", href="/docs"),
                            " · ", A("Ayuda", href="/help")),
                       cls="bar"),
                   cls="site-footer"))


def _head(title, text=None, eyebrow=None, extra=None):
    """Heading block of an inner page."""
    return Div(P(eyebrow, cls="eyebrow") if eyebrow else None, H1(title), P(text) if text else None, extra,
               cls="page-head reveal")


# ------------------------------------------------------------------------------
# form
# ------------------------------------------------------------------------------
def _fields(controller, scenario, shape="figure_eight", values=None):
    """Editable fields with the default values of (controller, scenario, course shape)."""
    values = values or {}
    base = load_config(settings.config_file(controller, scenario))

    def inputs(spec, texts):
        out = []
        for path, label in spec:
            ref = _get(base, path)
            lo, hi, _ = limits.bounds(controller, path) or (None, None, None)
            extra = {}
            if not isinstance(ref, list):
                if lo is not None:
                    extra["min"] = f"{lo:g}"
                if hi is not None:
                    extra["max"] = f"{hi:g}"
            rng = "" if lo is None and hi is None else f" Valores permitidos: {limits.describe(lo, hi)}."
            out.append(Label(label, Input(name=path, value=_fmt(values.get(path, ref)),
                                          type="text" if isinstance(ref, list) else "number",
                                          step="any", required=True, **extra),
                             title=texts[path]["what"] + rng))
        return out

    def help_link(anchor):
        return A("¿Qué significa cada parámetro?", href=f"/help?controller={controller}#{anchor}",
                 target="_blank", cls="help-link")

    notice = []
    if controller == "lqr" and scenario == "digital_twin":
        applied = all(_fmt(values.get(k, _get(base, k))) == _fmt(v) for k, v in helptext.LQR_TWIN_PRESET.items())
        notice = [Div(Strong("Atención: "), helptext.LQR_TWIN, " ", helptext.LQR_TWIN_FIX, " ",
                      Span(Strong("Ajuste aplicado."), cls="state-done") if applied else
                      A("Volver al ajuste recomendado",
                        hx_get="/form-fields?preset=lqr_twin", hx_target="#fields", hx_swap="outerHTML",
                        hx_include="[name=controller],[name=scenario],[name=shape]", href="#"),
                      cls="notice")]
    parts = [*notice,
             Fieldset(Legend(Strong(f"Pista: {SHAPES[shape]}"),
                             A("¿Qué pista elegir?", href=f"/help?controller={controller}#pista",
                               target="_blank", cls="help-link")),
                      Div(*inputs(TRACK_FIELDS[shape], helptext.TRACK), cls="fields")),
             Fieldset(Legend(Strong(f"Parámetros del controlador ({CONTROLLERS[controller]})"),
                             help_link("parametros")),
                      Div(*inputs(FIELDS[controller], helptext.PARAMS[controller]), cls="fields"))]
    if scenario == "digital_twin":
        parts.append(Fieldset(Legend(Strong("Gemelo digital"), help_link("gemelo")),
                              Div(*inputs(TWIN_FIELDS, helptext.TWIN), cls="fields")))
    parts.append(Small("Los valores mostrados son los de la configuración base ",
                       Code(settings.config_file(controller, scenario)),
                       ". Los demás parámetros (y cualquier otro por medio de la API) "
                       "conservan su valor por defecto.", cls="muted"))
    return Div(*parts, id="fields")


def _choice(name, value, checked, title, text=None, extra=None, dot=None):
    """Radio button drawn as a card (accessible: a real input inside its label)."""
    return Label(Input(type="radio", name=name, value=value, checked=checked),
                 Span(Span(Span(cls=f"dot dot-{dot}") if dot else None, Strong(title), cls="choice-title"),
                      Small(text) if text else None, extra, cls="choice-body"),
                 cls="choice")


def _shape_icons():
    """Small drawing of each course (computed once)."""
    if not _SHAPE_ICONS:
        track = load_config(settings.config_file("cascade", "nominal"))["track"]
        for key in SHAPES:
            _SHAPE_ICONS[key] = _track_svg(build_track(**{**track, "shape": key, "num_points": 300}),
                                           SHAPES[key], cls="choice-track", size=(120, 64), marker=False)
    return _SHAPE_ICONS


_SHAPE_ICONS = {}


def _form(controller="cascade", scenario="nominal", time=60.0, seed=0, label="", values=None, error=None,
          shape="figure_eight", video=False):
    tip = {name: what for name, what, _ in helptext.GENERAL}
    icons = _shape_icons()
    swap = dict(hx_get="/form-fields", hx_target="#fields", hx_swap="outerHTML", hx_trigger="change",
                hx_include="[name=controller],[name=scenario],[name=shape]")
    return Form(
        Div(Strong("No se pudo lanzar. "), error.removeprefix("No se pudo lanzar: "), cls="form-error",
            role="alert") if error else None,
        Section(H2(Span("1", cls="n"), "Controlador, escenario y pista",
                   A("¿Cuál elegir?", href="/help#opciones", target="_blank", cls="help-link")),
                Fieldset(Legend("Controlador", cls="visually-hidden"),
                         Div(*[_choice("controller", k, k == controller, v, helptext.CONTROLLER_INFO[k]["short"],
                                       dot=k) for k, v in CONTROLLERS.items()], cls="choice-grid"),
                         title=tip["Controlador"], cls="plain"),
                Fieldset(Legend("Escenario"),
                         Div(*[_choice("scenario", k, k == scenario, v.split(" (")[0], helptext.SCENARIO_INFO[k])
                               for k, v in SCENARIOS.items()], cls="choice-grid two"),
                         title=tip["Escenario"], cls="plain"),
                Fieldset(Legend("Pista"),
                         Div(*[_choice("shape", k, k == shape, v, extra=icons[k]) for k, v in SHAPES.items()],
                             cls="choice-grid shapes"),
                         title=tip["Pista"], cls="plain"),
                cls="form-section", **swap),
        Section(H2(Span("2", cls="n"), "Duración y repetición"),
                Div(Label(f"Tiempo simulado [s]",
                          Input(name="time", type="number", value=f"{time:g}", min="1",
                                max=f"{settings.MAX_TIME:g}", step="any", required=True,
                                aria_describedby="time-hint"),
                          Small(f"Máximo {settings.MAX_TIME:g} s. Una vuelta tarda de 8 a 35 s según la pista.",
                                id="time-hint"),
                          title=tip["Tiempo simulado"]),
                    Label("Semilla",
                          Input(name="seed", type="number", value=str(seed), min="0", step="1", required=True,
                                aria_describedby="seed-hint"),
                          Small("Solo influye en el gemelo digital.", id="seed-hint"),
                          title=tip["Semilla"]),
                    Label("Etiqueta (opcional)",
                          Input(name="label", value=label or "", maxlength="80", placeholder="p. ej. Qi = 80"),
                          Small("Para reconocerlo en el historial."),
                          title=tip["Etiqueta"]),
                    cls="fields"),
                Label(Input(type="checkbox", name="video", role="switch", checked=video),
                      f" Grabar video de la simulación en MuJoCo (tarda más; máximo {settings.MAX_VIDEO_TIME:g} s "
                      "simulados)", title=tip["Video"], cls="switch"),
                cls="form-section"),
        Section(H2(Span("3", cls="n"), "Parámetros"),
                P(Small("Pase el ratón sobre un parámetro para ver qué hace y qué valores se permiten. La ",
                        A("Ayuda", href="/help", target="_blank"), " lo explica con más detalle.")),
                _fields(controller, scenario, shape, values),
                cls="form-section"),
        Div(Small("El experimento entra a la cola y la página muestra el avance."),
            Button(NotStr('<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
                          '<path d="M8 5v14l11-7z"/></svg>'), "Lanzar experimento", type="submit",
                   cls="btn btn-primary"),
            cls="submit-bar"),
        method="post", action="/experiments", cls="experiment-form")


def _request_from_form(form):
    controller = form.get("controller", "cascade")
    scenario = form.get("scenario", "nominal")
    shape = form.get("shape", "figure_eight")
    if controller not in FIELDS or scenario not in settings.SCENARIOS or shape not in SHAPES:
        raise ValueError("controlador, escenario o pista no válidos")
    base = load_config(settings.config_file(controller, scenario))
    over = {}
    if shape != base["track"]["shape"]:
        _set(over, "track.shape", shape)
    specs = TRACK_FIELDS[shape] + FIELDS[controller] + (TWIN_FIELDS if scenario == "digital_twin" else [])
    for path, label in specs:
        if form.get(path) is None:              # field not sent: keep the default value
            continue
        ref = _get(base, path)
        value = _parse(form.get(path), ref, label)
        if value != ref:
            _set(over, path, value)
    try:
        time, seed = float(form.get("time", 30)), int(float(form.get("seed", 0)))
    except ValueError:
        raise ValueError("tiempo o semilla no válidos")
    labels = {path: label for path, label in specs}
    cfg = load_config(settings.config_file(controller, scenario),
                      {"track": over.get("track", {}), "params": over.get("params", {}),
                       "uncertainty": over.get("uncertainty", {})})
    problems = []
    for path, value, lo, hi in limits.violations(cfg):
        base_path, _, idx = path.partition("[")
        name = labels.get(base_path, base_path)
        if idx:
            name += f" (valor {int(idx.rstrip(']')) + 1})"
        if path == "params.v_min_profile" and lo is None and hi == cfg["params"]["v_max_profile"]:
            problems.append("la velocidad mínima del perfil no puede ser mayor que la máxima")
        else:
            verb = "estar" if lo is not None and hi is not None else "ser"
            shown = f"{value:g}" if isinstance(value, (int, float)) else value
            problems.append(f"«{name}» debe {verb} {limits.describe(lo, hi)} (se escribió {shown})")
    if problems:
        raise ValueError("; ".join(problems))
    track = {**base["track"], **over.get("track", {})}
    radius = min_turn_radius(build_track(**track))
    if radius < MIN_RADIUS:
        raise ValueError(f"la curva más cerrada de la pista tiene un radio de {radius * 100:.1f} cm y el "
                         f"carrito necesita al menos {MIN_RADIUS * 100:.0f} cm; use un tamaño mayor, menos "
                         "ondas o una amplitud menor")
    video = form.get("video") in ("on", "true", "1")
    if video and time > settings.MAX_VIDEO_TIME:
        raise ValueError(f"con video, el tiempo simulado debe ser de {settings.MAX_VIDEO_TIME:g} s o menos")
    return ExperimentRequest(controller=controller, scenario=scenario, time=time, seed=seed, video=video,
                             label=(form.get("label") or "").strip() or None, track=over.get("track", {}),
                             params=over.get("params", {}), uncertainty=over.get("uncertainty", {}))


def _flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(_flatten(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


# ------------------------------------------------------------------------------
# results
# ------------------------------------------------------------------------------
def _status_block(jobs, job_id, local=False):
    s = jobs.get(job_id)
    state = s["state"]
    head = H3(_pill(state), cls="status-title")
    if state in ("queued", "running"):
        pct = int(round(100 * s.get("progress", 0)))
        info = (f"Esperando turno (hay {s['queue_position']} antes)" if state == "queued" and s.get("queue_position")
                else "Esperando turno" if state == "queued"
                else "Guardando el video..." if s.get("video") and pct >= 100 and not s.get("video_error")
                else f"{pct} % del tiempo simulado" + (" (grabando el video)" if s.get("video") and not s.get("video_error") else ""))
        return Article(head, Progress(value=str(pct), max="100", aria_label="Avance de la simulación"),
                       P(info, aria_live="polite"), id="status", hx_get=f"/experiments/{job_id}/status",
                       hx_trigger="every 2s", hx_swap="outerHTML")
    if state == "error":
        return Article(head, P(s.get("error", "error desconocido"), cls="error"),
                       Div(A("Volver a intentarlo con estos parámetros", href=f"/new?from={job_id}",
                             cls="btn btn-ghost btn-sm"),
                           _delete_button(job_id, state, s.get("label") or job_id) if settings.ALLOW_DELETE else None,
                           cls="btn-row"),
                       Div(id="delete-msg"), id="status")

    summary = s.get("summary", {})
    warn = None
    if summary.get("unstable_at_s") is not None or summary.get("lost_track_at_s") is not None:
        what = ("la simulación se volvió inestable a los {:.1f} s".format(summary["unstable_at_s"])
                if summary.get("unstable_at_s") is not None
                else "el carrito se salió del camino a los {:.1f} s".format(summary["lost_track_at_s"]))
        why = (helptext.LQR_TWIN + " " + helptext.LQR_TWIN_FIX
               if s.get("controller") == "lqr" and s.get("scenario") == "digital_twin"
               else "Los parámetros elegidos no permiten seguir el camino; pruebe valores más cercanos a los "
                    "originales o una pista más suave. Es un resultado del experimento, no una falla.")
        warn = Div(Strong(f"En este experimento {what}. "), why, cls="notice")
    rows = []
    for key, label, fmt in SUMMARY:
        v = summary.get(key)
        rows.append(Tr(Td(label), Td("—" if v is None else fmt.format(v))))

    def tile(key, label, unit, hint):
        v = summary.get(key)
        fmt = next(f for k, _, f in SUMMARY if k == key)
        return Div(P(label, cls="label"), P("—" if v is None else fmt.format(v), Small(unit) if unit else None,
                                            cls="value"), P(hint, cls="hint"), cls="stat")
    first = (tile("mean_lap_rms_cm", "RMS medio por vuelta", "cm", "Error lateral típico; menor es mejor")
             if summary.get("mean_lap_rms_cm") is not None else
             tile("rms_cm", "RMS de toda la corrida", "cm", "No se completó una vuelta; menor es mejor"))
    tiles = Div(first,
                tile("max_abs_error_cm", "Error lateral máximo", "cm", "El peor instante de la corrida"),
                tile("laps", "Vueltas completas", None, "Vueltas usadas para el RMS"),
                tile("mean_speed", "Velocidad media", "m/s", "Promedio de toda la corrida"),
                cls="grid-4 stats")
    icon = NotStr('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                  'stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m0 0l-4-4m4 4l4-4M5 21h14"/></svg>')
    files = [A(icon, name, href=f"/api/experiments/{job_id}/files/{name}", cls="btn btn-ghost btn-sm",
               download=name) for name in ("timeseries.csv", "summary.json", "config.yaml")]
    cfg_path = jobs.file(job_id, "config.yaml")
    with open(cfg_path, encoding="utf-8") as f:
        cfg_text = f.read()
    return Div(
        Div(head, Span(f"{s.get('duration_s', 0):.1f} s de cómputo", cls="chip"), cls="status-line"),
        warn,
        tiles,
        Div(Article(H3("Simulación en MuJoCo"), *_video_block(jobs, job_id, s, local), cls="video-card"),
            Article(H3("Todos los resultados"), Div(Table(Tbody(*rows), cls="summary"), cls="overflow-auto"),
                    A("¿Cómo leer estos resultados?", href="/help#resultados", target="_blank",
                      cls="help-link"), cls="summary-card"),
            cls="result-grid"),
        Article(H3("Gráficas"), Img(src=f"/api/experiments/{job_id}/files/plot.svg", loading="lazy",
                                    alt="Trayectoria, error lateral y velocidad"), cls="plot"),
        Article(H3("Descargas y siguiente paso"),
                Div(*files, cls="downloads"),
                Div(A("Repetir con otros parámetros", href=f"/new?from={job_id}", cls="btn btn-primary"),
                    A("Ver el historial", href="/experiments", cls="btn btn-ghost"),
                    _delete_button(job_id, state, s.get("label") or job_id) if settings.ALLOW_DELETE else None,
                    cls="btn-row", style="margin-top:var(--space-4)"),
                Div(id="delete-msg")),
        Details(Summary("Configuración completa usada"), Pre(cfg_text), cls="card"),
        id="status")


def _video_block(jobs, job_id, s, local):
    """Video of the run (if recorded) and button to open the MuJoCo viewer (local only)."""
    parts = []
    found = None
    for name in (settings.VIDEO, settings.VIDEO_GIF):
        try:
            jobs.file(job_id, name)
            found = name
            break
        except KeyError:
            pass
    if found:
        url = f"/api/experiments/{job_id}/files/{found}"
        media = (Video(src=url, controls=True, preload="metadata", playsinline=True, muted=True) if found.endswith(".mp4")
                 else Img(src=url, alt="Animación de la simulación en MuJoCo"))
        parts += [Div(media, cls="video-box"),
                  P(Small("Video en tiempo real: vista 3D de MuJoCo a la izquierda y el camino visto desde "
                          "arriba a la derecha. ", A("Descargar", href=url, download=found)))]
        if found.endswith(".gif"):
            parts.append(P(Small("Se guardó como GIF porque falta la librería imageio-ffmpeg. Para obtener un "
                                 "video MP4 (más liviano y con controles de reproducción), ejecute ",
                                 Code("python -m pip install -r requirements.txt"),
                                 " y vuelva a encender la plataforma.")))
    else:
        if s.get("video_error"):
            parts.append(P(Small("No se pudo grabar el video en este computador (", s["video_error"][:300],
                                 "). El experimento se hizo sin video; el botón del visor sigue disponible.")))
        else:
            parts.append(P(Small("Este experimento se lanzó sin video. Para verlo, use ",
                                 A("Repetir con otros parámetros", href=f"/new?from={job_id}"),
                                 " y marque «Grabar video».")))
    if local:
        parts += [Button("Abrir en el visor de MuJoCo", cls="btn btn-ghost", type="button", hx_post=f"/experiments/{job_id}/viewer",
                         hx_target=f"#viewer-{job_id}", hx_swap="innerHTML"),
                  Div(id=f"viewer-{job_id}", cls="viewer-msg")]
    return parts


# ------------------------------------------------------------------------------
# help page
# ------------------------------------------------------------------------------
KIND = {"tested": "mínimo comprobado en simulación", "physical": "límite físico o matemático"}


def _help_card(label, key, default, text, rng=None):
    lo, hi, kind = rng or (None, None, None)
    allowed = (P("Valores permitidos: ", Strong(limits.describe(lo, hi)), Small(f" ({KIND[kind]})"),
                 cls="help-meta") if kind else None)
    return Article(
        H4(label),
        P(Code(key.split(".", 1)[1]), " · por defecto: ", Strong(_fmt(default)), cls="help-meta"),
        allowed,
        P(text["what"]),
        Div(Span("▲"), Span(Strong("Si se aumenta: "), text["up"]), cls="effect"),
        Div(Span("▼"), Span(Strong("Si se disminuye: "), text["down"]), cls="effect"),
        P(Strong("Consejo: "), text["tip"], cls="tip") if text.get("tip") else None)


def _track_points(path, w, h, pad):
    """Course points scaled to an SVG box of w x h (y axis upwards)."""
    (x0, y0), (x1, y1) = path.min(axis=0), path.max(axis=0)
    k = min((w - 2 * pad) / (x1 - x0), (h - 2 * pad) / (y1 - y0))
    ox, oy = (w - k * (x1 - x0)) / 2, (h - k * (y1 - y0)) / 2
    return [(ox + k * (x - x0), h - (oy + k * (y - y0))) for x, y in path]


def _track_svg(path, label, cls="track-preview", size=(260, 170), marker=True):
    """Small drawing of a course (inline SVG, start point and direction of travel marked)."""
    w, h = size
    pts = _track_points(path, w, h, max(6, w // 20))
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts + pts[:1])
    (sx, sy), (nx, ny) = pts[0], pts[min(6, len(pts) - 1)]
    start = (f'<circle class="track-start" cx="{sx:.1f}" cy="{sy:.1f}" r="5"/>'
             f'<line class="track-dir" x1="{sx:.1f}" y1="{sy:.1f}" x2="{nx:.1f}" y2="{ny:.1f}"/>' if marker else "")
    return NotStr(
        f'<svg class="{cls}" viewBox="0 0 {w} {h}" role="img" aria-label="Pista: {label}">'
        f'<polyline class="track-line" points="{line}"/>{start}</svg>')


def _help_page(controller):
    nominal = load_config(settings.config_file(controller, "nominal"))
    twin = load_config(settings.config_file(controller, "digital_twin"))
    summary_labels = {key: label for key, label, _ in SUMMARY}
    sections = [("empezar", "Cómo empezar"), ("opciones", "Opciones del experimento"), ("pista", "Pistas"),
                ("parametros", "Parámetros del controlador"), ("gemelo", "Gemelo digital"),
                ("resultados", "Resultados"), ("herramientas", "Herramientas"), ("consejos", "Consejos")]
    selector = Div(*[A(Span(cls=f"dot dot-{key}"), name, href=f"/help?controller={key}#parametros",
                       cls="btn btn-sm " + ("btn-primary" if key == controller else "btn-ghost"),
                       aria_current="true" if key == controller else None)
                     for key, name in CONTROLLERS.items()], cls="selector")
    return _page(
        "Ayuda",
        _head("Ayuda", "Qué hace cada opción del simulador y cada parámetro de los controladores. Los "
              "parámetros cambian según el controlador elegido.", eyebrow="Guía"),
        Nav(*[A(title, href=f"#{key}") for key, title in sections], cls="help-toc", aria_label="Secciones de la ayuda"),

        Div(H2("Cómo empezar"),
            Ol(Li("En ", A("Nuevo experimento", href="/new"), ", elija el controlador y el escenario."),
               Li("Escriba el tiempo simulado (60 s permite ver al menos una vuelta) y, si quiere, "
                  "cambie algún parámetro."),
               Li("Pulse ", Strong("Lanzar experimento"), " y espere a que termine."),
               Li("Revise los resultados y las gráficas; compare con otros experimentos en el ",
                  A("Historial", href="/experiments"), ".")),
            id="empezar", cls="help-section"),

        Div(H2("Opciones del experimento"),
            Div(*[Article(H4(name), P(what), P(Strong("Consejo: "), tip, cls="tip"))
                  for name, what, tip in helptext.GENERAL], cls="help-grid"),
            id="opciones", cls="help-section"),

        Div(H2("Pistas"),
            P("Las tres pistas son circuitos cerrados, así que en todas se mide el error por vuelta. "
              "El punto naranja marca la salida y la dirección de recorrido con ",
              Strong(CONTROLLERS[controller]), "."),
            Div(*[Article(H4(t["name"]),
                          _track_svg(build_track(**{**nominal["track"], "shape": key, "num_points": 400}),
                                     t["name"]),
                          P(t["what"]), P(Strong("Qué pone a prueba: "), t["tests"], cls="tip"))
                  for key, t in helptext.SHAPES.items()], cls="help-grid"),
            H3("Parámetros de las pistas", style="margin-top:1.5rem"),
            P("Aparecen en el formulario según la pista elegida. Una pista con curvas más cerradas "
              "que 15 cm de radio no se acepta, porque el carrito no puede girar tanto."),
            Div(*[_help_card(label, path, _get(nominal, path), helptext.TRACK[path], limits.TRACK[path])
                  for spec in TRACK_FIELDS.values() for path, label in spec], cls="help-grid"),
            id="pista", cls="help-section"),

        Div(H2("Parámetros del controlador"),
            P("Elija el controlador para ver sus parámetros:"),
            selector,
            P(f"Parámetros de ", Strong(CONTROLLERS[controller]),
              " que se pueden cambiar en el formulario. Los efectos descritos son la tendencia "
              "habitual; conviene cambiar un parámetro a la vez y comparar con el historial. Cada "
              "parámetro tiene un rango permitido: el mínimo comprobado se obtuvo bajando el parámetro "
              "en simulación hasta que el carrito dejaba de seguir el ocho; valores fuera del rango no "
              "se aceptan."),
            Div(*[_help_card(label, path, _get(nominal, path), helptext.PARAMS[controller][path],
                             limits.bounds(controller, path))
                  for path, label in FIELDS[controller]], cls="help-grid"),
            id="parametros", cls="help-section"),

        Div(H2("Gemelo digital"),
            P("Estos parámetros aparecen solo con el escenario ", Strong("Gemelo digital"),
              ". Describen las imperfecciones del carrito real: sensores, servo, motor y diferencias "
              "físicas. Poner un valor en 0 elimina esa fuente de error, lo que permite ver cuánto "
              "influye cada una."),
            Div(*[_help_card(label, path, _get(twin, path), helptext.TWIN[path], limits.TWIN[path])
                  for path, label in TWIN_FIELDS], cls="help-grid"),
            id="gemelo", cls="help-section"),

        Div(H2("Resultados"),
            P("El ", Strong("error lateral"), " es la distancia entre el carrito y el camino. El ",
              Strong("RMS"), " resume ese error en un solo número, como un promedio: cuanto más "
              "pequeño, mejor."),
            Div(Table(Thead(Tr(Th("Resultado"), Th("Qué significa"))),
                      Tbody(*[Tr(Td(summary_labels[key]), Td(text)) for key, text in helptext.RESULTS])),
                cls="table-wrap"),
            id="resultados", cls="help-section"),

        Div(H2("Herramientas"),
            Div(Table(Tbody(*[Tr(Td(Strong(name)), Td(text)) for name, text in helptext.TOOLS])),
                cls="table-wrap"),
            id="herramientas", cls="help-section"),

        Div(H2("Consejos"), Ul(*[Li(t) for t in helptext.TIPS]), id="consejos", cls="help-section"),
    )


# ------------------------------------------------------------------------------
# home page
# ------------------------------------------------------------------------------
# mean RMS per lap in the ideal scenario on the figure eight (README, "Resultados"); each controller
# uses its own configuration (course size, speed profile, torque limits), see doc/5_results.md
KEY_RESULTS = {"lqr": ("0.18", "cm", "RMS por vuelta, escenario ideal"),
               "mpc": ("2.05", "cm", "RMS por vuelta, escenario ideal"),
               "cascade": ("1.37", "cm", "RMS por vuelta, escenario ideal")}
HOME_ORDER = ("lqr", "mpc", "cascade")


def _hero_svg():
    """Figure eight with the three controllers driving on it (SVG animation, paused with reduced motion)."""
    track = load_config(settings.config_file("cascade", "nominal"))["track"]
    w, h = 520, 300
    pts = _track_points(build_track(**{**track, "num_points": 240}), w, h, 34)
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"
    cars = []
    for i, key in enumerate(HOME_ORDER):
        cars.append(
            f'<g class="car"><rect x="-11" y="-6.5" width="22" height="13" rx="4" fill="var(--color-{key})" '
            f'stroke="var(--color-surface)" stroke-width="2"/><rect x="4" y="-4" width="4" height="8" rx="1.5" '
            f'fill="var(--color-surface)" opacity=".85"/>'
            f'<animateMotion dur="14s" repeatCount="indefinite" rotate="auto" begin="-{i * 14 / 3:.2f}s">'
            f'<mpath href="#hero-track"/></animateMotion></g>')
    return NotStr(
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-labelledby="hero-svg-title">'
        f'<title id="hero-svg-title">Pista en forma de ocho con los tres controladores recorriéndola</title>'
        f'<path id="hero-track" class="track" d="{d}"/><path class="track-center" d="{d}"/>'
        + "".join(cars) + "</svg>")


def _controller_card(key, i):
    info = helptext.CONTROLLER_INFO[key]
    value, unit, what = KEY_RESULTS[key]
    return Article(
        Div(Video(Source(src=f"/static/media/{key}.mp4", type="video/mp4"), poster=f"/static/media/{key}.jpg",
                  muted=True, loop=True, autoplay=True, playsinline=True, preload="none",
                  aria_label=f"Simulación en MuJoCo del controlador {CONTROLLERS[key]}"),
            Span(Span(cls=f"dot dot-{key}"), info["tag"], cls="chip badge"), cls="media"),
        Div(H3(CONTROLLERS[key]), P(Strong(info["short"])), P(info["long"]),
            Div(Strong(value, Small(f" {unit}") if unit else None, cls="num"), Span(what), cls="metric"),
            A("Probar este controlador", href=f"/new?controller={key}", cls="btn btn-ghost btn-sm"),
            cls="body"),
        cls=f"ctrl-card accent-top accent-{key} reveal reveal-{i + 2}")


def _home(jobs):
    nominal = load_config(settings.config_file("cascade", "nominal"))
    recent = jobs.list()[:4]
    rows = [A(Span(Span(cls=f"dot dot-{r.get('controller')}"), Strong(r.get("label") or r["id"]), cls="who"),
              Span(CONTROLLERS.get(r.get("controller"), ""), " · ", SHAPES.get(r.get("shape", "figure_eight"), ""),
                   cls="muted"),
              _pill(r["state"]), href=f"/experiments/{r['id']}", cls="recent-row") for r in recent]
    hero = Section(
        Div(Div(P("Universidad de Antioquia · Control de vehículos autónomos", cls="eyebrow"),
                H1("Experimente con ", Span("LQR, MPC y la cascada", cls="gradient-text"), " en un carrito autónomo"),
                P("Una plataforma para lanzar simulaciones en MuJoCo desde el navegador: elija un controlador, "
                  "una pista y un escenario, cambie sus parámetros y compare el error de seguimiento, la "
                  "velocidad y el video de cada corrida.", cls="lead"),
                Div(A(NotStr('<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
                             '<path d="M8 5v14l11-7z"/></svg>'), "Lanzar un experimento", href="/new",
                      cls="btn btn-primary"),
                    A("Cómo funciona", href="#como-funciona", cls="btn btn-ghost"),
                    cls="btn-row"),
                cls="reveal"),
            Figure(_hero_svg(),
                   Figcaption(*[Span(Span(cls=f"dot dot-{k}"), CONTROLLERS[k], cls="chip") for k in HOME_ORDER],
                              cls="legend"),
                   cls="hero-visual reveal reveal-2"),
            cls="hero-grid"),
        cls="hero")
    numbers = Div(
        Div(P("Controladores", cls="label"), P("3", cls="value"), P("LQR, MPC y cascada MPC + LQR", cls="hint"),
            cls="stat"),
        Div(P("Pistas", cls="label"), P("3", cls="value"), P("Ocho, circunferencia y óvalo con ondas", cls="hint"),
            cls="stat"),
        Div(P("Escenarios", cls="label"), P("2", cls="value"), P("Ideal y gemelo digital con sensores reales",
                                                                 cls="hint"), cls="stat"),
        Div(P("Mejor RMS por vuelta", cls="label"), P("0.18", Small("cm"), cls="value"),
            P("LQR en el escenario ideal", cls="hint"), cls="stat"),
        cls="grid-4 reveal reveal-3")
    controllers = Section(
        Div(Div(H2("Tres controladores"),
                P("Los tres siguen el mismo camino con el mismo carrito simulado. Cada uno tiene su propia "
                  "configuración, así que conviene leer la ", A("discusión de resultados",
                  href=f"{REPO}/blob/main/doc/es/5_resultados.md"), " antes de comparar los números.")),
            cls="section-head"),
        Div(*[_controller_card(k, i) for i, k in enumerate(HOME_ORDER)], cls="grid-3"),
        cls="section", id="controladores")
    courses = Section(
        Div(Div(H2("Tres pistas"),
                P("Todas son circuitos cerrados, así que en todas se mide el error por vuelta. El punto "
                  "naranja marca la salida y la dirección de recorrido.")),
            A("Ver los parámetros de las pistas", href="/help#pista", cls="btn btn-ghost btn-sm"),
            cls="section-head"),
        Div(*[Article(_track_svg(build_track(**{**nominal["track"], "shape": key, "num_points": 400}), t["name"]),
                      H3(t["name"]), P(t["what"]), P(Strong("Pone a prueba: "), t["tests"], cls="tip"),
                      cls="course-card")
              for key, t in helptext.SHAPES.items()], cls="grid-3"),
        cls="section", id="pistas")
    steps = Section(
        Div(Div(H2("Cómo funciona"), P("Del formulario al resultado en cuatro pasos; no hace falta instalar "
                                        "nada en el navegador.")), cls="section-head"),
        Div(Div(H3("Elija"), P("Controlador, escenario (ideal o gemelo digital) y pista."), cls="step"),
            Div(H3("Ajuste"), P("Cambie los parámetros que quiera comparar; los rangos permitidos se "
                                "comprueban antes de lanzar."), cls="step"),
            Div(H3("Lance"), P("El experimento entra a una cola y la página muestra el avance de la "
                               "simulación."), cls="step"),
            Div(H3("Analice"), P("Error por vuelta, gráficas, video de MuJoCo y los datos en CSV para "
                                 "seguir trabajando."), cls="step"),
            cls="steps"),
        cls="section", id="como-funciona")
    history = Section(
        Div(Div(H2("Experimentos recientes")),
            A("Ver todo el historial", href="/experiments", cls="btn btn-ghost btn-sm"), cls="section-head"),
        Div(*rows, cls="recent card") if rows else
        Div(P("Todavía no hay experimentos. El primero tarda menos de un minuto con los valores por defecto."),
            A("Lanzar el primero", href="/new", cls="btn btn-primary"), cls="card empty"),
        cls="section")
    cta = Section(Div(H2("¿Listo para probar?"),
                      P("La cascada con el escenario ideal es un buen punto de partida; después cambie un parámetro "
                        "a la vez y compare en el historial."),
                      Div(A("Lanzar un experimento", href="/new", cls="btn btn-primary"),
                          A("Leer la ayuda", href="/help", cls="btn btn-ghost"), cls="btn-row"),
                      cls="cta"), cls="section")
    return _page("Inicio", hero, numbers, controllers, courses, steps, history, cta, active="home")


# ------------------------------------------------------------------------------
# application
# ------------------------------------------------------------------------------
def create_ui(jobs):
    # htmx and Pico CSS are served from app/static (no external CDN needed);
    # FastHTML is used without its default catch-all static route on purpose.
    app = FastHTML(default_hdrs=False, title="Plataforma MPC + LQR",
                   secret_key=os.environ.get("PLATFORM_SECRET", "plataforma-mpc-lqr"),
                   hdrs=(Meta(charset="utf-8"),
                         Meta(name="viewport", content="width=device-width, initial-scale=1"),
                         Meta(name="color-scheme", content="light dark"),
                         Meta(name="description", content="Plataforma de experimentación con controladores "
                              "LQR, MPC y cascada MPC + LQR para un vehículo autónomo simulado en MuJoCo."),
                         Link(rel="icon", href="/static/favicon.svg", type="image/svg+xml"),
                         Link(rel="preload", href="/static/fonts/inter-latin-wght-normal.woff2", **{"as": "font"},
                              type="font/woff2", crossorigin=""),
                         Link(rel="stylesheet", href="/static/pico.min.css"),
                         Link(rel="stylesheet", href="/static/theme.css"),
                         Script(src="/static/theme.js"),          # before the body: no flash of the other theme
                         Script(src="/static/htmx.min.js", defer=True)))
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    def home(req):
        src = req.query_params.get("from")
        if src:                                   # old links: /?from=<id> now lives in /new
            return RedirectResponse(f"/new?from={quote(src)}", status_code=307)
        return _home(jobs)

    @app.get("/new")
    def new_experiment(req):
        src = req.query_params.get("from")
        head = _head("Nuevo experimento", "Elija el controlador y la pista, ajuste los parámetros y lance la "
                     "simulación. El resultado queda guardado en el historial con todos sus archivos.",
                     eyebrow="Experimento")
        if src:
            try:
                with open(os.path.join(jobs._dir(src), "request.json"), encoding="utf-8") as f:
                    r = json.load(f)
                track = r.get("track", {})
                values = _flatten({"track": track, "params": r["params"], "uncertainty": r["uncertainty"]})
                return _page("Nuevo experimento",
                             _head("Nuevo experimento", None, eyebrow="Experimento",
                                   extra=P("Copia del experimento ", A(src, href=f"/experiments/{src}"),
                                           ": cambie lo que quiera comparar y vuelva a lanzarlo.")),
                             _form(r["controller"], r["scenario"], r["time"], r["seed"],
                                   r.get("label") or "", values, shape=track.get("shape", "figure_eight"),
                                   video=r.get("video", False)),
                             active="new")
            except (KeyError, OSError, ValueError):
                pass
        q = req.query_params
        controller = q.get("controller") if q.get("controller") in FIELDS else "cascade"
        scenario = q.get("scenario") if q.get("scenario") in settings.SCENARIOS else "nominal"
        shape = q.get("shape") if q.get("shape") in SHAPES else "figure_eight"
        return _page("Nuevo experimento", head, _form(controller, scenario, shape=shape), active="new")

    @app.get("/form-fields")
    def form_fields(controller: str = "cascade", scenario: str = "nominal", shape: str = "figure_eight",
                    preset: str = ""):
        if controller not in FIELDS or scenario not in settings.SCENARIOS:
            controller, scenario = "cascade", "nominal"
        values = dict(helptext.LQR_TWIN_PRESET) if preset == "lqr_twin" and controller == "lqr" else None
        return _fields(controller, scenario, shape if shape in SHAPES else "figure_eight", values)

    @app.post("/experiments")
    async def launch(req):
        form = await req.form()
        try:
            status = jobs.submit(_request_from_form(form))
        except (ValueError, KeyError, QueueFull) as exc:
            msg = getattr(exc, "errors", None)
            msg = "; ".join(e["msg"] for e in exc.errors()) if callable(msg) else str(exc).strip("'\"")
            c, s = form.get("controller", "cascade"), form.get("scenario", "nominal")
            shape = form.get("shape", "figure_eight")
            if c not in FIELDS or s not in settings.SCENARIOS:
                c, s = "cascade", "nominal"
            shape = shape if shape in SHAPES else "figure_eight"
            specs = TRACK_FIELDS[shape] + FIELDS[c] + TWIN_FIELDS
            values = {k: form.get(k) for k, _ in specs if form.get(k) is not None}

            def number(key, default, kind=float):
                try:
                    return kind(float(form.get(key) or default))
                except ValueError:
                    return default
            return _page("Nuevo experimento", _head("Nuevo experimento", eyebrow="Experimento"),
                         _form(c, s, number("time", 60.0), number("seed", 0, int), form.get("label", ""),
                               values, error=f"No se pudo lanzar: {msg}", shape=shape,
                               video=form.get("video") in ("on", "true", "1")),
                         active="new")
        return RedirectResponse(f"/experiments/{status['id']}", status_code=303)

    @app.get("/experiments")
    def history(req):
        allow = settings.ALLOW_DELETE
        rows = []
        for s in jobs.list():
            rms = (s.get("summary") or {}).get("rms_cm")
            c = s.get("controller")
            rows.append(Tr(Td(A(s.get("label") or s["id"], href=f"/experiments/{s['id']}"),
                              Small(s["id"], cls="muted id") if s.get("label") else None),
                           Td(Span(Span(cls=f"dot dot-{c}"), CONTROLLERS.get(c, ""), cls="who")),
                           Td(SCENARIOS.get(s.get("scenario"), "").split(" (")[0]),
                           Td(SHAPES.get(s.get("shape", "figure_eight"), "")),
                           Td(f"{s.get('time', 0):g}", cls="num"), Td(str(s.get("seed", "")), cls="num"),
                           Td(_pill(s["state"])),
                           Td("—" if rms is None else f"{rms:.3f}", cls="num"),
                           Td(_when(s.get("created")), cls="muted nowrap"),
                           Td(_delete_button(s["id"], s["state"], s.get("label") or s["id"], row=True))
                           if allow else None,
                           id=f"row-{s['id']}"))
        new = A("Nuevo experimento", href="/new", cls="btn btn-primary")
        q = req.query_params
        msg = None
        if q.get("deleted") is not None:
            try:
                n, freed, skipped = int(q.get("deleted")), int(q.get("freed", 0)), int(q.get("skipped", 0))
                msg = Div(Strong("Se eliminó 1 experimento" if n == 1 else f"Se eliminaron {n} experimentos"), f" y se liberaron {_size(freed)}.",
                          f" {skipped} en cola o simulando se conservaron." if skipped else "",
                          f" {q.get('failed')} no se pudieron borrar (¿hay un archivo abierto en otro programa?)."
                          if q.get("failed") else "", cls="notice notice-ok", role="status")
            except ValueError:
                pass
        actions = [new]
        if rows and allow:
            actions.append(Button(TRASH, "Eliminar todo el historial", type="button", cls="btn btn-ghost btn-danger",
                                  hx_post="/experiments/delete-all",
                                  hx_confirm="¿Eliminar TODOS los experimentos terminados y sus archivos (videos, "
                                             "datos y gráficas)? Los que están en cola o simulando se conservan. "
                                             "No se puede deshacer."))
        if rows:
            heads = ["Experimento", "Controlador", "Escenario", "Pista", "t [s]", "Semilla", "Estado", "RMS [cm]",
                     "Creado"] + (["Acciones"] if allow else [])
            body = Div(Table(Thead(Tr(*[Th(Span(h, cls="visually-hidden") if h == "Acciones" else h,
                                           cls="num" if h in ("t [s]", "Semilla", "RMS [cm]") else None)
                                        for h in heads])),
                             Tbody(*rows)), cls="table-wrap reveal reveal-2")
        else:
            body = Div(H3("Todavía no hay experimentos"),
                       P("Lance el primero: tarda menos de un minuto con los valores por defecto."), new,
                       cls="card empty")
        return _page("Historial",
                     _head("Historial de experimentos", "Todos los experimentos lanzados desde esta página o "
                           "por medio de la API, del más reciente al más antiguo. Eliminar los que ya no necesite "
                           "libera espacio en el disco." if allow else
                           "Todos los experimentos lanzados desde esta página o por medio de la API, del más "
                           "reciente al más antiguo.", eyebrow="Resultados",
                           extra=Div(*actions, _usage(jobs), cls="btn-row history-actions") if rows else None),
                     msg, Div(id="history-msg"), body, active="history")

    def _deleted_redirect(req, url):
        """After a deletion: htmx follows HX-Redirect; a plain form post follows the 303."""
        if req.headers.get("HX-Request"):
            return HTMLResponse("", headers={"HX-Redirect": url})
        return RedirectResponse(url, status_code=303)

    @app.post("/experiments/delete-all")
    def delete_all(req):
        if not settings.ALLOW_DELETE:
            return HTMLResponse("Eliminar está desactivado en este servidor.", status_code=403)
        r = jobs.delete_all()
        url = f"/experiments?deleted={r['deleted']}&freed={r['freed_bytes']}&skipped={r['skipped']}"
        if r["failed"]:
            url += f"&failed={len(r['failed'])}"
        return _deleted_redirect(req, url)

    @app.post("/experiments/{job_id}/delete")
    def delete_one(req, job_id: str):
        row = req.query_params.get("row") == "1"
        problem = None
        if not settings.ALLOW_DELETE:
            problem = "Eliminar experimentos está desactivado en este servidor."
        else:
            try:
                freed = jobs.delete(job_id)
            except KeyError:
                problem = "Ese experimento ya no existe."
            except ValueError:
                problem = "No se puede eliminar un experimento que está en cola o simulando; espere a que termine."
            except OSError:
                problem = ("No se pudieron borrar todos los archivos: puede que uno esté abierto en otro programa "
                           "(por ejemplo el video). Ciérrelo e intente de nuevo.")
        if problem:
            note = Div(problem, cls="form-error", role="alert", id="history-msg", hx_swap_oob="true")
            if row:     # keep the row, show the message above the table
                return HTMLResponse(to_xml(note), headers={"HX-Reswap": "none"})
            return HTMLResponse(to_xml(Div(problem, cls="form-error", role="alert")), status_code=409,
                                headers={"HX-Retarget": "#delete-msg", "HX-Reswap": "innerHTML"}) \
                if req.headers.get("HX-Request") else RedirectResponse(f"/experiments/{job_id}", status_code=303)
        if row:         # the row disappears; the counter of experiments and space is updated
            return HTMLResponse(to_xml(_usage(jobs, oob=True)))
        return _deleted_redirect(req, f"/experiments?deleted=1&freed={freed}")

    @app.get("/experiments/{job_id}")
    def experiment(req, job_id: str):
        try:
            s = jobs.get(job_id)
        except KeyError:
            return _page("No encontrado", _head("Experimento no encontrado", "Puede que se haya borrado o que el "
                                               "enlace esté incompleto."),
                         A("Volver al historial", href="/experiments", cls="btn btn-ghost"), active="history")
        title = s.get("label") or f"Experimento {job_id}"
        c = s["controller"]
        chips = Div(Span(Span(cls=f"dot dot-{c}"), CONTROLLERS.get(c), cls="chip"),
                    Span(SCENARIOS.get(s["scenario"]), cls="chip"),
                    Span("Pista: ", SHAPES.get(s.get("shape", "figure_eight"), ""), cls="chip"),
                    Span(f"{s['time']:g} s simulados", cls="chip"), Span(f"Semilla {s['seed']}", cls="chip"),
                    Span(_when(s.get("created")), cls="chip"), cls="chips")
        return _page(title, _head(title, None, eyebrow=Span("Experimento ", Span(job_id, cls="id-plain")), extra=chips),
                     _status_block(jobs, job_id, viewer.available(req)), active="history")

    @app.get("/help")
    def help_page(controller: str = "cascade"):
        return _help_page(controller if controller in FIELDS else "cascade")

    @app.post("/experiments/{job_id}/viewer")
    def open_in_viewer(req, job_id: str):
        if not viewer.available(req):
            return P("El visor de MuJoCo solo se puede abrir desde el computador donde corre la plataforma.",
                     cls="error")
        try:
            s = jobs.get(job_id)
            viewer.open_viewer(jobs._dir(job_id))
        except (KeyError, OSError) as exc:
            return P(f"No se pudo abrir el visor: {exc}", cls="error")
        return P(f"Se abrió la ventana de MuJoCo en este computador. Muestra el mismo experimento en tiempo "
                 f"real y se cierra sola a los {s['time']:g} s; también puede cerrarla antes.")

    @app.get("/experiments/{job_id}/status")
    def status(req, job_id: str):
        try:
            return _status_block(jobs, job_id, viewer.available(req))
        except KeyError:
            return P("Experimento no encontrado", cls="error", id="status")

    return app
