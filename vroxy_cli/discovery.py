"""Find the workspace a directory tree belongs to.

A `.vroxy` file at (or above) the current directory names the
workspace, so a `vroxy` command run anywhere inside a checkout resolves
it without an argument.  Walk UP the tree: the nearest ancestor wins,
so a subfolder can be scoped to a different workspace than its parent.

The file is line-based `key = value` with `#` comments:

    workspace = vroxy_web
    ignore = node_modules, vendor, .git

`workspace` is the name or hashid.  `ignore` is a comma-separated list
of first-level folders provisioning should skip — parsed here so the
installer and the CLI read one source of truth.
"""

import os
from pathlib import Path

VROXY_FILE = ".vroxy"


def parse_file(path):
    data = {}
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().lower()
        value = value.strip()
        if key and value:
            data[key] = value
    return data


def _ignored(data):
    raw = data.get("ignore") or ""
    return [item.strip() for item in raw.split(",") if item.strip()]


def discover(start=None):
    start = Path(start or os.getcwd()).expanduser()
    if not start.is_dir():
        start = start.parent
    for directory in (start.resolve(), *start.resolve().parents):
        candidate = directory / VROXY_FILE
        if not candidate.is_file():
            continue
        data = parse_file(candidate)
        workspace = (data.get("workspace") or data.get("name") or "").strip()
        if not workspace:
            continue
        return {
            "workspace": workspace,
            "path": str(candidate),
            "config": data,
            "ignore": _ignored(data),
        }
    return None


def write(path, workspace, ignore=None):
    path = Path(path)
    lines = [f"workspace = {workspace}"]
    if ignore:
        lines.append(f"ignore = {', '.join(ignore)}")
    path.write_text("\n".join(lines) + "\n")
    return path
