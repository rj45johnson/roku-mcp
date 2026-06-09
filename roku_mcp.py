#!/usr/bin/env python3
"""Roku MCP server — control a Roku TV over the LAN from Claude.

Wraps the Roku ECP API (port 8060). Free, local, no cloud, no account.
Requires:  pip install "mcp[cli]"
Run:       python roku_mcp.py        (stdio transport)

Set the default device with env var ROKU_IP, or call discover_rokus first.
NOTE: control commands require the TV's
  Settings > System > Advanced > Control by mobile apps > Network access = Default
"""

import os
from mcp.server.fastmcp import FastMCP
import roku  # reuse the CLI module's transport/helpers

mcp = FastMCP("roku")

_state = {"ip": os.environ.get("ROKU_IP", "192.168.219.14")}


@mcp.tool()
def discover_rokus() -> str:
    """Find Roku devices on the local network. Returns IP, name, and model for each."""
    found = roku.discover()
    if not found:
        return "No Roku found. Ensure the TV is powered on and on the same Wi-Fi."
    if len(found) == 1:
        _state["ip"] = found[0][0]
    lines = [f"{ip}  {name} ({model})" for ip, name, model in found]
    return "Found:\n" + "\n".join(lines) + f"\n\nActive device: {_state['ip']}"


@mcp.tool()
def set_device(ip: str) -> str:
    """Set the active Roku IP address for subsequent commands."""
    _state["ip"] = ip
    return f"Active Roku set to {ip}"


@mcp.tool()
def get_status() -> str:
    """Get the active Roku's name, model, power mode, location, and current app."""
    ip = _state["ip"]
    xml = roku._get(ip, "query/device-info")
    parts = []
    for t in ("user-device-name", "model-name", "power-mode",
              "user-device-location", "network-name", "software-version"):
        v = roku._tag(xml, t)
        if v:
            parts.append(f"{t}: {v}")
    try:
        a = roku._get(ip, "query/active-app")
        m = roku.re.search(r"<app[^>]*>(.*?)</app>", a)
        if m:
            parts.append(f"active-app: {m.group(1)}")
    except SystemExit:
        pass
    return "\n".join(parts)


@mcp.tool()
def list_apps() -> str:
    """List the channels/apps installed on the active Roku (name and id)."""
    return "\n".join(f"{aid}: {label}" for aid, label in roku.list_apps(_state["ip"]))


@mcp.tool()
def launch_app(name: str) -> str:
    """Launch an app by name (e.g. 'netflix', 'youtube', 'disney', 'prime')."""
    ip = _state["ip"]
    aid, label = roku.find_app_id(ip, name)
    if not aid:
        return f"'{name}' is not installed. Call list_apps to see options."
    ok, detail = roku._post(ip, f"launch/{aid}")
    return f"Launched {label}" if ok else f"Failed: {detail}"


@mcp.tool()
def press_keys(keys: str) -> str:
    """Send one or more remote keys, space-separated.
    Valid: Home Back Up Down Left Right Select Play Rev Fwd
    Info Backspace Enter VolumeUp VolumeDown VolumeMute PowerOn PowerOff."""
    res = roku.send_keys(_state["ip"], keys.split())
    bad = [r for r in res if not r[1]]
    return f"Blocked: {bad[0][2]}" if bad else f"Sent: {keys}"


@mcp.tool()
def power_on() -> str:
    """Turn the TV on / wake the display."""
    ok, detail = roku._post(_state["ip"], "keypress/PowerOn")
    return "Powered on" if ok else f"Failed: {detail}"


@mcp.tool()
def power_off() -> str:
    """Turn the TV off (standby)."""
    ok, detail = roku._post(_state["ip"], "keypress/PowerOff")
    return "Powered off" if ok else f"Failed: {detail}"


@mcp.tool()
def search_and_play(query: str, select_first: bool = True) -> str:
    """Open the Roku home, type a show/movie name into search, and optionally select the first result."""
    ip = _state["ip"]
    roku.send_keys(ip, ["Home"])
    roku.time.sleep(1)
    res = roku.type_text(ip, query)
    bad = [r for r in res if not r[1]]
    if bad:
        return f"Blocked: {bad[0][2]}"
    if select_first:
        roku.time.sleep(0.6)
        roku.send_keys(ip, ["Select"])
    return f"Searched for '{query}'" + (" and selected first result" if select_first else "")


if __name__ == "__main__":
    mcp.run()
