"""Plugin entry point: export one module-level ``plugin`` (Hermes Python SDK).

Do not also define ``register(ctx)``: it takes precedence and the SDK object is ignored.
"""

from __future__ import annotations

from hermes_sdk import Plugin

from .provider import MyProvider

plugin = Plugin()
plugin.speech(MyProvider)   # Hermes calls MyProvider(services) at activation; TTS and STT only
# Backends that need no secrets or settings, and every other family: plugin.provider(instance)
