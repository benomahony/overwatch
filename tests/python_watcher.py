"""Exercise the configured Python watch command with uv and a nested test file."""
import json
import tempfile
from pathlib import Path

import paths
from daemons import eventually
from watching import Watching


# What pytest-watcher prints once it watches the files; whatever comes before it, such as uv installing it, does not
# say so. Python holds the line back from a pipe unless told not to buffer.
WATCHING = "Waiting for file changes"
# Runs the command after its first argument, which names a file to copy the output to.
COPIED = ["sh", "-c", 'log=$1; shift; "$@" 2>&1 | tee "$log"', "sh"]


def exercise(project: Path, log: Path) -> None:
    """Save a failing test once, when the real watcher says it watches, and wait for pytest."""
    table = json.loads((paths.ROOT / "watchers.json").read_text())
    python = next(w for w in table["watchers"] if w["name"] == "python" and w.get("argv"))
    del python["baseline"]
    python["argv"] = [*COPIED, str(log), *python["argv"]]
    python["env"] = {"PYTHONUNBUFFERED": "1"}
    log.touch()
    test = project / "tests" / "test_nested.py"
    test.parent.mkdir()
    test.write_text("def test_nested(): assert True\n")
    watching = Watching(python, project)
    watching.start()
    try:
        eventually(log.read_text, lambda output: WATCHING in output, seconds=60)
        test.write_text("def test_nested(): assert False\n")
        report = eventually(watching.latest, bool, seconds=30)
        assert report.failed, f"nested test failure missing from {report}"
        assert "test_nested" in report.text, f"unexpected failure in {report}"
    finally:
        watching.stop()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as logs:
        exercise(Path(directory), Path(logs) / "output")
