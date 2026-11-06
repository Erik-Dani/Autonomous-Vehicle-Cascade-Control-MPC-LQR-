"""``python -m app [--host H] [--port P]`` starts the web platform."""

import argparse
import os

import uvicorn

parser = argparse.ArgumentParser(description="Plataforma web de experimentación MPC + LQR")
parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"), help="0.0.0.0 to accept connections from other machines")
parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
args = parser.parse_args()
uvicorn.run("app.main:app", host=args.host, port=args.port, workers=1)
