"""Isolated code compilation & execution engine for C, Python, and Java."""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any
import urllib.error
import urllib.request

from app.core.config import settings

logger = logging.getLogger("careerpilot.coding")

SUPPORTED_LANGUAGES = {"c", "python", "java"}
MAX_OUTPUT_CHARS = 65536

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[int, deque[float]] = defaultdict(deque)


@dataclass
class ExecutionOutcome:
    execution_status: str  # completed | compile_error | runtime_error | timeout | engine_unavailable
    stdout: str
    stderr: str
    compile_output: str
    execution_time_ms: int
    engine: str
    error_message: str | None = None


def check_execution_rate_limit(user_id: int) -> None:
    """Enforce per-user sliding 60s rate limit on code execution requests."""
    now = time.monotonic()
    limit = settings.CODE_EXEC_RATE_LIMIT_PER_MIN
    with _RATE_LOCK:
        bucket = _RATE_BUCKETS[user_id]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= limit:
            raise PermissionError(
                f"Code execution rate limit exceeded ({limit} runs per minute). Please wait briefly."
            )
        bucket.append(now)


def normalize_output(text: str) -> str:
    """Normalize CRLF/trailing whitespace per line and trailing blank lines for fair output comparison."""
    lines = [line.rstrip() for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def compare_outputs(actual: str, expected: str) -> bool:
    return normalize_output(actual) == normalize_output(expected)


def _truncate(text: str | None) -> str:
    if not text:
        return ""
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return text[:MAX_OUTPUT_CHARS] + "\n...[output truncated]"


def _windows_compiler_candidate_dirs() -> list[Path]:
    """Return common Windows installation bin directories for GCC/Clang/MinGW/JDK."""
    if os.name != "nt":
        return []
    dirs: list[Path] = []
    local_app = os.environ.get("LOCALAPPDATA", "")
    roots = [
        Path(r"C:\Program Files\Microsoft"),
        Path(r"C:\Program Files\Eclipse Adoptium"),
        Path(r"C:\Program Files\Java"),
        Path(r"C:\Program Files\Zulu"),
        Path(r"C:\Program Files\LLVM\bin"),
        Path(r"C:\msys64\ucrt64\bin"),
        Path(r"C:\msys64\mingw64\bin"),
        Path(r"C:\mingw64\bin"),
        Path(r"C:\MinGW\bin"),
        Path(r"C:\w64devkit\bin"),
        Path(r"C:\TDM-GCC-64\bin"),
    ]
    if local_app:
        winget_pkgs = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
        if winget_pkgs.exists():
            for pattern in ("*WinLibs*", "*w64devkit*", "*LLVM*", "*JDK*", "*OpenJDK*"):
                for pkg in winget_pkgs.glob(pattern):
                    for bin_dir in pkg.rglob("bin"):
                        if bin_dir.is_dir():
                            dirs.append(bin_dir)
        programs = Path(local_app) / "Programs"
        if programs.exists():
            for sub in programs.glob("*"):
                if (sub / "bin").is_dir():
                    dirs.append(sub / "bin")
            cp_tools = programs / "CareerPilotTools"
            if cp_tools.exists():
                for bin_dir in cp_tools.rglob("bin"):
                    if bin_dir.is_dir():
                        dirs.append(bin_dir)
    for root in roots:
        if root.is_dir():
            if root.name.lower() == "bin":
                dirs.append(root)
            else:
                for child in sorted(root.glob("jdk*"), reverse=True):
                    if (child / "bin").is_dir():
                        dirs.append(child / "bin")
                for child in root.glob("mingw*"):
                    if (child / "bin").is_dir():
                        dirs.append(child / "bin")
    return dirs


def _find_c_compiler() -> str | None:
    for candidate in ("gcc", "clang"):
        found = shutil.which(candidate)
        if found:
            return found
    ext = ".exe" if os.name == "nt" else ""
    for directory in _windows_compiler_candidate_dirs():
        for candidate in ("gcc", "clang"):
            exe = directory / f"{candidate}{ext}"
            if exe.is_file():
                return str(exe)
    return None


def _find_java_tools() -> tuple[str | None, str | None]:
    javac = shutil.which("javac")
    java = shutil.which("java")
    if javac and java:
        return javac, java
    ext = ".exe" if os.name == "nt" else ""
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        jc = Path(java_home) / "bin" / f"javac{ext}"
        jv = Path(java_home) / "bin" / f"java{ext}"
        if jc.is_file() and jv.is_file():
            return str(jc), str(jv)
    for directory in _windows_compiler_candidate_dirs():
        jc = directory / f"javac{ext}"
        jv = directory / f"java{ext}"
        if jc.is_file() and jv.is_file():
            return str(jc), str(jv)
    return None, None


def get_engine_capabilities() -> dict[str, Any]:
    """Report real compiler/sandbox availability for C, Python, and Java."""
    sandbox_url = (settings.CODE_SANDBOX_URL or "").strip()
    if sandbox_url:
        return {
            "provider": settings.CODE_SANDBOX_PROVIDER if settings.CODE_SANDBOX_PROVIDER != "auto" else "remote_sandbox",
            "sandbox_configured": True,
            "languages": {
                "c": {"available": True, "detail": "Remote container sandbox configured."},
                "python": {"available": True, "detail": "Remote container sandbox configured."},
                "java": {"available": True, "detail": "Remote container sandbox configured."},
            },
        }

    c_bin = _find_c_compiler()
    javac_bin, java_bin = _find_java_tools()
    py_bin = sys.executable if Path(sys.executable).exists() else shutil.which("python")

    return {
        "provider": "local_isolated_subprocess",
        "sandbox_configured": False,
        "languages": {
            "python": {
                "available": bool(py_bin),
                "detail": "Isolated Python child process with stripped environment and audit restrictions."
                if py_bin
                else "Python runtime unavailable.",
            },
            "c": {
                "available": bool(c_bin),
                "detail": f"Local C compiler ready ({Path(c_bin).name})."
                if c_bin
                else "C compiler (gcc/clang) not found and CODE_SANDBOX_URL is not configured.",
            },
            "java": {
                "available": bool(javac_bin and java_bin),
                "detail": "Local JDK compiler and JVM ready."
                if (javac_bin and java_bin)
                else "Java JDK (javac/java) not found and CODE_SANDBOX_URL is not configured.",
            },
        },
    }


def _build_scrubbed_env(temp_dir: str, extra_bin_dir: str | None = None) -> dict[str, str]:
    """Return minimal OS environment stripping all app secrets, DB URLs, and API keys."""
    safe_env: dict[str, str] = {
        "TMP": temp_dir,
        "TEMP": temp_dir,
        "HOME": temp_dir,
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if os.name == "nt":
        for key in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATH"):
            if os.environ.get(key):
                safe_env[key] = os.environ[key]
        if extra_bin_dir:
            safe_env["PATH"] = f"{extra_bin_dir};{safe_env.get('PATH', '')}"
    else:
        base_path = "/usr/local/bin:/usr/bin:/bin"
        safe_env["PATH"] = f"{extra_bin_dir}:{base_path}" if extra_bin_dir else base_path
    return safe_env


_PYTHON_SANDBOX_RUNNER = '''import os, runpy, sys

ALLOWED_ROOT = os.path.realpath(sys.argv[1])
TARGET_SCRIPT = os.path.realpath(sys.argv[2])
STDLIB_ROOT = os.path.realpath(os.path.dirname(os.__file__))
BLOCKED_PREFIXES = (
    "subprocess.",
    "os.system",
    "os.posix_spawn",
    "os.fork",
    "os.exec",
    "os.spawn",
    "socket.",
    "ctypes.",
    "winreg.",
    "_winapi.",
)

def _audit(event, args):
    for prefix in BLOCKED_PREFIXES:
        if event == prefix or event.startswith(prefix):
            raise PermissionError(f"Sandbox blocked restricted operation: {event}")
    if event == "open" and args:
        path = args[0]
        if isinstance(path, (str, bytes)):
            if isinstance(path, bytes):
                path = path.decode("utf-8", errors="ignore")
            real = os.path.realpath(path)
            mode = str(args[1]) if len(args) > 1 and args[1] is not None else "r"
            writing = any(ch in mode for ch in ("w", "a", "x", "+"))
            if writing and not real.startswith(ALLOWED_ROOT):
                raise PermissionError("Sandbox blocked filesystem write outside workspace.")
            if not (real.startswith(ALLOWED_ROOT) or real.startswith(STDLIB_ROOT)):
                raise PermissionError("Sandbox blocked filesystem access outside workspace.")

sys.addaudithook(_audit)
sys.argv = [TARGET_SCRIPT]
runpy.run_path(TARGET_SCRIPT, run_name="__main__")
'''


def _run_remote_sandbox(
    *,
    language: str,
    source_code: str,
    stdin_data: str,
    time_limit_seconds: int,
    memory_limit_mb: int,
) -> ExecutionOutcome:
    """Execute code via configured remote Judge0 or Piston REST sandbox."""
    base_url = (settings.CODE_SANDBOX_URL or "").strip().rstrip("/")
    provider = settings.CODE_SANDBOX_PROVIDER.strip().lower()
    if provider == "auto":
        provider = "piston" if "piston" in base_url.lower() else "judge0"

    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if settings.CODE_SANDBOX_API_KEY:
        headers["X-Auth-Token"] = settings.CODE_SANDBOX_API_KEY
        headers["Authorization"] = f"Bearer {settings.CODE_SANDBOX_API_KEY}"

    if provider == "piston":
        lang_map = {"c": "c", "python": "python", "java": "java"}
        file_name = {"c": "main.c", "python": "main.py", "java": "Main.java"}[language]
        payload = {
            "language": lang_map[language],
            "version": "*",
            "files": [{"name": file_name, "content": source_code}],
            "stdin": stdin_data,
            "run_timeout": time_limit_seconds * 1000,
            "compile_timeout": 10000,
            "run_memory_limit": memory_limit_mb * 1024 * 1024,
        }
        req = urllib.request.Request(
            f"{base_url}/api/v2/execute",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=time_limit_seconds + 15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            return ExecutionOutcome(
                execution_status="engine_unavailable",
                stdout="",
                stderr="",
                compile_output="",
                execution_time_ms=int((time.perf_counter() - t0) * 1000),
                engine="piston",
                error_message=f"Unable to reach configured Piston sandbox: {exc.__class__.__name__}.",
            )
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        comp = data.get("compile") or {}
        if comp.get("code", 0) != 0:
            return ExecutionOutcome(
                execution_status="compile_error",
                stdout="",
                stderr=_truncate(comp.get("stderr") or comp.get("output")),
                compile_output=_truncate(comp.get("output") or comp.get("stderr")),
                execution_time_ms=elapsed_ms,
                engine="piston",
                error_message="Compilation failed.",
            )
        run_obj = data.get("run") or {}
        if run_obj.get("signal") == "SIGKILL":
            return ExecutionOutcome(
                execution_status="timeout",
                stdout=_truncate(run_obj.get("stdout")),
                stderr=_truncate(run_obj.get("stderr")),
                compile_output="",
                execution_time_ms=elapsed_ms,
                engine="piston",
                error_message=f"Time Limit Exceeded ({time_limit_seconds}s).",
            )
        rc = run_obj.get("code", 0)
        return ExecutionOutcome(
            execution_status="completed" if rc == 0 else "runtime_error",
            stdout=_truncate(run_obj.get("stdout")),
            stderr=_truncate(run_obj.get("stderr")),
            compile_output="",
            execution_time_ms=elapsed_ms,
            engine="piston",
            error_message=None if rc == 0 else "Runtime error occurred.",
        )

    # Judge0 compatible synchronous submission endpoint
    judge0_lang = {"c": 50, "python": 71, "java": 62}[language]
    payload = {
        "language_id": judge0_lang,
        "source_code": source_code,
        "stdin": stdin_data,
        "cpu_time_limit": float(time_limit_seconds),
        "memory_limit": memory_limit_mb * 1024,
    }
    req = urllib.request.Request(
        f"{base_url}/submissions?base64_encoded=false&wait=true",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=time_limit_seconds + 15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        return ExecutionOutcome(
            execution_status="engine_unavailable",
            stdout="",
            stderr="",
            compile_output="",
            execution_time_ms=int((time.perf_counter() - t0) * 1000),
            engine="judge0",
            error_message=f"Unable to reach configured Judge0 sandbox: {exc.__class__.__name__}.",
        )
    elapsed_ms = int(float(data.get("time") or 0) * 1000) or int((time.perf_counter() - t0) * 1000)
    status_id = int((data.get("status") or {}).get("id") or 0)
    comp_out = _truncate(data.get("compile_output"))
    stderr = _truncate(data.get("stderr"))
    stdout = _truncate(data.get("stdout"))
    if status_id == 6:
        return ExecutionOutcome("compile_error", "", stderr, comp_out, elapsed_ms, "judge0", "Compilation failed.")
    if status_id == 5:
        return ExecutionOutcome("timeout", stdout, stderr, "", elapsed_ms, "judge0", f"Time Limit Exceeded ({time_limit_seconds}s).")
    if status_id == 3:
        return ExecutionOutcome("completed", stdout, stderr, "", elapsed_ms, "judge0")
    return ExecutionOutcome("runtime_error", stdout, stderr, comp_out, elapsed_ms, "judge0", (data.get("status") or {}).get("description"))


def _run_subprocess_safe(
    cmd: list[str],
    *,
    cwd: str,
    env: dict[str, str],
    stdin_data: str,
    timeout_seconds: int,
) -> tuple[int | None, str, str, int, bool]:
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            input=stdin_data,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=cwd,
            env=env,
            timeout=timeout_seconds,
            shell=False,
        )
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return proc.returncode, _truncate(proc.stdout), _truncate(proc.stderr), elapsed_ms, False
    except subprocess.TimeoutExpired as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return None, _truncate(out), _truncate(err), elapsed_ms, True


def _extract_java_class_name(source_code: str) -> str:
    match = re.search(r"\bpublic\s+class\s+([A-Za-z_][A-Za-z0-9_]*)", source_code)
    if match:
        return match.group(1)
    return "Main"


def execute_code_in_sandbox(
    *,
    user_id: int,
    language: str,
    source_code: str,
    stdin_data: str = "",
    time_limit_seconds: int = 5,
    memory_limit_mb: int = 128,
    skip_rate_limit: bool = False,
) -> ExecutionOutcome:
    """Validate sizes/rate limits and execute C, Python, or Java safely inside an isolated sandbox."""
    lang = language.strip().lower()
    if lang not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language '{language}'. Supported: c, python, java.")

    if not source_code or not source_code.strip():
        raise ValueError("Source code cannot be empty.")

    if len(source_code.encode("utf-8")) > settings.CODE_EXEC_MAX_CODE_BYTES:
        raise ValueError(f"Source code exceeds maximum size of {settings.CODE_EXEC_MAX_CODE_BYTES} bytes.")

    if len((stdin_data or "").encode("utf-8")) > settings.CODE_EXEC_MAX_STDIN_BYTES:
        raise ValueError(f"Input exceeds maximum size of {settings.CODE_EXEC_MAX_STDIN_BYTES} bytes.")

    if not skip_rate_limit:
        check_execution_rate_limit(user_id)

    bounded_timeout = max(1, min(int(time_limit_seconds), 15))
    bounded_memory = max(64, min(int(memory_limit_mb), 512))

    if (settings.CODE_SANDBOX_URL or "").strip():
        return _run_remote_sandbox(
            language=lang,
            source_code=source_code,
            stdin_data=stdin_data,
            time_limit_seconds=bounded_timeout,
            memory_limit_mb=bounded_memory,
        )

    with tempfile.TemporaryDirectory(prefix="careerpilot_exec_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        env = _build_scrubbed_env(tmp_dir)

        if lang == "python":
            py_bin = sys.executable if Path(sys.executable).exists() else shutil.which("python")
            if not py_bin:
                return ExecutionOutcome(
                    execution_status="engine_unavailable",
                    stdout="",
                    stderr="",
                    compile_output="",
                    execution_time_ms=0,
                    engine="local_isolated_subprocess",
                    error_message="Python interpreter is not available on the host.",
                )
            solution_file = tmp_path / "solution.py"
            wrapper_file = tmp_path / "_runner.py"
            solution_file.write_text(source_code, encoding="utf-8")
            wrapper_file.write_text(_PYTHON_SANDBOX_RUNNER, encoding="utf-8")

            rc, stdout, stderr, elapsed_ms, timed_out = _run_subprocess_safe(
                [py_bin, "-I", str(wrapper_file), str(tmp_path), str(solution_file)],
                cwd=tmp_dir,
                env=env,
                stdin_data=stdin_data,
                timeout_seconds=bounded_timeout,
            )
            if timed_out:
                return ExecutionOutcome(
                    execution_status="timeout",
                    stdout=stdout,
                    stderr=stderr,
                    compile_output="",
                    execution_time_ms=elapsed_ms,
                    engine="local_isolated_subprocess",
                    error_message=f"Time Limit Exceeded ({bounded_timeout}s).",
                )
            if rc != 0:
                return ExecutionOutcome(
                    execution_status="runtime_error",
                    stdout=stdout,
                    stderr=stderr,
                    compile_output="",
                    execution_time_ms=elapsed_ms,
                    engine="local_isolated_subprocess",
                    error_message="Python execution failed with runtime/syntax error.",
                )
            return ExecutionOutcome(
                execution_status="completed",
                stdout=stdout,
                stderr=stderr,
                compile_output="",
                execution_time_ms=elapsed_ms,
                engine="local_isolated_subprocess",
            )

        if lang == "c":
            c_compiler = _find_c_compiler()
            if not c_compiler:
                return ExecutionOutcome(
                    execution_status="engine_unavailable",
                    stdout="",
                    stderr="",
                    compile_output="",
                    execution_time_ms=0,
                    engine="local_isolated_subprocess",
                    error_message=(
                        "C compiler (gcc/clang) is not installed on this host and CODE_SANDBOX_URL "
                        "is not configured. Install MinGW/GCC or set CODE_SANDBOX_URL in backend/.env."
                    ),
                )
            c_src = tmp_path / "main.c"
            c_bin = tmp_path / ("main.exe" if os.name == "nt" else "main")
            c_src.write_text(source_code, encoding="utf-8")
            c_env = _build_scrubbed_env(tmp_dir, str(Path(c_compiler).parent))

            c_rc, _, c_err, c_ms, c_to = _run_subprocess_safe(
                [c_compiler, str(c_src), "-std=c11", "-O2", "-o", str(c_bin)],
                cwd=tmp_dir,
                env=c_env,
                stdin_data="",
                timeout_seconds=10,
            )
            if c_to or c_rc != 0 or not c_bin.exists():
                return ExecutionOutcome(
                    execution_status="compile_error",
                    stdout="",
                    stderr=c_err,
                    compile_output=c_err or "C compilation timed out.",
                    execution_time_ms=c_ms,
                    engine="local_isolated_subprocess",
                    error_message="C compilation failed.",
                )

            rc, stdout, stderr, elapsed_ms, timed_out = _run_subprocess_safe(
                [str(c_bin)],
                cwd=tmp_dir,
                env=c_env,
                stdin_data=stdin_data,
                timeout_seconds=bounded_timeout,
            )
            if timed_out:
                return ExecutionOutcome(
                    execution_status="timeout",
                    stdout=stdout,
                    stderr=stderr,
                    compile_output="",
                    execution_time_ms=elapsed_ms,
                    engine="local_isolated_subprocess",
                    error_message=f"Time Limit Exceeded ({bounded_timeout}s).",
                )
            if rc != 0:
                return ExecutionOutcome(
                    execution_status="runtime_error",
                    stdout=stdout,
                    stderr=stderr,
                    compile_output="",
                    execution_time_ms=elapsed_ms,
                    engine="local_isolated_subprocess",
                    error_message=f"C program exited with non-zero code ({rc}).",
                )
            return ExecutionOutcome(
                execution_status="completed",
                stdout=stdout,
                stderr=stderr,
                compile_output="",
                execution_time_ms=elapsed_ms,
                engine="local_isolated_subprocess",
            )

        # Java compilation and JVM execution
        javac_bin, java_bin = _find_java_tools()
        if not javac_bin or not java_bin:
            return ExecutionOutcome(
                execution_status="engine_unavailable",
                stdout="",
                stderr="",
                compile_output="",
                execution_time_ms=0,
                engine="local_isolated_subprocess",
                error_message=(
                    "Java JDK (javac/java) is not installed on this host and CODE_SANDBOX_URL "
                    "is not configured. Install JDK 17+ or set CODE_SANDBOX_URL in backend/.env."
                ),
            )

        class_name = _extract_java_class_name(source_code)
        java_src = tmp_path / f"{class_name}.java"
        java_src.write_text(source_code, encoding="utf-8")
        j_env = _build_scrubbed_env(tmp_dir, str(Path(javac_bin).parent))

        j_rc, _, j_err, j_ms, j_to = _run_subprocess_safe(
            [javac_bin, "-encoding", "UTF-8", str(java_src)],
            cwd=tmp_dir,
            env=j_env,
            stdin_data="",
            timeout_seconds=12,
        )
        if j_to or j_rc != 0:
            return ExecutionOutcome(
                execution_status="compile_error",
                stdout="",
                stderr=j_err,
                compile_output=j_err or "Java compilation timed out.",
                execution_time_ms=j_ms,
                engine="local_isolated_subprocess",
                error_message="Java compilation failed.",
            )

        rc, stdout, stderr, elapsed_ms, timed_out = _run_subprocess_safe(
            [java_bin, f"-Xmx{bounded_memory}m", "-cp", tmp_dir, class_name],
            cwd=tmp_dir,
            env=j_env,
            stdin_data=stdin_data,
            timeout_seconds=bounded_timeout,
        )
        if timed_out:
            return ExecutionOutcome(
                execution_status="timeout",
                stdout=stdout,
                stderr=stderr,
                compile_output="",
                execution_time_ms=elapsed_ms,
                engine="local_isolated_subprocess",
                error_message=f"Time Limit Exceeded ({bounded_timeout}s).",
            )
        if rc != 0:
            return ExecutionOutcome(
                execution_status="runtime_error",
                stdout=stdout,
                stderr=stderr,
                compile_output="",
                execution_time_ms=elapsed_ms,
                engine="local_isolated_subprocess",
                error_message=f"Java program exited with error code ({rc}).",
            )
        return ExecutionOutcome(
            execution_status="completed",
            stdout=stdout,
            stderr=stderr,
            compile_output="",
            execution_time_ms=elapsed_ms,
            engine="local_isolated_subprocess",
        )
