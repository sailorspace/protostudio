import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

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


def test_homepage_chat_window_supports_dragging(dashboard):
    with urlopen(dashboard) as response:
        page = response.read().decode("utf-8")

    assert 'id="chat-head"' in page
    assert "pointerdown" in page
    assert "pointermove" in page
    assert "setPointerCapture" in page
    assert "clampChatPosition" in page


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
        broadcast_space="192.168.1.255",
        wait_time=5.0,
    )
    assert devices == [
        {"ip": bulb.ip, "mac": bulb.mac, "name": "Desk"}
    ]


def test_chat_endpoint_executes_power_action_for_discovered_device(dashboard):
    request = Request(
        f"{dashboard}/api/chat",
        data=json.dumps(
            {
                "assistant": "ollama",
                "message": "Turn off the desk light",
                "devices": [{"name": "Desk", "ip": "192.168.1.45"}],
            }
        ).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with (
        patch.object(
            web_app,
            "_call_chat_model",
            return_value={
                "reply": "Turning it off.",
                "action": {"type": "power", "device": "Desk", "on": False},
            },
        ),
        patch.object(
            web_app.server, "turn_off_bulb", AsyncMock(return_value="Turned OFF.")
        ) as turn_off,
    ):
        with urlopen(request) as response:
            result = json.loads(response.read())

    assert response.status == 200
    assert result == {
        "reply": "Turning it off.",
        "action_result": "Turned OFF.",
    }
    turn_off.assert_awaited_once_with("192.168.1.45")


def test_chat_endpoint_rejects_action_for_undiscovered_device(dashboard):
    request = Request(
        f"{dashboard}/api/chat",
        data=json.dumps(
            {
                "assistant": "gpt",
                "message": "Turn on the kitchen light",
                "devices": [{"name": "Desk", "ip": "192.168.1.45"}],
            }
        ).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with (
        patch.object(
            web_app,
            "_call_chat_model",
            return_value={
                "reply": "Turning on the kitchen light.",
                "action": {"type": "power", "device": "Kitchen", "on": True},
            },
        ),
        patch.object(web_app.server, "turn_on_bulb", AsyncMock()) as turn_on,
        pytest.raises(HTTPError) as error,
    ):
        urlopen(request)

    assert error.value.code == 400
    assert "not discovered" in error.value.read().decode()
    turn_on.assert_not_awaited()


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        (
            {
                "type": "settings",
                "device": "Desk",
                "mode": "color",
                "color": "#ff7800",
                "brightness": 128,
            },
            {"brightness": 128, "r": 255, "g": 120, "b": 0},
        ),
        (
            {
                "type": "settings",
                "device": "Desk",
                "mode": "temperature",
                "colortemp": 3000,
            },
            {"brightness": 255, "colortemp": 3000},
        ),
    ],
)
def test_chat_settings_action_uses_existing_light_control(action, expected):
    with patch.object(
        web_app.server, "turn_on_bulb", AsyncMock(return_value="OK")
    ) as turn_on:
        result = web_app._execute_chat_action(
            action, [{"name": "Desk", "ip": "192.168.1.45"}]
        )

    assert result == "OK"
    turn_on.assert_awaited_once_with("192.168.1.45", **expected)


@pytest.mark.parametrize("assistant", ["ollama", "gpt"])
def test_chat_model_uses_selected_provider_and_device_context(
    assistant, monkeypatch
):
    provider_response = (
        {"message": {"content": json.dumps({"reply": "OK", "action": None})}}
        if assistant == "ollama"
        else {
            "choices": [
                {"message": {"content": json.dumps({"reply": "OK", "action": None})}}
            ]
        }
    )
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(
        provider_response
    ).encode()
    with patch.object(web_app, "urlopen", return_value=response) as open_url:
        if assistant == "gpt":
            monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        result = web_app._call_chat_model(
            assistant,
            "Turn on Desk",
            [],
            [{"name": "Desk", "ip": "192.168.1.45"}],
        )

    request = open_url.call_args.args[0]
    request_body = json.loads(request.data)
    assert result == {"reply": "OK", "action": None}
    assert request.full_url.endswith(
        "/api/chat" if assistant == "ollama" else "/v1/chat/completions"
    )
    assert "Desk" in request_body["messages"][0]["content"]
