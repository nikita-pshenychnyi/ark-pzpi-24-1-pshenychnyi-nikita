"""HTTP/JSON client of the server API for the IoT device."""
import json

try:  # MicroPython on ESP32
    import urequests as _http
except ImportError:  # CPython: emulation mode
    _http = None
    import ssl
    import urllib.error
    import urllib.request


class ServerUnavailable(Exception):
    """No connection to the server: the device keeps working offline."""


class ServerError(Exception):
    """The server rejected the request (HTTP 4xx/5xx)."""

    def __init__(self, status, detail):
        super().__init__("HTTP {}: {}".format(status, detail))
        self.status = status
        self.detail = detail


def urllib_transport(method, url, body, headers, ca_file=""):
    """Send a request with the standard library; returns (status, parsed JSON).

    For HTTPS the server certificate is verified, with `ca_file` when it is self-signed.
    """
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    context = ssl.create_default_context(cafile=ca_file or None) \
        if url.startswith("https") else None
    try:
        with urllib.request.urlopen(request, timeout=5, context=context) as response:
            return response.status, json.loads(response.read() or b"null")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"null")
    except (urllib.error.URLError, OSError) as error:
        raise ServerUnavailable(str(error))


def urequests_transport(method, url, body, headers):
    """Send a request with urequests on the microcontroller."""
    try:
        response = _http.request(method, url, json=body, headers=headers)
    except OSError as error:
        raise ServerUnavailable(str(error))
    try:
        return response.status_code, response.json()
    finally:
        response.close()


class ServerClient:
    """Calls of the /api/iot endpoints with the device token."""

    def __init__(self, config, transport=None):
        self.config = config
        self.transport = transport or (urequests_transport if _http else self._urllib)

    def _urllib(self, method, url, body, headers):
        return urllib_transport(method, url, body, headers, self.config.get("ca_file"))

    def _call(self, method, path, body=None):
        headers = {"Content-Type": "application/json",
                   "X-Device-Token": self.config.get("device_token"),
                   "Accept-Language": self.config.get("language")}
        url = self.config.get("server_url").rstrip("/") + path
        status, payload = self.transport(method, url, body, headers)
        if status >= 400:
            detail = payload.get("detail") if isinstance(payload, dict) else payload
            raise ServerError(status, detail)
        return payload

    def kit_path(self, suffix):
        return "/api/iot/kits/{}/{}".format(self.config.get("kit_id"), suffix)

    def fetch_config(self):
        return self._call("GET", self.kit_path("config"))

    def upload_readings(self, readings):
        return self._call("POST", self.kit_path("readings"), {"readings": readings})

    def report_return(self, scanned_uids, case_temperature_c):
        return self._call("POST", self.kit_path("return"), {
            "scanned_uids": scanned_uids, "case_temperature_c": case_temperature_c})
