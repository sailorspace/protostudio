import ipaddress
import json
from pathlib import Path

from fastmcp import FastMCP
from pywizlight import PilotBuilder, discovery, wizlight


mcp = FastMCP("WiZ Smart Lights")
BULBS_FILE = Path(__file__).with_name("bulbs.json")


def _validate_ip(ip: str) -> str:
    try:
        return str(ipaddress.ip_address(ip))
    except ValueError as exc:
        raise ValueError(f"Invalid IP address: {ip}") from exc


def _validate_brightness(brightness: int) -> int:
    if not 10 <= brightness <= 255:
        raise ValueError("brightness must be between 10 and 255")
    return brightness


def _validate_rgb(r: int, g: int, b: int) -> tuple[int, int, int]:
    values = (r, g, b)
    if any(value < 0 or value > 255 for value in values):
        raise ValueError("RGB values must be between 0 and 255")
    return values


def resolve_bulb_ip(name_or_ip: str) -> str:
    try:
        return _validate_ip(name_or_ip)
    except ValueError:
        pass

    if BULBS_FILE.exists():
        with BULBS_FILE.open(encoding="utf-8") as bulb_file:
            bulbs = json.load(bulb_file)
        ip = bulbs.get(name_or_ip.lower())
        if ip:
            return _validate_ip(ip)

    raise ValueError(
        f"Unknown bulb name '{name_or_ip}'. Add it to bulbs.json or provide an IP address."
    )


@mcp.tool()
async def discover_bulbs(
    broadcast_space: str = "192.168.1.255",
) -> str:
    """Discover WiZ bulbs on the local network."""
    _validate_ip(broadcast_space)
    bulbs = await discovery.discover_lights(
        broadcast_space=broadcast_space,
        wait_time=5.0,
    )
    if not bulbs:
        return (
            "No WiZ bulbs found. Ensure your PC and bulbs share the same Wi-Fi "
            "network."
        )

    return "Found bulbs:\n" + "\n".join(
        f"IP: {bulb.ip} (MAC: {bulb.mac})" for bulb in bulbs
    )


@mcp.tool()
async def turn_on_bulb(
    ip: str,
    brightness: int = 255,
    colortemp: int = 3000,
    r: int | None = None,
    g: int | None = None,
    b: int | None = None,
) -> str:
    """Turn on a bulb by IP or room name with brightness, color temperature, or RGB."""
    ip = resolve_bulb_ip(ip)
    brightness = _validate_brightness(brightness)

    if any(channel is not None for channel in (r, g, b)):
        if r is None or g is None or b is None:
            raise ValueError("RGB requires r, g, and b values")
        rgb = _validate_rgb(r, g, b)
        pilot = PilotBuilder(rgb=rgb, brightness=brightness)
        mode = f"RGB ({rgb[0]}, {rgb[1]}, {rgb[2]})"
    else:
        if not 2200 <= colortemp <= 6500:
            raise ValueError("colortemp must be between 2200 and 6500 Kelvin")
        pilot = PilotBuilder(colortemp=colortemp, brightness=brightness)
        mode = f"{colortemp}K"

    await wizlight(ip).turn_on(pilot)
    return f"Turned ON bulb at {ip} at brightness {brightness} using {mode}."


@mcp.tool()
async def turn_off_bulb(ip: str) -> str:
    """Turn off a bulb by IP or room name."""
    ip = resolve_bulb_ip(ip)
    await wizlight(ip).turn_off()
    return f"Turned OFF bulb at {ip}."


@mcp.tool()
async def turn_off_all_bulbs(
    broadcast_space: str = "192.168.1.255",
) -> str:
    """Discover WiZ bulbs on the local network and turn each one off."""
    _validate_ip(broadcast_space)
    bulbs = await discovery.discover_lights(
        broadcast_space=broadcast_space,
        wait_time=5.0,
    )
    if not bulbs:
        return "No WiZ bulbs found."

    for bulb in bulbs:
        await bulb.turn_off()
    return f"Turned OFF {len(bulbs)} WiZ bulb(s)."


@mcp.tool()
async def set_scene_bulb(ip: str, scene: int, brightness: int = 255) -> str:
    """Set a bulb scene by IP or room name."""
    ip = resolve_bulb_ip(ip)
    brightness = _validate_brightness(brightness)
    if scene < 1:
        raise ValueError("scene must be a positive WiZ scene ID")
    await wizlight(ip).turn_on(PilotBuilder(scene=scene, brightness=brightness))
    return f"Set scene {scene} on bulb at {ip}."


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
