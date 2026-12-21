from __future__ import annotations

import json
import queue
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Sequence


class BridgeError(RuntimeError):
    pass


class BridgeTimeout(BridgeError):
    pass


class BridgeClosed(BridgeError):
    pass


class JsonLineProcess:
    """Long-lived Rust process speaking JSON Lines on stdin/stdout.

    Request:  {"id": <int>, "cmd": <str>, "args": <object>}
    Response: {"id": <int>, "ok": <bool>, "result": <object> | "error": <object>}

    stderr is collected in a background thread (Rust projects use it for logs and
    the premium-discount startup line).
    """

    def __init__(
        self,
        argv: Sequence[str],
        *,
        env: dict[str, str] | None = None,
        cwd: str | Path | None = None,
        default_timeout: float = 300.0,
    ) -> None:
        self.argv = [str(part) for part in argv]
        self.env = env
        self.cwd = str(cwd) if cwd is not None else None
        self.default_timeout = default_timeout
        self._proc: subprocess.Popen[str] | None = None
        self._stdout_queue: queue.Queue[str | None] = queue.Queue()
        self._stderr_lines: list[str] = []
        self._stderr_lock = threading.Lock()
        self._call_lock = threading.Lock()
        self._next_id = 0
        self._threads: list[threading.Thread] = []

    def start(self) -> "JsonLineProcess":
        if self._proc is not None:
            return self
        self._proc = subprocess.Popen(
            self.argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=self.env,
            cwd=self.cwd,
        )
        stdout_thread = threading.Thread(target=self._pump_stdout, daemon=True, name="benchbridge-stdout")
        stderr_thread = threading.Thread(target=self._pump_stderr, daemon=True, name="benchbridge-stderr")
        self._threads = [stdout_thread, stderr_thread]
        stdout_thread.start()
        stderr_thread.start()
        return self

    def _pump_stdout(self) -> None:
        assert self._proc is not None and self._proc.stdout is not None
        try:
            for line in self._proc.stdout:
                self._stdout_queue.put(line)
        finally:
            self._stdout_queue.put(None)

    def _pump_stderr(self) -> None:
        assert self._proc is not None and self._proc.stderr is not None
        for line in self._proc.stderr:
            with self._stderr_lock:
                self._stderr_lines.append(line.rstrip("\r\n"))

    @property
    def stderr_lines(self) -> list[str]:
        with self._stderr_lock:
            return list(self._stderr_lines)

    def stderr_text(self) -> str:
        return "\n".join(self.stderr_lines)

    def call(
        self,
        cmd: str,
        args: dict[str, Any] | None = None,
        *,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        if self._proc is None:
            raise BridgeClosed("process has not been started")
        with self._call_lock:
            if self._proc.poll() is not None:
                raise BridgeClosed(
                    f"process exited with code {self._proc.returncode}; stderr={self.stderr_text()[-1000:]}"
                )
            self._next_id += 1
            request_id = self._next_id
            payload: dict[str, Any] = {"id": request_id, "cmd": cmd}
            if args is not None:
                payload["args"] = args
            try:
                assert self._proc.stdin is not None
                self._proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
                self._proc.stdin.flush()
            except (BrokenPipeError, OSError) as exc:
                raise BridgeClosed(f"could not write to bridge: {exc}") from exc

            deadline = time.monotonic() + (timeout if timeout is not None else self.default_timeout)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise BridgeTimeout(f"{cmd} timed out after {timeout or self.default_timeout}s")
                try:
                    line = self._stdout_queue.get(timeout=remaining)
                except queue.Empty:
                    raise BridgeTimeout(f"{cmd} timed out after {timeout or self.default_timeout}s") from None
                if line is None:
                    raise BridgeClosed(
                        f"bridge closed while waiting for {cmd}; stderr={self.stderr_text()[-1000:]}"
                    )
                line = line.strip()
                if not line:
                    continue
                try:
                    response = json.loads(line)
                except json.JSONDecodeError:
                    # Rust logs must go to stderr. Ignore a stray non-JSON stdout line rather than
                    # turning a protocol issue into a false success.
                    continue
                if response.get("id") == request_id:
                    return response

    def close(self, timeout: float = 10.0) -> None:
        proc = self._proc
        if proc is None:
            return
        try:
            if proc.stdin is not None:
                proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
        for thread in self._threads:
            thread.join(timeout=2.0)
        for stream in (proc.stdout, proc.stderr):
            try:
                if stream is not None:
                    stream.close()
            except OSError:
                pass
        self._proc = None

    def __enter__(self) -> "JsonLineProcess":
        return self.start()

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()
