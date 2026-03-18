"""Black-box shell tests for agent-style CLI invocation."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from docx import Document

FIXTURES = Path(__file__).parent / "fixtures"


def _run_cli(args: list[str], *, sessions_root: Path, cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path.cwd() / "src")
    env["DOCCTL_SESSIONS_ROOT"] = str(sessions_root)
    return subprocess.run(
        [sys.executable, "-m", "docctl.cli", *args],
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_agent_shell_happy_path(tmp_path: Path):
    src = tmp_path / "input.docx"
    out = tmp_path / "output.docx"
    sessions_root = tmp_path / "sessions"
    shutil.copy(FIXTURES / "simple_table.docx", src)

    result = _run_cli(["open", str(src)], sessions_root=sessions_root, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    opened = json.loads(result.stdout)
    session_id = opened["data"]["session_id"]

    result = _run_cli(["outline", session_id], sessions_root=sessions_root, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    outline = json.loads(result.stdout)
    blocks = outline["data"]["blocks"]
    para = next(block for block in blocks if block["type"] == "paragraph")
    table = next(block for block in blocks if block["type"] == "table")
    rev = outline["data"]["rev"]

    result = _run_cli(
        [
            "replace-paragraph",
            session_id,
            "--target",
            para["node_id"],
            "--rev",
            str(rev),
            "--text",
            "Agent-updated paragraph",
        ],
        sessions_root=sessions_root,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    replace_data = json.loads(result.stdout)
    rev = replace_data["rev"]

    result = _run_cli(
        [
            "table-set-cell",
            session_id,
            "--table",
            table["node_id"],
            "--rev",
            str(rev),
            "--row",
            "1",
            "--col",
            "1",
            "--text",
            "321",
        ],
        sessions_root=sessions_root,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr

    result = _run_cli(["save-as", session_id, str(out)], sessions_root=sessions_root, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert out.exists()

    doc = Document(str(out))
    assert doc.paragraphs[0].text == "Agent-updated paragraph"
    assert doc.tables[0].cell(1, 1).text == "321"


def test_agent_shell_error_is_json(tmp_path: Path):
    src = tmp_path / "input.docx"
    sessions_root = tmp_path / "sessions"
    shutil.copy(FIXTURES / "simple_paragraphs.docx", src)

    result = _run_cli(["open", str(src)], sessions_root=sessions_root, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    opened = json.loads(result.stdout)
    session_id = opened["data"]["session_id"]

    result = _run_cli(["outline", session_id], sessions_root=sessions_root, cwd=tmp_path)
    outline = json.loads(result.stdout)
    node_id = outline["data"]["blocks"][0]["node_id"]

    result = _run_cli(
        [
            "format-paragraph",
            session_id,
            "--target",
            node_id,
            "--rev",
            "0",
            "--alignment",
            "diagonal",
        ],
        sessions_root=sessions_root,
        cwd=tmp_path,
    )
    assert result.returncode == 1
    err = json.loads(result.stderr)
    assert err["ok"] is False
    assert err["error"] == "invalid_alignment"
