import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from handlers.files import FileSearchHandler, _normalize_pattern, _normalize_path


def test_normalize_pattern():
    assert _normalize_pattern(".mp3") == "*.mp3"
    assert _normalize_pattern("mp3") == "*.mp3"
    assert _normalize_pattern("*.mp3") == "*.mp3"
    assert _normalize_pattern("report.txt") == "*report.txt"


def test_normalize_path_strips_directory_word(tmp_path):
    p = _normalize_path(str(tmp_path) + " directory")
    assert p == tmp_path


def test_file_search_finds_matches(tmp_path):
    (tmp_path / "a.mp3").write_text("x")
    (tmp_path / "b.txt").write_text("x")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.mp3").write_text("x")

    result = asyncio.run(FileSearchHandler().execute({"pattern": ".mp3", "path": str(tmp_path)}, {}))
    assert result["success"] is True
    assert len(result["data"]["matches"]) == 2
    assert result["data"]["truncated"] is False


def test_file_search_no_matches(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    result = asyncio.run(FileSearchHandler().execute({"pattern": "mp3", "path": str(tmp_path)}, {}))
    assert result["success"] is True
    assert result["data"]["matches"] == []


def test_file_search_missing_path():
    result = asyncio.run(FileSearchHandler().execute({"pattern": "mp3", "path": "/nope/does-not-exist"}, {}))
    assert result["success"] is False


def test_file_search_requires_pattern():
    result = asyncio.run(FileSearchHandler().execute({}, {}))
    assert result["success"] is False
