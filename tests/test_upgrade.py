from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uv_pep723_upgrade as hook

VALID = """\
# /// script
# dependencies = [
#     "requests",
# ]
# ///
print("hi")
"""

MARKER = "# upgraded-by-stub\n"


def _install_stub_uv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, exit_code: int = 0) -> Path:
    """Put a fake `uv` on PATH that appends MARKER to the script and logs its argv."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "uv_calls.log"
    stub = bin_dir / "uv"
    stub.write_text(
        "#!/bin/sh\n"
        f'echo "$@" >> "{log}"\n'
        f"if [ {exit_code} -ne 0 ]; then echo 'resolution failed' >&2; exit {exit_code}; fi\n"
        # argv: add --script --upgrade <path> <packages...>
        f"printf '%s' '{MARKER}' >> \"$4\"\n",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    return log


def test_all_files_are_processed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = _install_stub_uv(tmp_path, monkeypatch)
    a = tmp_path / "a.py"
    b = tmp_path / "b.py"
    a.write_text(VALID)
    b.write_text(VALID)

    assert hook.main([str(a), str(b)]) == 1

    assert a.read_text().endswith(MARKER)
    assert b.read_text().endswith(MARKER)
    calls = log.read_text().splitlines()
    assert calls == [f"add --script --upgrade {a} requests", f"add --script --upgrade {b} requests"]


def test_block_without_script_type_is_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = _install_stub_uv(tmp_path, monkeypatch)
    f = tmp_path / "untyped.py"
    content = VALID.replace("# /// script\n", "# ///\n", 1)
    f.write_text(content)

    assert hook.main([str(f)]) == 0
    assert f.read_text() == content
    assert not log.exists()


def test_uv_failure_gives_nonzero_exit_and_continues(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = _install_stub_uv(tmp_path, monkeypatch, exit_code=1)
    a = tmp_path / "a.py"
    b = tmp_path / "b.py"
    a.write_text(VALID)
    b.write_text(VALID)

    assert hook.main([str(a), str(b)]) == 2
    assert len(log.read_text().splitlines()) == 2


def test_multiple_script_blocks_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = _install_stub_uv(tmp_path, monkeypatch)
    f = tmp_path / "double.py"
    f.write_text(VALID + "\n" + VALID)

    assert hook.main([str(f)]) == 2
    assert not log.exists()


def test_failure_takes_precedence_over_change(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _install_stub_uv(tmp_path, monkeypatch)
    good = tmp_path / "good.py"
    bad = tmp_path / "bad.py"
    good.write_text(VALID)
    bad.write_text(VALID + "\n" + VALID)

    assert hook.main([str(bad), str(good)]) == 2
    assert good.read_text().endswith(MARKER)


def test_readme_behavior_example_is_recognised() -> None:
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    example = readme.split("## Behavior", 1)[1].split("```python\n", 1)[1].split("```", 1)[0]
    block = hook.find_pep723_block(example)
    assert block is not None
    assert hook.dependency_names(block) == ["requests"]


def test_module_own_metadata_is_valid_pep723() -> None:
    source = Path(hook.__file__).read_text(encoding="utf-8")
    block = hook.find_pep723_block(source)
    assert block is not None
    assert hook.dependency_names(block) == ["packaging"]
