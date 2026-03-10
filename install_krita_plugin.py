"""
Installer script for the Krita MCP Bridge plugin.
Copies plugin files to Krita's pykrita resource directory.
"""

import os
import shutil
import sys


def find_krita_resources():
    """Find the Krita resources directory on common platforms."""
    candidates = []
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", "")
        if appdata:
            candidates.append(os.path.join(appdata, "krita"))
        localappdata = os.environ.get("LOCALAPPDATA", "")
        if localappdata:
            candidates.append(os.path.join(localappdata, "krita"))
    elif sys.platform == "darwin":
        home = os.path.expanduser("~")
        candidates.append(os.path.join(home, "Library", "Application Support", "krita"))
    else:
        home = os.path.expanduser("~")
        candidates.append(os.path.join(home, ".local", "share", "krita"))

    for c in candidates:
        if os.path.isdir(c):
            return c

    # Return the first candidate even if it doesn't exist yet
    return candidates[0] if candidates else None


def install():
    resources_dir = find_krita_resources()
    if not resources_dir:
        print("ERROR: Could not determine Krita resources directory.")
        sys.exit(1)

    pykrita_dir = os.path.join(resources_dir, "pykrita")
    os.makedirs(pykrita_dir, exist_ok=True)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    plugin_src = os.path.join(script_dir, "krita_plugin")

    # Copy .desktop file
    desktop_src = os.path.join(plugin_src, "krita_mcp_bridge.desktop")
    desktop_dst = os.path.join(pykrita_dir, "krita_mcp_bridge.desktop")
    shutil.copy2(desktop_src, desktop_dst)
    print(f"Copied: {desktop_dst}")

    # Copy plugin directory
    plugin_dir_src = os.path.join(plugin_src, "krita_mcp_bridge")
    plugin_dir_dst = os.path.join(pykrita_dir, "krita_mcp_bridge")
    if os.path.exists(plugin_dir_dst):
        shutil.rmtree(plugin_dir_dst)
    shutil.copytree(plugin_dir_src, plugin_dir_dst)
    print(f"Copied: {plugin_dir_dst}")

    print(f"\nPlugin installed to: {pykrita_dir}")
    print("\nNext steps:")
    print("1. Open Krita")
    print("2. Go to Settings > Configure Krita > Python Plugin Manager")
    print("3. Enable 'MCP Bridge'")
    print("4. Restart Krita")
    print("5. Go to Tools > Scripts > MCP Bridge: Start/Stop to start the server")


if __name__ == "__main__":
    install()
