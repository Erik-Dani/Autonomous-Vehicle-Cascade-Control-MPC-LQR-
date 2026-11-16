"""
Web interface (FastHTML + HTMX), in Spanish.

    /                      form to launch an experiment (``?from=<id>`` copies a previous one)
    /experiments           history of experiments
    /experiments/{id}      progress and results of one experiment
    /help                  help: what each option and parameter does (``?controller=lqr|mpc|cascade``)

The pages use the same ``JobManager`` as the JSON API, so an experiment launched
from a script appears here and vice versa.
"""

import json
import os
from datetime import datetime

from fasthtml.common import (A, Article, Button, Code, Details, Div, Fieldset, Footer, Form, H1, H2,
                             H3, H4, Header, Img, Input, Label, Legend, Li, Main, Nav, Ol, Option, P, Pre,
                             Progress, Select, Small, Span, Strong, Style, Summary, Table, Tbody, Td,
                             Th, Thead, Title, Tr, Ul, Video, FastHTML, Link, Meta, NotStr, Script)
from starlette.staticfiles import StaticFiles
from starlette.responses import RedirectResponse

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

CSS = """
:root { --pico-font-size: 100%; }
main.container { max-width: 1100px; }
header nav { border-bottom: 1px solid var(--pico-muted-border-color); margin-bottom: 1.5rem; }
header nav, header nav ul { flex-wrap: wrap; }
@media (max-width: 600px) { header nav ul:last-child { margin-left: 0; } header nav li { padding: .35rem .5rem; } }
.fields { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 0 1rem; }
.fields label { font-size: .85rem; }
.error { color: var(--pico-del-color); }
.state-done { color: #1baf7a; } .state-error { color: #d03b3b; } .state-running, .state-queued { color: #eb6834; }
.summary td:last-child { text-align: right; font-variant-numeric: tabular-nums; }
legend .help-link, .help-link { font-size: .85rem; font-weight: normal; margin-left: .5rem; }
.fields label[title] { cursor: help; }
.help-toc { display: flex; flex-wrap: wrap; gap: .25rem 1.25rem; font-size: .9rem; margin-bottom: 2rem; }
.help-section { margin-top: 2.5rem; scroll-margin-top: 1rem; }
.help-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 1rem; }
.help-grid article { margin: 0; padding: 1rem 1.1rem; }
.help-grid h4 { margin-bottom: .3rem; font-size: 1rem; }
.help-grid p { margin-bottom: .45rem; font-size: .92rem; }
.help-meta { font-size: .8rem; color: var(--pico-muted-color); margin-bottom: .5rem; }
.effect { display: grid; grid-template-columns: 1.4rem 1fr; font-size: .9rem; margin-bottom: .2rem; }
.effect b { color: var(--pico-muted-color); }
.tip { font-size: .85rem; border-left: 3px solid #1baf7a; padding-left: .6rem; margin-top: .5rem; }
.selector { display: flex; flex-wrap: wrap; gap: .5rem; margin: .5rem 0 1.25rem; }
.selector a { margin: 0; }
.video-box video, .video-box img { width: 100%; border-radius: .4rem; background: #000; }
.notice { border-left: 4px solid #eda100; background: rgba(237, 161, 0, .08); padding: .7rem 1rem;
          border-radius: .3rem; font-size: .9rem; margin-bottom: 1rem; }
.viewer-msg { font-size: .9rem; margin-top: .5rem; }
.track-preview { display: block; width: 100%; max-width: 260px; height: auto; margin: .25rem 0 .5rem; }
figure img { width: 100%; background: #fff; border-radius: .4rem; }
pre { max-height: 22rem; overflow: auto; font-size: .8rem; }
"""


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


def _when(ts):
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else ""


def _page(title, *content):
    return (Title(f"{title} · Plataforma MPC + LQR"),
            Style(CSS),
            Main(Header(Nav(Ul(Li(Strong("Plataforma de experimentación MPC + LQR"))),
                            Ul(Li(A("Nuevo experimento", href="/")),
                               Li(A("Historial", href="/experiments")),
                               Li(A("Ayuda", href="/help")),
                               Li(A("API", href="/docs"))))),
                 *content,
                 Footer(Small("Simulación en MuJoCo · ",
                              A("Repositorio", href="https://github.com/Erik-Dani/AutonomousVehicleCascadeControl-MPC-LQR"),
                              f" · v{settings.VERSION}")),
                 cls="container"))


# ------------------------------------------------------------------------------
# form
# ------------------------------------------------------------------------------
def _fields(controller, scenario, shape="figure_eight", values=None):
    """Editable fields with the default values of (controller, scenario, course shape)."""
    values = values or {}
    base = load_config(settings.SCENARIOS[scenario].format(controller=controller))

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
        applied = all(_fmt(values.get(k)) == _fmt(v) for k, v in helptext.LQR_TWIN_PRESET.items())
        notice = [Div(Strong("Atención: "), helptext.LQR_TWIN, " ", helptext.LQR_TWIN_FIX, " ",
                      Span(Strong("Ajuste aplicado."), cls="state-done") if applied else
                      A("Aplicar el ajuste recomendado",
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
                       Code(settings.SCENARIOS[scenario].format(controller=controller)),
                       ". Los demás parámetros (y cualquier otro por medio de la API) "
                       "conservan su valor por defecto. Pase el ratón sobre un parámetro para ver "
                       "qué hace."))
    return Div(*parts, id="fields")


def _form(controller="cascade", scenario="nominal", time=60.0, seed=0, label="", values=None, error=None,
          shape="figure_eight", video=False):
    swap = dict(hx_get="/form-fields", hx_target="#fields", hx_swap="outerHTML",
                hx_include="[name=controller],[name=scenario],[name=shape]")
    tip = {name: what for name, what, _ in helptext.GENERAL}
    return Form(
        P(error, cls="error") if error else None,
        P(Small("¿Primera vez? La ", A("Ayuda", href="/help", target="_blank"),
                " explica qué hace cada opción y cada parámetro.")),
        Grid(Label("Controlador", Select(*[Option(v, value=k, selected=k == controller)
                                           for k, v in CONTROLLERS.items()], name="controller", **swap),
                   title=tip["Controlador"]),
             Label("Escenario", Select(*[Option(v, value=k, selected=k == scenario)
                                         for k, v in SCENARIOS.items()], name="scenario", **swap),
                   title=tip["Escenario"]),
             Label("Pista", Select(*[Option(v, value=k, selected=k == shape)
                                     for k, v in SHAPES.items()], name="shape", **swap),
                   title=tip["Pista"])),
        Grid(Label(f"Tiempo simulado [s] (máx. {settings.MAX_TIME:g}; una vuelta tarda de 8 a 35 s según la pista)",
                   Input(name="time", type="number", value=f"{time:g}", min="1",
                         max=f"{settings.MAX_TIME:g}", step="any", required=True),
                   title=tip["Tiempo simulado"]),
             Label("Semilla (solo influye en el gemelo digital)",
                   Input(name="seed", type="number", value=str(seed), min="0", step="1", required=True),
                   title=tip["Semilla"]),
             Label("Etiqueta (opcional)", Input(name="label", value=label or "", maxlength="80",
                                                placeholder="p. ej. Qi = 80"),
                   title=tip["Etiqueta"])),
        _fields(controller, scenario, shape, values),
        Label(Input(type="checkbox", name="video", role="switch", checked=video),
              f" Grabar video de la simulación en MuJoCo (tarda más; máximo {settings.MAX_VIDEO_TIME:g} s simulados)",
              title=tip["Video"]),
        Button("Lanzar experimento", type="submit"),
        method="post", action="/experiments")


def _request_from_form(form):
    controller = form.get("controller", "cascade")
    scenario = form.get("scenario", "nominal")
    shape = form.get("shape", "figure_eight")
    if controller not in FIELDS or scenario not in settings.SCENARIOS or shape not in SHAPES:
        raise ValueError("controlador, escenario o pista no válidos")
    base = load_config(settings.SCENARIOS[scenario].format(controller=controller))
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
    cfg = load_config(settings.SCENARIOS[scenario].format(controller=controller),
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
    head = H3(Span(STATES.get(state, state), cls=f"state-{state}"))
    if state in ("queued", "running"):
        pct = int(round(100 * s.get("progress", 0)))
        info = (f"Esperando turno (hay {s['queue_position']} antes)" if state == "queued" and s.get("queue_position")
                else "Esperando turno" if state == "queued"
                else "Guardando el video..." if s.get("video") and pct >= 100 and not s.get("video_error")
                else f"{pct} % del tiempo simulado" + (" (grabando el video)" if s.get("video") and not s.get("video_error") else ""))
        return Article(head, Progress(value=str(pct), max="100"), P(info),
                       id="status", hx_get=f"/experiments/{job_id}/status",
                       hx_trigger="every 2s", hx_swap="outerHTML")
    if state == "error":
        return Article(head, P(s.get("error", "error desconocido"), cls="error"),
                       P(A("Volver a intentarlo con estos parámetros", href=f"/?from={job_id}")), id="status")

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
    files = [A(name, href=f"/api/experiments/{job_id}/files/{name}", role="button", cls="outline secondary")
             for name in ("timeseries.csv", "summary.json", "config.yaml")]
    cfg_path = jobs.file(job_id, "config.yaml")
    with open(cfg_path, encoding="utf-8") as f:
        cfg_text = f.read()
    return Div(
        Article(head, warn, P(f"Duración de la simulación: {s.get('duration_s', 0):.1f} s de cómputo."),
                Grid(Table(Tbody(*rows), cls="summary"),
                     Div(P(Strong("Descargas")), *[Div(a, style="margin-bottom:.5rem") for a in files],
                         P(A("Repetir con otros parámetros", href=f"/?from={job_id}")),
                         P(A("¿Cómo leer estos resultados?", href="/help#resultados", target="_blank"))))),
        _video_block(jobs, job_id, s, local),
        Article(H3("Gráficas"), Img(src=f"/api/experiments/{job_id}/files/plot.svg",
                                    alt="Trayectoria, error lateral y velocidad")),
        Details(Summary("Configuración completa usada"), Pre(cfg_text)),
        id="status")


def _video_block(jobs, job_id, s, local):
    """Video of the run (if recorded) and button to open the MuJoCo viewer (local only)."""
    parts = [H3("Simulación en MuJoCo")]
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
        media = (Video(src=url, controls=True, preload="metadata", playsinline=True) if found.endswith(".mp4")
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
                                 A("Repetir con otros parámetros", href=f"/?from={job_id}"),
                                 " y marque «Grabar video».")))
    if local:
        parts += [Button("Abrir en el visor de MuJoCo", cls="secondary", hx_post=f"/experiments/{job_id}/viewer",
                         hx_target=f"#viewer-{job_id}", hx_swap="innerHTML"),
                  Div(id=f"viewer-{job_id}", cls="viewer-msg")]
    return Article(*parts)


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


def _track_svg(path, label):
    """Small drawing of a course (inline SVG, start point and direction of travel marked)."""
    w, h, pad = 260, 170, 12
    (x0, y0), (x1, y1) = path.min(axis=0), path.max(axis=0)
    k = min((w - 2 * pad) / (x1 - x0), (h - 2 * pad) / (y1 - y0))
    ox, oy = (w - k * (x1 - x0)) / 2, (h - k * (y1 - y0)) / 2
    pts = [(ox + k * (x - x0), h - (oy + k * (y - y0))) for x, y in path]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts + pts[:1])
    (sx, sy), (nx, ny) = pts[0], pts[min(6, len(pts) - 1)]
    return NotStr(
        f'<svg class="track-preview" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">'
        f'<polyline points="{line}" fill="none" stroke="#1baf7a" stroke-width="2.5" stroke-linejoin="round"/>'
        f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="5" fill="#eb6834"/>'
        f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="#eb6834" stroke-width="2.5"/>'
        "</svg>")


def _help_page(controller):
    nominal = load_config(settings.SCENARIOS["nominal"].format(controller=controller))
    twin = load_config(settings.SCENARIOS["digital_twin"].format(controller=controller))
    summary_labels = {key: label for key, label, _ in SUMMARY}
    sections = [("empezar", "Cómo empezar"), ("opciones", "Opciones del experimento"), ("pista", "Pistas"),
                ("parametros", "Parámetros del controlador"), ("gemelo", "Gemelo digital"),
                ("resultados", "Resultados"), ("herramientas", "Herramientas"), ("consejos", "Consejos")]
    selector = Div(*[A(name, href=f"/help?controller={key}#parametros", role="button",
                       cls=None if key == controller else "outline")
                     for key, name in CONTROLLERS.items()], cls="selector")
    return _page(
        "Ayuda",
        H1("Ayuda"),
        P("Esta página explica qué hace cada opción del simulador y cada parámetro de los "
          "controladores. Los parámetros cambian según el controlador elegido."),
        Nav(*[A(title, href=f"#{key}") for key, title in sections], cls="help-toc"),

        Div(H2("Cómo empezar"),
            Ol(Li("En ", A("Nuevo experimento", href="/"), ", elija el controlador y el escenario."),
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
                cls="overflow-auto"),
            id="resultados", cls="help-section"),

        Div(H2("Herramientas"),
            Div(Table(Tbody(*[Tr(Td(Strong(name)), Td(text)) for name, text in helptext.TOOLS])),
                cls="overflow-auto"),
            id="herramientas", cls="help-section"),

        Div(H2("Consejos"), Ul(*[Li(t) for t in helptext.TIPS]), id="consejos", cls="help-section"),
    )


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
                         Link(rel="stylesheet", href="/static/pico.min.css"),
                         Script(src="/static/htmx.min.js")))
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    def new_experiment(req):
        src = req.query_params.get("from")
        if src:
            try:
                with open(os.path.join(jobs._dir(src), "request.json"), encoding="utf-8") as f:
                    r = json.load(f)
                track = r.get("track", {})
                values = _flatten({"track": track, "params": r["params"], "uncertainty": r["uncertainty"]})
                return _page("Nuevo experimento", H1("Nuevo experimento"),
                             P("Copia del experimento ", A(src, href=f"/experiments/{src}"), "."),
                             _form(r["controller"], r["scenario"], r["time"], r["seed"],
                                   r.get("label") or "", values, shape=track.get("shape", "figure_eight"),
                                   video=r.get("video", False)))
            except (KeyError, OSError, ValueError):
                pass
        return _page("Nuevo experimento", H1("Nuevo experimento"),
                     P("Se elige el controlador y el escenario, se ajustan los parámetros y se lanza la "
                       "simulación. El resultado queda guardado en el historial con todos sus archivos."),
                     _form())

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
            return _page("Nuevo experimento", H1("Nuevo experimento"),
                         _form(c, s, number("time", 60.0), number("seed", 0, int), form.get("label", ""),
                               values, error=f"No se pudo lanzar: {msg}", shape=shape,
                               video=form.get("video") in ("on", "true", "1")))
        return RedirectResponse(f"/experiments/{status['id']}", status_code=303)

    @app.get("/experiments")
    def history():
        rows = []
        for s in jobs.list():
            rms = (s.get("summary") or {}).get("rms_cm")
            rows.append(Tr(Td(A(s["id"], href=f"/experiments/{s['id']}")), Td(s.get("label") or ""),
                           Td(CONTROLLERS.get(s.get("controller"), "")),
                           Td(SCENARIOS.get(s.get("scenario"), "").split(" (")[0]),
                           Td(SHAPES.get(s.get("shape", "figure_eight"), "")),
                           Td(f"{s.get('time', 0):g}"), Td(str(s.get("seed", ""))),
                           Td(Span(STATES.get(s["state"], s["state"]), cls=f"state-{s['state']}")),
                           Td("—" if rms is None else f"{rms:.3f}"), Td(_when(s.get("created")))))
        table = (Table(Thead(Tr(*[Th(h) for h in ("Id", "Etiqueta", "Controlador", "Escenario", "Pista", "t [s]",
                                                  "Semilla", "Estado", "RMS [cm]", "Creado")])),
                       Tbody(*rows)) if rows else P("Todavía no hay experimentos."))
        return _page("Historial", H1("Historial de experimentos"), Div(table, cls="overflow-auto"))

    @app.get("/experiments/{job_id}")
    def experiment(req, job_id: str):
        try:
            s = jobs.get(job_id)
        except KeyError:
            return _page("No encontrado", H1("Experimento no encontrado"), A("Volver", href="/experiments"))
        title = s.get("label") or f"Experimento {job_id}"
        sub = (f"{CONTROLLERS.get(s['controller'])} · {SCENARIOS.get(s['scenario'])} · "
               f"pista: {SHAPES.get(s.get('shape', 'figure_eight'), '')} · "
               f"{s['time']:g} s simulados · semilla {s['seed']} · {_when(s.get('created'))}")
        return _page(title, H1(title), P(sub), _status_block(jobs, job_id, viewer.available(req)))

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
