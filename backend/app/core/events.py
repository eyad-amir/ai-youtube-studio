"""Lightweight in-process event bus for event-driven automation workflows."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable

EventHandler = Callable[[str, dict[str, Any]], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_name: str, handler: EventHandler) -> None:
        if handler not in self._handlers[event_name]:
            self._handlers[event_name].append(handler)

    def emit(self, event_name: str, payload: dict[str, Any]) -> None:
        for handler in list(self._handlers.get(event_name, [])):
            try:
                handler(event_name, payload)
            except Exception:
                pass
        for handler in list(self._handlers.get("*", [])):
            try:
                handler(event_name, payload)
            except Exception:
                pass


event_bus = EventBus()
