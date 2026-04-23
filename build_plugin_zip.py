"""
Build a Krita-importable zip of the MCP Bridge plugin.

Produces ./krita_mcp_bridge.zip with the layout Krita's "Python Plugin
Importer" bundled plugin (Krita 5.x) expects:

    krita_mcp_bridge.zip
    ├── krita_mcp_bridge.desktop
    └── krita_mcp_bridge/           ← explicit directory entry (required)
        ├── __init__.py
        ├── krita_mcp_bridge.py
        ├── chat_docker.py
        ├── embedded_client.py
        └── tool_schemas.py

The importer matches the X-KDE-Library value from the .desktop against
directory entries in the zip (see Krita's plugin_importer.py:get_source_module
— it scans namelist() for entries ending with '/<name>/' or equal to
'<name>/'). Python's zipfile.write() does not emit directory entries by
default; we add them explicitly with writestr(zinfo) so the importer can
locate the module.

End users:
  Tools > Scripts > Import Python Plugin from File… → pick the zip,
  restart Krita, then open Settings > Dockers > MCP Chat.

Stdlib only. Run from the repo root:
    python build_plugin_zip.py
"""

import os
import time
import zipfile


REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.join(REPO_ROOT, "krita_plugin")
OUTPUT_ZIP = os.path.join(REPO_ROOT, "krita_mcp_bridge.zip")


EXCLUDE_DIRS = {"__pycache__"}
EXCLUDE_EXTS = {".pyc", ".pyo"}


def _file_entries():
    """Yield (source_abs_path, zip_arcname) for every file in the plugin."""
    desktop = os.path.join(PLUGIN_DIR, "krita_mcp_bridge.desktop")
    if not os.path.isfile(desktop):
        raise SystemExit(f"Missing {desktop}")
    yield desktop, "krita_mcp_bridge.desktop"

    pkg_src = os.path.join(PLUGIN_DIR, "krita_mcp_bridge")
    if not os.path.isdir(pkg_src):
        raise SystemExit(f"Missing {pkg_src}")

    for dirpath, dirnames, filenames in os.walk(pkg_src):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext in EXCLUDE_EXTS:
                continue
            abs_path = os.path.join(dirpath, fn)
            rel = os.path.relpath(abs_path, PLUGIN_DIR).replace(os.sep, "/")
            yield abs_path, rel


def _directory_arcnames(file_arcnames):
    """Every unique directory prefix implied by a list of file arcnames."""
    dirs = set()
    for name in file_arcnames:
        parts = name.split("/")
        for i in range(1, len(parts)):
            dirs.add("/".join(parts[:i]) + "/")
    return sorted(dirs)


def build():
    if os.path.exists(OUTPUT_ZIP):
        os.remove(OUTPUT_ZIP)

    files = list(_file_entries())
    dirs = _directory_arcnames([arc for _, arc in files])

    # Zip directory entries need a specific external attr so readers (including
    # Krita's plugin_importer) treat them as directories: unix mode 0o40755
    # shifted into the high 16 bits, plus bit 0x10 (MS-DOS directory).
    dir_external_attr = (0o40755 << 16) | 0x10
    now = time.localtime(time.time())[:6]

    with zipfile.ZipFile(OUTPUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for d in dirs:
            zi = zipfile.ZipInfo(d, date_time=now)
            zi.external_attr = dir_external_attr
            zf.writestr(zi, b"")
        for src, arc in files:
            zf.write(src, arc)

    size_kb = os.path.getsize(OUTPUT_ZIP) / 1024
    print(f"Wrote {OUTPUT_ZIP} ({size_kb:.1f} KB, {len(files)} files, {len(dirs)} dir entries)")
    print()
    print("Install in Krita (5.x):")
    print("  Tools > Scripts > Import Python Plugin from File…")
    print(f"  Pick: {OUTPUT_ZIP}")
    print("  Restart Krita, then open Settings > Dockers > MCP Chat.")


if __name__ == "__main__":
    build()
