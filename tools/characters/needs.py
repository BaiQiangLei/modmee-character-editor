"""Can this Python run the character tools? Said in one sentence. Until 0.42.6 a missing package ended in a traceback."""
import importlib.util
import struct
import sys

PACKAGES = (("numpy", "NumPy"), ("scipy", "SciPy"), ("PIL", "Pillow"))
INSTALL = 'pip install "numpy>=2" "scipy>=1.13" "Pillow>=12"'


def wrong(in_f5):
    """What is missing, '' when nothing is. F5 shows no more than 180 characters and no message that could hold a path."""
    if sys.version_info < (3, 11) or struct.calcsize("P") != 8:
        return "Use 64-bit Python 3.12 with NumPy, SciPy and Pillow"
    missing = [name for module, name in PACKAGES if importlib.util.find_spec(module) is None]
    if not missing:
        return ""
    names = ", ".join(missing)
    if in_f5:
        return (f"The Python in MODMEE_MODEL_PYTHON has no {names}. Packages in your user folder do not count. "
                "Make an environment (py -3.12 -m venv) and install them there")
    return (f'This Python has no {names}. This line installs what it needs: "{sys.executable}" -m {INSTALL}. If pip says that all of '
            "it is there already, it lies in your user folder, which Python leaves out with -I. Then make an environment "
            "(py -3.12 -m venv) and use its python.exe")


def check(in_f5):
    words = wrong(in_f5)
    if words:
        raise SystemExit("Import failed - " + words)
