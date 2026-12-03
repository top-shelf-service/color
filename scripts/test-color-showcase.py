#!/usr/bin/env python3
"""Verify the live Color showcase in a PTY and in redirected/plain mode."""
import errno
import hashlib
import os
import pty
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path

loader = Path(sys.argv[1]).resolve()
runtime = loader.parent
env = dict(os.environ)
for key in (
    "COLOR_RUNTIME_HOME", "COLOR_ROLE_SCHEMA_PATH", "COLOR_LAWS_PATH",
    "COLOR_PROMPT_DISABLE", "COLOR_QUIET", "BASH_ENV", "ENV", "NO_COLOR",
):
    env.pop(key, None)
env["TERM"] = "xterm-256color"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def execute(body, tty):
    args = [
        "bash", "-c",
        'set -e; source "$1"; shift; ' + body,
        "showcase-test", str(loader),
    ]
    if not tty:
        result = subprocess.run(
            args, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=10, check=False,
        )
        return result.returncode, result.stdout

    master, slave = pty.openpty()
    proc = None
    try:
        proc = subprocess.Popen(args, env=env, stdout=slave, stderr=slave)
        os.close(slave)
        slave = None
        chunks = []
        deadline = time.monotonic() + 10
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([master], [], [], remaining)[0]:
                raise TimeoutError("showcase PTY test timed out")
            try:
                data = os.read(master, 4096)
            except OSError as exc:
                if exc.errno == errno.EIO:
                    break
                raise
            if not data:
                break
            chunks.append(data)
        return proc.wait(timeout=5), b"".join(chunks).replace(b"\r\n", b"\n")
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        if slave is not None:
            os.close(slave)

roles = {
    "directory": (184, 88, 244),
    "prompt": (250, 153, 195),
    "files": (30, 144, 255),
    "links": (0, 206, 209),
    "scripts": (255, 158, 74),
    "errors": (255, 46, 46),
    "warnings": (255, 255, 0),
    "success": (0, 255, 0),
    "typescript": (66, 179, 255),
    "javascript": (247, 223, 30),
    "python": (75, 139, 190),
    "nodejs": (104, 160, 99),
}
with tempfile.TemporaryDirectory(prefix="color-showcase-test-") as temp:
    temp_root = Path(temp)
    env["TMPDIR"] = temp
    roles_before = digest(runtime / "color_roles.json")
    cache_before = digest(runtime / "cache" / "roles.sh")

    rc, output = execute("color showcase", tty=True)
    assert rc == 0, output.decode(errors="replace")
    for role, rgb in roles.items():
        assert role.encode() in output, f"missing role label: {role}"
        sgr = f"\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m".encode()
        assert sgr in output, f"missing live ANSI color for {role}"
    for rgb in (roles["errors"], roles["warnings"], roles["success"]):
        sgr = f"\x1b[1m\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m".encode()
        assert sgr in output, f"missing hierarchy emphasis for {rgb}"
    for name in (
        b"README.md", b"package.json", b"src/", b"deploy.sh",
        b"app.ts", b"app.js", b"app.py", b"current", b"broken-link",
    ):
        assert name in output, f"missing filesystem example: {name!r}"
    filesystem = output.split(b"2. REAL FILESYSTEM CLASSIFICATION", 1)[1].split(
        b"3. HIERARCHY EMPHASIS", 1
    )[0]
    for role in ("directory", "links", "scripts", "typescript", "javascript", "python"):
        rgb = roles[role]
        sgr = f"\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m".encode()
        assert sgr in filesystem, f"filesystem renderer did not use {role}"
    broken = f"\x1b[38;2;{roles['errors'][0]};{roles['errors'][1]};{roles['errors'][2]}m".encode()
    assert broken in filesystem, "broken symlink did not use the errors role"
    ordinary = f"\x1b[1m\x1b[38;2;{roles['files'][0]};{roles['files'][1]};{roles['files'][2]}m".encode()
    assert ordinary not in output, "ordinary file role unexpectedly received hierarchy bold"
    assert list(temp_root.iterdir()) == [], "showcase left temporary files behind"

    rc, plain = execute("color showcase", tty=False)
    assert rc == 0, plain.decode(errors="replace")
    assert b"\x1b[" not in plain, "redirected output must remain plain"
    assert b"broken-link" in plain and b"deploy.sh" in plain
    assert list(temp_root.iterdir()) == [], "plain showcase left temporary files behind"

    rc, invalid = execute("color showcase extra", tty=False)
    assert rc == 2, f"unexpected-argument status was {rc}: {invalid!r}"
    assert list(temp_root.iterdir()) == [], "invalid invocation created temporary files"

    assert digest(runtime / "color_roles.json") == roles_before, "role data changed"
    assert digest(runtime / "cache" / "roles.sh") == cache_before, "generated cache changed"

print("Terminal showcase contract passed.")
