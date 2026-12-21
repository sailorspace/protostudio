import asyncio
import sys

from pywizlight import PilotBuilder, wizlight


async def control_bulb(ip: str) -> None:
    bulb = wizlight(ip)
    print("Turning bulb ON...")
    await bulb.turn_on(PilotBuilder(brightness=255, colortemp=3000))
    await asyncio.sleep(3)
    print("Turning bulb OFF...")
    await bulb.turn_off()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: uv run python control_bulb.py <bulb-ip>")
    asyncio.run(control_bulb(sys.argv[1]))
