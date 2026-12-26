---
name: hermes-plugin-development
description: "Write, enable and debug Hermes provider plugins."
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [plugins, providers, tts, stt, browsers, delegation, hermes]
---

# Hermes native plugins and provider backends

Hermes ships a plugin system whose main use is registering a _backend_ for an existing tool
(TTS, STT, browser, terminal, delegation, secrets). The contract is small, the failure modes
are silent, and `hermes plugins doctor` does not tell you whether the provider actually landed.

## When to Use

- The user wants a new speech engine, transcription backend, browser cloud, terminal backend,
  delegation route or secret source that Hermes does not ship.
- An existing provider cannot express something the upstream API supports (extra request
  fields, a catalog, PCM streaming).
- A plugin loads but the tool still uses the old backend, or enabling it changed nothing.

## Two plugin APIs: know which one you are in

Checked on Hermes v1.1.1.

- **New plugin: the Python SDK.** `__init__.py` exports `plugin = Plugin()` and every Hermes import
  comes from `hermes_sdk`. Needs Hermes >= 1.1.0. The API is in beta (`hermes_sdk.API_VERSION`), so
  re-read the docs before relying on a signature. The templates here use it.
- **Existing plugin: `def register(ctx)`.** Deprecated for new Python plugins but still loaded, with
  no removal date. Do not port a working one just to modernise it.
- A package that defines both runs `register(ctx)` only and ignores the exported `plugin`; only
  `hermes plugins validate --require-sdk` reports it. Delete `register` in the same change that adds
  the SDK object.

Docs ship with the install, so they always match the running version:
`~/.hermes/hermes-agent/apps/docs/content/en/developer-guide/plugins/` — `sdk-guide.md` (start here,
includes migration), `sdk/providers.md` (every ABC), `public-api.md` (what a native plugin may import).

## Pick the cheapest mechanism that works

1. **Config only** when a built-in provider covers it — no plugin, no script.
2. **`type: command` provider** when the backend is a shell command:
   `tts.providers.<name>: {type: command, command: "… {input_path} {output_path}"}`. Lives
   entirely in the user's config + a script they own, survives updates, cannot collide with a
   built-in name. Limitations: fixed placeholders, no catalog, no PCM streaming, no
   per-provider Python API.
3. **Native plugin registering a provider ABC** when you need a real client: streaming, a voice
   or model catalog, runtime knobs, request shapes the built-ins never send.

## Layout and manifest

```
~/.hermes/plugins/<plugin-name>/
  plugin.yaml        # manifest_version: 1, name, kind: standalone, version, requires_hermes, optional_env
  __init__.py        # plugin = Plugin(); plugin.speech(Provider)   (native: def register(ctx))
  provider.py        # the ABC subclass
  README.md          # every config key, mapped to the upstream capability
  tests/selftest.py  # plain-assert suite (no pytest in the bundled venv)
```

`kind` is one of `standalone | backend | exclusive | platform | model-provider`; an unknown
value degrades to `standalone` with only a log warning. Starter files: `templates/plugin.yaml`,
`templates/__init__.py`, `templates/provider.py`.

How an SDK plugin registers a backend:

- `plugin.speech(factory)` — TTS or STT. Hermes calls `factory(services)` at activation.
- `plugin.provider(instance_or_factory)` — the other families, and speech that needs no services.
- `plugin.model_provider(factory)` with `kind: model-provider` — LLM backends. (A native
  model-provider plugin registers a `ProviderProfile` at import instead.)

`services.secrets.get(NAME)` only sees names listed under `requires_env` or `optional_env` in
`plugin.yaml`. Prefer `optional_env` for a fallback key: `requires_env` gates loading.

## Enable, then prove registration

```
hermes plugins manifest <dir>                 # SDK only: sync provides_* in plugin.yaml
hermes plugins validate <dir> --require-sdk   # drop --require-sdk for a register(ctx) plugin
hermes plugins doctor <name-or-dir>           # manifest + import + registration contract
hermes plugins enable <name>                  # gateway reloads plugins live, says so in the output
```

These import the plugin's code, so run them only on code you trust. In `validate`, the `Isolation`
line is not the current setting; `hermes config get plugins.isolation` is.

**Doctor's `registrations: 0 tool(s), 0 hook(s)` is not a failure** for a provider-only plugin —
providers are neither tools nor hooks. Prove it in the registry instead, once the plugin is enabled:
`python3 scripts/verify_registration.py <name>` (it switches to Hermes' own venv by itself) prints the provider object plus `is_available()`,
`streams_pcm`, `stream_sample_rate` and `voice_compatible`. A plugin can load cleanly and still
never dispatch if its `name` collides with a built-in (the registry logs a warning and ignores
it), so this check is the one that matters.

## Provider ABC details that bite

- `name` must be unique and must differ from every built-in name; a collision is logged and
  dropped, and the tool then falls back to its default provider with no other symptom.
- `is_available()` runs on every picker paint and every dispatch: no network, no exceptions.
- `voice_compatible` defaults to **False** — without overriding it the gateway ships an audio
  file instead of a Telegram voice bubble.
- `streams_pcm = True` needs a finite `stream_sample_rate >= 1`; a bad rate falls back to
  per-sentence synthesis silently.
- `stream()` may be called concurrently (the speaker prefetches several sentences): keep it
  stateless or lock it.
- `synthesize()` must **raise** on failure — the dispatcher turns the exception into its error
  envelope — and must write `output_path`. Its `format=` argument is **not** the destination
  container: `_dispatch_to_plugin_provider` passes `tts.output_format` (global, default `mp3`),
  and the path Hermes hands over always ends `.mp3` because `_NATIVE_OPUS_PROVIDERS` excludes
  plugin names. With `voice_compatible = True` Hermes then transcodes to Ogg/Opus itself in
  `_finalize_voice_delivery`, so an mp3-writing plugin pays two ffmpeg passes per reply: return
  a sibling `.ogg` path and the second pass is skipped. A container that disagrees with the path
  is only repaired for `.ogg` paths (`_repair_ogg_container`), so foreign bytes in a `.mp3` path
  reach ffmpeg unchecked. To re-check any of this: dispatch is in `speech/synthesis/plugins.py`,
  caps and container repair in `speech/synthesis/delivery.py`, voice delivery in `tools/tts_tool.py`.
- Built-in names always win, and a `tts.providers.<name>: type: command` entry wins over a
  plugin of the same name. Config is treated as more specific than an install.

## Runtime-tunable config (no restart)

Read config on **every call**, never at import. SDK plugin: `services.settings.get(key, default)`,
which reads `plugins.entries.<id>.settings`. Native plugin: `hermes_cli.config.load_config_readonly()`,
cached on the file's signature (`config_cache_version`), so an edit is visible to the next call.
Layer the resolution and document the order in the README:

```
built-in defaults  <  config.yaml section  <  per-call kwargs  <  a flat JSON override file
```

The last layer is what makes "change it at runtime" real for a user who does not want to touch
`config.yaml`, and it lets a CLI helper pin one knob for a single render. Write schema-less
nested keys with `hermes config set --force <path> <value>`; comments already in the file
survive later `config set` writes, so documenting a provider block inline is safe.

## Testing without pytest

Hermes' runtime venvs have no pytest (still true in v1.1.1). Write `tests/selftest.py` as plain `assert`-style checks that
print `PASS`/`FAIL` per case and exit non-zero.

- Loading `provider.py` by path breaks `from . import api`: register a synthetic package first
  (`m = types.ModuleType("pkg"); m.__path__ = [dir]; sys.modules["pkg"] = m`) and then
  `spec_from_file_location("pkg.provider", …)`. Plugin directory names may contain hyphens,
  which are legal for Hermes and not for `import`.
- SDK provider: `from hermes_sdk.testing import FakeServices`, then
  `MyProvider(FakeServices(secrets={"MY_API_KEY": "x"}, settings={…}).to_services())` exercises it with
  no network and no Hermes home. `TestHost(plugin, services=…)` does the same for tools and hooks.
- For audio/image/file paths, generate a deterministic fixture (a sine of known length) and
  assert with `ffprobe` on duration/format — never by listening or eyeballing.
- Mock at the transport boundary (`api._post = lambda …`). A synthetic payload proves your
  assumption; keep one **captured** real response on disk and replay it through the parser,
  because event/SSE/JSON shapes drift from what the docs show.

## After a Hermes upgrade

The breakage seen so far came from private imports, not from the provider ABC. Before trusting an old
plugin on a new version:

1. `hermes plugins validate <dir>` and read the `private core imports` warning. It lists each
   import of a Hermes module that is not public, with file and line. Validation still _passes_.
2. Check that every listed module and name still exists. A lazy import inside a function passes
   `doctor` and fails only when that function runs.
3. `scripts/verify_registration.py <name>`, then one real call through the tool.

Known move in 1.x: `tools.tts_tool_delivery` became `speech.synthesis.delivery`. A plugin that must
run on both catches `ModuleNotFoundError` and falls back to the old path. Replace a private import
with a `hermes_sdk` or `public-api.md` equivalent when there is one; otherwise note in the README
which internal the plugin depends on.

## Pitfalls

- **A key in your `DEFAULTS` dict and your README is not a key anyone reads.** Grep the plugin for
  reads of the key before describing its behaviour to the user: an unused knob is silent — no
  error, no log, defaults always win — and "the README says it strips tags" then becomes a false
  claim about the code.
- **The chunk cap is resolved by Hermes core, not by the plugin.** `_resolve_max_text_length`
  (`speech.synthesis.delivery`) looks in `tts.<provider>.max_text_length` — _not_ `tts.providers.<provider>.max_text_length`,
  where a provider block temptingly puts it — and an unrecognised (plugin) provider name falls
  through to a 4000-character cap. Splitting runs before dispatch, so N chunks are N vendor
  requests against the quota, and a plugin that ignores `text` (script/turns mode) renders its
  script once per chunk into a file that is then concatenated.
- `capabilities:` as a mapping is ignored with a warning — it must be a **list**.
- `hermes plugins enable/disable` reloads plugins live; hand-editing `plugins.enabled` needs a
  gateway restart.
- Never cache the API key at import or in `__init__`: resolve it per call (SDK:
  `services.secrets.get`; native: process env, then the profile dotenv), or a key added after the
  plugin loaded stays invisible until a restart.
- Do not leave a quota-bound backend as the default while you iterate. Probes, retries and
  chunking all spend quota, and the resulting 429 reads like a broken plugin.
- An upstream that returns a different container than requested (or clamps a sample rate) must
  drive decoding from the **reported** mime type, not from the requested one.

## Reference

- `references/provider-registration.md` — each provider family: SDK class, native `ctx` hook, the
  config key that selects it, and the dispatch rules.
- `scripts/verify_registration.py` — registry probe used to prove a provider landed.
