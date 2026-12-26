# Installing, adopting and versioning plugins

Which sources `hermes plugins install` accepts, what each route costs, and which
one keeps a plugin directory you version yourself under one writer.

## Identifier grammar (verified behaviour, not `--help` text)

`hermes plugins install` resolves `_resolve_git_url()` first, so only three
shapes are valid:

| Identifier | Becomes |
|---|---|
| bare catalog name (`homeassistant`) | reviewed entry, pinned to its SHA |
| git URL — `https://`, `http://`, `file://`, `git@host:owner/repo` | cloned |
| `owner/repo[/subdir][#subdir]` | `https://github.com/owner/repo.git` |

**A filesystem path is not an identifier.** `hermes plugins install ~/my/plugin`
is parsed as `owner/repo` shorthand and fails with
`could not read Username for 'https://github.com'` — a message that reads like a
credential or network problem but is a grammar problem. Check the identifier
shape before debugging auth.

`file://` is a real local route with two properties that bite:

- it **clones**, so the plugin is a *copy* in `~/.hermes/plugins/<name>` — edits to
the source tree never reach the running plugin;
- the target must be an actual git repo (`does not appear to be a git repository`
  otherwise). One `git init` + commit is enough.

Non-catalog sources print `Warning: custom (unreviewed) source` and still go
through the install-time security scan; `http://`/`file://` additionally print
`insecure/local URL scheme`.

## Which route for which plugin

| You have | Do | Provenance | `update` owns it |
|---|---|---|---|
| A plugin you wrote (or any dir with no `.git`) | place/symlink it in `~/.hermes/plugins/<name>/`, `hermes plugins enable <name>` | `manual` | no |
| A remote you want to track and update | `install <git-url>` (add `--ref <40-char SHA>` to pin) | `git` | yes |
| A clone you already made by hand | place it in `~/.hermes/plugins/`, then `hermes plugins adopt <name>` | `git` | yes |
| Something to distribute to others | pip package + `[project.entry-points."hermes_agent.plugins"]` | entry point | pip |

Provenance classes (`hermes_cli/plugins_provenance.py`) are exactly four:
`git` = sidecar row **and** `.git`; `drift` = row, no `.git`; `self-cloned` =
`.git`, no row; `manual` = neither. Only `self-cloned` is adoptable.

## `adopt` is narrow, not "the robust one"

Three gates, each with its own refusal:

1. the dir is already under `~/.hermes/plugins/`;
2. it classifies as `SELF_CLONED` — `not classifiable` (manual) and
   `<klass>, not self-cloned` (git/drift) both exit 1;
3. it has a readable origin remote that resolves as an installable git URL
   (`has no readable git origin remote`).

What it writes is only the sidecar row — `pinned: False` plus the current
revision. It **never touches the code**, which is why it is risk-free and also
why it is not a general-purpose installer. Consequences:

- adopting cannot be repeated (`already has a provenance row`);
- `pinned: False` means the next `update` follows the branch, not a pinned SHA;
- from then on `hermes plugins update` runs `git pull` **in place** inside that
  directory. Adopting a directory that a dotfile manager also writes gives two
  writers to one tree — see `references/chezmoi-integration.md`.

For a plugin you wrote yourself, adopt is the wrong verb: there is no origin to
read, and adding a fake one only arms `update` to overwrite your work.

## Every route lands disabled

General plugins and user backends do not run until the name is in
`plugins.enabled`. `install` prompts (`--enable`/`--no-enable` to skip), and
`hermes plugins enable <name>` reloads plugins live — but **new or edited plugin
code still needs a gateway restart**, since modules are imported once per process
(`references/local-config-and-providers.md`).

Also: project-local `./.hermes/plugins/` is *not* loaded by the gateway that runs
sessions, so "local" means `~/.hermes/plugins/`, never "the repo I am sitting in".

## Prove it rather than infer it

Cheap evidence, in order:

```bash
hermes plugins list            # Source column: user / git / bundled
hermes plugins show <name>     # status, source, runs-in, emits, listens
hermes plugins doctor <name>   # manifest + import + registration contract
hermes plugins validate <path> # catalog admission gate for any local dir
```

To answer a question about install grammar empirically, build a throwaway
minimal plugin in the scratch dir (`plugin.yaml` with `manifest_version: 1`,
`name`, `kind: standalone`, `version`, `capabilities: []`, plus an
`__init__.py` whose `register(ctx)` is a no-op), install it, read the printed
`Location:`, then `hermes plugins remove <name>` and delete both dirs. The
plugins directory is live state the gateway reads — leave it as found.

`hermes plugins doctor` reporting `registrations: 0 tool(s), 0 hook(s)` is **not**
a failure for a provider-only plugin: providers are neither tools nor hooks.
