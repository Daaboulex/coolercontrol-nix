"""Every request coolerctl sends is one the packaged daemon's own API document describes."""

import io
import json
import os
import re
import sys
from urllib.parse import parse_qs, urlsplit

import click
import jsonschema
import pytest
import requests
from click.testing import CliRunner

from coolerctl import api as client
from coolerctl import cli
from coolerctl.test_coolerctl import REPLIES

with open(os.environ["COOLERCONTROL_OPENAPI"]) as document_file:
    DOCUMENT = json.load(document_file)

BASE = "https://daemon.invalid"
SESSION_COOKIE = ("id", "session")


def sample(schema):
    """The smallest value a schema allows, with one entry in every list."""
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[1]
        return sample(DOCUMENT["components"]["schemas"][name])
    if "const" in schema:
        return schema["const"]
    if "enum" in schema:
        return schema["enum"][0]
    fields = {}
    for part in (
        *schema.get("allOf", []),
        *schema.get("oneOf", [])[:1],
        *schema.get("anyOf", [])[:1],
    ):
        value = sample(part)
        if not isinstance(value, dict):
            return value
        fields |= value
    kinds = schema.get("type", "object")
    kind = kinds if isinstance(kinds, str) else kinds[0]
    if kind == "object":
        properties = schema.get("properties", {})
        return fields | {
            name: sample(properties[name]) for name in schema.get("required", [])
        }
    if kind == "array":
        return [
            sample(part) for part in schema.get("prefixItems", [schema.get("items")])
        ]
    if kind == "string":
        return "2026-01-02T03:04:05Z" if schema.get("format") == "date-time" else "x"
    return {"boolean": True, "null": None}.get(kind, 1)


def reply_to(method, path):
    content = operation(method, path)["responses"]["200"].get("content", {})
    if "application/json" not in content:
        return None
    return sample(content["application/json"]["schema"])


def request_sample(method, path):
    body = operation(method, path)["requestBody"]["content"]["application/json"]
    return sample(body["schema"])


STATE = {
    "custom_sensors": [],
    "functions": [],
    "profiles": [],
    "modes": [],
    "devices": [],
    "alerts": [],
    "settings": {},
}

LOCAL = {"auth token", "auth status", "auth clear"}

COMMANDS = {
    "acknowledge": [[]],
    "apply": [["state.json"]],
    "alerts create": [
        ["Hot", "--min", "0", "--max", "90", "--device", "dev", "--channel", "temp1"]
    ],
    "alerts delete": [["x", "--yes"]],
    "alerts list": [[]],
    "alerts update": [["x", "--max", "80"], ["x", "--from-json", "alert.json"]],
    "auth login": [["--password", "secret"]],
    "auth set-password": [["--current-password", "secret", "--new-password", "new"]],
    "auth verify": [[]],
    "custom-sensors create": [
        ["hottest", "--source", "dev:temp1", "--source", "dev:temp2:3"]
    ],
    "custom-sensors delete": [["hottest", "--yes"]],
    "custom-sensors list": [[]],
    "custom-sensors show": [["hottest"]],
    "custom-sensors update": [["sensor.json"]],
    "detect": [[], ["--load-modules"]],
    "devices asetek690": [["dev", "--legacy"]],
    "devices list": [[]],
    "devices reset-channel": [["dev", "fan1"]],
    "devices set-lcd": [
        ["dev", "lcd", "--mode", "liquid", "--brightness", "50", "--orientation", "90"]
    ],
    "devices set-lighting": [["dev", "ring", "--mode", "fixed", "--color", "1,2,3"]],
    "devices set-manual": [["dev", "fan1", "50"]],
    "devices set-profile": [["dev", "fan1", "profile"]],
    "devices set-pwm": [["dev", "fan1", "1"]],
    "devices settings": [["dev"]],
    "export-config": [[]],
    "fan": [["dev", "fan1", "50"]],
    "fans": [[]],
    "functions create": [
        ["Smooth"],
        ["Slow", "--type", "Standard", "--response-delay", "3", "--deviance", "2"],
    ],
    "functions delete": [["function", "--yes"]],
    "functions list": [[]],
    "functions order": [["x"]],
    "functions update": [
        ["x", "--duty-min", "3"],
        ["x", "--from-json", "function.json"],
    ],
    "handshake": [[]],
    "health": [[]],
    "lcd clear-shutdown-image": [["dev", "lcd"]],
    "lcd download-image": [["dev", "lcd", "saved.png"]],
    "lcd set-shutdown-image": [["dev", "lcd", "image.png"]],
    "lcd upload-image": [["dev", "lcd", "image.png"]],
    "logs": [[]],
    "modes activate": [["mode"]],
    "modes active": [[]],
    "modes create": [["Quiet"]],
    "modes delete": [["mode", "--yes"]],
    "modes duplicate": [["mode"]],
    "modes list": [[]],
    "modes order": [["x"]],
    "modes set-settings": [["mode"]],
    "modes show": [["mode"]],
    "modes update": [["mode", "--name", "Loud"]],
    "plugins config": [["plugin"]],
    "plugins lib": [[]],
    "plugins list": [[]],
    "plugins ui-check": [["plugin"]],
    "plugins ui-file": [["plugin", "index.html"]],
    "plugins update-config": [["plugin", "settings.json"]],
    "profiles create": [
        [
            "Curve",
            "--speed-profile",
            "30:20,80:100",
            "--temp-source",
            "dev:temp1",
            "--function",
            "function",
        ],
        ["Half", "--type", "Fixed", "--speed-fixed", "50"],
    ],
    "profiles delete": [["profile", "--yes"]],
    "profiles list": [[]],
    "profiles order": [["x"]],
    "profiles update": [
        ["x", "--name", "New"],
        ["x", "--from-json", "profile.json"],
    ],
    "settings devices": [[], ["--uid", "dev"]],
    "settings show": [[]],
    "settings ui": [[]],
    "settings update": [
        [
            "--startup-delay",
            "4",
            "--apply-on-boot",
            "--poll-rate",
            "1",
            "--liquidctl-integration",
        ],
        ["--from-json", "settings.json"],
    ],
    "settings update-device": [["dev", "device.json"]],
    "settings update-ui": [["ui.json"]],
    "shutdown": [[]],
    "status": [[], ["--device", "dev", "--channel", "fan1"]],
    "temps": [[]],
    "thinkpad-fan-control": [["--enable"]],
    "tokens create": [[]],
    "tokens delete": [["token"]],
    "tokens list": [[]],
    "watch-alerts": [[]],
    "watch-logs": [[]],
    "watch-modes": [[]],
    "watch-status": [[]],
}


def leaves(command, path=()):
    if isinstance(command, click.Group):
        for name, child in command.commands.items():
            yield from leaves(child, (*path, name))
    else:
        yield " ".join(path), command


def operation(method, path):
    exact = DOCUMENT["paths"].get(path)
    for template, item in [(path, exact), *DOCUMENT["paths"].items()]:
        pattern = re.sub(r"\\\{[^}]*\\\}", "[^/]+", re.escape(template))
        if item and re.fullmatch(pattern, path):
            assert method in item, (
                f"{template} takes {', '.join(item)}, not {method.upper()}"
            )
            return item[method]
    raise AssertionError(f"the daemon has no route {path}")


def assert_matches(value, schema, what):
    strict = {
        "$ref": schema.get("$ref", "#/schema"),
        "schema": schema,
        "components": DOCUMENT["components"],
        "unevaluatedProperties": False,
    }
    errors = list(jsonschema.Draft202012Validator(strict).iter_errors(value))
    assert not errors, f"{what}: {errors[0].message}"


class Daemon(requests.adapters.BaseAdapter):
    """Answers a request the document describes and refuses every other."""

    def __init__(self):
        super().__init__()
        self.sent = []

    def close(self):
        pass

    def send(self, request, **_):
        url = urlsplit(request.url)
        method = request.method.lower()
        described = operation(method, url.path)
        self.sent.append(f"{request.method} {url.path}")
        self.check_credentials(request, described)
        self.check_query(url, described)
        self.check_body(request, described)
        return self.answer(request, method, url.path)

    def check_credentials(self, request, described):
        ways = [set(way) for way in described.get("security", [])]
        if not ways:
            return
        held = set()
        authorization = request.headers.get("Authorization", "")
        if authorization.startswith("Bearer "):
            held.add("BearerAuth")
        if authorization.startswith("Basic "):
            held.add("BasicAuth")
        if "=".join(SESSION_COOKIE) in request.headers.get("Cookie", ""):
            held.add("CookieAuth")
        assert any(way <= held for way in ways), (
            f"{request.method} {request.path_url} takes {ways}, coolerctl sent {held or 'nothing'}"
        )

    def check_query(self, url, described):
        known = {
            p["name"] for p in described.get("parameters", []) if p["in"] == "query"
        }
        unknown = set(parse_qs(url.query)) - known
        assert not unknown, f"{url.path} has no query parameter {unknown}"

    def check_body(self, request, described):
        content = described.get("requestBody", {}).get("content", {})
        if not content:
            assert not request.body, (
                f"{request.method} {request.path_url} takes no body, coolerctl sent {request.body}"
            )
            return
        kind = request.headers.get("Content-Type", "").split(";")[0]
        wanted = {name.split(";")[0]: value for name, value in content.items()}
        assert kind in wanted, (
            f"{request.method} {request.path_url} takes {list(wanted)}, coolerctl sent {kind or 'no body'}"
        )
        if kind == "application/json":
            assert_matches(
                json.loads(request.body),
                wanted[kind]["schema"],
                f"the body of {request.method} {request.path_url}",
            )
        if kind == "multipart/form-data":
            properties = DOCUMENT["components"]["schemas"]["LcdImageForm"]
            names = set(re.findall(rb' name="([^"]+)"', request.body))
            sent = {name.decode() for name in names}
            assert (
                set(properties["required"]) <= sent <= set(properties["properties"])
            ), (
                f"{request.path_url} takes the form fields {list(properties['properties'])}, coolerctl sent {sent}"
            )

    def answer(self, request, method, path):
        response = requests.Response()
        response.request = request
        response.url = request.url
        response.status_code = 200
        response.encoding = "utf-8"
        reply = reply_to(method, path)
        response.raw = io.BytesIO(b"" if reply is None else json.dumps(reply).encode())
        if path == "/login":
            client.SESSION.cookies.set(*SESSION_COOKIE)
        return response


@pytest.fixture
def daemon(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name, content in {
        "profile.json": request_sample("put", "/profiles"),
        "function.json": request_sample("put", "/functions"),
        "alert.json": request_sample("put", "/alerts"),
        "sensor.json": request_sample("put", "/custom-sensors"),
        "device.json": request_sample("put", "/settings/devices/dev"),
        "settings.json": {"poll_rate": 1.0},
        "ui.json": {},
        "image.png": "",
        "state.json": STATE,
    }.items():
        (tmp_path / name).write_text(json.dumps(content))
    token = tmp_path / "token"
    token.write_text("cc_token")
    monkeypatch.setattr(client, "TOKEN_PATH", str(token))
    monkeypatch.setattr(sys.modules["coolerctl.auth"], "TOKEN_PATH", str(token))
    client.SESSION.cookies.clear()
    adapter = Daemon()
    client.SESSION.mount(BASE, adapter)
    return adapter


def test_every_command_is_covered():
    commands = {name for name, _ in leaves(cli)}
    assert commands - LOCAL == set(COMMANDS)


@pytest.mark.parametrize(
    ("command", "arguments"),
    [(name, arguments) for name, all_of in COMMANDS.items() for arguments in all_of],
    ids=lambda value: value if isinstance(value, str) else " ".join(value),
)
def test_the_request_is_in_the_document(daemon, command, arguments):
    result = CliRunner().invoke(
        cli,
        ["--base-url", BASE, *command.split(), *arguments],
        input="secret\n",
        catch_exceptions=True,
    )
    if isinstance(result.exception, AssertionError):
        raise result.exception
    assert result.exit_code == 0, result.output
    assert daemon.sent, "the command sent nothing"


@pytest.mark.parametrize("path", REPLIES)
def test_the_export_fixture_is_a_reply_the_daemon_gives(path):
    schema = operation("get", path)["responses"]["200"]["content"]["application/json"]
    assert_matches(REPLIES[path], schema["schema"], path)


def test_an_exported_state_applied_again_changes_nothing(daemon, monkeypatch):
    monkeypatch.setattr(
        sys.modules[__name__], "reply_to", lambda _, path: REPLIES.get(path)
    )
    result = CliRunner().invoke(
        cli, ["--base-url", BASE, "apply", os.environ["COOLERCONTROL_EXPORTED_STATE"]]
    )
    assert result.exit_code == 0, result.output
    assert not [sent for sent in daemon.sent if not sent.startswith("GET ")]
