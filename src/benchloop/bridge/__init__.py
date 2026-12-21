"""Python↔Rust bridge: JSON Lines subprocess protocol + routing matrix."""

from .process import BridgeClosed, BridgeError, BridgeTimeout, JsonLineProcess
from .premium_discount import DEFAULT_BINARY, PremiumDiscountBridge
from .routing import ROUTING_PATH, load_routing, suite_routes

__all__ = [
    "BridgeError",
    "BridgeTimeout",
    "BridgeClosed",
    "JsonLineProcess",
    "PremiumDiscountBridge",
    "DEFAULT_BINARY",
    "ROUTING_PATH",
    "load_routing",
    "suite_routes",
]
