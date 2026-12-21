import argparse
import asyncio
import ipaddress
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from pywizlight import discovery

import server


WEB_ROOT = Path(__file__).with_name("web")
MAX_REQUEST_SIZE = 4096
DEFAULT_BROADCAST = "192.168.1.255"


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
