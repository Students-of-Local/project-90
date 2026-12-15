"""Run the repository verification steps in one process with a bounded scan session."""
from __future__ import annotations

import argparse
import difflib
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

from p90.cli import main as cli
from p90.schema import repo_root
from p90.security import scan_session


def verify(out_dir: Path) -> int:
    with scan_session() as session:
        for command in (["verify"], ["certify", "conventional-commit"], ["certify", "invoice-extract"]):
            if code := cli(command):
                return code
        board = io.StringIO()
        with redirect_stdout(board):
            code = cli(["scoreboard"])
        if code:
            sys.stderr.write(board.getvalue())
            return code
        path = repo_root() / "docs" / "SCOREBOARD.md"
        saved = path.read_bytes()
        rendered = board.getvalue().encode("utf-8")
        if saved != rendered:
            diff = difflib.unified_diff(
                saved.decode("utf-8", errors="replace").splitlines(True), board.getvalue().splitlines(True),
                fromfile=str(path), tofile="generated scoreboard",
            )
            sys.stderr.writelines(diff)
            return 1
        code = cli(["build-site", "--out-dir", str(out_dir)])
        print(f"Scan session reused {session.hits} exact matches after rereading files.")
        return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    raise SystemExit(verify(parser.parse_args().out_dir))
