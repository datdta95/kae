"""Dispatch named events synchronously inside the KAE process."""

import logging
from collections.abc import Callable

Callback = Callable[[object], None]


class EventBus:
    """Run callbacks in subscription order and log any callback failure."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger if logger is not None else logging.getLogger(__name__)
        self._subscribers: dict[str, list[Callback]] = {}

    def subscribe(self, event_name: str, callback: Callback) -> None:
        if not isinstance(event_name, str) or not event_name.strip():
            raise ValueError("event name must be a non-empty string")
        if not callable(callback):
            raise TypeError("event callback must be callable")
        subscribers = self._subscribers.setdefault(event_name, [])
        if callback not in subscribers:
            subscribers.append(callback)

    def unsubscribe(self, event_name: str, callback: Callback) -> None:
        subscribers = self._subscribers.get(event_name)
        if subscribers is not None and callback in subscribers:
            subscribers.remove(callback)
            if not subscribers:
                del self._subscribers[event_name]

    def publish(self, event_name: str, payload: object) -> None:
        # Changes to subscriptions inside callbacks apply to subsequent publishes.
        subscribers = tuple(self._subscribers.get(event_name, ()))
        self.logger.debug(
            "Publishing event %r to %d subscribers", event_name, len(subscribers)
        )
        for callback in subscribers:
            try:
                callback(payload)
            except Exception:
                self.logger.exception(
                    "Subscriber %r failed for event %r", callback, event_name
                )
