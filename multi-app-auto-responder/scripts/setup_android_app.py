#!/usr/bin/env python3
"""Verify and optionally ADB-install the official Multi-App-Auto-Responder v1.0.0 APK."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

OFFICIAL_APK_URL = (
    "https://github.com/Prince-nebhwani/Multi-App-Auto-Responder/"
    "releases/download/v1.0.0/Multi-App-Auto-Responder.apk"
)
OFFICIAL_PACKAGE_ID = "com.aistudio.whatsappautoresponder.zkympl"
MAIN_ACTIVITY = "com.example.MainActivity"
OFFICIAL_APK_SHA256 = "304930a35bc60196502c068fd0bca5a59a816ad60a80299abc05cc357b848fb3"
OFFICIAL_APK_SIZE = 19751318
DOWNLOAD_TIMEOUT_SEC = 30
CHUNK_SIZE = 65536

SKILL_ROOT = Path(__file__).resolve().parent.parent

POST_INSTALL_CHECKLIST = [
    "1. Android 13/14/15 Restricted Settings: Settings -> Apps -> Multi-App Auto-Responder -> 3 dots -> Allow restricted settings.",
    "2. Notification Access: Open app -> Enable Notification Access -> toggle Multi-App Auto-Responder ON.",
    "3. Battery: Settings -> Apps -> Multi-App Auto-Responder -> Battery -> Unrestricted (+ OEM Autostart/Recent Apps Lock).",
    "4. Personal Gemini API Key (BYOK): Create a free key at https://aistudio.google.com/app/apikey and paste it ONLY inside the app UI.",
    "5. Pick a tone preset (or custom prompt) and toggle Auto-Responder ON.",
]


def is_within_skill_dir(candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(SKILL_ROOT.resolve())
        return True
    except ValueError:
        return False


def parse_adb_devices(output: str) -> list[dict[str, str]]:
    devices: list[dict[str, str]] = []
    for raw in output.splitlines():
        line = raw.strip()
        if not line or line.startswith(("List of devices attached", "*")):
            continue
        parts = line.split()
        if len(parts) >= 2:
            devices.append({"serial": parts[0], "state": parts[1], "details": " ".join(parts[2:])})
    return devices


def summarize_readiness(devices: list[dict[str, str]]) -> str:
    states = {d["state"] for d in devices}
    for state in ("device", "unauthorized", "offline"):
        if state in states:
            return state
    return "none"


def run_check() -> dict[str, object]:
    tools = {name: shutil.which(name) for name in ("python3", "adb", "curl", "sha256sum")}
    missing = [name for name, path in tools.items() if path is None]
    devices: list[dict[str, str]] = []
    adb_error: str | None = None

    if tools["adb"] is not None:
        try:
            proc = subprocess.run([tools["adb"], "devices", "-l"], capture_output=True, text=True, timeout=10, check=False)
            if proc.returncode == 0:
                devices = parse_adb_devices(proc.stdout)
            else:
                adb_error = (proc.stderr or proc.stdout).strip() or f"adb exited {proc.returncode}"
        except (OSError, subprocess.SubprocessError) as exc:
            adb_error = str(exc)

    readiness = summarize_readiness(devices) if tools["adb"] is not None and adb_error is None else "none"
    return {
        "ok": True,
        "mode": "check",
        "tools": tools,
        "missing_tools": missing,
        "devices": devices,
        "device_readiness": readiness,
        "adb_error": adb_error,
    }


def verify_apk(apk_path: Path) -> tuple[bool, dict[str, object]]:
    info: dict[str, object] = {
        "apk_path": str(apk_path),
        "expected_size": OFFICIAL_APK_SIZE,
        "expected_sha256": OFFICIAL_APK_SHA256,
    }
    if not apk_path.is_file():
        info["error"] = f"APK file not found: {apk_path}"
        return False, info

    actual_size = apk_path.stat().st_size
    info["actual_size"] = actual_size
    if actual_size != OFFICIAL_APK_SIZE:
        info["error"] = f"APK size mismatch: expected {OFFICIAL_APK_SIZE} bytes, got {actual_size} bytes."
        return False, info

    digest = hashlib.sha256()
    with apk_path.open("rb") as fh:
        while chunk := fh.read(CHUNK_SIZE):
            digest.update(chunk)

    actual_sha256 = digest.hexdigest()
    info["actual_sha256"] = actual_sha256
    if actual_sha256 != OFFICIAL_APK_SHA256:
        info["error"] = f"APK SHA-256 mismatch: expected {OFFICIAL_APK_SHA256}, got {actual_sha256}."
        return False, info
    return True, info


def download_official_apk(download_dir: Path) -> tuple[Path | None, str | None]:
    download_dir.mkdir(parents=True, exist_ok=True)
    target_path = download_dir / "Multi-App-Auto-Responder.apk"
    req = urllib.request.Request(OFFICIAL_APK_URL, headers={"User-Agent": "multi-app-auto-responder-setup/1.0"})

    try:
        with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT_SEC) as resp:
            content_len = resp.headers.get("Content-Length")
            if content_len and content_len.isdigit() and int(content_len) > OFFICIAL_APK_SIZE:
                return None, f"Remote Content-Length ({content_len}) exceeds pinned {OFFICIAL_APK_SIZE}-byte limit."

            written = 0
            with target_path.open("wb") as out:
                while chunk := resp.read(CHUNK_SIZE):
                    written += len(chunk)
                    if written > OFFICIAL_APK_SIZE:
                        out.close()
                        target_path.unlink(missing_ok=True)
                        return None, f"Download exceeded strict {OFFICIAL_APK_SIZE}-byte cap. Aborted."
                    out.write(chunk)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        target_path.unlink(missing_ok=True)
        return None, f"Download failed: {exc}"
    return target_path, None


def obtain_and_verify_apk(
    apk_path_arg: str | None, download_dir: Path
) -> tuple[bool, Path | None, bool, dict[str, object]]:
    if apk_path_arg:
        local_path = Path(apk_path_arg).expanduser()
        ok, info = verify_apk(local_path)
        info["source"] = "local"
        return ok, local_path if ok else None, False, info

    downloaded_path, dl_err = download_official_apk(download_dir)
    if dl_err or downloaded_path is None:
        return False, None, True, {"source": "download", "error": dl_err or "Download failed"}

    ok, info = verify_apk(downloaded_path)
    info["source"] = "download"
    if not ok:
        downloaded_path.unlink(missing_ok=True)
        info["deleted_untrusted_file"] = True
        return False, None, True, info
    return True, downloaded_path, True, info


def build_dry_run(
    apk_path_arg: str | None, download_dir: Path, serial: str | None, include_install: bool
) -> dict[str, object]:
    planned_apk = str(Path(apk_path_arg).expanduser()) if apk_path_arg else str(download_dir / "Multi-App-Auto-Responder.apk")
    actions = (
        [f"Verify local APK offline: {planned_apk}"]
        if apk_path_arg
        else [
            f"Download official APK from {OFFICIAL_APK_URL} to {planned_apk}",
            f"Verify exact size ({OFFICIAL_APK_SIZE} bytes) and SHA-256 ({OFFICIAL_APK_SHA256})",
        ]
    )
    adb_commands: list[str] = []
    if include_install:
        prefix = f"adb -s {serial}" if serial else "adb"
        inst_cmd = f"{prefix} install -r {planned_apk}"
        launch_cmd = f"{prefix} shell am start -n {OFFICIAL_PACKAGE_ID}/{MAIN_ACTIVITY}"
        adb_commands.extend([inst_cmd, launch_cmd])
        actions.extend([f"Check authorized ADB device and run: {inst_cmd}", f"Best-effort app launch: {launch_cmd}"])

    return {
        "ok": True,
        "mode": "dry-run",
        "source": "local" if apk_path_arg else OFFICIAL_APK_URL,
        "planned_apk_path": planned_apk,
        "expected_size": OFFICIAL_APK_SIZE,
        "expected_sha256": OFFICIAL_APK_SHA256,
        "adb_commands": adb_commands,
        "planned_actions": actions,
        "post_install_checklist": POST_INSTALL_CHECKLIST,
    }


def select_adb_target(adb_bin: str, serial: str | None) -> tuple[str | None, str | None]:
    try:
        proc = subprocess.run([adb_bin, "devices", "-l"], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, f"Failed to run 'adb devices -l': {exc}"
    if proc.returncode != 0:
        return None, f"'adb devices -l' failed: {(proc.stderr or proc.stdout).strip() or proc.returncode}"

    devices = parse_adb_devices(proc.stdout)
    authorized = [d for d in devices if d["state"] == "device"]

    if serial:
        match = next((d for d in devices if d["serial"] == serial), None)
        if not match:
            return None, f"Requested device serial '{serial}' is not connected."
        if match["state"] != "device":
            return None, f"Device '{serial}' is '{match['state']}', not 'device'. Accept USB debugging prompt."
        return serial, None

    if not authorized:
        if any(d["state"] == "unauthorized" for d in devices):
            return None, "Android device is 'unauthorized'. Unlock phone and accept 'Allow USB debugging?' prompt."
        if any(d["state"] == "offline" for d in devices):
            return None, "Android device is 'offline'. Reconnect USB cable or restart adb server."
        return None, "No authorized Android device detected. Enable Developer Options -> USB debugging and connect."

    if len(authorized) > 1:
        serials = ", ".join(d["serial"] for d in authorized)
        return None, f"Multiple authorized devices connected ({serials}). Re-run with --serial <SERIAL>."
    return authorized[0]["serial"], None


def run_auto_install(apk_path_arg: str | None, download_dir: Path, serial: str | None) -> tuple[int, dict[str, object]]:
    ok, verified_path, _, verify_info = obtain_and_verify_apk(apk_path_arg, download_dir)
    if not ok or verified_path is None:
        return 1, {"ok": False, "mode": "auto-install", "verification": verify_info, "error": verify_info.get("error")}

    adb_bin = shutil.which("adb")
    if adb_bin is None:
        return 1, {
            "ok": False,
            "mode": "auto-install",
            "verification": verify_info,
            "error": "ADB ('adb') not found on PATH. Install Android Platform Tools (e.g., 'sudo apt install adb').",
        }

    target_serial, target_err = select_adb_target(adb_bin, serial)
    if target_err or not target_serial:
        return 1, {"ok": False, "mode": "auto-install", "verification": verify_info, "error": target_err}

    try:
        inst = subprocess.run(
            [adb_bin, "-s", target_serial, "install", "-r", str(verified_path)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, {"ok": False, "mode": "auto-install", "serial": target_serial, "verification": verify_info, "error": f"adb install failed: {exc}"}

    combined = f"{inst.stdout}\n{inst.stderr}".strip()
    if inst.returncode != 0 or "INSTALL_FAILED_" in combined:
        err_msg = f"adb install failed: {combined or inst.returncode}"
        if "INSTALL_FAILED_UPDATE_INCOMPATIBLE" in combined:
            err_msg += f" Uninstall any prior test build first: adb -s {target_serial} uninstall {OFFICIAL_PACKAGE_ID}"
        return 1, {"ok": False, "mode": "auto-install", "serial": target_serial, "verification": verify_info, "error": err_msg}

    warnings: list[str] = []
    launched = False
    try:
        launch = subprocess.run(
            [adb_bin, "-s", target_serial, "shell", "am", "start", "-n", f"{OFFICIAL_PACKAGE_ID}/{MAIN_ACTIVITY}"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        launch_out = f"{launch.stdout}\n{launch.stderr}".strip()
        if launch.returncode == 0 and "Error:" not in launch_out:
            launched = True
        else:
            warnings.append(f"APK installed, but best-effort launch failed ({launch_out or launch.returncode}). Open app manually.")
    except (OSError, subprocess.SubprocessError) as exc:
        warnings.append(f"APK installed, but best-effort launch failed ({exc}).")

    return 0, {
        "ok": True,
        "mode": "auto-install",
        "serial": target_serial,
        "verification": verify_info,
        "install_output": combined,
        "launched": launched,
        "warnings": warnings,
        "post_install_checklist": POST_INSTALL_CHECKLIST,
    }


def print_human(payload: dict[str, object]) -> None:
    mode = payload.get("mode")
    if mode == "check":
        print("Environment & ADB Readiness Check:")
        for tool, path in dict(payload["tools"]).items():
            print(f"  {tool}: {path or 'MISSING'}")
        print(f"  Device readiness: {payload['device_readiness']}")
        if payload.get("adb_error"):
            print(f"  ADB note: {payload['adb_error']}")
        for dev in list(payload.get("devices", [])):
            print(f"  Device: {dev['serial']} ({dev['state']}) {dev['details']}".rstrip())
    elif mode == "dry-run":
        print("Dry-Run Plan (no network or device changes):")
        print(f"  Source: {payload['source']}\n  Planned APK: {payload['planned_apk_path']}")
        print(f"  Expected: {payload['expected_size']} bytes, SHA-256 {payload['expected_sha256']}")
        for idx, step in enumerate(list(payload["planned_actions"]), 1):
            print(f"  {idx}. {step}")
        for cmd in list(payload.get("adb_commands", [])):
            print(f"  ADB: {cmd}")
        print("  Post-install checklist:")
        for item in list(payload["post_install_checklist"]):
            print(f"    {item}")
    elif not payload.get("ok"):
        print(f"ERROR: {payload.get('error', 'Operation failed.')}", file=sys.stderr)
    elif mode == "verify-only":
        ver = dict(payload["verification"])
        print(f"APK Verification Passed:\n  Path: {ver['apk_path']}\n  Size: {ver['actual_size']} bytes\n  SHA-256: {ver['actual_sha256']}")
    elif mode == "auto-install":
        ver = dict(payload["verification"])
        print(f"Installed {OFFICIAL_PACKAGE_ID} on device {payload['serial']}.")
        print(f"  Verified APK: {ver['apk_path']} ({ver['actual_size']} bytes, SHA-256 {ver['actual_sha256']})")
        for warn in list(payload.get("warnings", [])):
            print(f"  WARNING: {warn}")
        print("Post-install steps on your phone:")
        for item in list(payload["post_install_checklist"]):
            print(f"  {item}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check, verify, or ADB-install Multi-App-Auto-Responder v1.0.0 APK.")
    parser.add_argument("--check", action="store_true", help="Non-destructive environment and ADB check (exits 0).")
    parser.add_argument("--dry-run", action="store_true", help="Preview planned actions without network or ADB changes.")
    parser.add_argument("--verify-only", action="store_true", help="Download (or check --apk-path) and verify size/SHA-256.")
    parser.add_argument("--auto-install", action="store_true", help="Verify APK and install via ADB on connected phone.")
    parser.add_argument("--apk-path", help="Verify/use an existing local APK file offline.")
    parser.add_argument("--download-dir", help="Temp download directory (must be outside skill directory).")
    parser.add_argument("--serial", help="Target ADB device serial when multiple devices are connected.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    args = parser.parse_args(argv)

    if not (args.check or args.dry_run or args.verify_only or args.auto_install):
        parser.print_help(sys.stderr)
        return 2

    download_dir = Path(args.download_dir).expanduser() if args.download_dir else Path(tempfile.gettempdir())
    if is_within_skill_dir(download_dir):
        msg = f"Unsafe --download-dir inside skill directory is forbidden: {download_dir}"
        print(json.dumps({"ok": False, "exit_code": 2, "error": msg}, indent=2) if args.json else f"ERROR: {msg}", file=sys.stdout if args.json else sys.stderr)
        return 2
    if download_dir.exists() and not download_dir.is_dir():
        msg = f"--download-dir is not a directory: {download_dir}"
        print(json.dumps({"ok": False, "exit_code": 2, "error": msg}, indent=2) if args.json else f"ERROR: {msg}", file=sys.stdout if args.json else sys.stderr)
        return 2

    if args.dry_run:
        payload, code = build_dry_run(args.apk_path, download_dir, args.serial, args.auto_install), 0
    elif args.check and not (args.verify_only or args.auto_install):
        payload, code = run_check(), 0
    elif args.auto_install:
        code, payload = run_auto_install(args.apk_path, download_dir, args.serial)
    else:
        ok, _, _, info = obtain_and_verify_apk(args.apk_path, download_dir)
        code = 0 if ok else 1
        payload = {"ok": ok, "mode": "verify-only", "verification": info, **({"error": info["error"]} if not ok and "error" in info else {})}

    if args.json:
        payload["exit_code"] = code
        print(json.dumps(payload, indent=2))
    else:
        print_human(payload)
    return code


if __name__ == "__main__":
    sys.exit(main())
