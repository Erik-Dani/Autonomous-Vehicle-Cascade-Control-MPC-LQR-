"""
Banco de pruebas de un controlador por medio de la API de la plataforma.

Para cada pista lanza:
  * un experimento en el escenario ideal (no hay azar: una corrida basta), y
  * un lote de N semillas en el gemelo digital,
espera a que terminen, muestra una tabla y la guarda en results/banco_<controlador>.csv.

Uso (con la plataforma encendida en otra terminal: python -m app):

    python tools/banco_de_pruebas.py                     # cascada, 10 semillas, 60 s
    python tools/banco_de_pruebas.py --controller mpc --seeds 5 --time 40

Los lotes se lanzan de uno en uno, para no llenar la cola de la plataforma.
"""

import argparse
import csv
import os
import sys
import time

import httpx

SHAPES = {"figure_eight": "Ocho", "circle": "Circunferencia", "wavy_oval": "Óvalo con ondas"}


def wait(client, ids, label):
    """Wait until every experiment in ``ids`` is done or failed; returns their status."""
    while True:
        states = [client.get(f"/api/experiments/{i}").json() for i in ids]
        done = sum(s["state"] in ("done", "error") for s in states)
        print(f"\r  {label}: {done}/{len(ids)} terminadas", end="", flush=True)
        if done == len(ids):
            print()
            return states
        time.sleep(2)


def fmt(m, key="mean"):
    return "—" if not m else f"{m['mean']:.2f} ± {m['std']:.2f}" if m["n"] > 1 else f"{m['mean']:.2f}"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--controller", default="cascade", choices=["cascade", "lqr", "mpc"])
    p.add_argument("--seeds", type=int, default=10, help="semillas del gemelo digital (2 a 10)")
    p.add_argument("--first-seed", type=int, default=0)
    p.add_argument("--time", type=float, default=60.0, help="tiempo simulado [s]")
    args = p.parse_args()

    client = httpx.Client(base_url=args.url, timeout=30)
    try:
        client.get("/api/health").raise_for_status()
    except httpx.HTTPError:
        sys.exit(f"No se pudo conectar con {args.url}. Encienda la plataforma con: python -m app")

    rows = []
    for shape, name in SHAPES.items():
        base = {"controller": args.controller, "time": args.time, "track": {"shape": shape}}
        # ideal: one run
        r = client.post("/api/experiments", json={**base, "scenario": "nominal",
                                                  "label": f"Banco {args.controller} · {name} · ideal"})
        r.raise_for_status()
        s = wait(client, [r.json()["id"]], f"{name}, ideal")[0]
        sm = s.get("summary") or {}
        ok = s["state"] == "done" and sm.get("lost_track_at_s") is None and sm.get("unstable_at_s") is None \
            and (sm.get("max_abs_error_cm") or 0) <= 30
        rows.append(dict(pista=name, escenario="Ideal", corridas=1, validas=int(ok),
                         rms_vuelta_cm=f"{sm['mean_lap_rms_cm']:.2f}" if sm.get("mean_lap_rms_cm") is not None else "—",
                         rms_corrida_cm=f"{sm['rms_cm']:.2f}" if sm.get("rms_cm") is not None else "—",
                         error_max_cm=f"{sm['max_abs_error_cm']:.2f}" if sm.get("max_abs_error_cm") is not None else "—",
                         velocidad_ms=f"{sm['mean_speed']:.3f}" if sm.get("mean_speed") is not None else "—",
                         semillas_fallidas="", enlace=f"{args.url}/experiments/{s['id']}"))
        # digital twin: a batch of seeds
        r = client.post("/api/batches", json={**base, "scenario": "digital_twin", "runs": args.seeds,
                                              "seed": args.first_seed,
                                              "label": f"Banco {args.controller} · {name} · gemelo"})
        r.raise_for_status()
        batch = r.json()
        wait(client, [run["id"] for run in batch["runs"]], f"{name}, gemelo digital ({args.seeds} semillas)")
        st = client.get(f"/api/batches/{batch['id']}").json()["statistics"]
        m = st["metrics"]
        rows.append(dict(pista=name, escenario="Gemelo digital", corridas=st["done"], validas=st["valid"],
                         rms_vuelta_cm=fmt(m["mean_lap_rms_cm"]), rms_corrida_cm=fmt(m["rms_cm"]),
                         error_max_cm=fmt(m["max_abs_error_cm"]), velocidad_ms=fmt(m["mean_speed"]),
                         semillas_fallidas=" ".join(map(str, st["seeds_invalid"])),
                         enlace=f"{args.url}/batches/{batch['id']}"))

    print(f"\nBanco de pruebas: {args.controller}, {args.time:g} s simulados "
          f"(válida = no se salió, estable y error máximo ≤ 30 cm; media ± desviación de las válidas)\n")
    head = ("Pista", "Escenario", "Válidas", "RMS/vuelta [cm]", "RMS corrida [cm]", "Error máx [cm]", "Fallan")
    print(f"{head[0]:<16}{head[1]:<16}{head[2]:<9}{head[3]:<17}{head[4]:<18}{head[5]:<16}{head[6]}")
    for r in rows:
        print(f"{r['pista']:<16}{r['escenario']:<16}{str(r['validas']) + '/' + str(r['corridas']):<9}"
              f"{r['rms_vuelta_cm']:<17}{r['rms_corrida_cm']:<18}{r['error_max_cm']:<16}{r['semillas_fallidas']}")

    os.makedirs("results", exist_ok=True)
    out = os.path.join("results", f"banco_{args.controller}.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\nTabla guardada en {out}. Cada fila tiene el enlace a su experimento o lote en la plataforma.")


if __name__ == "__main__":
    main()
