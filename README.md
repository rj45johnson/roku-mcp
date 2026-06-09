# roku-mcp

Control a Roku TV from the command line **and** from any MCP client (Claude, etc.) over your local network — no cloud, no Roku account, no API keys. Pure [Roku ECP](https://developer.roku.com/docs/developer-program/dev-tools/external-control-api.md) on port 8060.

- 🔌 **Zero cloud** — talks directly to the TV on your LAN
- 🐍 **Stdlib-only CLI** — `roku.py` has no dependencies
- 🤖 **MCP server** — `roku_mcp.py` exposes 9 tools to Claude and other MCP clients
- 🔎 **Auto-discovery** — finds Rokus via SSDP, falls back to a subnet probe

## Quick start (CLI)

```bash
python roku.py discover                 # find Rokus on your network
python roku.py info                     # device name, model, power state
python roku.py launch netflix           # open an app by name
python roku.py search "The Bear"        # global search + select first result
python roku.py key Down Down Select      # raw remote keys
```

Set a default device so you can skip `--ip`:

```bash
# Windows
setx ROKU_IP 192.168.1.50
# macOS/Linux
export ROKU_IP=192.168.1.50
```

## MCP server (Claude Desktop / Claude Code)

```bash
pip install "mcp[cli]"
```

Add to your MCP config (`.mcp.json` for Claude Code, or the Claude Desktop config):

```json
{
  "mcpServers": {
    "roku": {
      "command": "python",
      "args": ["/path/to/roku_mcp.py"],
      "env": { "ROKU_IP": "192.168.1.50" }
    }
  }
}
```

Then just ask: *"launch Netflix on the Roku"* or *"search for The Bear on the TV."*

**Tools:** `discover_rokus`, `set_device`, `get_status`, `list_apps`, `launch_app`, `press_keys`, `power_on`, `power_off`, `search_and_play`.

## Heads-up: enable local control on the TV

Control commands (launch/navigate/power) require the TV's local API to be open:

> **Settings → System → Advanced system settings → Control by mobile apps → Network access → Default**

If it's set to *Limited*, status queries work but commands return `403 Forbidden`. This is a Roku firmware setting — there is no bypass, and this tool doesn't attempt one.

## License

MIT
