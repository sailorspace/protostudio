## WiZ MCP Server

This project provides local discovery and control of WiZ smart bulbs.

## Setup

```bash
uv sync
```

Your computer and WiZ bulbs should be connected to the same local network.
Discover your bulbs first and note the IP address shown in the output.

## Web dashboard

Start the local dashboard:

```bash
cd .\IOT\wiz-mcp-server\      
uv run python web_app.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) to discover devices and
control power, brightness, RGB color, and white color temperature. The
dashboard binds to localhost only. Stop it with `Ctrl+C`.

## Command line

```bash
uv run python -m pywizlight.cli discover
uv run python -m pywizlight.cli on 192.168.1.45
uv run python -m pywizlight.cli off 192.168.1.45
```

Replace `192.168.1.45` with the IP address of your bulb. The `on` command
accepts optional settings, for example:

```bash
uv run python -m pywizlight.cli on 192.168.1.45 --brightness 180 --kelvin 3000
uv run python -m pywizlight.cli on 192.168.1.45 --rgb 255,80,0
```

For a quick connection test, `control_bulb.py` turns the bulb on at full
brightness and 3000K, waits three seconds, then turns it off. It does not leave
the bulb on:

```bash
uv run python control_bulb.py 192.168.1.45
```

## MCP server

Start the MCP server for VS Code integration:

```bash
uv run python server.py
```

The server waits for VS Code to call its tools; starting it does not itself
control a bulb. `.vscode/mcp.json` registers `wiz-lights` over stdio. Configure
bulb names in `bulbs.json`.

## discovery first 
uv run python -m pywizlight.cli discover
uv run python control_bulb.py <bulb-ip> 
<!-- The script connects to that bulb, turns it on at full brightness and 3000K, waits three seconds, then turns it off. It’s a quick connection test—not a discovery command or a way to leave the bulb on.-->

uv run server.py
<!--starts your MCP server and keeps it running so VS Code can connect to it. It registers tools like turn_off_bulb and discover_bulbs, then waits for requests. It doesn’t control a bulb just by starting; a bulb command happens when VS Code invokes one of those tools.-->
uv run python -m pywizlight.cli on 192.168.1.3
uv run python -m pywizlight.cli off 192.168.1.3

e.g agent commands - "Turn on the bulb at 192.168.1.3 "

## web based app run 
uv run python web_app.py

## Remote Control Architecture (Tailscale + MCP)

```mermaid
flowchart TB
    subgraph Office["Office / Remote Location"]
        App["Your App / AI Agent<br/>(Natural Language → MCP JSON-RPC)"]
        TS_Office["Tailscale Client<br/>(IP: 100.85.10.50)"]
        App -->|"1. HTTP POST http://100.85.10"| TS_Office
    end

    subgraph Home["Home Network (LAN: 192.168.1.x)"]
        subgraph HomePC["Home Windows Laptop (IP: 100.85.10.20)"]
            TS_Home["Tailscale Client"]
            MCP["wiz-lights MCP Server<br/>(Python FastMCP + pywizlight)"]
            TS_Home -->|"3. Routes to local port 8000"| MCP
        end

        Bulb1["WiZ Bulb 1<br/>192.168.1.2"]
        Bulb2["WiZ Bulb 2<br/>192.168.1.3"]

        MCP -->|"4. Local Wi-Fi UDP (Port 38899)"| Bulb1
        MCP -->|"4. Local Wi-Fi UDP (Port 38899)"| Bulb2
    end

    TS_Office <==>|"2. Encrypted WireGuard Tunnel<br/>(No Router Port Forwarding)"| TS_Home
```
