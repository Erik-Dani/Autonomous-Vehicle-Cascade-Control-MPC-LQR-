"""MuJoCo must import even if Windows blocks its optional plugin DLLs."""

import subprocess
import sys

from src.components.vehicle.mujoco_car import REPO_ROOT

CODE = r'''
import ctypes, os
original = ctypes.CDLL
def blocked(name, *a, **k):
    if "plugin" in str(name).replace("\\", "/").split("/"):
        raise OSError("[WinError 4551] Una directiva de Control de aplicaciones bloqueo este archivo")
    return original(name, *a, **k)
ctypes.CDLL = blocked
import src                                    # loads MuJoCo, skipping the blocked plugins
import mujoco
from src.api import simulate, summarize
s = summarize(simulate("configs/cascade.yaml", time=1.0))
assert ctypes.CDLL is blocked                 # the patch is removed after importing MuJoCo
print("ok", round(s["rms_cm"], 3))
'''


def test_mujoco_imports_when_plugins_are_blocked():
    import mujoco, os
    if not any(f.endswith((".dll", ".so", ".dylib")) for f in os.listdir(mujoco.PLUGINS_DIR)):
        return                                            # wheel without plugins: nothing to test
    r = subprocess.run([sys.executable, "-c", CODE], cwd=REPO_ROOT, capture_output=True, text=True,
                       timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.startswith("ok")
    assert "MuJoCo plugin not loaded" in r.stderr
