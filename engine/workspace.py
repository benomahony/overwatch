"""The git repository a check runs in: the files it tracks, the commit checked out and how HEAD reached it, and a
fingerprint that changes whenever a file does.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import subprocess

from client import repository_root
from discovery import GIT_TIMEOUT, ConfigurationError


# The size, in bytes, of a workspace fingerprint's digest.
FINGERPRINT_BYTES = 20


# How many of the files that changed during a check its message names.
CHANGED_LIMIT = 5


class WorkspaceChanged(Exception):
    """The workspace did not stay stable long enough to verify a guarded action."""


def workspace_files(cwd: Path) -> list[Path]:
    """Every tracked file and non-ignored input outside generated Python caches in cwd, a repository repository_of found, each once, although git lists a file that
    a merge left in conflict once for each stage of the index; or ConfigurationError saying why git could not list
    them."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "-co", "--exclude-standard", "-z",
             "--exclude=.testmondata", "--exclude=.testmondata-wal", "--exclude=.testmondata-shm",
             "--exclude=.testmondata-journal", "--exclude=__pycache__/"],
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=GIT_TIMEOUT,
            check=True,
        )
        paths = list(dict.fromkeys(cwd / os.fsdecode(part) for part in result.stdout.split(b"\0") if part))
    except (OSError, subprocess.SubprocessError) as error:
        raise ConfigurationError(f"git could not list the files of {cwd}: {error}; check that git is installed and can read the repository") from error
    assert all(path.is_relative_to(cwd) for path in paths), f"listed {[path for path in paths if not path.is_relative_to(cwd)]} outside {cwd}; list only the workspace"
    assert len(set(paths)) == len(paths), f"listed {len(paths) - len(set(paths))} files of {cwd} twice; list each once"
    return paths


def commit_of(cwd: Path) -> str | None:
    """The checked-out commit, including linked worktrees; None before the first commit."""
    try:
        result = subprocess.run(['git', 'rev-parse', '--verify', 'HEAD'], cwd=cwd,
                                capture_output=True, text=True, timeout=GIT_TIMEOUT, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    head = result.stdout.strip()
    if re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', head) is None:
        return None
    assert head == head.strip(), f'Commit {head!r} keeps whitespace'
    assert len(head) in (40, 64), f'Commit {head!r} is neither a SHA-1 nor SHA-256 object ID'
    return head


# The reflog message of a move that records the workspace without changing it: a commit, or an amended one.
RECORDING = re.compile(r'commit(?: \(amend\))?: ')


def head_moves(cwd: Path) -> list[tuple[str, str, str]]:
    """Each move of HEAD git's reflog shows, latest first: the commit it left, the one it reached and what moved it.
    Empty when the reflog cannot be read, as when it is off."""
    try:
        result = subprocess.run(['git', 'rev-parse', '--git-path', 'logs/HEAD'], cwd=cwd,
                                capture_output=True, text=True, timeout=GIT_TIMEOUT, check=True)
        lines = (cwd / result.stdout.strip()).read_text(errors='replace').splitlines()
    except (OSError, subprocess.SubprocessError):
        return []
    moves: list[tuple[str, str, str]] = []
    for line in reversed(lines):
        moved, _, message = line.partition('\t')
        commits = moved.split(' ')
        if len(commits) < 2:
            break
        moves.append((commits[0], commits[1], message))
    assert len(moves) <= len(lines), f'{len(lines)} reflog lines gave {len(moves)} moves; read one from each'
    assert all(before and after for before, after, _ in moves), f'the reflog of {cwd} gave a move with no commit at one end'
    return moves


def is_committed(cwd: Path, old: str, new: str) -> bool:
    """Whether HEAD went from old to new by commits alone, as git's reflog shows: a commit records the workspace
    without changing it, so it brings in no failure the agent did not make. False when the reflog cannot show every
    step, as when it is off, or when a pull, checkout or reset came between."""
    assert old != new, f'is_committed was asked about {old}..{new}; pass two different commits'
    at, is_reached = new, False
    for before, after, message in head_moves(cwd):
        if after != at or RECORDING.match(message) is None:
            break
        at = before
        is_reached = at == old
        if is_reached:
            break
    assert not is_reached or at == old, f'is_committed reached {at}, not {old}; follow the reflog back to the old HEAD'
    return is_reached


# The reflog message of a move that made a commit here, by any command that writes one.
MAKING = re.compile(r'(?:commit(?: \([\w-]+\))?|cherry-pick|revert): ')


def commits_made(cwd: Path, old: str, new: str) -> tuple[str, ...]:
    """The authorship of each commit made here while HEAD went from old to new, as git's reflog shows, so one that was
    then rebased in the same step counts and one a pull brought in does not."""
    assert old != new, f'commits_made was asked about {old}..{new}; pass two different commits'
    made: list[str] = []
    for before, after, message in head_moves(cwd):
        if after == old:
            break
        if MAKING.match(message) is not None:
            made.append(after)
        if before == old:
            break
    written = tuple(who for who in (authorship(cwd, commit) for commit in made) if who is not None)
    assert len(written) <= len(made), f'{len(made)} commits gave {len(written)} authorships'
    return written


def authorship(cwd: Path, commit: str) -> str | None:
    """When commit was written and by whom, which a rebase or an amendment keeps though the commit's name changes;
    None when this repository does not have it."""
    assert re.fullmatch(r'[0-9a-f]{7,64}', commit), f'{commit!r} is not the name of a commit'
    try:
        result = subprocess.run(['git', 'show', '--no-patch', '--format=%at %ae', f'{commit}^{{commit}}'], cwd=cwd,
                                capture_output=True, text=True, timeout=GIT_TIMEOUT, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    written = result.stdout.strip()
    assert '\n' not in written, f'{commit} gave the authorship {written!r}, more than one line'
    return written or None


def file_versions(cwd: Path) -> dict[str, str]:
    """The size and modification time of each of workspace_files(cwd), by its path in cwd, or the content of
    .overwatch.json. A file that goes missing while it is read is given as missing, which is itself a change the next
    reading sees."""
    versions: dict[str, str] = {}
    for path in workspace_files(cwd):
        name = os.path.relpath(path, cwd)
        try:
            if path.name == ".overwatch.json":
                versions[name] = f"content {path.read_bytes().hex()}"
                continue
            stat = path.stat()
        except OSError:
            versions[name] = "missing"
        else:
            versions[name] = f"{stat.st_size}:{stat.st_mtime_ns}"
    assert all(not os.path.isabs(name) for name in versions), f"files of {cwd} are named by absolute paths; name each within it"
    assert all(versions.values()), f"a file of {cwd} has no version; give missing for one that is gone"
    return versions


def fingerprint(cwd: Path) -> str:
    """A digest of file_versions(cwd), which changes whenever a file does."""
    digest = hashlib.blake2b(digest_size=FINGERPRINT_BYTES)
    for name, version in sorted(file_versions(cwd).items()):
        digest.update(os.fsencode(f"{name}\0{version}\0"))
    value = digest.hexdigest()
    assert len(value) == FINGERPRINT_BYTES * 2, f"fingerprint {value} is not {FINGERPRINT_BYTES} bytes; keep digest_size=FINGERPRINT_BYTES"
    assert all(character in "0123456789abcdef" for character in value), f"fingerprint {value} is not hexadecimal; use hexdigest"
    return value


def overtaken(cwd: Path, before: dict[str, str]) -> WorkspaceChanged:
    """The problem to raise once every attempt to check cwd was overtaken by a change: it names the files that differ
    from before, their versions when the last attempt started, since a check that writes one of them never settles."""
    after = file_versions(cwd)
    changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
    more = f" and {len(changed) - CHANGED_LIMIT} more" if len(changed) > CHANGED_LIMIT else ""
    names = f" Changed during the last: {', '.join(changed[:CHANGED_LIMIT])}{more}. If a check writes these itself, add them to .gitignore." if changed else ""
    problem = WorkspaceChanged(f"Workspace {cwd} changed during three checks. Retry after edits stop.{names}")
    assert all(name in str(problem) for name in changed[:CHANGED_LIMIT]), f"{problem} does not name {changed[:CHANGED_LIMIT]}"
    assert bool(names) == bool(changed), f"{len(changed)} changed files gave {names!r}"
    return problem


def repository_of(cwd: Path) -> Path | None:
    """The root of the git repository holding cwd; None outside one."""
    found = repository_root(cwd)
    if found is None:
        return None
    root = Path(found)
    assert root.is_absolute(), f"repository root {root} is relative; resolve it"
    assert cwd.resolve().is_relative_to(root), f"repository root {root} does not hold {cwd}; ask git from cwd"
    return root
