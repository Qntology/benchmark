"""Python↔Rust bridge: JSON Lines subprocess protocol + routing matrix."""

from .process import BridgeClosed, BridgeError, BridgeTimeout, JsonLineProcess
from .premium_discount import DEFAULT_BINARY, PremiumDiscountBridge
from .logis_center import LogisCenterBridge
from .louis_vision import LouisVisionBridge
from .routing import ROUTING_PATH, load_routing, suite_routes
from .specs import load_adapter_spec, validate_adapter_spec

__all__ = [
    "BridgeError",
    "BridgeTimeout",
    "BridgeClosed",
    "JsonLineProcess",
    "PremiumDiscountBridge",
    "LogisCenterBridge",
    "LouisVisionBridge",
    "DEFAULT_BINARY",
    "ROUTING_PATH",
    "load_routing",
    "suite_routes",
    "load_adapter_spec",
    "validate_adapter_spec",
]
