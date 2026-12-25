"""HTTP client for coolercontrold REST API."""

import os

import click
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DEFAULT_BASE = "https://localhost:11987"
TOKEN_PATH = os.path.expanduser("~/.config/coolerctl/token")
SESSION = requests.Session()
# why: the daemon serves a certificate it signed itself
SESSION.verify = False


class ApiError(click.ClickException):
    """API call failed."""


def _load_token() -> str | None:
    """Load saved bearer token from disk."""
    if os.path.isfile(TOKEN_PATH):
        with open(TOKEN_PATH) as f:
            return f.read().strip()
    return os.environ.get("COOLERCONTROL_TOKEN")


def _reason(response: requests.Response) -> str:
    try:
        return response.json()["error"]
    except (ValueError, KeyError, TypeError):
        return response.text


def send(
    method: str,
    path: str,
    base: str = DEFAULT_BASE,
    timeout: float | None = 10,
    **kwargs,
) -> requests.Response:
    """Send one request, with the saved token unless the call brings its own credentials."""
    headers = dict(kwargs.pop("headers", {}))
    token = _load_token()
    if token and "Authorization" not in headers:
        headers["Authorization"] = f"Bearer {token}"
    try:
        response = SESSION.request(
            method, f"{base}{path}", timeout=timeout, headers=headers, **kwargs
        )
    except requests.ConnectionError:
        raise ApiError(
            f"Cannot connect to coolercontrold at {base}. Is the daemon running?"
        ) from None
    if response.status_code not in (200, 204):
        raise ApiError(f"API error {response.status_code}: {_reason(response)}")
    return response


def api(
    method: str, path: str, base: str = DEFAULT_BASE, **kwargs
) -> dict | list | None:
    """Make an API call to coolercontrold."""
    try:
        return send(method, path, base, **kwargs).json()
    except ValueError:
        return None


def api_raw(method: str, path: str, base: str = DEFAULT_BASE, **kwargs) -> str:
    """Make an API call returning raw text."""
    return send(method, path, base, **kwargs).text


def send_image(
    method: str, path: str, image_path: str, base: str = DEFAULT_BASE, **fields
) -> requests.Response:
    """Send an image in the form every LCD image route reads."""
    with open(image_path, "rb") as image:
        return send(
            method,
            path,
            base,
            timeout=30,
            files={"images[]": (os.path.basename(image_path), image)},
            data={"mode": "image", **fields},
        )


def latest_statuses(
    status_reply: dict | None, devices_reply: dict | None
) -> list[dict]:
    names = {
        device["uid"]: device.get("name", device["uid"])
        for device in (devices_reply or {}).get("devices", [])
    }
    return [
        {
            "uid": device["uid"],
            "name": names.get(device["uid"], device["uid"]),
            "type": device.get("type", ""),
            "status": (device.get("status_history") or [{}])[-1],
        }
        for device in (status_reply or {}).get("devices", [])
    ]


def device_statuses(base: str = DEFAULT_BASE) -> list[dict]:
    return latest_statuses(
        api("POST", "/status", base, json={}), api("GET", "/devices", base)
    )
