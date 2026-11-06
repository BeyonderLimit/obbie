"""Milestone 1 tests: hardware profiler with mocked system information."""
import json

from setup import hardware_profiler as hp
from setup.hardware_profiler import HardwareProfiler


def test_full_profile_is_valid_json():
    report = HardwareProfiler().profile(with_network=False)
    json.dumps(report)  # must not raise
    assert report["schema"] == "obbie.hardware_report"
    assert report["architecture"] in {"x86_64", "arm64", "armv7", "armv6", "unknown"}
    assert isinstance(report["cpu"], dict)
    assert isinstance(report["memory"], dict)


def test_architecture_mapping():
    for machine, expected in [
        ("x86_64", "x86_64"), ("AMD64", "x86_64"), ("aarch64", "arm64"),
        ("armv7l", "armv7"), ("riscv64", "riscv64"),
    ]:
        hp.platform.machine = lambda m=machine: m
        assert hp.detect_architecture() == expected
    hp.platform = __import__("platform")


def test_reports_distinct_total_and_available(tmp_path, monkeypatch):
    monkeypatch.setattr(
        hp, "_read_proc",
        lambda p: "MemTotal: 8000000 kB\nMemAvailable: 4() kB\nMemAvailable: 2000000 kB\nSwapTotal: 1000000 kB"
        if p == "/proc/meminfo" else None,
    )
    mem = hp.detect_memory()
    assert mem["total_mb"] == round(8_000_000 / 1024)
    assert mem["available_mb"] == round(2_000_000 / 1024)
    assert mem["available_mb"] != mem["total_mb"]


def test_missing_tools_do_not_crash(monkeypatch):
    monkeypatch.setattr(hp, "_safe_run", lambda argv, timeout=5.0: None)
    monkeypatch.setattr(hp, "_read_proc", lambda p: None)
    report = HardwareProfiler().profile(with_network=False)
    assert report["audio"]["input"] == "unknown"
    assert report["gpu"]["present"] == "unknown"
    assert report["distro"] if "distro" in report else True


def test_audio_status_values():
    statuses = {"present", "absent", "unknown", None}
    for value in (hp.detect_audio()["input"], hp.detect_audio()["output"]):
        assert value in statuses


def test_os_detection_reads_os_release(monkeypatch):
    os_release = 'ID=debian\nVERSION_ID="12"\nPRETTY_NAME="Debian GNU/Linux 12"\n'
    monkeypatch.setattr(hp, "_read_proc", lambda p: os_release if "os-release" in p else None)
    info = hp.detect_os()
    assert info["distro"] == "debian"
    assert info["distro_version"] == "12"
