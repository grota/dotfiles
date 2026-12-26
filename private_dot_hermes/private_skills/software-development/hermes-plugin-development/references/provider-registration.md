# Which hook registers which backend

Checked on Hermes v1.1.1. Import the class from `hermes_sdk.providers` in a new plugin; the native
column is for existing `register(ctx)` plugins and is derived from `_SCOPED_PROVIDER_REGISTRARS` in
`hermes_cli/plugins_registrars.py` — read that table when a row looks wrong.

| Class (`hermes_sdk.providers`)                             | Native `ctx` hook                        | Selected by                                                  | Notes                                                                                                  |
| ---------------------------------------------------------- | ---------------------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------ |
| `TTSProvider`                                              | `register_tts_provider`                  | `tts.provider`                                               | dispatched only when the value is neither a built-in nor a `tts.providers.<name>: type: command` entry |
| `TranscriptionProvider`                                    | `register_transcription_provider`        | `stt.provider`                                               | same precedence rules as TTS                                                                           |
| `BrowserProvider`                                          | `register_browser_provider`              | `browser.cloud_provider`                                     | consulted by `browser.session_cloud.get_cloud_provider`                                                |
| `ImageGenProvider`                                         | `register_image_gen_provider`            | `image_gen.provider`                                         |                                                                                                        |
| `VideoGenProvider`                                         | `register_video_gen_provider`            | `video_gen.provider`                                         |                                                                                                        |
| `WebSearchProvider`                                        | `register_web_search_provider`           | `web.search_backend` / `web.extract_backend` / `web.backend` |                                                                                                        |
| `DelegationProvider`                                       | `register_delegation_provider`           | `delegation.backend`                                         | may add per-task schema parameters; core keeps the subagent lifecycle                                  |
| `SecretSource`                                             | `register_secret_source`                 | `secrets.<name>.enabled`                                     | runs inside `load_hermes_dotenv()`; plugin sources are re-pulled after discovery                       |
| `TerminalEnvironmentProvider` (from `hermes_sdk.terminal`) | `register_terminal_environment_provider` | `terminal.backend`                                           | built-in backends (local, docker, modal, daytona, vercel_sandbox, ssh) are rejected                    |

SDK registration: `plugin.speech(factory)` for the first two when they need secrets or settings,
otherwise `plugin.provider(instance_or_factory)`. Memory providers use `plugin.memory(factory)`.

## Dispatch rules that decide whether a plugin is ever called

1. **Built-in names win.** The registry refuses a colliding plugin name with a warning; the
   plugin still _loads_, which is why "enabled but ignored" has no error to grep for.
2. **Config wins over install.** A `tts.providers.<name>: type: command` entry with the same
   name takes precedence over a plugin — config is more local than an install.
3. **Exact registered name only.** The configured value is lowercased and stripped before
   lookup; anything unmatched falls through to the built-in default (for TTS, Edge), which
   hides the mistake.

## Three plugin shapes seen in the wild

- **SDK plugin** (new code): `plugin = Plugin()` in `__init__.py`. `kind: standalone`.
- **Context hook plugin** (native, still loaded): `def register(ctx)` in `__init__.py`, provider
  instance registered there. `kind: standalone`. It wins if the package also exports `plugin`.
- **Model-provider plugin**: declared `kind: model-provider`; discovery treats it as its own
  category. SDK: `plugin.model_provider(factory)`. Native: a `ProviderProfile` registered at module
  import, and the kind can be auto-detected from the `__init__.py` source when omitted.

## Minimal check that a provider is reachable

`scripts/verify_registration.py <name> [--registry …]` does this. By hand:

```python
from hermes_cli.plugins import _ensure_plugins_discovered
_ensure_plugins_discovered()
from agent.tts_registry import get_provider
p = get_provider("<name>")
assert p is not None, "not registered"
print(p.name, p.is_available(), p.streams_pcm, getattr(p, "stream_sample_rate", None), p.voice_compatible)
```

Run it from `~/.hermes/hermes-agent` with the active venv's python. System `python3` lacks Hermes'
dependencies (`No module named 'ruamel'`). The active venv is recorded in
`~/.hermes/installs/<id>/facts.json` under `packages.venv.environment`; its path changes when
Hermes rebuilds dependencies, so look it up instead of hard-coding it.

To try a plugin without touching the live profile, point `HERMES_HOME` at a temporary directory that
holds `plugins/<name>/` and a `config.yaml` with `plugins.enabled: [<name>]`.
