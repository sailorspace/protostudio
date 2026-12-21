import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

import web_app


@pytest.fixture
def dashboard():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), web_app.WebHandler)
    thread = threading.Thread(target=httpd.serve_forever)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    thread.join()
    httpd.server_close()


def test_homepage_serves_dashboard(dashboard):
    with urlopen(dashboard) as response:
        page = response.read().decode("utf-8")

    assert response.status == 200
    assert "Your lighting" in page
    assert "Discover devices" in page


def test_power_endpoint_rejects_invalid_ip(dashboard):
    request = Request(
        f"{dashboard}/api/devices/not-an-ip/power",
        data=json.dumps({"on": True}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with pytest.raises(HTTPError) as error:
        urlopen(request)

    assert error.value.code == 400
    assert "IPv4 or IPv6" in error.value.read().decode()


def test_color_settings_endpoint_uses_rgb_values(dashboard):
    request = Request(
        f"{dashboard}/api/devices/192.168.1.45/settings",
        data=json.dumps(
            {"mode": "color", "color": "#ff7800", "brightness": 128}
        ).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with patch.object(
        web_app.server, "turn_on_bulb", AsyncMock(return_value="OK")
    ) as turn_on:
        with urlopen(request) as response:
            result = json.loads(response.read())

    assert response.status == 200
    assert result == {"message": "OK"}
    turn_on.assert_awaited_once_with(
        "192.168.1.45",
        brightness=128,
        r=255,
        g=120,
        b=0,
    )


def test_discovery_uses_wifi_broadcast_and_saved_names(tmp_path):
    bulb = SimpleNamespace(ip="192.168.1.45", mac="AA:BB:CC:DD:EE:FF")
    bulbs_file = tmp_path / "bulbs.json"
    bulbs_file.write_text(json.dumps({"desk": bulb.ip}), encoding="utf-8")

    with (
        patch.object(web_app.server, "BULBS_FILE", bulbs_file),
        patch.object(
            web_app.discovery, "discover_lights", AsyncMock(return_value=[bulb])
        ) as discover,
    ):
        devices = web_app.discover_devices()

    discover.assert_awaited_once_with(
        broadcast_space="255.255.255.255",
        wait_time=5.0,
    )
    assert devices == [
        {"ip": bulb.ip, "mac": bulb.mac, "name": "Desk"}
    ]
