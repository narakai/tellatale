"""Headless Mesen, untouched by personal settings."""
import subprocess
import sys
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parent.parent
MESEN = ROOT / "tools/mesen/Mesen.app"
LOCK = Lock()


def portable():
    """A clone with settings beside the binary (Mesen's portable mode): no first-run
    wizard, and personal Mesen settings can neither change the result nor be changed."""
    app = ROOT / "build/mesen-test.app"
    exe = app / "Contents/MacOS/Mesen"
    with LOCK:
        if not exe.exists():
            subprocess.run(["cp", "-Rc", MESEN, app], check=True)
            (exe.parent / "settings.json").write_text('{"Nes": {"Port1": {"Type": "NesController"}}}')
    return exe


def mesen(rom, lua, seconds=90):
    """Run a ROM with a script until the script stops it; returns what the script printed."""
    p = subprocess.run([portable(), "--testRunner", "--enableStdout", "--doNotSaveSettings", f"--timeout={seconds}",
                        "--debug.scriptWindow.allowIoOsAccess=true", lua, rom],
                       capture_output=True, text=True, timeout=seconds + 10)
    if p.returncode:
        sys.exit(f"{rom}: Mesen exit code {p.returncode} (255: ran out of time)\n{(p.stdout + p.stderr)[-3000:]}")
    return p.stdout
