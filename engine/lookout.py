"""How the daemon's clients wait for a result: told of each as it is published, and sharing the searches for changed
files and settings, however many of them wait.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from client import ConfigurationError

# How often the daemon looks for changed files and settings while clients wait, in case a watch command missed an edit.
# Each search reads the version of every file, which takes 70ms in a project of a few thousand. A hook's request
# searches for itself, so no completion rests on this.
LOOK_SECONDS = 2.0


@dataclass
class News:
    """A count of what has been announced, which a thread can wait to see move on. It holds a lock of its own and takes
    no other, so a watcher can announce its report while whoever waits is reading the watchers."""

    count: int = 0
    moved: threading.Condition = field(default_factory=threading.Condition)

    def announce(self) -> None:
        """Wakes every thread waiting, once what it waits for is there to be read."""
        with self.moved:
            before = self.count
            assert before >= 0, f"{before} announcements were counted; count up from 0"
            self.count = before + 1
            self.moved.notify_all()
        assert self.count > before, f"an announcement left the count at {self.count}, after {before}"

    def wait(self, heard: int, seconds: float) -> None:
        """Waits until there has been an announcement past heard, the count read before looking for what it tells of,
        or seconds have passed."""
        assert 0 <= heard <= self.count, f"waiting past announcement {heard} of {self.count}; pass a count read earlier"
        with self.moved:
            is_told = self.moved.wait_for(lambda: self.count > heard, max(seconds, 0.0))
        assert not is_told or self.count > heard, f"woken at announcement {self.count}, not past {heard}"


class Lookout:
    """The searches of one project for changed files and settings, which search makes, raising ConfigurationError when
    it cannot read them; pace, how many seconds of clock's to leave between those made for waiting clients; and the news
    those clients hear."""

    def __init__(self, search: Callable[[], None], pace: float, clock: Callable[[], float]) -> None:
        assert pace > 0, f"searches {pace}s apart would never pause; give a positive time"
        assert callable(search) and callable(clock), f"the lookout was given search {search!r} and clock {clock!r}; pass functions"
        self.search, self.pace, self.clock = search, pace, clock
        self.news = News()
        # Why the latest search could not read the project's watchers, None when it could, and when it was made.
        self.unreadable: str | None = None
        self.searched = clock()
        self.lock = threading.Lock()

    def look(self) -> str | None:
        """Searches now, telling the clients waiting when whether the watchers can be read has changed; why they
        cannot be, or None."""
        unreadable = None
        try:
            self.search()
        except ConfigurationError as error:
            unreadable = f"{error}"
        assert unreadable != "", f"the search failed with the reason {unreadable!r}; say what to change in the ConfigurationError"
        with self.lock:
            self.searched = self.clock()
            before, self.unreadable = self.unreadable, unreadable
        if before != unreadable:
            self.news.announce()
        assert self.searched <= self.clock(), f"the latest search is dated {self.searched}, in the future"
        return unreadable

    def look_when_due(self) -> str | None:
        """Searches when no one has for as long as the pace, so the clients waiting share each search; why the latest
        search could not read the watchers, or None."""
        with self.lock:
            now = self.clock()
            waited = now - self.searched
            assert waited >= 0, f"the latest search was {-waited}s in the future; read the same clock"
            is_due = waited >= self.pace
            if is_due:
                # Claimed before it is made, so no other client makes it too.
                self.searched = now
        unreadable = self.look() if is_due else self.unreadable
        assert unreadable != "", f"the watchers cannot be read, for the reason {unreadable!r}; look keeps the search's"
        return unreadable

    def wait_until(self, is_there: Callable[[], bool], seconds: float, still_waiting: Callable[[], None]) -> str | None:
        """Waits, at most seconds, until is_there, asked again after each announcement, or until the watchers cannot be
        read, and says why they cannot; None while they can. It searches once at the start, and calls still_waiting
        each time it wakes."""
        assert seconds > 0, f"waiting {seconds}s is no wait; give a positive time"
        deadline = self.clock() + seconds
        unreadable = self.look()
        # Read before is_there is asked, so what is announced in between ends the next wait at once.
        heard = self.news.count
        while unreadable is None and not is_there() and (now := self.clock()) < deadline:
            self.news.wait(heard, min(deadline, self.searched + self.pace) - now)
            still_waiting()
            unreadable = self.look_when_due()
            heard = self.news.count
        assert unreadable != "", f"the wait ended with the reason {unreadable!r}; pass on what look gave"
        return unreadable
