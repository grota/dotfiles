"""Provider skeleton. Copy, rename, fill in the methods that matter.

Rules that are easy to get wrong:
  * __init__ runs at activation, before any key is guaranteed to exist: store services, read nothing.
  * is_available() must not network and must not raise — it runs on every dispatch.
  * voice_compatible opt-in: default False ships a file, not a voice bubble.
  * synthesize() must raise on failure and return the path it wrote.
  * stream() may run concurrently; keep it stateless.
"""

from __future__ import annotations

from typing import Any, Iterator, Optional

from hermes_sdk import Services
from hermes_sdk.providers import TTSProvider


class MyProvider(TTSProvider):
    streams_pcm = False          # True only if stream() yields raw int16 PCM
    stream_sample_rate = None    # required (finite, >= 1) when streams_pcm is True

    def __init__(self, services: Services) -> None:
        self._services = services

    @property
    def name(self) -> str:
        return "my-provider"     # must not equal a built-in provider name

    @property
    def voice_compatible(self) -> bool:
        return True

    def is_available(self) -> bool:
        return bool(self._key())  # no network here

    def _key(self) -> Optional[str]:
        return self._services.secrets.get("MY_API_KEY")  # per call; declared in plugin.yaml

    def _setting(self, key: str, default: Any = None) -> Any:
        return self._services.settings.get(key, default)  # plugins.entries.<id>.settings.<key>

    def list_voices(self) -> list[dict[str, Any]]:
        return []                # [{"id": ..., "display": ..., "language": ...}]

    def synthesize(self, text: str, output_path: str, *, voice: Optional[str] = None,
                   model: Optional[str] = None, speed: Optional[float] = None,
                   format: str = "mp3", **extra: Any) -> str:
        raise NotImplementedError

    def stream(self, text: str, *, voice: Optional[str] = None,
               model: Optional[str] = None, format: str = "opus",
               **extra: Any) -> Iterator[bytes]:
        raise NotImplementedError
