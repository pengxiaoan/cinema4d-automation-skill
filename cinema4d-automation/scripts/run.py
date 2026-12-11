"""Windows launcher for Codex's Cinema 4D skill. No third-party Python packages."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
import winreg
from scene_spec import validate

ROOT = Path(__file__).resolve().parent
BASE = Path(os.environ["LOCALAPPDATA"]) / "Codex" / "Cinema4D" / "v1"


def detect(override):
    if override:
        path = Path(override).resolve()
        if not path.is_file() or path.name.casefold() != "cinema 4d.exe":
            raise ValueError("Expected an installed Cinema 4D.exe")
        return path
    candidates = []
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall") as db:
                for idx in range(winreg.QueryInfoKey(db)[0]):
                    try:
                        with winreg.OpenKey(db, winreg.EnumKey(db, idx)) as key:
                            name = winreg.QueryValueEx(key, "DisplayName")[0]
                            if "cinema 4d" in name.lower():
                                candidates.append(Path(winreg.QueryValueEx(key, "InstallLocation")[0]) / "Cinema 4D.exe")
                    except (OSError, TypeError):
                        pass
        except OSError:
            pass
    candidates.append(Path(r"E:\Maxon Cinema 4D 2025\Cinema 4D.exe"))
    candidates.extend(Path(os.environ["ProgramFiles"]).glob("Maxon Cinema 4D */Cinema 4D.exe"))
    return next((p.resolve() for p in sorted(candidates, key=str, reverse=True) if p.is_absolute() and p.is_file()), None)


def pids():
    data = subprocess.check_output([str(Path(os.environ["SystemRoot"]) / "System32" / "tasklist.exe"),
        "/FI", "IMAGENAME eq Cinema 4D.exe", "/FO", "CSV", "/NH"], creationflags=subprocess.CREATE_NO_WINDOW)
    return [int(row[1]) for row in csv.reader(data.decode("mbcs", "replace").splitlines())
            if len(row) > 1 and row[0].casefold() == "cinema 4d.exe"]


def mailbox(pid):
    host = BASE / str(pid)
    try:
        details = json.loads((host / "ready.json").read_text("utf-8"))
        if Path(details["root"]) == ROOT and uuid.UUID(details["mail"]).hex == details["mail"]:
            path = host / details["mail"]
            if path.is_dir():
                return path
    except (OSError, KeyError, ValueError):
        pass
    return None


def dump(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2), flush=True)


def allocate(base):
    for i in range(1, 10000):
        dest = base if i == 1 else base.with_name(f"{base.name}-v{i:02d}")
        try:
            dest.mkdir(parents=True, exist_ok=False)
            return dest
        except FileExistsError:
            continue
    raise FileExistsError("Choose a fresh project path")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scene", type=Path, nargs="?")
    cli.add_argument("--exe", help="Override the discovered Cinema 4D.exe")
    cli.add_argument("--out", type=Path, help="New output directory. Existing names get version suffixes.")
    cli.add_argument("--show", action="store_true", help="Open the verified result as a new tab")
    cli.add_argument("--doctor", action="store_true")
    cli.add_argument("--validate", action="store_true", help="Check JSON without launching Cinema 4D")
    cli.add_argument("--timeout", type=int, default=240, help="Max wait in seconds")
    args = cli.parse_args()
    if args.doctor:
        running = pids()
        dump({"executable": str(detect(args.exe) or ""), "running": running,
              "ready": [pid for pid in running if mailbox(pid)], "skill": str(ROOT.parent)})
        return 0
    if not args.scene:
        cli.error("Pass a scene JSON file")
    spec = json.loads(args.scene.read_text("utf-8-sig"))
    counts = validate(spec)
    if args.validate:
        dump({"valid": True, "objects": counts})
        return 0
    running = pids()
    inbox = next((m for pid in running if (m := mailbox(pid))), None)
    if not running:
        exe = detect(args.exe)
        if not exe:
            raise RuntimeError("Cannot find Cinema 4D. Pass --exe with the path to Cinema 4D.exe.")
        env = os.environ.copy()
        env["CODEX_C4D_ROOT"] = str(ROOT)
        env["g_additionalModulePath"] = str(ROOT / "bridge")
        app = subprocess.Popen([str(exe), "g_additionalModulePath=" + str(ROOT / "bridge")],
             cwd=exe.parent, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
             stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        print(f"Starting Cinema 4D ({app.pid})", flush=True)
        deadline = time.monotonic() + min(args.timeout, 120)
        while not inbox and time.monotonic() < deadline:
            inbox = mailbox(app.pid)
            if app.poll() is not None:
                raise RuntimeError("Cinema 4D exited before the session loaded. Inspect startup and licensing.")
            if not inbox:
                time.sleep(.65)
        if not inbox:
            raise RuntimeError("Cinema 4D has not loaded the session. Check startup dialogs, then run --doctor.")
    target = (args.out or args.scene.with_name(args.scene.stem + "_C4D")).resolve()
    dest = allocate(target)
    payload = json.dumps(spec, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    (dest / "scene.json").write_bytes(payload)
    token = uuid.uuid4().hex
    request = {"out": str(dest), "show": args.show, "token": token,
               "sha256": hashlib.sha256(payload).hexdigest(), "expires": time.time()+args.timeout}
    (dest / ".ticket").write_text(token, encoding="ascii")
    print("Output directory " + str(dest), flush=True)
    if not inbox:
        # An ordinary desktop instance has no inbox. Stage an explicit one-shot console action.
        console = "import runpy; runpy.run_path(" + repr(str(ROOT / "engine.py")) + ")['process'](" + repr(request) + ")"
        dump({"mode": "existing_desktop", "console": console, "result": str(dest / "check.json")})
        return 3
    staging = inbox / (token + ".tmp")
    staging.write_text(json.dumps(request), encoding="utf-8")
    pending = staging.with_suffix(".job")
    staging.replace(pending)
    deadline = time.monotonic() + args.timeout
    status = dest / "check.json"
    while time.monotonic() < deadline:
        if status.is_file():
            result = json.loads(status.read_text("utf-8"))
            dump(result)
            return 0 if result.get("verified") else 1
        err = staging.with_suffix(".error")
        if err.exists():
            raise RuntimeError(err.read_text("utf-8"))
        time.sleep(.5)
    if pending.is_file():
        pending.unlink(missing_ok=True)
    raise TimeoutError(f"Wait elapsed. A running render may still finish. Inspect {status} before retrying.")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
