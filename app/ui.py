"""
Web interface (FastHTML + HTMX), in Spanish and English (``?lang=en``).

    /                      home page: the project, the controllers, the courses and recent experiments
    /new                   form to launch an experiment or a batch of seeds (``?from=<id>`` copies one)
    /experiments           history, with filters and selection for comparing
    /experiments/{id}      progress and results of one experiment
    /batches/{id}          runs of a batch of seeds and their statistics
    /compare?ids=a,b,...   2 to 6 experiments side by side
    /help                  what each option and parameter does (``?controller=lqr|mpc|cascade``)

The pages use the same ``JobManager`` as the JSON API, so an experiment launched
from a script appears here and vice versa. Texts are written in Spanish and
translated with ``_()`` (app/i18n.py); the help texts come from ``H()``.

The look comes from ``app/static/theme.css`` (design tokens, light and dark themes) on top of
Pico CSS; ``app/static/theme.js`` remembers the theme chosen with the button in the header.
"""

import json
import os
from datetime import datetime
from urllib.parse import quote, urlencode

from fasthtml.common import (A, Article, Button, Code, Details, Div, FastHTML, Fieldset, Figcaption, Figure,
                             Footer, Form, FtResponse, H1, H2, H3, Header, Img, Input, Label, Legend, Li,
                             Link, Main, Meta, Nav, NotStr, Ol, Option, P, Pre, Progress, Script, Section,
                             Select, Small, Source, Span, Strong, Summary, Table, Tbody, Td, Th, Thead, Title,
                             Tr, Ul, Video, to_xml)
from starlette.responses import HTMLResponse, RedirectResponse
from starlette.staticfiles import StaticFiles

from app import limits, settings, stats, viewer, web
from app.i18n import H, _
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
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]   # same order as app/plots.py
DASHES = ["", "6 3", "6 2 1.5 2", "1.5 2.5", "6 1.5 1.5 1.5", "3 1.5"]


# ------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------
def cname(key):
    return _(CONTROLLERS.get(key, key or ""))


def sname(key, short=False):
    text = _(SCENARIOS.get(key, key or ""))
    return text.split(" (")[0] if short else text


def tname(key):
    return _(SHAPES.get(key or "figure_eight", key or ""))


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
        n = _(" ({n} números separados por coma)").format(n=len(ref)) if isinstance(ref, list) else ""
        raise ValueError(_("valor no válido en «{label}»").format(label=label) + n)


def _pill(state):
    """Colored label of the state of an experiment (the text always says the state)."""
    return Span(_(STATES.get(state, state)), cls=f"pill pill-{state}")


TRASH = NotStr('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
               'stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14M10 11v6M14 11v6"/>'
               '</svg>')
PLAY = NotStr('<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>')
DOWNLOAD = NotStr('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                  'stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m0 0l-4-4m4 4l4-4M5 21h14"/></svg>')
COMPARE = NotStr('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                 'aria-hidden="true"><path d="M3 17l5-6 4 4 8-10M3 21h18"/></svg>')


def _size(n):
    """Bytes in a readable unit."""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def _count(n, one, many):
    return (_(one) if n == 1 else _(many)).format(n=n)


def _usage(jobs, oob=False):
    """Number of experiments and disk space; updated in place after a deletion."""
    u = jobs.usage()
    text = _count(u["experiments"], "{n} experimento", "{n} experimentos") + " · " + \
        _("{size} en disco").format(size=_size(u["bytes"]))
    return Span(text, id="usage", cls="chip", hx_swap_oob="true" if oob else None)


def _delete_button(job_id, state, label, row=False):
    """Button that deletes one experiment (asks for confirmation first)."""
    cls = "btn btn-ghost btn-sm btn-danger" + (" btn-icon" if row else "")
    if state in ("queued", "running"):
        return Button(TRASH, Span(_("Eliminar"), cls="visually-hidden" if row else None), type="button",
                      disabled=True, cls=cls, title=_("No se puede eliminar mientras está en cola o simulando"))
    return Button(TRASH, Span(_("Eliminar") if row else _("Eliminar este experimento"),
                              cls="visually-hidden" if row else None),
                  type="button", cls=cls, title=_("Eliminar «{label}»").format(label=label) if row else None,
                  aria_label=_("Eliminar el experimento {label}").format(label=label),
                  hx_post=f"/experiments/{job_id}/delete" + ("?row=1" if row else ""),
                  hx_confirm=_("¿Eliminar el experimento «{label}» y todos sus archivos? No se puede deshacer.")
                  .format(label=label),
                  **({"hx_target": "closest tr", "hx_swap": "outerHTML swap:250ms"} if row else {}))


def _can_delete(status):
    return settings.ALLOW_DELETE and web.owns(status)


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


def _lang_switch(req):
    """Link to the same page in the other language."""
    other = "en" if web.lang() == "es" else "es"
    params = {k: v for k, v in req.query_params.multi_items() if k != "lang"} if req else {}
    query = urlencode(list(params.items()) + [("lang", other)]) if params else f"lang={other}"
    path = req.url.path if req else "/"
    return A(other.upper(), href=f"{path}?{query}", cls="lang-toggle", hreflang=other, lang=other,
             aria_label="Read in English" if other == "en" else "Ver en español",
             title="English" if other == "en" else "Español")


def _page(title, *content, active=None, req=None):
    """Whole page: header with the menu, the language and theme buttons, content and footer."""
    links = [A(_(text), href=href, aria_current="page" if key == active else None) for key, text, href in NAV]
    return (Title(f"{title} · {_('Plataforma MPC + LQR')}"),
            A(_("Saltar al contenido"), href="#contenido", cls="skip-link"),
            Header(Div(A(LOGO, Span(_("Plataforma MPC + LQR"), Small(_("Experimentos de control en MuJoCo"))),
                         href="/", cls="brand", aria_label=_("Inicio: Plataforma MPC + LQR")),
                       Nav(*links, cls="nav-links", aria_label=_("Menú principal")),
                       Div(_lang_switch(req),
                           Button(THEME_ICONS, id="theme-toggle", type="button", cls="theme-toggle",
                                  aria_label=_("Cambiar tema"), aria_pressed="false",
                                  data_light=_("Cambiar a tema claro"), data_dark=_("Cambiar a tema oscuro")),
                           cls="header-tools"),
                       cls="bar"),
                   cls="site-header"),
            Main(*content, id="contenido", cls="page", tabindex="-1"),
            Footer(Div(Span(_("Universidad de Antioquia · Simulación en MuJoCo"), f" · v{settings.VERSION}"),
                       Span(A(_("Repositorio"), href=REPO), " · ", A(_("Documentación de la API"), href="/docs"),
                            " · ", A(_("Ayuda"), href="/help")),
                       cls="bar"),
                   cls="site-footer"))


def _head(title, text=None, eyebrow=None, extra=None):
    """Heading block of an inner page."""
    return Div(P(eyebrow, cls="eyebrow") if eyebrow else None, H1(title), P(text) if text else None, extra,
               cls="page-head reveal")


def _not_found(title, text, back="/experiments", back_text="Volver al historial", req=None, active="history"):
    return FtResponse(_page(title, _head(title, text),
                            A(_(back_text), href=back, cls="btn btn-ghost"), active=active, req=req),
                      status_code=404)


# ------------------------------------------------------------------------------
# form
# ------------------------------------------------------------------------------
def _fields(controller, scenario, shape="figure_eight", values=None):
    """Editable fields with the default values of (controller, scenario, course shape)."""
    values = values or {}
    base = load_config(settings.config_file(controller, scenario))
    h = H()

    def inputs(spec, texts):
        out = []
        for path, label in spec:
            ref = _get(base, path)
            lo, hi, _kind = limits.bounds(controller, path) or (None, None, None)
            extra = {}
            if not isinstance(ref, list):
                if lo is not None:
                    extra["min"] = f"{lo:g}"
                if hi is not None:
                    extra["max"] = f"{hi:g}"
            rng = "" if lo is None and hi is None else \
                " " + _("Valores permitidos: {range}.").format(range=limits.describe(lo, hi, lang=web.lang()))
            out.append(Label(_(label), Input(name=path, value=_fmt(values.get(path, ref)),
                                             type="text" if isinstance(ref, list) else "number",
                                             step="any", required=True, **extra),
                             title=texts[path]["what"] + rng))
        return out

    def help_link(anchor):
        return A(_("¿Qué significa cada parámetro?"), href=f"/help?controller={controller}#{anchor}",
                 target="_blank", cls="help-link")

    notice = []
    if controller == "lqr" and scenario == "digital_twin":
        applied = all(_fmt(values.get(k, _get(base, k))) == _fmt(v) for k, v in h.LQR_TWIN_PRESET.items())
        notice = [Div(Strong(_("Atención: ")), h.LQR_TWIN, " ", h.LQR_TWIN_FIX, " ",
                      Span(Strong(_("Ajuste aplicado.")), cls="state-done") if applied else
                      A(_("Volver al ajuste recomendado"),
                        hx_get="/form-fields?preset=lqr_twin", hx_target="#fields", hx_swap="outerHTML",
                        hx_include="[name=controller],[name=scenario],[name=shape]", href="#"),
                      cls="notice")]
    parts = [*notice,
             Fieldset(Legend(Strong(_("Pista: {name}").format(name=tname(shape))),
                             A(_("¿Qué pista elegir?"), href=f"/help?controller={controller}#pista",
                               target="_blank", cls="help-link")),
                      Div(*inputs(TRACK_FIELDS[shape], h.TRACK), cls="fields")),
             Fieldset(Legend(Strong(_("Parámetros del controlador ({name})").format(name=cname(controller))),
                             help_link("parametros")),
                      Div(*inputs(FIELDS[controller], h.PARAMS[controller]), cls="fields"))]
    if scenario == "digital_twin":
        parts.append(Fieldset(Legend(Strong(_("Gemelo digital")), help_link("gemelo")),
                              Div(*inputs(TWIN_FIELDS, h.TWIN), cls="fields")))
    parts.append(Small(_("Los valores mostrados son los de la configuración base "),
                       Code(settings.config_file(controller, scenario)),
                       _(". Los demás parámetros (y cualquier otro por medio de la API) "
                         "conservan su valor por defecto."), cls="muted"))
    return Div(*parts, id="fields")


def _choice(name, value, checked, title, text=None, extra=None, dot=None):
    """Radio button drawn as a card (accessible: a real input inside its label)."""
    return Label(Input(type="radio", name=name, value=value, checked=checked),
                 Span(Span(Span(cls=f"dot dot-{dot}") if dot else None, Strong(title), cls="choice-title"),
                      Small(text) if text else None, extra, cls="choice-body"),
                 cls="choice")


_SHAPE_POINTS = {}


def _shape_icon(key):
    """Small drawing of a course for the form."""
    if key not in _SHAPE_POINTS:
        track = load_config(settings.config_file("cascade", "nominal"))["track"]
        _SHAPE_POINTS[key] = build_track(**{**track, "shape": key, "num_points": 300})
    return _track_svg(_SHAPE_POINTS[key], tname(key), cls="choice-track", size=(120, 64), marker=False)


def _form(controller="cascade", scenario="nominal", time=60.0, seed=0, label="", values=None, error=None,
          shape="figure_eight", video=False, runs=1):
    h = H()
    tip = {key: what for key, (name, what, _tip) in zip(("controller", "scenario", "track", "time", "seed",
                                                          "video", "label"), h.GENERAL)}
    swap = dict(hx_get="/form-fields", hx_target="#fields", hx_swap="outerHTML", hx_trigger="change",
                hx_include="[name=controller],[name=scenario],[name=shape]")
    return Form(
        Div(Strong(_("No se pudo lanzar. ")), error, cls="form-error", role="alert") if error else None,
        Section(H2(Span("1", cls="n"), _("Controlador, escenario y pista"),
                   A(_("¿Cuál elegir?"), href="/help#opciones", target="_blank", cls="help-link")),
                Fieldset(Legend(_("Controlador"), cls="visually-hidden"),
                         Div(*[_choice("controller", k, k == controller, cname(k), h.CONTROLLER_INFO[k]["short"],
                                       dot=k) for k in CONTROLLERS], cls="choice-grid"),
                         title=tip["controller"], cls="plain"),
                Fieldset(Legend(_("Escenario")),
                         Div(*[_choice("scenario", k, k == scenario, sname(k, short=True), h.SCENARIO_INFO[k])
                               for k in SCENARIOS], cls="choice-grid two"),
                         title=tip["scenario"], cls="plain"),
                Fieldset(Legend(_("Pista")),
                         Div(*[_choice("shape", k, k == shape, tname(k), extra=_shape_icon(k)) for k in SHAPES],
                             cls="choice-grid shapes"),
                         title=tip["track"], cls="plain"),
                cls="form-section", **swap),
        Section(H2(Span("2", cls="n"), _("Duración y repetición")),
                Div(Label(_("Tiempo simulado [s]"),
                          Input(name="time", type="number", value=f"{time:g}", min="1",
                                max=f"{settings.MAX_TIME:g}", step="any", required=True,
                                aria_describedby="time-hint"),
                          Small(_("Máximo {max} s. Una vuelta tarda de 8 a 35 s según la pista.")
                                .format(max=f"{settings.MAX_TIME:g}"), id="time-hint"),
                          title=tip["time"]),
                    Label(_("Semilla"),
                          Input(name="seed", type="number", value=str(seed), min="0", step="1", required=True,
                                aria_describedby="seed-hint"),
                          Small(_("Solo influye en el gemelo digital."), id="seed-hint"),
                          title=tip["seed"]),
                    Label(_("Repeticiones (semillas)"),
                          Input(name="runs", type="number", value=str(runs), min="1",
                                max=str(settings.MAX_BATCH), step="1", required=True, aria_describedby="runs-hint"),
                          Small(_("1 = un experimento. De 2 a {max}: un lote con semillas consecutivas y su "
                                  "estadística (sin video).").format(max=settings.MAX_BATCH), id="runs-hint"),
                          title=_("Repite el mismo experimento con las semillas siguientes y resume media, "
                                  "desviación y corridas válidas.")),
                    Label(_("Etiqueta (opcional)"),
                          Input(name="label", value=label or "", maxlength="80", placeholder=_("p. ej. Qi = 80")),
                          Small(_("Para reconocerlo en el historial.")),
                          title=tip["label"]),
                    cls="fields"),
                Label(Input(type="checkbox", name="video", role="switch", checked=video),
                      " " + _("Grabar video de la simulación en MuJoCo (tarda más; máximo {max} s simulados)")
                      .format(max=f"{settings.MAX_VIDEO_TIME:g}"), title=tip["video"], cls="switch"),
                cls="form-section"),
        Section(H2(Span("3", cls="n"), _("Parámetros")),
                P(Small(_("Pase el ratón sobre un parámetro para ver qué hace y qué valores se permiten. La "),
                        A(_("Ayuda"), href="/help", target="_blank"), _(" lo explica con más detalle."))),
                _fields(controller, scenario, shape, values),
                cls="form-section"),
        Div(Small(_("El experimento entra a la cola y la página muestra el avance.")),
            Button(PLAY, _("Lanzar experimento"), type="submit", cls="btn btn-primary"),
            cls="submit-bar"),
        method="post", action="/experiments", cls="experiment-form")


def _request_from_form(form):
    controller = form.get("controller", "cascade")
    scenario = form.get("scenario", "nominal")
    shape = form.get("shape", "figure_eight")
    if controller not in FIELDS or scenario not in settings.SCENARIOS or shape not in SHAPES:
        raise ValueError(_("controlador, escenario o pista no válidos"))
    base = load_config(settings.config_file(controller, scenario))
    over = {}
    if shape != base["track"]["shape"]:
        _set(over, "track.shape", shape)
    specs = TRACK_FIELDS[shape] + FIELDS[controller] + (TWIN_FIELDS if scenario == "digital_twin" else [])
    labels = {path: _(label) for path, label in specs}
    for path, _label in specs:
        if form.get(path) is None:              # field not sent: keep the default value
            continue
        ref = _get(base, path)
        value = _parse(form.get(path), ref, labels[path])
        if value != ref:
            _set(over, path, value)
    try:
        time, seed = float(form.get("time", 30)), int(float(form.get("seed", 0)))
        runs = int(float(form.get("runs") or 1))
    except ValueError:
        raise ValueError(_("tiempo, semilla o repeticiones no válidos"))
    cfg = load_config(settings.config_file(controller, scenario),
                      {"track": over.get("track", {}), "params": over.get("params", {}),
                       "uncertainty": over.get("uncertainty", {})})
    problems = []
    for path, value, lo, hi in limits.violations(cfg):
        base_path, _sep, idx = path.partition("[")
        name = labels.get(base_path, base_path)
        if idx:
            name += _(" (valor {i})").format(i=int(idx.rstrip("]")) + 1)
        if path == "params.v_min_profile" and lo is None and hi == cfg["params"]["v_max_profile"]:
            problems.append(_("la velocidad mínima del perfil no puede ser mayor que la máxima"))
        else:
            shown = f"{value:g}" if isinstance(value, (int, float)) else value
            text = (_("«{name}» debe estar {range} (se escribió {value})") if lo is not None and hi is not None
                    else _("«{name}» debe ser {range} (se escribió {value})"))
            problems.append(text.format(name=name, range=limits.describe(lo, hi, lang=web.lang()), value=shown))
    if problems:
        raise ValueError("; ".join(problems))
    track = {**base["track"], **over.get("track", {})}
    radius = min_turn_radius(build_track(**track))
    if radius < MIN_RADIUS:
        raise ValueError(_("la curva más cerrada de la pista tiene un radio de {r} cm y el carrito necesita al "
                           "menos {min} cm; use un tamaño mayor, menos ondas o una amplitud menor")
                         .format(r=f"{radius * 100:.1f}", min=f"{MIN_RADIUS * 100:.0f}"))
    video = form.get("video") in ("on", "true", "1")
    if video and time > settings.MAX_VIDEO_TIME:
        raise ValueError(_("con video, el tiempo simulado debe ser de {max} s o menos")
                         .format(max=f"{settings.MAX_VIDEO_TIME:g}"))
    if not 1 <= runs <= settings.MAX_BATCH:
        raise ValueError(_("las repeticiones deben estar entre 1 y {max}").format(max=settings.MAX_BATCH))
    if runs > 1 and video:
        raise ValueError(_("un lote de varias semillas no graba video; deje 1 repetición para grabarlo"))
    request = ExperimentRequest(controller=controller, scenario=scenario, time=time, seed=seed, video=video,
                                label=(form.get("label") or "").strip() or None, track=over.get("track", {}),
                                params=over.get("params", {}), uncertainty=over.get("uncertainty", {}))
    return request, runs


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
    head = H2(_pill(state), cls="status-title")
    can_delete = _can_delete(s)
    if state in ("queued", "running"):
        pct = int(round(100 * s.get("progress", 0)))
        recording = s.get("video") and not s.get("video_error")
        info = (_("Esperando turno (hay {n} antes)").format(n=s["queue_position"])
                if state == "queued" and s.get("queue_position")
                else _("Esperando turno") if state == "queued"
                else _("Guardando el video...") if recording and pct >= 100
                else _("{pct} % del tiempo simulado").format(pct=pct) + (_(" (grabando el video)") if recording else ""))
        return Article(head, Progress(value=str(pct), max="100", aria_label=_("Avance de la simulación")),
                       P(info, aria_live="polite"), id="status", hx_get=f"/experiments/{job_id}/status",
                       hx_trigger="every 2s", hx_swap="outerHTML")
    if state == "error":
        return Article(head, P(s.get("error", _("error desconocido")), cls="error"),
                       Div(A(_("Volver a intentarlo con estos parámetros"), href=f"/new?from={job_id}",
                             cls="btn btn-ghost btn-sm"),
                           _delete_button(job_id, state, s.get("label") or job_id) if can_delete else None,
                           cls="btn-row"),
                       Div(id="delete-msg"), id="status")

    h = H()
    summary = s.get("summary", {})
    warn = None
    if summary.get("unstable_at_s") is not None or summary.get("lost_track_at_s") is not None:
        what = (_("la simulación se volvió inestable a los {t} s").format(t=f"{summary['unstable_at_s']:.1f}")
                if summary.get("unstable_at_s") is not None
                else _("el carrito se salió del camino a los {t} s").format(t=f"{summary['lost_track_at_s']:.1f}"))
        why = (h.LQR_TWIN + " " + h.LQR_TWIN_FIX
               if s.get("controller") == "lqr" and s.get("scenario") == "digital_twin"
               else _("Los parámetros elegidos no permiten seguir el camino; pruebe valores más cercanos a los "
                      "originales o una pista más suave. Es un resultado del experimento, no una falla."))
        warn = Div(Strong(_("En este experimento {what}. ").format(what=what)), why, cls="notice")
    rows = []
    for key, label, fmt in SUMMARY:
        v = summary.get(key)
        rows.append(Tr(Td(_(label)), Td("—" if v is None else fmt.format(v))))

    def tile(key, label, unit, hint):
        v = summary.get(key)
        fmt = next(f for k, _l, f in SUMMARY if k == key)
        return Div(P(_(label), cls="label"), P("—" if v is None else fmt.format(v), Small(unit) if unit else None,
                                               cls="value"), P(_(hint), cls="hint"), cls="stat")
    first = (tile("mean_lap_rms_cm", "RMS medio por vuelta", "cm", "Error lateral típico; menor es mejor")
             if summary.get("mean_lap_rms_cm") is not None else
             tile("rms_cm", "RMS de toda la corrida", "cm", "No se completó una vuelta; menor es mejor"))
    tiles = Div(first,
                tile("max_abs_error_cm", "Error lateral máximo", "cm", "El peor instante de la corrida"),
                tile("laps", "Vueltas completas", None, "Vueltas usadas para el RMS"),
                tile("mean_speed", "Velocidad media", "m/s", "Promedio de toda la corrida"),
                cls="grid-4 stats")
    files = [A(DOWNLOAD, name, href=f"/api/experiments/{job_id}/files/{name}", cls="btn btn-ghost btn-sm",
               download=name) for name in ("timeseries.csv", "summary.json", "config.yaml")]
    with open(jobs.file(job_id, "config.yaml"), encoding="utf-8") as f:
        cfg_text = f.read()
    batch = s.get("batch")
    return Div(
        Div(head, Span(_("{t} s de cómputo").format(t=f"{s.get('duration_s', 0):.1f}"), cls="chip"),
            A(_("Ver el lote de semillas"), href=f"/batches/{batch}", cls="chip chip-link") if batch else None,
            cls="status-line"),
        warn,
        tiles,
        Div(Article(H3(_("Simulación en MuJoCo")), *_video_block(jobs, job_id, s, local), cls="video-card"),
            Article(H3(_("Todos los resultados")), Div(Table(Tbody(*rows), cls="summary"), cls="overflow-auto"),
                    A(_("¿Cómo leer estos resultados?"), href="/help#resultados", target="_blank",
                      cls="help-link"), cls="summary-card"),
            cls="result-grid"),
        Article(H3(_("Gráficas")), Img(src=f"/api/experiments/{job_id}/files/plot.svg?lang={web.lang()}",
                                       loading="lazy", alt=_("Trayectoria, error lateral y velocidad")), cls="plot"),
        Article(H3(_("Descargas y siguiente paso")),
                Div(*files, cls="downloads"),
                Div(A(_("Repetir con otros parámetros"), href=f"/new?from={job_id}", cls="btn btn-primary"),
                    A(_("Ver el historial"), href="/experiments", cls="btn btn-ghost"),
                    _delete_button(job_id, state, s.get("label") or job_id) if can_delete else None,
                    cls="btn-row btn-row-top"),
                Div(id="delete-msg")),
        Details(Summary(_("Configuración completa usada")), Pre(cfg_text), cls="card"),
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
        media = (Video(src=url, controls=True, preload="metadata", playsinline=True, muted=True)
                 if found.endswith(".mp4") else Img(src=url, alt=_("Animación de la simulación en MuJoCo")))
        parts += [Div(media, cls="video-box"),
                  P(Small(_("Video en tiempo real: vista 3D de MuJoCo a la izquierda y el camino visto desde "
                            "arriba a la derecha. "), A(_("Descargar"), href=url, download=found)))]
        if found.endswith(".gif"):
            parts.append(P(Small(_("Se guardó como GIF porque falta la librería imageio-ffmpeg. Para obtener un "
                                   "video MP4 (más liviano y con controles de reproducción), ejecute "),
                                 Code("python -m pip install -r requirements.txt"),
                                 _(" y vuelva a encender la plataforma."))))
    elif s.get("video_error"):
        parts.append(P(Small(_("No se pudo grabar el video en este computador ("), s["video_error"][:300],
                             _("). El experimento se hizo sin video; el botón del visor sigue disponible."))))
    else:
        parts.append(P(Small(_("Este experimento se lanzó sin video. Para verlo, use "),
                             A(_("Repetir con otros parámetros"), href=f"/new?from={job_id}"),
                             _(" y marque «Grabar video»."))))
    if local:
        parts += [Button(_("Abrir en el visor de MuJoCo"), cls="btn btn-ghost", type="button",
                         hx_post=f"/experiments/{job_id}/viewer", hx_target=f"#viewer-{job_id}", hx_swap="innerHTML"),
                  Div(id=f"viewer-{job_id}", cls="viewer-msg", aria_live="polite")]
    return parts


# ------------------------------------------------------------------------------
# batches of seeds
# ------------------------------------------------------------------------------
def _stat_text(m, decimals=3):
    if not m:
        return "—"
    return f"{m['mean']:.{decimals}f} ± {m['std']:.{decimals}f}" if m["n"] > 1 else f"{m['mean']:.{decimals}f}"


def _batch_block(jobs, batch_id):
    runs = jobs.batch(batch_id)
    st = stats.batch_summary(runs)
    poll = dict(hx_get=f"/batches/{batch_id}/status", hx_trigger="every 2s", hx_swap="outerHTML") if st["active"] else {}
    m = st["metrics"]
    progress = None
    if st["active"]:
        progress = Article(H2(_("Simulando el lote"), cls="status-title"),
                           Progress(value=str(st["done"] + st["error"]), max=str(st["runs"]),
                                    aria_label=_("Corridas terminadas")),
                           P(_("{done} de {total} corridas terminadas").format(done=st["done"] + st["error"],
                                                                               total=st["runs"]), aria_live="polite"))
    tiles = Div(
        Div(P(_("Corridas válidas"), cls="label"), P(f"{st['valid']}", Small(f"/ {st['done']}"), cls="value"),
            P(_("Sin salirse, estable y error máximo ≤ {cm} cm").format(cm=f"{stats.VALID_MAX_ERROR_CM:g}"),
              cls="hint"), cls="stat"),
        Div(P(_("RMS medio por vuelta") if m["mean_lap_rms_cm"] else _("RMS de toda la corrida"), cls="label"),
            P(_stat_text(m["mean_lap_rms_cm"] or m["rms_cm"]), Small("cm"), cls="value"),
            P(_("Media ± desviación de las válidas"), cls="hint"), cls="stat"),
        Div(P(_("Error lateral máximo"), cls="label"), P(_stat_text(m["max_abs_error_cm"]), Small("cm"), cls="value"),
            P(_("Media ± desviación de las válidas"), cls="hint"), cls="stat"),
        Div(P(_("Velocidad media"), cls="label"), P(_stat_text(m["mean_speed"]), Small("m/s"), cls="value"),
            P(_("Media ± desviación de las válidas"), cls="hint"), cls="stat"),
        cls="grid-4 stats")
    rows = []
    for r in runs:
        sm = r.get("summary") or {}
        valid = stats.is_valid(sm) if r["state"] == "done" else None
        rows.append(Tr(Td(A(_("Semilla {seed}").format(seed=r["seed"]), href=f"/experiments/{r['id']}"),
                          Small(r["id"], cls="muted id")),
                       Td(_pill(r["state"])),
                       Td("—" if valid is None else Span(_("Válida") if valid else _("No válida"),
                                                         cls="tag tag-ok" if valid else "tag tag-bad")),
                       Td("—" if sm.get("rms_cm") is None else f"{sm['rms_cm']:.3f}", cls="num"),
                       Td("—" if sm.get("max_abs_error_cm") is None else f"{sm['max_abs_error_cm']:.3f}", cls="num"),
                       Td("—" if sm.get("mean_speed") is None else f"{sm['mean_speed']:.3f}", cls="num"),
                       Td(_("t = {t} s").format(t=f"{sm['lost_track_at_s']:.1f}")
                          if sm.get("lost_track_at_s") is not None else "—", cls="num")))
    done_ids = [r["id"] for r in runs if r["state"] == "done"]
    compare = None
    if len(done_ids) >= 2:
        ids = done_ids[:settings.MAX_COMPARE]
        compare = A(COMPARE, _("Comparar las corridas") if len(done_ids) <= settings.MAX_COMPARE
                    else _("Comparar las primeras {n} corridas").format(n=len(ids)),
                    href=f"/compare?ids={','.join(ids)}", cls="btn btn-primary")
    table = Div(Table(Thead(Tr(*[Th(_(x), cls="num" if i >= 3 else None) for i, x in enumerate(
        ("Corrida", "Estado", "Resultado", "RMS [cm]", "Error máx. [cm]", "Velocidad [m/s]",
         "Se salió en"))])), Tbody(*rows)), cls="table-wrap")
    note = P(Small(_("Las estadísticas usan solo las corridas válidas (criterio del cuaderno 05). En el escenario "
                     "ideal no hay azar, así que todas las semillas dan el mismo resultado.")), cls="muted")
    return Div(progress, tiles, Article(H2(_("Corridas")), table, note,
                                        Div(compare, A(_("Repetir el lote con otros parámetros"),
                                                       href=f"/new?from={runs[0]['id']}&runs={len(runs)}",
                                                       cls="btn btn-ghost"), cls="btn-row btn-row-top")),
               id="batch", **poll)


# ------------------------------------------------------------------------------
# comparison
# ------------------------------------------------------------------------------
def _ids_from(req):
    raw = ",".join(req.query_params.getlist("ids"))
    return [i for i in dict.fromkeys(x.strip() for x in raw.split(",")) if i]


def _request_values(jobs, job_id):
    try:
        with open(os.path.join(jobs._dir(job_id), "request.json"), encoding="utf-8") as f:
            r = json.load(f)
    except (OSError, ValueError, KeyError):
        return {}
    return _flatten({"track": r.get("track", {}), "params": r.get("params", {}),
                     "uncertainty": r.get("uncertainty", {})})


def _compare_page(jobs, ids, req):
    runs, problems = [], []
    for job_id in ids[:settings.MAX_COMPARE]:
        try:
            s = jobs.get(job_id)
        except KeyError:
            problems.append(_("{id} no existe").format(id=job_id))
            continue
        if s["state"] != "done":
            problems.append(_("{id} todavía no ha terminado").format(id=job_id))
            continue
        runs.append(s)
    head = _head(_("Comparar experimentos"), _("Las mismas gráficas y medidas, lado a lado. Cada experimento tiene "
                                              "un color y un tipo de línea; la tabla dice cuál es cuál."),
                 eyebrow=_("Resultados"))
    if len(ids) > settings.MAX_COMPARE:
        problems.append(_("se muestran solo los primeros {n}").format(n=settings.MAX_COMPARE))
    warn = Div(Strong(_("Atención: ")), "; ".join(problems) + ".", cls="notice") if problems else None
    if len(runs) < 2:
        return _page(_("Comparar experimentos"), head, warn,
                     Div(P(_("Elija al menos dos experimentos terminados en el historial (casillas de la izquierda) "
                             "y pulse «Comparar seleccionados».")),
                         A(_("Ir al historial"), href="/experiments", cls="btn btn-primary"), cls="card empty"),
                     active="history", req=req)
    ids = [s["id"] for s in runs]

    def swatch(i):
        dash = f' stroke-dasharray="{DASHES[i]}"' if DASHES[i] else ""
        return NotStr(f'<svg class="swatch" viewBox="0 0 28 10" aria-hidden="true"><line x1="1" y1="5" x2="27" y2="5" '
                      f'stroke="{SERIES[i]}" stroke-width="3"{dash}/></svg>')

    header = Tr(Th(_("Medida")), *[Th(Div(swatch(i), Span(f"{i + 1}.", cls="series-n"),
                                          A(s.get("label") or s["id"], href=f"/experiments/{s['id']}"),
                                          cls="series-head"), scope="col") for i, s in enumerate(runs)])
    info_rows = [
        Tr(Th(_("Controlador"), scope="row"), *[Td(Span(Span(cls=f"dot dot-{s['controller']}"), cname(s["controller"]),
                                                        cls="who")) for s in runs]),
        Tr(Th(_("Escenario"), scope="row"), *[Td(sname(s["scenario"], short=True)) for s in runs]),
        Tr(Th(_("Pista"), scope="row"), *[Td(tname(s.get("shape"))) for s in runs]),
        Tr(Th(_("Tiempo simulado [s]"), scope="row"), *[Td(f"{s['time']:g}", cls="num") for s in runs]),
        Tr(Th(_("Semilla"), scope="row"), *[Td(str(s["seed"]), cls="num") for s in runs]),
    ]
    values = [_request_values(jobs, s["id"]) for s in runs]
    changed = sorted({k for v in values for k in v} - {"track.shape"})
    labels = {p: _(lbl) for spec in list(FIELDS.values()) + list(TRACK_FIELDS.values()) + [TWIN_FIELDS]
              for p, lbl in spec}
    param_rows = [Tr(Th(labels.get(k, k), Small(f" {k}", cls="muted mono"), scope="row"),
                     *[Td(_fmt(v[k]) if k in v else Span(_("por defecto"), cls="muted"), cls="num") for v in values])
                  for k in changed]
    metric_rows = []
    for key, label, fmt in SUMMARY:
        vals = [(s.get("summary") or {}).get(key) for s in runs]
        if all(v is None for v in vals):
            continue
        metric_rows.append(Tr(Th(_(label), scope="row"),
                              *[Td("—" if v is None else fmt.format(v), cls="num") for v in vals]))
    metric_rows.append(Tr(Th(_("Corrida válida"), scope="row"),
                          *[Td(Span(_("Sí"), cls="tag tag-ok") if stats.is_valid(s.get("summary"))
                               else Span(_("No"), cls="tag tag-bad")) for s in runs]))
    table = Div(Table(Thead(header), Tbody(*info_rows),
                      Tbody(Tr(Th(_("Parámetros cambiados respecto a la configuración base"),
                                  colspan=str(len(runs) + 1), cls="group"))) if param_rows else None,
                      Tbody(*param_rows) if param_rows else None,
                      Tbody(Tr(Th(_("Resultados"), colspan=str(len(runs) + 1), cls="group"))),
                      Tbody(*metric_rows), cls="compare-table"), cls="table-wrap")
    plot = f"/api/compare/plot.svg?ids={','.join(ids)}&lang={web.lang()}"
    return _page(
        _("Comparar experimentos"), head, warn,
        Article(H2(_("Gráficas")), Img(src=plot, alt=_("Trayectorias, error lateral y velocidad de los "
                                                       "experimentos comparados")),
                P(Small(_("El camino de referencia aparece en gris discontinuo. "),
                        A(_("Descargar la figura (SVG)"), href=plot, download="comparacion.svg"))), cls="plot"),
        Article(H2(_("Tabla comparativa")), table,
                P(Small(_("Datos en JSON: "), A(f"/api/compare?ids={','.join(ids)}",
                                                 href=f"/api/compare?ids={','.join(ids)}"))), cls="summary-card"),
        active="history", req=req)


# ------------------------------------------------------------------------------
# history
# ------------------------------------------------------------------------------
def _filters(q, allow_mine=True):
    def select(name, label, options):
        return Label(_(label), Select(Option(_("Todos"), value=""),
                                      *[Option(text, value=k, selected=q.get(name) == k) for k, text in options],
                                      name=name))
    return Form(
        Div(Label(_("Buscar"), Input(type="search", name="q", value=q.get("q", ""), maxlength="80",
                                     placeholder=_("etiqueta o id"))),
            select("controller", "Controlador", [(k, cname(k)) for k in CONTROLLERS]),
            select("scenario", "Escenario", [(k, sname(k, short=True)) for k in SCENARIOS]),
            select("shape", "Pista", [(k, tname(k)) for k in SHAPES]),
            select("state", "Estado", [(k, _(v)) for k, v in STATES.items()]),
            cls="filter-grid"),
        Div(Label(Input(type="checkbox", name="mine", value="1", checked=q.get("mine") == "1"),
                  " " + _("Solo mis experimentos"), cls="check") if allow_mine else None,
            Button(_("Filtrar"), type="submit", cls="btn btn-ghost btn-sm"),
            A(_("Quitar filtros"), href="/experiments", cls="btn-link") if any(q.get(k) for k in
                                                                             ("q", "controller", "scenario", "shape",
                                                                              "state", "mine")) else None,
            cls="filter-actions"),
        method="get", action="/experiments", cls="filters card", aria_label=_("Filtros del historial"))


def _history(jobs, req):
    q = {k: req.query_params.get(k, "") for k in ("q", "controller", "scenario", "shape", "state", "mine")}
    allow = settings.ALLOW_DELETE
    me = web.owner_hash(web.owner())
    all_runs = jobs.list()
    found = jobs.search(q["controller"] or None, q["scenario"] or None, q["shape"] or None, q["state"] or None,
                        q["q"] or None, owner=me if q["mine"] == "1" else None)
    rows = []
    for s in found:
        rms = (s.get("summary") or {}).get("rms_cm")
        c = s.get("controller")
        label = s.get("label") or s["id"]
        done = s["state"] == "done"
        rows.append(Tr(
            Td(Input(type="checkbox", name="ids", value=s["id"], disabled=not done,
                     aria_label=_("Seleccionar «{label}» para comparar").format(label=label),
                     title=None if done else _("Solo se pueden comparar experimentos terminados"))),
            Td(A(label, href=f"/experiments/{s['id']}"),
               Small(s["id"], cls="muted id") if s.get("label") else None,
               A(_("lote"), href=f"/batches/{s['batch']}", cls="tag tag-link",
                 title=_("Parte de un lote de semillas")) if s.get("batch") else None),
            Td(Span(Span(cls=f"dot dot-{c}"), cname(c), cls="who")),
            Td(sname(s.get("scenario"), short=True)),
            Td(tname(s.get("shape"))),
            Td(f"{s.get('time', 0):g}", cls="num"), Td(str(s.get("seed", "")), cls="num"),
            Td(_pill(s["state"])),
            Td("—" if rms is None else f"{rms:.3f}", cls="num"),
            Td(_when(s.get("created")), cls="muted nowrap"),
            Td(_delete_button(s["id"], s["state"], label, row=True) if allow and web.owns(s) else None)
            if allow else None,
            id=f"row-{s['id']}"))
    new = A(_("Nuevo experimento"), href="/new", cls="btn btn-primary")
    msg = None
    if req.query_params.get("deleted") is not None:
        try:
            n, freed = int(req.query_params.get("deleted")), int(req.query_params.get("freed", 0))
            skipped = int(req.query_params.get("skipped", 0))
            msg = Div(Strong(_count(n, "Se eliminó {n} experimento", "Se eliminaron {n} experimentos")),
                      " " + _("y se liberaron {size}.").format(size=_size(freed)),
                      " " + _("{n} en cola o simulando se conservaron.").format(n=skipped) if skipped else "",
                      " " + _("{n} no se pudieron borrar (¿hay un archivo abierto en otro programa?).")
                      .format(n=req.query_params.get("failed")) if req.query_params.get("failed") else "",
                      cls="notice notice-ok", role="status")
        except ValueError:
            pass
    actions = [new]
    mine = [s for s in all_runs if web.owns(s)]
    if allow and mine:
        everything = web.is_admin()
        actions.append(Button(TRASH, _("Eliminar todo el historial") if everything else _("Eliminar mis experimentos"),
                              type="button", cls="btn btn-ghost btn-danger", hx_post="/experiments/delete-all",
                              hx_confirm=(_("¿Eliminar TODOS los experimentos terminados y sus archivos (videos, datos y "
                                            "gráficas)? Los que están en cola o simulando se conservan. No se puede "
                                            "deshacer.") if everything else
                                          _("¿Eliminar todos SUS experimentos terminados y sus archivos? Los de otras "
                                            "personas y los que están en cola o simulando se conservan. No se puede "
                                            "deshacer."))))
    if all_runs:
        heads = ["", "Experimento", "Controlador", "Escenario", "Pista", "t [s]", "Semilla", "Estado", "RMS [cm]",
                 "Creado"] + (["Acciones"] if allow else [])
        table = Table(Thead(Tr(*[Th(Span(_("Seleccionar") if h == "" else _(h), cls="visually-hidden")
                                    if h in ("", "Acciones") else _(h),
                                    cls="num" if h in ("t [s]", "Semilla", "RMS [cm]") else None, scope="col")
                                 for h in heads])),
                      Tbody(*rows) if rows else
                      Tbody(Tr(Td(_("Ningún experimento coincide con los filtros."), colspan=str(len(heads)),
                                  cls="empty-row"))))
        body = Form(
            Div(Button(COMPARE, _("Comparar seleccionados"), type="submit", cls="btn btn-ghost btn-sm"),
                Small(_("Marque de 2 a {n} experimentos terminados.").format(n=settings.MAX_COMPARE), cls="muted"),
                cls="compare-bar"),
            Div(table, cls="table-wrap"),
            method="get", action="/compare", cls="reveal reveal-2")
        filters = _filters(q)
        summary = P(Small(_count(len(found), "{n} experimento mostrado", "{n} experimentos mostrados")
                          + (" " + _("de {total}").format(total=len(all_runs)) if len(found) != len(all_runs) else "")),
                    cls="muted", aria_live="polite")
    else:
        body = Div(H2(_("Todavía no hay experimentos")),
                   P(_("Lance el primero: tarda menos de un minuto con los valores por defecto.")), new,
                   cls="card empty")
        filters = summary = None
    intro = (_("Todos los experimentos lanzados desde esta página o por medio de la API, del más reciente al más "
               "antiguo. Marque varios para compararlos. Cada persona solo puede eliminar los suyos.") if allow else
             _("Todos los experimentos lanzados desde esta página o por medio de la API, del más reciente al más "
               "antiguo. Marque varios para compararlos."))
    return _page(_("Historial"),
                 _head(_("Historial de experimentos"), intro, eyebrow=_("Resultados"),
                       extra=Div(*actions, _usage(jobs), cls="btn-row history-actions") if all_runs else None),
                 msg, Div(id="history-msg"), filters, summary, body, active="history", req=req)


# ------------------------------------------------------------------------------
# help page
# ------------------------------------------------------------------------------
KIND = {"tested": "mínimo comprobado en simulación", "physical": "límite físico o matemático"}


def _help_card(label, key, default, text, rng=None):
    lo, hi, kind = rng or (None, None, None)
    allowed = (P(_("Valores permitidos: "), Strong(limits.describe(lo, hi, lang=web.lang())),
                 Small(f" ({_(KIND[kind])})"), cls="help-meta") if kind else None)
    return Article(
        H3(_(label)),
        P(Code(key.split(".", 1)[1]), " · " + _("por defecto: "), Strong(_fmt(default)), cls="help-meta"),
        allowed,
        P(text["what"]),
        Div(Span("▲", aria_hidden="true"), Span(Strong(_("Si se aumenta: ")), text["up"]), cls="effect"),
        Div(Span("▼", aria_hidden="true"), Span(Strong(_("Si se disminuye: ")), text["down"]), cls="effect"),
        P(Strong(_("Consejo: ")), text["tip"], cls="tip") if text.get("tip") else None)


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
        f'<svg class="{cls}" viewBox="0 0 {w} {h}" role="img" aria-label="{_("Pista")}: {label}">'
        f'<polyline class="track-line" points="{line}"/>{start}</svg>')


def _help_page(controller, req):
    h = H()
    nominal = load_config(settings.config_file(controller, "nominal"))
    twin = load_config(settings.config_file(controller, "digital_twin"))
    summary_labels = {key: _(label) for key, label, _f in SUMMARY}
    sections = [("empezar", "Cómo empezar"), ("opciones", "Opciones del experimento"), ("pista", "Pistas"),
                ("parametros", "Parámetros del controlador"), ("gemelo", "Gemelo digital"),
                ("resultados", "Resultados"), ("comparar", "Comparar y lotes"), ("herramientas", "Herramientas"),
                ("consejos", "Consejos")]
    selector = Div(*[A(Span(cls=f"dot dot-{key}"), cname(key), href=f"/help?controller={key}#parametros",
                       cls="btn btn-sm " + ("btn-primary" if key == controller else "btn-ghost"),
                       aria_current="true" if key == controller else None)
                     for key in CONTROLLERS], cls="selector")
    return _page(
        _("Ayuda"),
        _head(_("Ayuda"), _("Qué hace cada opción del simulador y cada parámetro de los controladores. Los "
                            "parámetros cambian según el controlador elegido."), eyebrow=_("Guía")),
        Nav(*[A(_(title), href=f"#{key}") for key, title in sections], cls="help-toc",
            aria_label=_("Secciones de la ayuda")),

        Div(H2(_("Cómo empezar")),
            Ol(Li(_("En "), A(_("Nuevo experimento"), href="/new"), _(", elija el controlador y el escenario.")),
               Li(_("Escriba el tiempo simulado (60 s permite ver al menos una vuelta) y, si quiere, "
                    "cambie algún parámetro.")),
               Li(_("Pulse "), Strong(_("Lanzar experimento")), _(" y espere a que termine.")),
               Li(_("Revise los resultados y las gráficas; compare con otros experimentos en el "),
                  A(_("Historial"), href="/experiments"), ".")),
            id="empezar", cls="help-section"),

        Div(H2(_("Opciones del experimento")),
            Div(*[Article(H3(name), P(what), P(Strong(_("Consejo: ")), tip, cls="tip"))
                  for name, what, tip in h.GENERAL], cls="help-grid"),
            id="opciones", cls="help-section"),

        Div(H2(_("Pistas")),
            P(_("Las tres pistas son circuitos cerrados, así que en todas se mide el error por vuelta. "
                "El punto naranja marca la salida y la dirección de recorrido con "),
              Strong(cname(controller)), "."),
            Div(*[Article(H3(t["name"]),
                          _track_svg(build_track(**{**nominal["track"], "shape": key, "num_points": 400}),
                                     t["name"]),
                          P(t["what"]), P(Strong(_("Qué pone a prueba: ")), t["tests"], cls="tip"))
                  for key, t in h.SHAPES.items()], cls="help-grid"),
            H3(_("Parámetros de las pistas"), cls="subhead"),
            P(_("Aparecen en el formulario según la pista elegida. Una pista con curvas más cerradas "
                "que 15 cm de radio no se acepta, porque el carrito no puede girar tanto.")),
            Div(*[_help_card(label, path, _get(nominal, path), h.TRACK[path], limits.TRACK[path])
                  for spec in TRACK_FIELDS.values() for path, label in spec], cls="help-grid"),
            id="pista", cls="help-section"),

        Div(H2(_("Parámetros del controlador")),
            P(_("Elija el controlador para ver sus parámetros:")),
            selector,
            P(_("Parámetros de "), Strong(cname(controller)),
              _(" que se pueden cambiar en el formulario. Los efectos descritos son la tendencia "
                "habitual; conviene cambiar un parámetro a la vez y comparar con el historial. Cada "
                "parámetro tiene un rango permitido: el mínimo comprobado se obtuvo bajando el parámetro "
                "en simulación hasta que el carrito dejaba de seguir el ocho, con margen para que el resultado "
                "no dependa del computador; valores fuera del rango no se aceptan.")),
            Div(*[_help_card(label, path, _get(nominal, path), h.PARAMS[controller][path],
                             limits.bounds(controller, path))
                  for path, label in FIELDS[controller]], cls="help-grid"),
            id="parametros", cls="help-section"),

        Div(H2(_("Gemelo digital")),
            P(_("Estos parámetros aparecen solo con el escenario "), Strong(_("Gemelo digital")),
              _(". Describen las imperfecciones del carrito real: sensores, servo, motor y diferencias "
                "físicas. Poner un valor en 0 elimina esa fuente de error, lo que permite ver cuánto "
                "influye cada una.")),
            Div(*[_help_card(label, path, _get(twin, path), h.TWIN[path], limits.TWIN[path])
                  for path, label in TWIN_FIELDS], cls="help-grid"),
            id="gemelo", cls="help-section"),

        Div(H2(_("Resultados")),
            P(_("El "), Strong(_("error lateral")), _(" es la distancia entre el carrito y el camino. El "),
              Strong("RMS"), _(" resume ese error en un solo número, como un promedio: cuanto más "
                               "pequeño, mejor.")),
            Div(Table(Thead(Tr(Th(_("Resultado")), Th(_("Qué significa")))),
                      Tbody(*[Tr(Td(summary_labels[key]), Td(text)) for key, text in h.RESULTS])),
                cls="table-wrap"),
            id="resultados", cls="help-section"),

        Div(H2(_("Comparar y lotes")),
            Div(*[Article(H3(name), P(text)) for name, text in h.COMPARE_BATCH], cls="help-grid"),
            id="comparar", cls="help-section"),

        Div(H2(_("Herramientas")),
            Div(Table(Tbody(*[Tr(Td(Strong(name)), Td(text)) for name, text in h.TOOLS])),
                cls="table-wrap"),
            id="herramientas", cls="help-section"),

        Div(H2(_("Consejos")), Ul(*[Li(t) for t in h.TIPS]), id="consejos", cls="help-section"),
        active="help", req=req)


# ------------------------------------------------------------------------------
# home page
# ------------------------------------------------------------------------------
# mean RMS per lap in the ideal scenario on the figure eight (README, "Resultados"); each controller
# uses its own configuration (course size, speed profile, torque limits), see doc/5_results.md
KEY_RESULTS = {"lqr": ("0.18", "cm"), "mpc": ("2.05", "cm"), "cascade": ("1.37", "cm")}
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
        f'<title id="hero-svg-title">{_("Pista en forma de ocho con los tres controladores recorriéndola")}</title>'
        f'<path id="hero-track" class="track" d="{d}"/><path class="track-center" d="{d}"/>'
        + "".join(cars) + "</svg>")


def _controller_card(key, i):
    info = H().CONTROLLER_INFO[key]
    value, unit = KEY_RESULTS[key]
    return Article(
        Div(Video(Source(src=f"/static/media/{key}.mp4", type="video/mp4"), poster=f"/static/media/{key}.jpg",
                  muted=True, loop=True, autoplay=True, playsinline=True, preload="none",
                  aria_label=_("Simulación en MuJoCo del controlador {name}").format(name=cname(key))),
            Span(Span(cls=f"dot dot-{key}"), info["tag"], cls="chip badge"), cls="media"),
        Div(H3(cname(key)), P(Strong(info["short"])), P(info["long"]),
            Div(Strong(value, Small(f" {unit}")), Span(_("RMS por vuelta, escenario ideal")), cls="metric"),
            A(_("Probar este controlador"), href=f"/new?controller={key}", cls="btn btn-ghost btn-sm"),
            cls="body"),
        cls=f"ctrl-card accent-top accent-{key} reveal reveal-{i + 2}")


def _home(jobs, req):
    h = H()
    nominal = load_config(settings.config_file("cascade", "nominal"))
    recent = jobs.list()[:4]
    rows = [A(Span(Span(cls=f"dot dot-{r.get('controller')}"), Strong(r.get("label") or r["id"]), cls="who"),
              Span(cname(r.get("controller")), " · ", tname(r.get("shape")), cls="muted"),
              _pill(r["state"]), href=f"/experiments/{r['id']}", cls="recent-row") for r in recent]
    hero = Section(
        Div(Div(P(_("Universidad de Antioquia · Control de vehículos autónomos"), cls="eyebrow"),
                H1(_("Experimente con "), Span(_("LQR, MPC y la cascada"), cls="gradient-text"),
                   _(" en un carrito autónomo")),
                P(_("Una plataforma para lanzar simulaciones en MuJoCo desde el navegador: elija un controlador, "
                    "una pista y un escenario, cambie sus parámetros y compare el error de seguimiento, la "
                    "velocidad y el video de cada corrida."), cls="lead"),
                Div(A(PLAY, _("Lanzar un experimento"), href="/new", cls="btn btn-primary"),
                    A(_("Cómo funciona"), href="#como-funciona", cls="btn btn-ghost"),
                    cls="btn-row"),
                cls="reveal"),
            Figure(_hero_svg(),
                   Figcaption(*[Span(Span(cls=f"dot dot-{k}"), cname(k), cls="chip") for k in HOME_ORDER],
                              cls="legend"),
                   cls="hero-visual reveal reveal-2"),
            cls="hero-grid"),
        cls="hero")
    numbers = Div(
        Div(P(_("Controladores"), cls="label"), P("3", cls="value"), P(_("LQR, MPC y cascada MPC + LQR"),
                                                                       cls="hint"), cls="stat"),
        Div(P(_("Pistas"), cls="label"), P("3", cls="value"), P(_("Ocho, circunferencia y óvalo con ondas"),
                                                                cls="hint"), cls="stat"),
        Div(P(_("Escenarios"), cls="label"), P("2", cls="value"), P(_("Ideal y gemelo digital con sensores reales"),
                                                                    cls="hint"), cls="stat"),
        Div(P(_("Mejor RMS por vuelta"), cls="label"), P("0.18", Small("cm"), cls="value"),
            P(_("LQR en el escenario ideal"), cls="hint"), cls="stat"),
        cls="grid-4 reveal reveal-3")
    discussion = f"{REPO}/blob/main/doc/" + ("5_results.md" if web.lang() == "en" else "es/5_resultados.md")
    controllers = Section(
        Div(Div(H2(_("Tres controladores")),
                P(_("Los tres siguen el mismo camino con el mismo carrito simulado. Cada uno tiene su propia "
                    "configuración, así que conviene leer la "), A(_("discusión de resultados"), href=discussion),
                  _(" antes de comparar los números."))),
            cls="section-head"),
        Div(*[_controller_card(k, i) for i, k in enumerate(HOME_ORDER)], cls="grid-3"),
        cls="section", id="controladores")
    courses = Section(
        Div(Div(H2(_("Tres pistas")),
                P(_("Todas son circuitos cerrados, así que en todas se mide el error por vuelta. El punto "
                    "naranja marca la salida y la dirección de recorrido."))),
            A(_("Ver los parámetros de las pistas"), href="/help#pista", cls="btn btn-ghost btn-sm"),
            cls="section-head"),
        Div(*[Article(_track_svg(build_track(**{**nominal["track"], "shape": key, "num_points": 400}), t["name"]),
                      H3(t["name"]), P(t["what"]), P(Strong(_("Pone a prueba: ")), t["tests"], cls="tip"),
                      cls="course-card")
              for key, t in h.SHAPES.items()], cls="grid-3"),
        cls="section", id="pistas")
    steps = Section(
        Div(Div(H2(_("Cómo funciona")), P(_("Del formulario al resultado en cuatro pasos; no hace falta instalar "
                                          "nada en el navegador."))), cls="section-head"),
        Div(Div(H3(_("Elija")), P(_("Controlador, escenario (ideal o gemelo digital) y pista.")), cls="step"),
            Div(H3(_("Ajuste")), P(_("Cambie los parámetros que quiera comparar; los rangos permitidos se "
                                     "comprueban antes de lanzar.")), cls="step"),
            Div(H3(_("Lance")), P(_("Un experimento o un lote de semillas entra a una cola y la página muestra el "
                                    "avance de la simulación.")), cls="step"),
            Div(H3(_("Analice")), P(_("Error por vuelta, gráficas, video de MuJoCo, comparación lado a lado y los "
                                      "datos en CSV para seguir trabajando.")), cls="step"),
            cls="steps"),
        cls="section", id="como-funciona")
    history = Section(
        Div(Div(H2(_("Experimentos recientes"))),
            A(_("Ver todo el historial"), href="/experiments", cls="btn btn-ghost btn-sm"), cls="section-head"),
        Div(*rows, cls="recent card") if rows else
        Div(P(_("Todavía no hay experimentos. El primero tarda menos de un minuto con los valores por defecto.")),
            A(_("Lanzar el primero"), href="/new", cls="btn btn-primary"), cls="card empty"),
        cls="section")
    cta = Section(Div(H2(_("¿Listo para probar?")),
                      P(_("La cascada con el escenario ideal es un buen punto de partida; después cambie un parámetro "
                          "a la vez y compare en el historial.")),
                      Div(A(_("Lanzar un experimento"), href="/new", cls="btn btn-primary"),
                          A(_("Leer la ayuda"), href="/help", cls="btn btn-ghost"), cls="btn-row"),
                      cls="cta"), cls="section")
    return _page(_("Inicio"), hero, numbers, controllers, courses, steps, history, cta, active="home", req=req)


# ------------------------------------------------------------------------------
# application
# ------------------------------------------------------------------------------
def create_ui(jobs):
    async def not_found(req, exc):
        return _not_found(_("Página no encontrada"), _("La dirección no existe o cambió."), back="/",
                          back_text="Volver al inicio", req=req, active=None)

    # htmx and Pico CSS are served from app/static (no external CDN needed);
    # FastHTML is used without its default catch-all static route on purpose.
    app = FastHTML(default_hdrs=False, title="Plataforma MPC + LQR",
                   secret_key=os.environ.get("PLATFORM_SECRET", "plataforma-mpc-lqr"),
                   exception_handlers={404: not_found},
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
        return _home(jobs, req)

    @app.get("/new")
    def new_experiment(req):
        q = req.query_params
        src = q.get("from")
        head = _head(_("Nuevo experimento"), _("Elija el controlador y la pista, ajuste los parámetros y lance la "
                                              "simulación. El resultado queda guardado en el historial con todos sus "
                                              "archivos."), eyebrow=_("Experimento"))
        try:
            runs = min(max(int(q.get("runs") or 1), 1), settings.MAX_BATCH)
        except ValueError:
            runs = 1
        if src:
            try:
                with open(os.path.join(jobs._dir(src), "request.json"), encoding="utf-8") as f:
                    r = json.load(f)
                track = r.get("track", {})
                values = _flatten({"track": track, "params": r["params"], "uncertainty": r["uncertainty"]})
                return _page(_("Nuevo experimento"),
                             _head(_("Nuevo experimento"), None, eyebrow=_("Experimento"),
                                   extra=P(_("Copia del experimento "), A(src, href=f"/experiments/{src}"),
                                           _(": cambie lo que quiera comparar y vuelva a lanzarlo."))),
                             _form(r["controller"], r["scenario"], r["time"], r["seed"],
                                   r.get("label") or "", values, shape=track.get("shape", "figure_eight"),
                                   video=r.get("video", False), runs=runs),
                             active="new", req=req)
            except (KeyError, OSError, ValueError):
                pass
        controller = q.get("controller") if q.get("controller") in FIELDS else "cascade"
        scenario = q.get("scenario") if q.get("scenario") in settings.SCENARIOS else "nominal"
        shape = q.get("shape") if q.get("shape") in SHAPES else "figure_eight"
        return _page(_("Nuevo experimento"), head, _form(controller, scenario, shape=shape, runs=runs),
                     active="new", req=req)

    @app.get("/form-fields")
    def form_fields(controller: str = "cascade", scenario: str = "nominal", shape: str = "figure_eight",
                    preset: str = ""):
        if controller not in FIELDS or scenario not in settings.SCENARIOS:
            controller, scenario = "cascade", "nominal"
        values = dict(H().LQR_TWIN_PRESET) if preset == "lqr_twin" and controller == "lqr" else None
        return _fields(controller, scenario, shape if shape in SHAPES else "figure_eight", values)

    @app.post("/experiments")
    async def launch(req):
        form = await req.form()
        owner = web.owner_hash(web.owner())
        try:
            request, runs = _request_from_form(form)
            if runs > 1:
                batch, _runs = jobs.submit_batch(request, runs, owner=owner)
                return RedirectResponse(f"/batches/{batch}", status_code=303)
            status = jobs.submit(request, owner=owner)
        except (ValueError, KeyError, QueueFull) as exc:
            msg = getattr(exc, "errors", None)
            msg = "; ".join(e["msg"] for e in exc.errors()) if callable(msg) else str(exc).strip("'\"")
            c, s = form.get("controller", "cascade"), form.get("scenario", "nominal")
            shape = form.get("shape", "figure_eight")
            if c not in FIELDS or s not in settings.SCENARIOS:
                c, s = "cascade", "nominal"
            shape = shape if shape in SHAPES else "figure_eight"
            specs = TRACK_FIELDS[shape] + FIELDS[c] + TWIN_FIELDS
            values = {k: form.get(k) for k, _l in specs if form.get(k) is not None}

            def number(key, default, kind=float):
                try:
                    return kind(float(form.get(key) or default))
                except ValueError:
                    return default
            return _page(_("Nuevo experimento"), _head(_("Nuevo experimento"), eyebrow=_("Experimento")),
                         _form(c, s, number("time", 60.0), number("seed", 0, int), form.get("label", ""),
                               values, error=msg, shape=shape, video=form.get("video") in ("on", "true", "1"),
                               runs=number("runs", 1, int)),
                         active="new", req=req)
        return RedirectResponse(f"/experiments/{status['id']}", status_code=303)

    @app.get("/experiments")
    def history(req):
        return _history(jobs, req)

    def _deleted_redirect(req, url):
        """After a deletion: htmx follows HX-Redirect; a plain form post follows the 303."""
        if req.headers.get("HX-Request"):
            return HTMLResponse("", headers={"HX-Redirect": url})
        return RedirectResponse(url, status_code=303)

    @app.post("/experiments/delete-all")
    def delete_all(req):
        if not settings.ALLOW_DELETE:
            return HTMLResponse(_("Eliminar está desactivado en este servidor."), status_code=403)
        r = jobs.delete_all(allowed=web.owns)
        url = f"/experiments?deleted={r['deleted']}&freed={r['freed_bytes']}&skipped={r['skipped']}"
        if r["failed"]:
            url += f"&failed={len(r['failed'])}"
        return _deleted_redirect(req, url)

    @app.post("/experiments/{job_id}/delete")
    def delete_one(req, job_id: str):
        row = req.query_params.get("row") == "1"
        problem, status = None, 409
        if not settings.ALLOW_DELETE:
            problem, status = _("Eliminar experimentos está desactivado en este servidor."), 403
        else:
            try:
                if not web.owns(jobs.get(job_id)):
                    problem, status = _("Solo quien lanzó este experimento puede eliminarlo."), 403
                else:
                    freed = jobs.delete(job_id)
            except KeyError:
                problem, status = _("Ese experimento ya no existe."), 404
            except ValueError:
                problem = _("No se puede eliminar un experimento que está en cola o simulando; espere a que termine.")
            except OSError:
                problem = _("No se pudieron borrar todos los archivos: puede que uno esté abierto en otro programa "
                            "(por ejemplo el video). Ciérrelo e intente de nuevo.")
        if problem:
            note = Div(problem, cls="form-error", role="alert", id="history-msg", hx_swap_oob="true")
            if row:     # keep the row, show the message above the table
                return HTMLResponse(to_xml(note), headers={"HX-Reswap": "none"})
            if req.headers.get("HX-Request"):
                return HTMLResponse(to_xml(Div(problem, cls="form-error", role="alert")), status_code=status,
                                    headers={"HX-Retarget": "#delete-msg", "HX-Reswap": "innerHTML"})
            return HTMLResponse(problem, status_code=status)
        if row:         # the row disappears; the counter of experiments and space is updated
            return HTMLResponse(to_xml(_usage(jobs, oob=True)))
        return _deleted_redirect(req, f"/experiments?deleted=1&freed={freed}")

    @app.get("/experiments/{job_id}")
    def experiment(req, job_id: str):
        try:
            s = jobs.get(job_id)
        except KeyError:
            return _not_found(_("Experimento no encontrado"),
                              _("Puede que se haya borrado o que el enlace esté incompleto."), req=req)
        title = s.get("label") or _("Experimento {id}").format(id=job_id)
        c = s["controller"]
        chips = Div(Span(Span(cls=f"dot dot-{c}"), cname(c), cls="chip"),
                    Span(sname(s["scenario"]), cls="chip"),
                    Span(_("Pista: {name}").format(name=tname(s.get("shape"))), cls="chip"),
                    Span(_("{t} s simulados").format(t=f"{s['time']:g}"), cls="chip"),
                    Span(_("Semilla {seed}").format(seed=s["seed"]), cls="chip"),
                    Span(_when(s.get("created")), cls="chip"), cls="chips")
        return _page(title, _head(title, None, eyebrow=Span(_("Experimento") + " ", Span(job_id, cls="id-plain")),
                                  extra=chips),
                     _status_block(jobs, job_id, viewer.available(req)), active="history", req=req)

    @app.get("/batches/{batch_id}")
    def batch_page(req, batch_id: str):
        try:
            runs = jobs.batch(batch_id)
        except KeyError:
            return _not_found(_("Lote no encontrado"), _("Puede que se hayan borrado sus corridas."), req=req)
        first = runs[0]
        c = first["controller"]
        title = first.get("label") or _("Lote de {n} semillas").format(n=len(runs))
        chips = Div(Span(Span(cls=f"dot dot-{c}"), cname(c), cls="chip"),
                    Span(sname(first["scenario"]), cls="chip"),
                    Span(_("Pista: {name}").format(name=tname(first.get("shape"))), cls="chip"),
                    Span(_("{t} s simulados").format(t=f"{first['time']:g}"), cls="chip"),
                    Span(_("Semillas {a} a {b}").format(a=runs[0]["seed"], b=runs[-1]["seed"]), cls="chip"),
                    cls="chips")
        return _page(title, _head(title, None, eyebrow=Span(_("Lote") + " ", Span(batch_id, cls="id-plain")),
                                  extra=chips),
                     _batch_block(jobs, batch_id), active="history", req=req)

    @app.get("/batches/{batch_id}/status")
    def batch_status(batch_id: str):
        try:
            return _batch_block(jobs, batch_id)
        except KeyError:
            return P(_("Lote no encontrado"), cls="error", id="batch")

    @app.get("/compare")
    def compare(req):
        return _compare_page(jobs, _ids_from(req), req)

    @app.get("/help")
    def help_page(req, controller: str = "cascade"):
        return _help_page(controller if controller in FIELDS else "cascade", req)

    @app.post("/experiments/{job_id}/viewer")
    def open_in_viewer(req, job_id: str):
        if not viewer.available(req):
            return P(_("El visor de MuJoCo solo se puede abrir desde el computador donde corre la plataforma."),
                     cls="error")
        try:
            s = jobs.get(job_id)
            viewer.open_viewer(jobs._dir(job_id))
        except (KeyError, OSError) as exc:
            return P(_("No se pudo abrir el visor: {error}").format(error=exc), cls="error")
        return P(_("Se abrió la ventana de MuJoCo en este computador. Muestra el mismo experimento en tiempo "
                   "real y se cierra sola a los {t} s; también puede cerrarla antes.").format(t=f"{s['time']:g}"))

    @app.get("/experiments/{job_id}/status")
    def status(req, job_id: str):
        try:
            return _status_block(jobs, job_id, viewer.available(req))
        except KeyError:
            return P(_("Experimento no encontrado"), cls="error", id="status")

    return app
