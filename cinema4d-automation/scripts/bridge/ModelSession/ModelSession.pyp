"""Ephemeral C4D main-thread inbox. No sockets, commands, or Python in requests."""
import json
import os
from pathlib import Path
import runpy
import time
import uuid
import traceback
import c4d

ROOT = Path(__file__).resolve().parents[2]
ARMED = os.environ.pop("CODEX_C4D_ROOT", "") == str(ROOT)
BASE = Path(os.environ["LOCALAPPDATA"]) / "Codex" / "Cinema4D" / "v1"
HOST = BASE / str(os.getpid())
MAIL = HOST / uuid.uuid4().hex
READY = HOST / "ready.json"
active = False


class ModelSession(c4d.plugins.MessageData):
    def GetTimer(self):
        return 800

    def CoreMessage(self, message, data):
        global active
        if message != c4d.MSG_TIMER or active or not MAIL.is_dir():
            return True
        active = True
        try:
            pending = next(MAIL.glob("*.job"), None)
            if pending is not None:
                taken = pending.with_suffix(".active")
                pending.replace(taken)
                try:
                    job = json.loads(taken.read_text("utf-8"))
                    if job["expires"] >= time.time():
                        runpy.run_path(str(ROOT / "engine.py"))["process"](job)
                except Exception:
                    taken.with_suffix(".error").write_text(traceback.format_exc(), encoding="utf-8")
                finally:
                    taken.unlink(missing_ok=True)
        except Exception:
            print(traceback.format_exc())
        finally:
            active = False
        return True


if ARMED:
    MAIL.mkdir(parents=True)
    # Temporary local-use IDs. Register no persistent scene data or commands.
    ident = next(i for i in range(1000001, 1000011) if not c4d.plugins.FindPlugin(i))
    registered = c4d.plugins.RegisterMessagePlugin(id=ident, str="Local C4D scene builder",
                                                    info=0, dat=ModelSession())
    if registered:
        temp = READY.with_suffix(".tmp")
        temp.write_text(json.dumps({"root": str(ROOT), "mail": MAIL.name,
                                   "version": c4d.GetC4DVersion()}), encoding="utf-8")
        temp.replace(READY)


def PluginMessage(message, data):
    if ARMED and message == c4d.C4DPL_ENDPROGRAM:
        try:
            if json.loads(READY.read_text("utf-8"))["mail"] == MAIL.name:
                READY.unlink()
                MAIL.rmdir()
                HOST.rmdir()
        except (OSError, ValueError):
            pass
    return False
