"""Hardware profiler (Milestone 1).

Inspects the host and produces a machine-readable JSON hardware report.
Detection is best-effort: missing optional tools (`lscpu`, `aplay`, …) or
unreadable /proc files degrade values to "unknown" instead of raising.
Hardware detection must stay separate from feature recommendations.

Python API:
    report = HardwareProfiler().profile()

CLI:
    python -m setup.hardware_profiler              # print report
    python -m setup.hardware_profiler --json out   # export JSON
"""
from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

UNKNOWN = "unknown"

REQUIRED_EXECUTABLES = ("python3",)
OPTIONAL_EXECUTABLES = (
    "lscpu",
    "lspci",
    "lsusb",
    "aplay",
    "arecord",
    "pactl",
    "llama-cli",
    "whisper-cli",
    "whisper-cpp",
    "piper",
)


def _read_proc(path: str) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None


def _safe_run(argv: list[str], timeout: float = 5.0) -> str | None:
    """Run an optional helper tool; return stripped stdout or None."""
    if shutil.which(argv[0]) is None:
        return None
    try:
        proc = subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def detect_os() -> dict[str, Any]:
    info: dict[str, Any] = {
        "system": platform.system() or UNKNOWN,
        "release": platform.release() or UNKNOWN,
        "distro": UNKNOWN,
        "distro_version": UNKNOWN,
    }
    # /etc/os-release (Debian, Ubuntu, Fedora, ...)
    os_release = _read_proc("../etc/os-release") or _read_proc("/etc/os-release")
    if os_release:
        fields: dict[str, str] = {}
        for line in os_release.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                fields[k.strip()] = v.strip().strip('"')
        info["distro"] = fields.get("ID", UNKNOWN)
        info["distro_version"] = fields.get("VERSION_ID", UNKNOWN)
        info["pretty_name"] = fields.get("PRETTY_NAME", UNKNOWN)
    return info


def detect_architecture() -> str:
    machine = platform.machine().lower()
    mapping = {
        "x86_64": "x86_64",
        "amd64": "x86_64",
        "aarch64": "arm64",
        "arm64": "arm64",
        "armv7l": "armv7",
        "armv6l": "armv6",
    }
    return mapping.get(machine, machine or UNKNOWN)


def detect_cpu() -> dict[str, Any]:
    cpu: dict[str, Any] = {
        "model": UNKNOWN,
        "cores": UNKNOWN,
        "threads": UNKNOWN,
        "instruction_sets": [],
        "mhz_max": UNKNOWN,
    }
    raw = _read_proc("/proc/cpuinfo")
    if raw:
        models = []
        flags: set[str] = set()
        mhz_values = []
        for block in raw.split("\n\n"):
            if not block.strip():
                continue
            fields = {
                key.strip(): value.strip()
                for key, _, value in (line.partition(":") for line in block.splitlines())
                if _
            }
            if not models and "model name" in fields:
                models.append(fields["model name"])
            if "flags" in fields:
                flags.update(fields["flags"].split())
            if "cpu MHz" in fields:
                try:
                    mhz_values.append(float(fields["cpu MHz"]))
                except ValueError:
                    pass
        if models:
            cpu["model"] = models[0]
        cpu["instruction_sets"] = sorted(flags)
        if mhz_values:
            cpu["mhz_max"] = max(mhz_values)
    lscpu = _safe_run(["lscpu"])
    if lscpu:
        def lscpu_val(pattern: str) -> Any:
            m = re.search(pattern, lscpu)
            if m:
                return m.group(1).strip()
            return None

        model = lscpu_val(r"Model name:\s+(.+)")
        if model:
            cpu["model"] = model
        for key, pat in (
            ("cores_per_socket", r"Core\(s\) per socket:\s+(\d+)"),
            ("sockets", r"Socket\(s\):\s+(\d+)"),
            ("threads_per_core", r"Thread\(s\) per core:\s+(\d+)"),
        ):
            val = lscpu_val(pat)
            if val:
                cpu[key] = int(val)
        if isinstance(cpu.get("cores_per_socket"), int) and isinstance(cpu.get("sockets"), int):
            cpu["cores"] = cpu["cores_per_socket"] * cpu["sockets"]
    nproc = _safe_run(["nproc"])
    if nproc and nproc.isdigit():
        cpu["threads_total"] = int(nproc)
    return cpu


def detect_memory() -> dict[str, Any]:
    """Report total and available RAM in MB — these are different numbers."""
    mem: dict[str, Any] = {
        "total_mb": UNKNOWN,
        "available_mb": UNKNOWN,
        "swap_total_mb": UNKNOWN,
        "swap_free_mb": UNKNOWN,
    }
    raw = _read_proc("/proc/meminfo")
    if raw:
        values: dict[str, float] = {}
        for line in raw.splitlines():
            key, _, rest = line.partition(":")
            try:
                values[key.strip()] = float(rest.strip().split()[0]) / 1024.0
            except (ValueError, IndexError):
                continue
        if "MemTotal" in values:
            mem["total_mb"] = round(values["MemTotal"])
        if "MemAvailable" in values:
            mem["available_mb"] = round(values["MemAvailable"])
        if "SwapTotal" in values:
            mem["swap_total_mb"] = round(values["SwapTotal"])
        if "SwapFree" in values:
            mem["swap_free_mb"] = round(values["SwapFree"])
    return mem


def detect_storage() -> dict[str, Any]:
    """Report disk capacity and free space for the project filesystem."""
    storage: dict[str, Any] = {"path": UNKNOWN, "total_gb": UNKNOWN, "free_gb": UNKNOWN}
    for path in ("/", "/home", str(Path.cwd())):
        try:
            usage = shutil.disk_usage(path)
            storage["path"] = path
            storage["total_gb"] = round(usage.total / 1024**3, 1)
            storage["free_gb"] = round(usage.free / 1024**3, 1)
            fs = _safe_run(["df", "--output=fstype", path])
            if fs:
                lines = [l for l in fs.splitlines() if l.strip()]
                if len(lines) >= 2:
                    storage["filesystem"] = lines[1].strip().split()[0]
            break
        except (OSError, ValueError):
            continue
    return storage


def detect_gpu() -> dict[str, Any]:
    """GPU detection is optional; absence of tooling means 'unknown'."""
    gpu: dict[str, Any] = {"present": UNKNOWN, "model": UNKNOWN, "acceleration": "none"}
    lspci = _safe_run(["lspci"])
    if lspci:
        gpu_lines = [
            line for line in lspci.splitlines()
            if re.search(r"VGA compatible controller|3D controller|Display", line)
        ]
        if gpu_lines:
            gpu["present"] = True
            gpu["model"] = gpu_lines[0].split(":", 2)[-1].strip()
        else:
            gpu["present"] = False
    return gpu


def detect_audio() -> dict[str, Any]:
    audio: dict[str, Any] = {
        "input": UNKNOWN,   # present | absent | unknown
        "output": UNKNOWN,
        "devices": [],
    }
    arecord = _safe_run(["arecord", "-l"])
    aplay = _safe_run(["aplay", "-l"])
    audio["input"] = "present" if arecord else ("absent" if arecord is not None else UNKNOWN)
    audio["output"] = "present" if aplay else ("absent" if aplay is not None else UNKNOWN)
    pactl = _safe_run(["pactl", "list", "short", "sources"])
    if pactl:
        audio["devices"] = [line.split("\t")[-1] for line in pactl.splitlines()[:5]]
    return audio


def detect_python() -> dict[str, Any]:
    return {
        "version": platform.python_version(),
        "implementation": platform.python_implementation(),
        "executable": sys.executable,
        "compatible": sys.version_info >= (3, 11),
    }


def detect_executables() -> dict[str, Any]:
    required = {name: shutil.which(name) is not None for name in REQUIRED_EXECUTABLES}
    optional = {name: shutil.which(name) for name in OPTIONAL_EXECUTABLES}
    return {
        "required": required,
        "optional_present": sorted(k for k, v in optional.items() if v),
        "optional_missing": sorted(k for k, v in optional.items() if not v),
    }


def detect_network(timeout: float = 3.0) -> str:
    """Network connectivity probe; returns present | absent | unknown."""
    import socket

    host, port = "1.1.1.1", 53  # DNS probe avoids needing HTTP
    try:
        socket.setdefaulttimeout(timeout)
        with socket.create_connection((host, port), timeout=timeout):
            return "present"
    except OSError:
        # Presence of a default route is a weaker, offline-friendly signal
        routes = _read_proc("/proc/net/route")
        if routes and any(line.split()[1] != "00000000" for line in routes.splitlines()[1:]):
            return "limited"
        return "absent"


class HardwareProfiler:
    """Produce the hardware capability report."""

    def profile(self, with_network: bool = True) -> dict[str, Any]:
        report: dict[str, Any] = {
            "schema": "obbie.hardware_report",
            "version": 1,
            "os": detect_os(),
            "architecture": detect_architecture(),
            "cpu": detect_cpu(),
            "memory": detect_memory(),
            "storage": detect_storage(),
            "gpu": detect_gpu(),
            "audio": detect_audio(),
            "python": detect_python(),
            "executables": detect_executables(),
            "network": detect_network() if with_network else UNKNOWN,
        }
        return report


def main() -> int:
    args = sys.argv[1:]
    export_path = None
    if "--json" in args:
        i = args.index("--json")
        export_path = args[i + 1] if i + 1 < len(args) else "hardware_report.json"
    report = HardwareProfiler().profile()
    text = json.dumps(report, indent=2, sort_keys=True)
    if export_path:
        Path(export_path).write_text(text + "\n", encoding="utf-8")
        print(f"hardware report written to {export_path}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
