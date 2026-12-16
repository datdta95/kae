import logging

import pytest

from kae.core.events import EventBus


def test_publish_is_ordered_and_unsubscribe_is_idempotent(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bus = EventBus()
    received: list[object] = []

    def second(payload: object) -> None:
        received.append(("second", payload))

    bus.subscribe("ready", received.append)
    bus.subscribe("ready", received.append)
    bus.subscribe("ready", second)
    with caplog.at_level(logging.DEBUG):
        bus.publish("ready", "first")
    assert "Publishing event 'ready' to 2 subscribers" in caplog.text
    bus.unsubscribe("ready", second)
    bus.unsubscribe("ready", second)
    bus.publish("ready", 2)
    bus.publish("unrelated", 3)
    assert received == ["first", ("second", "first"), 2]


def test_callback_exceptions_do_not_prevent_delivery(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bus = EventBus()
    received: list[object] = []

    def bad_callback(payload: object) -> None:
        raise ValueError("callback failed")

    bus.subscribe("async-result", bad_callback)
    bus.subscribe("async-result", received.append)
    bus.publish("async-result", {"status": "ready"})
    assert received == [{"status": "ready"}]
    assert "ValueError: callback failed" in caplog.text
    assert "async-result" in caplog.text


def test_callback_mutations_apply_to_subsequent_publishes() -> None:
    bus = EventBus()
    received: list[object] = []

    def change_subscription(payload: object) -> None:
        bus.unsubscribe("ready", received.append)

    bus.subscribe("ready", change_subscription)
    bus.subscribe("ready", received.append)
    bus.publish("ready", 1)
    bus.publish("ready", 2)
    assert received == [1]
