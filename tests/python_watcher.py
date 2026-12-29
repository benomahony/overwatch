"""Exercise the configured Python watch command with uv and a nested test file."""
import json
import tempfile
import time
from pathlib import Path

import paths
from daemons import eventually
from watching import Watching


def exercise(project: Path) -> None:
    """Save a failing test once the real watcher has started and wait for pytest."""
    table = json.loads((paths.ROOT / "watchers.json").read_text())
    python = next(w for w in table["watchers"] if w["name"] == "python" and w.get("argv"))
    del python["baseline"]
    test = project / "tests" / "test_nested.py"
    test.parent.mkdir()
    test.write_text("def test_nested(): assert True\n")
    watching = Watching(python, project)
    watching.start()
    try:
        eventually(lambda: watching.chunks, bool, seconds=60)
        time.sleep(1)
        test.write_text("def test_nested(): assert False\n")
        report = eventually(watching.latest, bool, seconds=30)
        assert report.failed, f"nested test failure missing from {report}"
        assert "test_nested" in report.text, f"unexpected failure in {report}"
    finally:
        watching.stop()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        exercise(Path(directory))
