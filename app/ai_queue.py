"""Bound outbound generations across the web and study threads in one process."""
from collections import Counter, deque
from contextlib import contextmanager
from contextvars import ContextVar
from itertools import count
from threading import Condition

from . import config

chat_ticket = ContextVar('chat_ticket', default=None)


class Busy(Exception):
    """No queue space or waiting time left."""


class GenerationQueue:
    def __init__(self, total, limits, max_waiters, timeout):
        self.total = total
        self.limits = limits
        self.max_waiters = max_waiters
        self.timeout = timeout
        self.active = Counter()
        self.lines = {name: deque() for name in limits}
        self.tickets = Counter()
        self.order = count()
        self.changed = Condition()

    def queued(self, ticket):
        with self.changed:
            return ticket is not None and ticket in self.tickets

    def _next(self):
        # Only eligible heads compete for global capacity. A saturated provider
        # never reserves a global slot or blocks the other provider's queue.
        if self.active.total() >= self.total:
            return None
        return min((line[0] for name, line in self.lines.items()
                    if line and self.active[name] < self.limits[name]), default=None)

    @contextmanager
    def slot(self, provider):
        ticket = chat_ticket.get()
        with self.changed:
            line = self.lines[provider]
            number = next(self.order)
            line.append(number)
            self.tickets[ticket] += 1
            try:
                if number != self._next() and len(line) > self.max_waiters:
                    raise Busy
                if not self.changed.wait_for(lambda: number == self._next(), self.timeout):
                    raise Busy
                self.active[provider] += 1
            finally:
                line.remove(number)
                self.tickets[ticket] -= 1
                if not self.tickets[ticket]:
                    del self.tickets[ticket]
                self.changed.notify_all()
        try:
            yield
        finally:
            with self.changed:
                self.active[provider] -= 1
                self.changed.notify_all()


generations = GenerationQueue(config.AI_GLOBAL_CONCURRENCY, config.AI_CONCURRENCY,
                              config.AI_QUEUE_LIMIT, config.AI_QUEUE_TIMEOUT)
