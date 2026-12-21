import argparse
import asyncio
import ipaddress
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

from pywizlight import discovery

import server


WEB_ROOT = Path(__file__).with_name("web")
MAX_REQUEST_SIZE = 16384
DEFAULT_BROADCAST = "192.168.1.255"
CHAT_SYSTEM_PROMPT = """You are a helpful assistant for controlling WiZ lights.
Only respond with a JSON object containing "reply" (a short user-facing string)
and "action" (null or one action object). Never include markdown.
Supported actions:
{"type":"power","device":"exact device name or IP","on":true or false}
{"type":"settings","device":"exact device name or IP","mode":"color","color":"#rrggbb","brightness":10-255}
{"type":"settings","device":"exact device name or IP","mode":"temperature","colortemp":2200-6500,"brightness":10-255}
Only use devices in the supplied device list. If the device or details are unclear,
ask a question in "reply" and set "action" to null. Do not claim an action happened;
the application will report its result."""


def discover_devices(broadcast_space: str = DEFAULT_BROADCAST) -> list[dict[str, str]]:
    broadcast_space = str(ipaddress.ip_address(broadcast_space))
    bulbs = asyncio.run(
        discovery.discover_lights(broadcast_space=broadcast_space, wait_time=5.0)
    )
    saved_names = {}
    if server.BULBS_FILE.exists():
        with server.BULBS_FILE.open(encoding="utf-8") as bulb_file:
            saved_names = {
                ip: name.title() for name, ip in json.load(bulb_file).items()
            }

    return [
        {
            "ip": str(ipaddress.ip_address(bulb.ip)),
            "mac": str(bulb.mac),
            "name": saved_names.get(bulb.ip, "WiZ light"),
        }
        for bulb in bulbs
    ]


def _call_chat_model(
    assistant: str,
    message: str,
    history: list[dict[str, str]],
    devices: list[dict[str, str]],
) -> dict:
    system_message = (
        f"{CHAT_SYSTEM_PROMPT}\nAvailable discovered devices:\n"
        f"{json.dumps([{'name': item['name'], 'ip': item['ip']} for item in devices])}"
    )
    if assistant == "ollama":
        base_url = os.environ.get(
            "OLLAMA_BASE_URL", "http://127.0.0.1:11434"
        ).rstrip("/")
        model = os.environ.get("OLLAMA_MODEL", "llama3.2")
        url = f"{base_url}/api/chat"
        request_body = {
            "model": model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system_message},
                *history,
                {"role": "user", "content": message},
            ],
        }
        response_path = ("message", "content")
    elif assistant == "gpt":
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("Set OPENAI_API_KEY to use GPT Assist.")
        base_url = os.environ.get(
            "OPENAI_BASE_URL", "https://api.openai.com/v1"
        ).rstrip("/")
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        url = f"{base_url}/chat/completions"
        request_body = {
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_message},
                *history,
                {"role": "user", "content": message},
            ],
        }
        response_path = ("choices", 0, "message", "content")
    else:
        raise ValueError("assistant must be 'ollama' or 'gpt'")

    headers = {"Content-Type": "application/json"}
    if assistant == "gpt":
        headers["Authorization"] = f"Bearer {api_key}"
    request = Request(
        url,
        data=json.dumps(request_body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            result = json.loads(response.read())
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Assistant request failed ({exc.code}): {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not connect to {assistant} assistant: {exc}") from exc

    try:
        content = result
        for key in response_path:
            content = content[key]
        parsed = json.loads(content)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError("The assistant returned an invalid response.") from exc
    if (
        not isinstance(parsed, dict)
        or not isinstance(parsed.get("reply"), str)
        or len(parsed["reply"]) > 2000
        or not isinstance(parsed.get("action"), (dict, type(None)))
    ):
        raise RuntimeError(
            "The assistant response must include a reply (up to 2000 characters) "
            "and action fields."
        )
    return parsed


def _validated_chat_devices(payload: dict) -> list[dict[str, str]]:
    devices = payload.get("devices")
    if not isinstance(devices, list) or len(devices) > 32:
        raise ValueError("Discover devices before using chat.")
    validated = []
    for device in devices:
        if not isinstance(device, dict):
            raise ValueError("Invalid device list.")
        name, ip = device.get("name"), device.get("ip")
        if not isinstance(name, str) or not isinstance(ip, str):
            raise ValueError("Invalid device list.")
        validated.append({"name": name[:100], "ip": str(ipaddress.ip_address(ip))})
    if not validated:
        raise ValueError("Discover devices before using chat.")
    return validated


def _execute_chat_action(action: dict, devices: list[dict[str, str]]) -> str:
    action_type = action.get("type")
    target = action.get("device")
    if not isinstance(target, str):
        raise ValueError("The assistant must select a discovered device.")
    device = next(
        (
            item
            for item in devices
            if target.casefold() in (item["name"].casefold(), item["ip"].casefold())
        ),
        None,
    )
    if device is None:
        raise ValueError("The assistant selected a device that was not discovered.")
    ip = device["ip"]

    if action_type == "power":
        state = action.get("on")
        if type(state) is not bool:
            raise ValueError("The assistant returned an invalid power action.")
        message = asyncio.run(
            server.turn_on_bulb(ip) if state else server.turn_off_bulb(ip)
        )
    elif action_type == "settings":
        brightness = action.get("brightness", 255)
        if type(brightness) is not int or not 10 <= brightness <= 255:
            raise ValueError("Brightness must be between 10 and 255.")
        mode = action.get("mode")
        if mode == "color":
            color = action.get("color")
            if not isinstance(color, str) or len(color) != 7 or color[0] != "#":
                raise ValueError("The assistant returned an invalid color.")
            try:
                red, green, blue = (
                    int(color[index : index + 2], 16) for index in (1, 3, 5)
                )
            except ValueError as exc:
                raise ValueError("The assistant returned an invalid color.") from exc
            message = asyncio.run(
                server.turn_on_bulb(
                    ip, brightness=brightness, r=red, g=green, b=blue
                )
            )
        elif mode == "temperature":
            colortemp = action.get("colortemp")
            if type(colortemp) is not int or not 2200 <= colortemp <= 6500:
                raise ValueError("Color temperature must be between 2200 and 6500K.")
            message = asyncio.run(
                server.turn_on_bulb(ip, brightness=brightness, colortemp=colortemp)
            )
        else:
            raise ValueError("The assistant returned an invalid settings action.")
    else:
        raise ValueError("The assistant returned an unsupported action.")
    return message


class WebHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict | list) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header") from exc
        if content_length < 0 or content_length > MAX_REQUEST_SIZE:
            raise ValueError("Request body is too large")
        try:
            payload = json.loads(self.rfile.read(content_length))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError("Request body must be valid JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError("Request body must be a JSON object")
        return payload

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            page = (WEB_ROOT / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return
        if path == "/api/devices":
            try:
                devices = discover_devices()
            except Exception as exc:
                self._send_json(502, {"error": str(exc)})
                return
            self._send_json(200, {"devices": devices})
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = unquote(urlparse(self.path).path)
        if path == "/api/chat":
            try:
                payload = self._read_json()
                assistant = payload.get("assistant")
                message = payload.get("message")
                if assistant not in ("ollama", "gpt"):
                    raise ValueError("assistant must be 'ollama' or 'gpt'")
                if (
                    not isinstance(message, str)
                    or not message.strip()
                    or len(message) > 1000
                ):
                    raise ValueError("message must contain 1 to 1000 characters")
                devices = _validated_chat_devices(payload)
                history = payload.get("history", [])
                if not isinstance(history, list) or len(history) > 10:
                    raise ValueError("Chat history is invalid.")
                clean_history = []
                for item in history:
                    if (
                        not isinstance(item, dict)
                        or item.get("role") not in ("user", "assistant")
                        or not isinstance(item.get("content"), str)
                        or len(item["content"]) > 1000
                    ):
                        raise ValueError("Chat history is invalid.")
                    clean_history.append(
                        {"role": item["role"], "content": item["content"]}
                    )
                result = _call_chat_model(
                    assistant, message.strip(), clean_history, devices
                )
                action_result = None
                if result["action"] is not None:
                    action_result = _execute_chat_action(result["action"], devices)
                self._send_json(
                    200,
                    {"reply": result["reply"], "action_result": action_result},
                )
            except (ValueError, TypeError) as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                self._send_json(502, {"error": str(exc)})
            return

        if path == "/api/discover":
            try:
                payload = self._read_json()
                devices = discover_devices(
                    payload.get("broadcast_space", DEFAULT_BROADCAST)
                )
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json(400, {"error": str(exc)})
                return
            except Exception as exc:
                self._send_json(502, {"error": str(exc)})
                return
            self._send_json(200, {"devices": devices})
            return

        parts = path.strip("/").split("/")
        if len(parts) != 4 or parts[:2] != ["api", "devices"]:
            self._send_json(404, {"error": "Not found"})
            return
        try:
            device_ip = str(ipaddress.ip_address(parts[2]))
            action = parts[3]
            payload = self._read_json()
            if action == "power":
                if payload.get("on") is True:
                    message = asyncio.run(server.turn_on_bulb(device_ip))
                elif payload.get("on") is False:
                    message = asyncio.run(server.turn_off_bulb(device_ip))
                else:
                    raise ValueError("'on' must be true or false")
            elif action == "settings":
                brightness = payload.get("brightness", 255)
                if type(brightness) is not int:
                    raise ValueError("brightness must be an integer")
                mode = payload.get("mode")
                if mode == "color":
                    color = payload.get("color")
                    if (
                        not isinstance(color, str)
                        or len(color) != 7
                        or not color.startswith("#")
                    ):
                        raise ValueError("color must be a hex value such as #ff8800")
                    red, green, blue = (
                        int(color[index : index + 2], 16) for index in (1, 3, 5)
                    )
                    message = asyncio.run(
                        server.turn_on_bulb(
                            device_ip,
                            brightness=brightness,
                            r=red,
                            g=green,
                            b=blue,
                        )
                    )
                elif mode == "temperature":
                    colortemp = payload.get("colortemp")
                    if type(colortemp) is not int:
                        raise ValueError("colortemp must be an integer")
                    message = asyncio.run(
                        server.turn_on_bulb(
                            device_ip,
                            brightness=brightness,
                            colortemp=colortemp,
                        )
                    )
                else:
                    raise ValueError("mode must be 'color' or 'temperature'")
            else:
                self._send_json(404, {"error": "Not found"})
                return
        except (ValueError, TypeError) as exc:
            self._send_json(400, {"error": str(exc)})
            return
        except Exception as exc:
            self._send_json(502, {"error": str(exc)})
            return
        self._send_json(200, {"message": message})

    def log_message(self, format: str, *args) -> None:
        print(f"{self.address_string()} - {format % args}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local WiZ light dashboard.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    with ThreadingHTTPServer(("127.0.0.1", args.port), WebHandler) as httpd:
        print(f"WiZ dashboard running at http://127.0.0.1:{args.port}")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopping WiZ dashboard.")


if __name__ == "__main__":
    main()
