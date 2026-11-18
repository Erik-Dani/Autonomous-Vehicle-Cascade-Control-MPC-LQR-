"""Source package of the project.

On import it loads MuJoCo tolerating *blocked plugin libraries*: Windows
security features (Smart App Control / application control policies) may
refuse the optional plugin DLLs bundled with MuJoCo (``mujoco/plugin/*.dll``),
and MuJoCo would then fail to import at all. This project does not use any
plugin, so a blocked plugin is skipped with a warning instead.
"""

import ctypes as _ctypes
import os as _os
import sys as _sys
import warnings as _warnings


def _import_mujoco_tolerating_blocked_plugins():
    if "mujoco" in _sys.modules:
        return
    original = _ctypes.CDLL

    def cdll(name, *args, **kwargs):
        try:
            return original(name, *args, **kwargs)
        except OSError as exc:
            path = str(name).replace("\\", "/").lower()
            if "/mujoco/plugin/" not in path:
                raise
            _warnings.warn(f"MuJoCo plugin not loaded (not used by this project): "
                           f"{_os.path.basename(str(name))} - {exc}", RuntimeWarning, stacklevel=2)
            return None

    _ctypes.CDLL = cdll
    try:
        import mujoco  # noqa: F401
    except ImportError:
        pass                      # MuJoCo not installed: the usual error appears where it is used
    finally:
        _ctypes.CDLL = original


_import_mujoco_tolerating_blocked_plugins()
