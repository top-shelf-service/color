#!/usr/bin/env python3
"""Verify automatic native ls palette setup in isolated interactive Bash shells."""

import os
import pty
import select
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def shell_env(home, overrides=None):
    env = os.environ.copy()
    for key in tuple(env):
        if key.startswith("COLOR_") or key in {"LS_COLORS", "NO_COLOR", "BASH_ENV"}:
            env.pop(key, None)
    env.update(
        {
            "HOME": str(home),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "TERM": "xterm-256color",
            "SHELL": "/bin/bash",
        }
    )
    if overrides:
        env.update(overrides)
    return env


def install(home, aliases=None):
    home.mkdir(parents=True, exist_ok=True)
    if aliases is not None:
        (home / ".bash_aliases").write_text(aliases, encoding="utf-8")
    result = subprocess.run(
        [str(ROOT / "install.sh"), "--skip-nano", "--no-prompt"],
        cwd=ROOT,
        env=shell_env(home),
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if result.returncode:
        raise AssertionError(
            "isolated install failed:\n" + result.stdout + "\n" + result.stderr
        )


def interactive(home, commands, overrides=None):
    env = shell_env(home, overrides)
    pid, master = pty.fork()
    if pid == 0:
        try:
            os.execvpe(
                "bash",
                [
                    "bash",
                    "--noprofile",
                    "--rcfile",
                    str(home / ".bashrc"),
                    "-i",
                ],
                env,
            )
        except Exception as exc:  # pragma: no cover - child-only failure path
            os.write(2, str(exc).encode("utf-8", errors="replace"))
            os._exit(127)

    output = []
    status = None
    try:
        os.write(master, ("set -e\n" + commands.strip() + "\nexit\n").encode("utf-8"))
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            ready, _, _ = select.select([master], [], [], 0.1)
            if ready:
                try:
                    chunk = os.read(master, 65536)
                except OSError:
                    chunk = b""
                if chunk:
                    output.append(chunk)
            waited, raw_status = os.waitpid(pid, os.WNOHANG)
            if waited:
                status = os.waitstatus_to_exitcode(raw_status)
                drain_until = time.monotonic() + 0.2
                while time.monotonic() < drain_until:
                    ready, _, _ = select.select([master], [], [], 0.05)
                    if not ready:
                        break
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    output.append(chunk)
                break
        if status is None:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
            raise AssertionError("interactive Bash test timed out")
    finally:
        os.close(master)
    return status, b"".join(output).decode("utf-8", errors="replace")


def require(fragment, output, reason):
    if fragment not in output:
        raise AssertionError(reason + "; missing " + repr(fragment) + "\n" + output)


def color_token(hex_value, filename):
    rgb = [int(hex_value[index : index + 2], 16) for index in (1, 3, 5)]
    return "\x1b[38;2;{};{};{}m{}\x1b[0m".format(*rgb, filename)


def run():
    with tempfile.TemporaryDirectory(prefix="color-native-ls-") as temporary:
        root = Path(temporary)

        # Fresh install: normal ls receives the palette and renders real entries.
        home = root / "fresh"
        install(home)
        fixture = home / "fixture"
        (fixture / "directory").mkdir(parents=True)
        for name in ("README.md", "deploy.sh", "app.ts", "app.js", "app.py", "addon.node"):
            (fixture / name).write_text("fixture\n", encoding="utf-8")
        (fixture / "deploy.sh").chmod(0o755)
        (fixture / "current").symlink_to("README.md")
        (fixture / "broken").symlink_to("missing-target")

        commands = r"""
alias ls
printf 'PALETTE_DI=%s\n' "$(printf '%s' "$LS_COLORS" | cut -d: -f1)"
ls "$HOME/fixture"
"""
        status, output = interactive(home, commands)
        if status != 0:
            raise AssertionError("fresh interactive shell failed:\n" + output)
        if shutil.which("gnuls"):
            require("alias ls='gnuls --color=auto'", output, "GNU ls alias missing")
        else:
            require("alias ls='ls --color=auto'", output, "native ls alias missing")
        require("PALETTE_DI=di=38;2;184;88;244", output, "directory role not exported")

        expected = (
            ("#B858F4", "directory"),
            ("#1E90FF", "README.md"),
            ("#00CED1", "current"),
            ("#FF2E2E", "broken"),
            ("#FF9E4A", "deploy.sh"),
            ("#42B3FF", "app.ts"),
            ("#F7DF1E", "app.js"),
            ("#4B8BBE", "app.py"),
            ("#68A063", "addon.node"),
        )
        for hex_value, filename in expected:
            require(
                color_token(hex_value, filename),
                output,
                "native ls did not render {} with {}".format(filename, hex_value),
            )

        # A role edit followed by reload refreshes LS_COLORS in the same shell.
        update_commands = r"""
"$HOME/.local/share/tss/color/install_hook.sh" --edit directory --hex '#FFAA55'
color reload
printf 'UPDATED_DI=%s\n' "$(printf '%s' "$LS_COLORS" | cut -d: -f1)"
"""
        status, updated = interactive(home, update_commands)
        if status != 0:
            raise AssertionError("palette refresh failed:\n" + updated)
        require(
            "UPDATED_DI=di=38;2;255;170;85",
            updated,
            "role reload did not refresh native ls palette",
        )

        # Existing user aliases and functions are never replaced.
        alias_home = root / "personal-alias"
        install(alias_home, "alias ls='ls --color=never -F'\n")
        status, alias_output = interactive(alias_home, "alias ls")
        if status != 0:
            raise AssertionError("personal alias shell failed:\n" + alias_output)
        require(
            "alias ls='ls --color=never -F'",
            alias_output,
            "personal ls alias was overwritten",
        )

        function_home = root / "personal-function"
        install(
            function_home,
            'ls() { command ls --color=never "$@"; }\n',
        )
        status, function_output = interactive(
            function_home,
            "declare -F ls >/dev/null && echo LS_FUNCTION_PRESERVED",
        )
        if status != 0:
            raise AssertionError("personal function shell failed:\n" + function_output)
        require(
            "LS_FUNCTION_PRESERVED",
            function_output,
            "personal ls function was overwritten",
        )

        # Respect opt-out and non-colour terminals without adding our alias.
        for name, overrides in (
            ("no-color", {"NO_COLOR": "1"}),
            ("dumb-terminal", {"TERM": "dumb"}),
        ):
            disabled_home = root / name
            install(disabled_home)
            status, disabled_output = interactive(
                disabled_home,
                r"""
if alias ls >/dev/null 2>&1; then echo LS_ALIAS_PRESENT; else echo LS_ALIAS_ABSENT; fi
if env | grep -q '^LS_COLORS='; then echo LS_COLORS_PRESENT; else echo LS_COLORS_ABSENT; fi
""",
                overrides,
            )
            if status != 0:
                raise AssertionError(name + " shell failed:\n" + disabled_output)
            require("LS_ALIAS_ABSENT", disabled_output, name + " unexpectedly added alias")
            require(
                "LS_COLORS_ABSENT",
                disabled_output,
                name + " unexpectedly exported the Color palette",
            )

    print("Native ls palette and interactive startup contract passed.")


if __name__ == "__main__":
    run()
