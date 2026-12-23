#!/usr/bin/env python3
"""Black-box acceptance and regression tests for scripts/setup_android_app.py."""

import contextlib
import hashlib
import http.server
import importlib.util
import inspect
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "multi-app-auto-responder"
SETUP_SCRIPT = SKILL_DIR / "scripts" / "setup_android_app.py"
REF_APK = Path("/home/prnce/Documents/GitHub/Multi-App-Auto-Responder/Multi-App-Auto-Responder.apk")

EXPECTED_APK_SHA256 = "304930a35bc60196502c068fd0bca5a59a816ad60a80299abc05cc357b848fb3"
EXPECTED_APK_SIZE = 19751318
EXPECTED_PACKAGE_ID = "com.aistudio.whatsappautoresponder.zkympl"
EXPECTED_MAIN_ACTIVITY = "com.example.MainActivity"
EXPECTED_APK_URL = (
    "https://github.com/Prince-nebhwani/Multi-App-Auto-Responder/releases/download/"
    "v1.0.0/Multi-App-Auto-Responder.apk"
)
MAX_SCRIPT_BYTES = 20480


def run_setup_cli(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SETUP_SCRIPT), *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def load_setup_module():
    spec = importlib.util.spec_from_file_location("setup_android_app_testmod", str(SETUP_SCRIPT))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    prev_dont_write = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = prev_dont_write
    return mod


def invoke_setup_main(mod, argv: list[str]) -> tuple[int, str, str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    sig = inspect.signature(mod.main)
    exit_code = 0
    with (
        contextlib.redirect_stdout(stdout_buf),
        contextlib.redirect_stderr(stderr_buf),
        mock.patch.object(sys, "argv", [str(SETUP_SCRIPT), *argv]),
    ):
        try:
            if len(sig.parameters) >= 1:
                result = mod.main(argv)
            else:
                result = mod.main()
            if isinstance(result, int):
                exit_code = result
        except SystemExit as exc:
            code = exc.code
            if code is None:
                exit_code = 0
            elif isinstance(code, int):
                exit_code = code
            else:
                exit_code = 1
    return exit_code, stdout_buf.getvalue(), stderr_buf.getvalue()


def make_mock_adb(
    bin_dir: Path,
    devices_output: str,
    install_exit: int = 0,
    install_output: str = "Success\n",
    am_start_exit: int = 0,
    am_start_output: str = "Starting: Intent { cmp=com.aistudio.whatsappautoresponder.zkympl/com.example.MainActivity }\n",
) -> Path:
    log_path = bin_dir / "adb_calls.log"
    adb_path = bin_dir / "adb"
    script = f"""#!{sys.executable}
import sys
from pathlib import Path

LOG = Path({str(log_path)!r})
args = sys.argv[1:]
with LOG.open("a", encoding="utf-8") as f:
    f.write(" ".join(args) + "\\n")

# Strip leading -s <serial> if present
cmd = list(args)
if len(cmd) >= 2 and cmd[0] == "-s":
    cmd = cmd[2:]

if cmd[:1] == ["devices"]:
    sys.stdout.write({devices_output!r})
    sys.exit(0)
if cmd[:1] == ["install"]:
    sys.stdout.write({install_output!r})
    sys.exit({install_exit})
if cmd[:3] == ["shell", "am", "start"]:
    sys.stdout.write({am_start_output!r})
    sys.exit({am_start_exit})

sys.stderr.write(f"Unexpected adb command: {{args}}\\n")
sys.exit(1)
"""
    adb_path.write_text(script, encoding="utf-8")
    adb_path.chmod(0o755)
    return log_path


class _MockApkHandler(http.server.BaseHTTPRequestHandler):
    payload: bytes = b""
    content_length_override: int | None = None
    chunk_size: int = 4096

    def do_GET(self) -> None:
        self.send_response(200)
        length = (
            self.content_length_override
            if self.content_length_override is not None
            else len(self.payload)
        )
        self.send_header("Content-Type", "application/vnd.android.package-archive")
        self.send_header("Content-Length", str(length))
        self.end_headers()
        for idx in range(0, len(self.payload), self.chunk_size):
            try:
                self.wfile.write(self.payload[idx : idx + self.chunk_size])
                self.wfile.flush()
            except BrokenPipeError:
                break

    def log_message(self, format: str, *args) -> None:
        return


@contextlib.contextmanager
def serve_payload(payload: bytes, content_length_override: int | None = None):
    class Handler(_MockApkHandler):
        pass

    Handler.payload = payload
    Handler.content_length_override = content_length_override
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/Multi-App-Auto-Responder.apk"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class TestSetupAndroidAppCLI(unittest.TestCase):
    def test_load_setup_module_preserves_dont_write_bytecode_and_avoids_pycache(self) -> None:
        pycache_dir = SKILL_DIR / "scripts" / "__pycache__"
        had_pycache = pycache_dir.exists()
        for initial in (False, True):
            with self.subTest(initial_dont_write_bytecode=initial):
                prev = sys.dont_write_bytecode
                sys.dont_write_bytecode = initial
                try:
                    mod = load_setup_module()
                    self.assertTrue(hasattr(mod, "main"))
                    self.assertEqual(sys.dont_write_bytecode, initial)
                finally:
                    sys.dont_write_bytecode = prev
        if not had_pycache:
            self.assertFalse(pycache_dir.exists())

    def test_script_size_and_no_api_key_flag(self) -> None:
        self.assertTrue(SETUP_SCRIPT.is_file(), f"Missing {SETUP_SCRIPT}")
        self.assertLess(SETUP_SCRIPT.stat().st_size, MAX_SCRIPT_BYTES)

        res_help = run_setup_cli("--help")
        self.assertEqual(res_help.returncode, 0, msg=res_help.stdout + res_help.stderr)
        self.assertNotIn("--api-key", res_help.stdout + res_help.stderr)

        res_api_key = run_setup_cli("--check", "--api-key", "fake-value")
        self.assertEqual(res_api_key.returncode, 2, msg=res_api_key.stdout + res_api_key.stderr)

    def test_no_action_flag_exits_2_with_usage(self) -> None:
        res = run_setup_cli()
        self.assertEqual(res.returncode, 2, msg=res.stdout + res.stderr)
        combined = (res.stdout + res.stderr).lower()
        self.assertIn("usage", combined)

    def test_check_exits_0_when_tools_missing_from_path(self) -> None:
        with tempfile.TemporaryDirectory() as empty_path_dir:
            env = {k: v for k, v in os.environ.items() if k != "PATH"}
            env["PATH"] = empty_path_dir

            res = run_setup_cli("--check", env=env)
            self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)

            res_json = run_setup_cli("--check", "--json", env=env)
            self.assertEqual(res_json.returncode, 0, msg=res_json.stdout + res_json.stderr)
            data = json.loads(res_json.stdout)
            self.assertIsInstance(data, dict)

    def test_check_with_mocked_adb_device_states(self) -> None:
        states = [
            "List of devices attached\n\n",
            "List of devices attached\nSER001\tunauthorized usb:1-1\n\n",
            "List of devices attached\nSER001\toffline usb:1-1\n\n",
            "List of devices attached\nSER001\tdevice usb:1-1 model:Pixel\n\n",
        ]
        for devices_out in states:
            with self.subTest(devices_out=devices_out.strip()):
                with tempfile.TemporaryDirectory() as bin_tmp:
                    bin_dir = Path(bin_tmp)
                    make_mock_adb(bin_dir, devices_output=devices_out)
                    env = dict(os.environ)
                    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
                    res = run_setup_cli("--check", "--json", env=env)
                    self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                    json.loads(res.stdout)

    def test_dry_run_and_dry_run_auto_install(self) -> None:
        res_plain = run_setup_cli("--dry-run")
        self.assertEqual(res_plain.returncode, 0, msg=res_plain.stdout + res_plain.stderr)
        out_plain = res_plain.stdout + res_plain.stderr
        self.assertIn(EXPECTED_APK_SHA256, out_plain)
        self.assertIn(str(EXPECTED_APK_SIZE), out_plain)

        res_auto = run_setup_cli("--dry-run", "--auto-install", "--serial", "DRY123")
        self.assertEqual(res_auto.returncode, 0, msg=res_auto.stdout + res_auto.stderr)
        out_auto = res_auto.stdout + res_auto.stderr
        self.assertIn(EXPECTED_APK_SHA256, out_auto)
        self.assertIn(str(EXPECTED_APK_SIZE), out_auto)
        self.assertIn("adb", out_auto)
        self.assertIn("install", out_auto)
        self.assertIn("am start", out_auto)
        self.assertIn("DRY123", out_auto)

    def test_download_dir_inside_skill_dir_rejected(self) -> None:
        for bad_dir in (SKILL_DIR, SKILL_DIR / "downloads", SKILL_DIR / "scripts"):
            with self.subTest(download_dir=str(bad_dir)):
                res = run_setup_cli("--dry-run", "--download-dir", str(bad_dir))
                self.assertEqual(res.returncode, 2, msg=res.stdout + res.stderr)

    def test_verify_only_bad_local_apk_exits_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_apk = Path(tmp) / "bad.apk"
            bad_apk.write_bytes(b"not-a-valid-apk")
            res = run_setup_cli("--verify-only", "--apk-path", str(bad_apk))
            self.assertEqual(res.returncode, 1, msg=res.stdout + res.stderr)

    def test_verify_only_real_apk_if_available(self) -> None:
        if REF_APK.is_file():
            res = run_setup_cli("--verify-only", "--apk-path", str(REF_APK))
            self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)


class TestSetupAndroidAppHttpAndAdb(unittest.TestCase):
    def _run_with_patched_constants(
        self,
        argv: list[str],
        payload_url: str,
        expected_size: int,
        expected_sha256: str,
        urlopen_override=None,
    ) -> tuple[int, str, str]:
        mod = load_setup_module()
        real_urlopen = urllib.request.urlopen

        def guarded_urlopen(url_or_req, *args, **kwargs):
            if urlopen_override is not None:
                return urlopen_override(url_or_req, *args, **kwargs)
            target = getattr(url_or_req, "full_url", url_or_req)
            if isinstance(target, str) and target == EXPECTED_APK_URL:
                if hasattr(url_or_req, "full_url"):
                    url_or_req = urllib.request.Request(
                        payload_url, headers=dict(url_or_req.header_items())
                    )
                else:
                    url_or_req = payload_url
            return real_urlopen(url_or_req, *args, **kwargs)

        patches = [
            mock.patch.object(urllib.request, "urlopen", side_effect=guarded_urlopen),
        ]
        for attr, val in (
            ("OFFICIAL_APK_URL", payload_url),
            ("OFFICIAL_APK_SIZE", expected_size),
            ("OFFICIAL_APK_SHA256", expected_sha256),
        ):
            if hasattr(mod, attr):
                patches.append(mock.patch.object(mod, attr, val))

        with contextlib.ExitStack() as stack:
            for p in patches:
                stack.enter_context(p)
            return invoke_setup_main(mod, argv)

    def test_verify_only_http_valid_payload(self) -> None:
        payload = b"PK\x03\x04valid-synthetic-apk-" * 200
        digest = hashlib.sha256(payload).hexdigest()

        with tempfile.TemporaryDirectory() as tmp, serve_payload(payload) as url:
            dl_dir = Path(tmp) / "dl"
            dl_dir.mkdir()
            code, out, err = self._run_with_patched_constants(
                ["--verify-only", "--download-dir", str(dl_dir)],
                payload_url=url,
                expected_size=len(payload),
                expected_sha256=digest,
            )
            self.assertEqual(code, 0, msg=out + err)
            apks = list(dl_dir.glob("*.apk"))
            self.assertEqual(len(apks), 1, msg=f"Expected downloaded APK in {dl_dir}")
            self.assertEqual(apks[0].read_bytes(), payload)

    def test_verify_only_http_corrupt_payload_deleted(self) -> None:
        good_payload = b"PK\x03\x04good-synthetic-apk-" * 200
        bad_payload = b"PK\x03\x04evil-synthetic-apk-" * 200
        self.assertEqual(len(good_payload), len(bad_payload))
        expected_digest = hashlib.sha256(good_payload).hexdigest()

        with tempfile.TemporaryDirectory() as tmp, serve_payload(bad_payload) as url:
            dl_dir = Path(tmp) / "dl"
            dl_dir.mkdir()
            code, out, err = self._run_with_patched_constants(
                ["--verify-only", "--download-dir", str(dl_dir)],
                payload_url=url,
                expected_size=len(good_payload),
                expected_sha256=expected_digest,
            )
            self.assertEqual(code, 1, msg=out + err)
            self.assertEqual(list(dl_dir.glob("*.apk")), [], msg="Corrupt APK must be deleted")

    def test_verify_only_http_oversized_payload_aborts_and_deletes(self) -> None:
        expected_payload = b"A" * 4096
        oversized_payload = b"A" * 16384
        expected_digest = hashlib.sha256(expected_payload).hexdigest()

        with tempfile.TemporaryDirectory() as tmp, serve_payload(oversized_payload) as url:
            dl_dir = Path(tmp) / "dl"
            dl_dir.mkdir()
            code, out, err = self._run_with_patched_constants(
                ["--verify-only", "--download-dir", str(dl_dir)],
                payload_url=url,
                expected_size=len(expected_payload),
                expected_sha256=expected_digest,
            )
            self.assertEqual(code, 1, msg=out + err)
            self.assertEqual(list(dl_dir.glob("*.apk")), [], msg="Oversized APK must be deleted")

    def test_verify_only_http_truncated_and_timeout(self) -> None:
        expected_payload = b"B" * 8192
        truncated_payload = b"B" * 1024
        expected_digest = hashlib.sha256(expected_payload).hexdigest()

        with tempfile.TemporaryDirectory() as tmp, serve_payload(truncated_payload) as url:
            dl_dir = Path(tmp) / "dl"
            dl_dir.mkdir()
            code, out, err = self._run_with_patched_constants(
                ["--verify-only", "--download-dir", str(dl_dir)],
                payload_url=url,
                expected_size=len(expected_payload),
                expected_sha256=expected_digest,
            )
            self.assertEqual(code, 1, msg=out + err)
            self.assertEqual(list(dl_dir.glob("*.apk")), [])

        with tempfile.TemporaryDirectory() as tmp:
            dl_dir = Path(tmp) / "dl"
            dl_dir.mkdir()

            def timeout_urlopen(*args, **kwargs):
                raise TimeoutError("simulated read timeout")

            code, out, err = self._run_with_patched_constants(
                ["--verify-only", "--download-dir", str(dl_dir)],
                payload_url="http://127.0.0.1:9/Multi-App-Auto-Responder.apk",
                expected_size=len(expected_payload),
                expected_sha256=expected_digest,
                urlopen_override=timeout_urlopen,
            )
            self.assertEqual(code, 1, msg=out + err)
            self.assertEqual(list(dl_dir.glob("*.apk")), [])

    def _run_auto_install_with_mock_adb(
        self,
        adb_devices_output: str | None,
        extra_args: list[str] | None = None,
        install_exit: int = 0,
        install_output: str = "Success\n",
        am_start_exit: int = 0,
        am_start_output: str = "Starting: Intent\n",
    ) -> tuple[int, str, str, list[str]]:
        payload = b"PK\x03\x04install-test-apk-" * 100
        digest = hashlib.sha256(payload).hexdigest()

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            apk_path = tmp_path / "test.apk"
            apk_path.write_bytes(payload)

            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            log_path = None
            if adb_devices_output is not None:
                log_path = make_mock_adb(
                    bin_dir,
                    devices_output=adb_devices_output,
                    install_exit=install_exit,
                    install_output=install_output,
                    am_start_exit=am_start_exit,
                    am_start_output=am_start_output,
                )

            env_path = str(bin_dir) if adb_devices_output is None else f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"
            argv = ["--auto-install", "--apk-path", str(apk_path), *(extra_args or [])]
            with mock.patch.dict(os.environ, {"PATH": env_path}):
                code, out, err = self._run_with_patched_constants(
                    argv,
                    payload_url="http://127.0.0.1:9/unused.apk",
                    expected_size=len(payload),
                    expected_sha256=digest,
                )
            calls = (
                log_path.read_text(encoding="utf-8").splitlines()
                if log_path is not None and log_path.is_file()
                else []
            )
            return code, out, err, calls

    def test_auto_install_missing_adb(self) -> None:
        code, out, err, _ = self._run_auto_install_with_mock_adb(adb_devices_output=None)
        self.assertEqual(code, 1, msg=out + err)

    def test_auto_install_no_device_or_unauthorized(self) -> None:
        for devices_out in (
            "List of devices attached\n\n",
            "List of devices attached\nDEV1\tunauthorized usb:1-1\n\n",
        ):
            with self.subTest(devices_out=devices_out.strip()):
                code, out, err, calls = self._run_auto_install_with_mock_adb(devices_out)
                self.assertEqual(code, 1, msg=out + err)
                self.assertFalse(any("install" in c for c in calls))

    def test_auto_install_multiple_devices_requires_serial(self) -> None:
        multi = (
            "List of devices attached\n"
            "DEV1\tdevice usb:1-1\n"
            "DEV2\tdevice usb:1-2\n\n"
        )
        code_fail, out, err, calls = self._run_auto_install_with_mock_adb(multi)
        self.assertEqual(code_fail, 1, msg=out + err)
        self.assertFalse(any("install" in c for c in calls))

        code_ok, out_ok, err_ok, calls_ok = self._run_auto_install_with_mock_adb(
            multi, extra_args=["--serial", "DEV2"]
        )
        self.assertEqual(code_ok, 0, msg=out_ok + err_ok)
        self.assertTrue(any(c.startswith("-s DEV2 install -r") for c in calls_ok), msg=calls_ok)

    def test_auto_install_incompatible_update_guidance(self) -> None:
        single = "List of devices attached\nDEV1\tdevice usb:1-1\n\n"
        code, out, err, _ = self._run_auto_install_with_mock_adb(
            single,
            install_exit=1,
            install_output="adb: failed to install test.apk: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]\n",
        )
        self.assertEqual(code, 1, msg=out + err)
        self.assertIn("uninstall", (out + err).lower())

    def test_auto_install_success_and_best_effort_launch(self) -> None:
        single = "List of devices attached\nDEV1\tdevice usb:1-1\n\n"
        code, out, err, calls = self._run_auto_install_with_mock_adb(single)
        self.assertEqual(code, 0, msg=out + err)
        self.assertTrue(any("install -r" in c for c in calls), msg=calls)
        self.assertTrue(
            any(
                f"am start -n {EXPECTED_PACKAGE_ID}/{EXPECTED_MAIN_ACTIVITY}" in c
                for c in calls
            ),
            msg=calls,
        )
        combined = (out + err).lower()
        self.assertIn("restricted", combined)
        self.assertIn("notification", combined)
        self.assertIn("battery", combined)
        self.assertIn("gemini", combined)

        # Best-effort am start failure should warn but still exit 0
        code_warn, out_warn, err_warn, _ = self._run_auto_install_with_mock_adb(
            single,
            am_start_exit=1,
            am_start_output="Error: Activity not started\n",
        )
        self.assertEqual(code_warn, 0, msg=out_warn + err_warn)


if __name__ == "__main__":
    unittest.main()
