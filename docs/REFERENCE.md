# Color — User and technical reference

Role-based colour enforcement for bash. Roles like `errors`, `success`, and
`typescript` map to hex values in one schema; a policy file decides which
colours are legal; the shell loader turns them into 24-bit ANSI.

## Install

```bash
git clone https://github.com/top-shelf-service/color.git
cd color
./install.sh
source ~/.bashrc
```

Color targets Bash on Linux with standard GNU utilities and `jq` (`sudo apt-get install -y jq` on Debian/Ubuntu). Git is needed for cloning and `color update`. Normal reinstallation is idempotent and preserves user data; `--force` explicitly replaces it. Missing or damaged runtime code may require reinstalling from a trusted checkout.

## Layout

```
~/.local/share/tss/color/          runtime  ($XDG_DATA_HOME/tss/color)
├── color_roles.json               role -> hex  (your data; preserved on upgrade)
├── laws/color/color-laws.json     policy       (code; refreshed on upgrade)
├── colors.source.sh               loader       (code)
├── install_hook.sh                role registration (code)
├── validate_color_roles.sh        enforcement engine (code)
├── color-cli.sh                   management commands (code)
├── vocabulary.json                shipped technical reference
├── alias-reference.txt            shipped shortcut definitions
└── cache/roles.sh                 compiled lookup table (generated)

~/ctl_environment      -> runtime          compatibility symlink, not load-bearing
~/.color_roles.json    -> color_roles.json compatibility symlink, not load-bearing
```

The loader derives its runtime directory from its own path. Delete both compat
symlinks, move the runtime anywhere, and it still works.

## Minimal management CLI

After a one-time normal install from a trusted Git checkout, `color update` fetches that checkout's `origin/main`, stages the existing runtime, runs the existing installer and validator on the candidate, then replaces the live runtime and reloads the calling shell. The prior runtime is retained inside a sibling `.color-backup.*/runtime` directory. A per-runtime update lock rejects overlapping updates; normal failures and catchable signals attempt to restore the prior runtime. A hard kill or power loss during replacement may require manual recovery from the retained backup; a stale lock is deliberately not removed automatically. The source checkout is not modified (only Git fetch metadata changes). The runtime-only update preserves role data, personal aliases, shell startup files and Nano settings; shipped runtime policy and code are refreshed. External schema/law overrides and symlinks inside the runtime are rejected. Git is required for update only. Use `color help`, `color version`, `color list`, and `color validate` for the other commands. The v3.4.0 release tag remains the immutable baseline; current main-branch work adds native `ls` palette integration without changing role data.

**Configuration recovery:** `backup=$(color backup)` creates a verified sibling `.color-backup.*/runtime` snapshot and prints its absolute path. `color restore "$backup"` restores only `color_roles.json`, validated against the current installed policy; it does not downgrade runtime code, policy or version, restore aliases, or copy the old cache. The calling shell reloads after a successful restore. Explicit backups include a role-file SHA-256 checksum; older update snapshots without that checksum are accepted based on current policy validation, not byte-integrity proof. Restore rejects invalid input before promotion and keeps the previous runtime in a retained snapshot. Both commands share the update lock and staged promotion/rollback path. Keep the printed path, and do not edit backup files. Backups are local snapshots, not off-device disaster recovery. If the loader/runtime itself is missing or the lock is stale after a hard kill/power loss, manual recovery from a trusted retained runtime or reinstall is required; these shell commands do not bypass the lock. The installed registration hook shares this lock; other out-of-band runtime edits are not coordinated and must not run during management operations.

**Diagnostics and repair:** `color doctor` observes the installed runtime without creating a lock, rebuilding or sourcing the cache, or changing files. It returns 0 for healthy on-disk checks, 3 for a missing/stale generated cache, or 1 for unknown/unsafe conditions. Health means required files are present, shell syntax checks and role policy validation pass, and the cache matches its source; it does not attest code provenance, in-memory palette freshness, or shell startup integrity. `color doctor --fix` and `color reload` acquire the existing update/restore lock, validate before repair, rebuild only the generated cache when necessary, and reload the caller from the verified cache snapshot. Neither rewrites roles, policy, aliases or startup files. Missing managed code, invalid policy/roles, unsafe paths and a held or stale lock require manual investigation; no automatic reinstall or lock removal. If the loader is missing in a fresh shell, the command itself may be unavailable. The installed registration hook shares the same lock; do not edit runtime files out of band during management transactions. Read-only diagnosis is observational, not a lock-held integrity snapshot.

## Native `ls` palette

In interactive Bash terminals, normal `ls` uses the current Color role palette through
`LS_COLORS`. The loader generates that mapping from the verified role cache; it
covers directories, regular files, symbolic links, broken links, shell scripts,
TypeScript, JavaScript and Node native modules. The special message roles
(`errors`, `warnings` and `success`) remain message roles rather than file
classifications.

The installer enables `ls --color=auto` only when no personal `ls` alias or
function already exists (using `gnuls` when available). It runs after the
personal alias file is sourced, so an existing user definition wins. The
palette is refreshed whenever the role cache is reloaded, including after
`color edit`, `color reload` and `color update`. `NO_COLOR` and
`TERM=dumb` prevent Color from exporting its palette or adding its own alias.
`color_ls` remains the explicit semantic long-listing command and shares the
same palette generator. A runtime-only `color update` deliberately leaves
`.bashrc` unchanged. Existing installations already using a color-enabled
`ls` alias receive the new palette when the loader is refreshed; if no
`ls` alias or function exists, run the normal `./install.sh` once to add
the managed startup hook.

## Commands

| Command | Does |
|---|---|
| `color_apply <role> "text"` | Print text in that role's colour |
| `color_ls [path ...]` | Semantic long filesystem listing with matching classification symbols |
| `color_roles` / `colorroles` | List every role with a colour sample |
| `colortest` | Print one sample per common role |
| `color_validate` | Check the live schema against the policy |
| `color doctor [--fix]` | Diagnose without writes; optionally repair the generated cache and reload |
| `color reload` / `color_reload` | Validate, repair cache if necessary, and reload the calling shell |
| `color show <role>` | Inspect the current on-disk role record |
| `color showcase` | Demonstrate all 11 live roles, filesystem classification and hierarchy emphasis without changing configuration |
| `color add <role> <category> <hierarchy> [--hex <hex>]` | Register a new role; reject duplicates |
| `color edit <role> <hex>` | Change an existing role's colour, preserving identity |
| `color edit <role> <category> <hierarchy> --hex <hex>` | Explicitly change category, hierarchy and colour |
| `color preview <role> <hex>` | Validate and display a candidate without changing role/cache files |
| `validate_color_roles.sh --emit-constraints` | Print the colour policy as shell assignments |
| `color_doctor` | Print resolved paths, versions and `COLOR_*` env — start here if something looks wrong |
| `install_hook.sh <role> <category> <hierarchy>` | Register a new role |

**Managed Color shortcuts:** `color aliases` inspects `colorreload`, `colortest` and `colorroles` (the Color-specific aliases already shipped in the existing alias template). `color aliases update` explicitly enables those shortcuts in the runtime, adds only absent names to the calling shell and reports existing conflicts without replacing them. Neither command writes or sources `~/.bash_aliases`. Inspection reports active aliases/commands and conservative literal personal-file references; it does not evaluate dynamic shell code. A name mentioned in an unloaded personal file is deferred until startup. Normal installations add an opt-in startup hook after the existing personal alias source; existing installations upgraded with `color update` need one normal `install.sh` run (without `--skip-aliases`) to install that hook. The marker persists across runtime updates and repeated alias updates; each new shell gets the current shipped definitions only where no personal alias or command already exists. Existing legacy aliases are not migrated or overwritten, even if their definitions differ. Open a new shell for changed shipped definitions. Malformed personal syntax, unsafe paths or a held runtime update lock reject the explicit operation. Existing install flags and uninstall behavior are unchanged; use `uninstall.sh --keep-aliases` to retain personal aliases.

### Live terminal showcase

Run `color showcase` directly in a terminal to see all 11 roles using the currently installed palette, followed by a real `color_ls` listing of temporary sample files (directory, regular file, symbolic link, broken link, shell script, TypeScript and JavaScript). It also contrasts bold alert/feedback roles with normal-weight roles. The fixture directory is removed automatically. The command does not write role data, generated cache, aliases or shell startup files. When output is redirected, the existing renderer deliberately emits plain text; run it directly in a supported terminal to see the colors.

### Role management

Use `color show directory`, `color add myapp deployment child --hex '#FFAA55'`, `color edit myapp '#42B3FF'` and `color preview myapp '#FFAA55'`. Quote hex values so Bash does not interpret `#` as a comment. Omit `--hex` on add to use the existing policy-compliant generator. Role names start with a letter or underscore and contain only letters, numbers, underscores, dots and hyphens. Categories must be nonempty, and hierarchy and colour must pass the installed validator. Edit requires an existing role; it changes only explicitly requested fields, preserving static/dynamic provenance and all other metadata. Preview validates a hypothetical change and uses the existing TTY-aware renderer with a function-local palette, with no live schema or cache changes. Show and preview are observations, not a reservation of a later edit.

The installed hook owns the same per-runtime lock as update, restore, backup and repair. The CLI reloads the calling shell after the hook releases the lock; if reload fails after commit, it explicitly reports that the role change was committed and asks for `color reload`. A legacy external schema override on the direct hook is supported for policy fixtures but is outside the CLI's managed-path contract; do not share such a file across runtimes or edit it concurrently. A hard kill can leave a recovery lock; do not remove it without inspection. The direct hook's `--replace` remains an explicit upsert and preserves identity metadata on an existing role. `--edit` requires an existing role. Issue #7's deletion and automatic category/hierarchy inference are deliberately not implemented; no new schema or policy engine.

Registering a role, with an explicit colour or an auto-generated one:

```bash
~/.local/share/tss/color/install_hook.sh nginx infrastructure parent
~/.local/share/tss/color/install_hook.sh nginx infrastructure parent --hex "#3A7BD5"
~/.local/share/tss/color/install_hook.sh nginx infrastructure parent --replace
```

Either way the candidate schema is validated against `color-laws.json` **before**
the write is committed. A rejected colour leaves your schema byte-identical.

## Technical vocabulary

See [Vocabulary library](VOCABULARY.md) and its [canonical JSON](vocabulary.json) for definitions, examples, existing hierarchy meanings and concept relationships. Vocabulary is independent of color registration.

Use `color man` for the complete grouped reference, `color man file` for a definition and example, `color man symlink` for alias lookup, or `color search 'regular file'` to discover matching concepts. Lookup ignores case and separators in canonical IDs and aliases; search matches names, aliases, domains, definitions and examples. Quote multiword terms and keywords. Unknown terms and searches without matches return nonzero; invalid arguments return status 2. Role associations come from the canonical reference mapping, not live custom role registration. These read-only commands use the installed `vocabulary.json`, refreshed by the normal installer or `color update`; they do not require a checkout or the system `man` program.

## Policy

`laws/color/color-laws.json` holds policy only — no colour data, so it cannot
drift from the schema. `validate_color_roles.sh` is the single engine that reads
it; `install.sh` and `install_hook.sh` both call that engine rather than
reimplementing checks.

| Rule | Default |
|---|---|
| `require_hex_format` | on — `^#[0-9A-Fa-f]{6}$` |
| `forbid_pure_white` / `forbid_pure_black` | on |
| `forbid_duplicate_roles` | on |
| `require_contrast_ratio` | on — 4.5:1 against `#1E1E1E` |
| `require_luminance_range` | on — perceived luminance 24–247 |
| `require_fields` | on — `role`, `category`, `hex_value`, `hierarchy` |
| `forbid_duplicate_hex` | off (advisory; `--strict` to enforce) |
| `required_roles` | `directory files scripts links prompt errors warnings success` |
| `allowed_hierarchies` | `parent child cousin alert feedback language runtime` |

`require_contrast_ratio` is the rule that reflects real legibility: it measures
WCAG relative contrast against a **declared terminal background**. If your
terminal is light, set `background` to it and the rule will start rejecting the
bright roles instead. `require_luminance_range` is a background-independent
guard that uses luminance rather than per-channel limits, so saturated terminal
semantics like `#FF0000` stay legal while `#0A0A0A` does not. Tighten a rule and both the
installer and the role generator tighten with it automatically.

### Rendering contract: semantic identity and symbol inheritance

Color identifies an object's semantic role. Classification suffixes (such as `*`, `/`, `@`, `|`, `=` and `>`) inherit the associated filename's role color; they must not fall back to the terminal's default foreground or introduce an unregistered pure-white color. Execution and permission attributes remain visible through classification symbols and long-list permission metadata, not by overriding the object's identity color. Broken links use the errors role. This rendering contract is checked by `scripts/test-filesystem-rendering.sh` in CI and the local gate; the JSON color laws still validate role data, not rendered bytes.

Use `color_ls` or `color_ls ~/color` for the managed GNU `ls -alF` view. It accepts paths, not options, and uses the existing schema without modifying ambient `LS_COLORS`. It deliberately leaves native `ls` aliases and metadata unchanged; pipes and `NO_COLOR` or `TERM=dumb` remain plain. Native `ls` remains available for other options. No new roles are required.

### Visual hierarchy: identity and attention (C05)

The existing role is the source of foreground color. The accepted [vocabulary](vocabulary.json) defines what concepts mean; it does not automatically create roles or assign colors. Existing hierarchy values retain their meanings. They are classification labels, not a numeric brightness scale or a requirement that all members share one hue.

For the first enhancement, use one additional visual distinction in the existing `color_apply` text renderer: the `alert` and `feedback` hierarchies receive bold emphasis (SGR 1) in addition to their existing foreground RGB color. Other hierarchies retain normal text weight. This separates operational signals from ordinary object identities, including warnings from JavaScript and success from Node.js, without changing any accepted hex value. The hierarchy comes from the existing role schema; do not add a per-role style field, new hierarchy value, mandatory color-distance threshold or separate palette. Do not imply that bold increases the measured WCAG contrast ratio.

| Positive example | Negative / contrast example |
|---|---|
| `color_apply warnings "[WARNING] retry needed"` uses the warning role RGB and bold. | `color_apply javascript "app.js"` uses its own RGB without added bold. |
| `color_apply success "[SUCCESS] validation passed"` uses the success role RGB and bold. | `color_apply nodejs "node"` uses the Node.js role RGB without added bold. |
| `color_apply errors "[ERROR] operation failed"` uses the error role RGB and bold. | A normal file, directory, link, script or language does not acquire alert emphasis merely because its hue is similar. |

C06 implementation contract: derive emphasis from the installed hierarchy using the existing loader/cache, keep the current role foreground bytes unchanged, reset style after the text, and preserve plain redirected output and unknown-role fallback. Verify a newly registered alert role also receives the same emphasis; verify non-alert roles, adjacent text after reset, and the existing filesystem suffix renderer are unaffected. Use the current contrast floor and existing validator; do not add a new color-law engine. Keep explicit message text meaningful even without color. This behavior is available in 3.2.0. The filesystem renderer retains its existing identity and suffix contract.

## Installer flags

```
--runtime-dir <path>   Install elsewhere (default $XDG_DATA_HOME/tss/color)
--runtime-only         Refresh an existing staged runtime; no shell-file changes
-f, --force            Replace user data too (color_roles.json, .bash_aliases)
-b, --backup           Back up anything --force replaces (requires --force)
--skip-aliases         Skip ~/.bash_aliases
--skip-nano            Skip nano TS/TSX syntax
--no-prompt            Leave PS1 alone
--strict               Treat advisory warnings as failures
```

Code files are refreshed on every run; `color_roles.json` and `.bash_aliases`
are your data and are only replaced under `--force`. That split is why upgrading
never eats roles you registered.

## Uninstall

```bash
./uninstall.sh --keep-aliases
```

The uninstaller removes the runtime and compatibility links under its documented path guards, and strips the managed block from `.bashrc`. Keep `--keep-aliases` to protect the personal alias file. Without it, alias removal is prompted separately; `-y` can remove that file. Inspect the removal paths before confirming. This is not a general purge or disaster-recovery tool.

## Docker

```bash
docker build -t color-module-env .
docker run -it color-module-env
```

## Upgrading from 2.x

Run `./install.sh`. A pre-3.0 `~/ctl_environment` directory is migrated into the
runtime with your registered roles intact, and `~/ctl_environment` becomes a
symlink. The old `.bashrc` lines are replaced by a single managed block.

The wrapper scripts `install_aliases.sh`, `install_core.sh`, `install_prompt.sh`,
`install_runtime.sh`, `bootstrap_color_env.sh` and `install_color_aliases.sh`
are gone — all of them were thin duplicates of `install.sh`. Their behaviour is
now flags:

| Was | Now |
|---|---|
| `install_aliases.sh` | `install.sh --skip-nano` |
| `install_core.sh` | `install.sh --skip-aliases --skip-nano --no-prompt` |
| `install_prompt.sh` | `install.sh --skip-aliases --skip-nano` |
| `install_runtime.sh --runtime-dir X` | `install.sh --runtime-dir X` |
| `bootstrap_color_env.sh` | `install.sh` |

## License

MIT — see [LICENSE](../LICENSE).
