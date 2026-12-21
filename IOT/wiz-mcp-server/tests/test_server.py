from unittest.mock import AsyncMock, patch

import pytest

import server


@pytest.mark.asyncio
async def test_discover_bulbs():
    bulb = type("Bulb", (), {"ip": "192.168.1.45", "mac": "AA:BB:CC:DD:EE:FF"})()

    with patch.object(server.discovery, "discover_lights", AsyncMock(return_value=[bulb])):
        result = await server.discover_bulbs()

    assert "192.168.1.45" in result
    assert "AA:BB:CC:DD:EE:FF" in result


@pytest.mark.asyncio
async def test_turn_on_bulb_uses_rgb():
    bulb = type("Bulb", (), {"turn_on": AsyncMock()})()

    with patch.object(server, "wizlight", return_value=bulb):
        result = await server.turn_on_bulb(
            "192.168.1.45",
            128,
            3000,
            0,
            120,
            255,
        )

    assert "192.168.1.45" in result
    bulb.turn_on.assert_awaited_once()


@pytest.mark.asyncio
async def test_turn_off_room_name():
    bulb = type("Bulb", (), {"turn_off": AsyncMock()})()

    with patch.object(server, "wizlight", return_value=bulb):
        result = await server.turn_off_bulb("desk")

    assert "192.168.1.45" in result
    bulb.turn_off.assert_awaited_once()


def test_invalid_brightness():
    with pytest.raises(ValueError, match="10 and 255"):
        server._validate_brightness(9)
