# Roblox Studio MCP bridge

Helper scripts that expose Roblox Studio's built-in MCP server (`StudioMCP.exe`) to OpenCode/any stdio MCP client on Linux (Vinegar Flatpak + Wine).

## Files

| File | Purpose |
|---|---|
| `roblox-studio-mcp` | Shell wrapper that launches `StudioMCP.exe` inside the Vinegar Flatpak sandbox with the MCP Wine prefix. |
| `roblox-studio-mcp-broker.py` | Long-running broker process. Starts a single Studio MCP host, exposes its stdio stream on a user-private Unix socket (`$XDG_RUNTIME_DIR/roblox-studio-mcp.sock`, mode 0600), and forwards data to the currently connected client. Keeps one StudioMCP process alive to avoid Wine/wineserver instability. |
| `roblox-studio-mcp-relay` | Stdio MCP bridge used by OpenCode. Connects to the broker socket, starting `roblox-studio-mcp-host.service` via systemd if needed, and relays stdin/stdout. |
| `roblox-studio-mcp-host.service` | systemd user unit that keeps the broker running (`Restart=on-failure`). |

## Install on this machine

```bash
mkdir -p ~/.local/bin ~/.local/state ~/.config/systemd/user
install -m 755 tools/roblox-studio-mcp/roblox-studio-mcp ~/.local/bin/
install -m 755 tools/roblox-studio-mcp/roblox-studio-mcp-broker.py ~/.local/bin/
install -m 755 tools/roblox-studio-mcp/roblox-studio-mcp-relay ~/.local/bin/
install -m 644 tools/roblox-studio-mcp/roblox-studio-mcp-host.service ~/.config/systemd/user/

systemctl --user daemon-reload
systemctl --user enable --now roblox-studio-mcp-host.service
```

The scripts contain `/home/slim/.local/bin` paths in the broker and systemd unit; adjust those if your username or install location differs.

## OpenCode config

Add the relay as a local MCP server in `~/.config/opencode/opencode.json`:

```json
{
  "mcp": {
    "servers": {
      "robloxstudio": {
        "type": "local",
        "command": ["/home/slim/.local/bin/roblox-studio-mcp-relay"],
        "timeout": 30000
      }
    }
  }
}
```

## Runtime

- Requires the Vinegar Flatpak (`org.vinegarhq.Vinegar`) with Roblox Studio's MCP build installed (a `StudioMCP.exe` under `$XDG_DATA_HOME/vinegar/versions/version-*`) and the `$XDG_DATA_HOME/vinegar/prefixes/mcp` Wine prefix.
- Logs: `~/.local/state/roblox-studio-mcp-host.log` and `~/.local/state/roblox-studio-mcp-broker.log`.
- The socket is restricted to the current user (`0600`) and lives in the user runtime directory.
