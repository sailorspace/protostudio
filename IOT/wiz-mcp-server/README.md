## WiZ MCP Server

This project provides local discovery and control of WiZ smart bulbs.

```bash
uv sync
uv run python control_bulb.py 192.168.1.45
uv run python -m pywizlight.cli discover
uv run server.py
```

For VS Code, `.vscode/mcp.json` registers `wiz-lights` over stdio. Configure
bulb names in `bulbs.json`.