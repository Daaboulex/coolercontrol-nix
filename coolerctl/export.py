"""Export daemon state as Nix configuration."""

import re

import click

from .api import ApiError, api
from .state import by_channel, mode_channels

_UNAVAILABLE = object()
_NIX_KEYWORDS = frozenset(
    ("assert", "else", "if", "in", "inherit", "let", "or", "rec", "then", "with")
)
_NIX_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_'-]*\Z")
_NIX_ESCAPES = {'"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t"}
_WRITTEN_BY_THE_DAEMON = frozenset(
    ("children", "parents", "state", "source_states", "tls_fingerprint")
)


def _nix_str(value):
    """Quote a value as a Nix string literal."""
    escaped = "".join(_NIX_ESCAPES.get(c, c) for c in str(value))
    return '"' + escaped.replace("${", "\\${") + '"'


def _nix_key(key):
    """Render a value as an attribute name, quoting whatever is not an identifier."""
    key = str(key)
    if _NIX_IDENT.match(key) and key not in _NIX_KEYWORDS:
        return key
    return _nix_str(key)


def _comment(text):
    """Collapse a value to one line so it cannot escape a '#' comment."""
    return " ".join(str(text).split())


def _unique_key(key, taken):
    """Suffix an attribute name already used in this set.

    Two identically named devices (a second `drivetemp`, a second GPU) would
    otherwise emit a duplicate attribute and the whole document would fail to
    evaluate. Every consumer of these keys reads the entry's own uid/id/name,
    so the key is a label and renaming it changes nothing that is applied.
    """
    candidate = str(key)
    n = 2
    while candidate in taken:
        candidate = f"{key}-{n}"
        n += 1
    taken.add(candidate)
    return candidate


def _to_nix(data, indent="", key_field=None):
    """Convert Python data to Nix representation."""
    if data is None:
        return "null"
    elif isinstance(data, bool):
        return "true" if data else "false"
    elif isinstance(data, (int, float)):
        return str(data)
    elif isinstance(data, str):
        return _nix_str(data)
    elif isinstance(data, list):
        if key_field and all(isinstance(x, dict) and key_field in x for x in data):
            if not data:
                return "{ }"
            taken = set()
            lines = ["{"]
            for x in data:
                key = _nix_key(_unique_key(x[key_field], taken))
                lines.append(f"{indent}  {key} = {_to_nix(x, indent + '  ')};")
            lines.append(f"{indent}}}")
            return "\n".join(lines)

        if not data:
            return "[ ]"
        if len(data) <= 3 and all(
            isinstance(x, (int, float, str, bool)) or x is None for x in data
        ):
            return "[ " + " ".join(_to_nix(x) for x in data) + " ]"

        lines = ["[\n"]
        for x in data:
            lines.append(f"{indent}  {_to_nix(x, indent + '  ')}\n")
        lines.append(f"{indent}]")
        return "".join(lines)
    elif isinstance(data, dict):
        if not data:
            return "{ }"

        if len(data) <= 2 and all(
            isinstance(v, (int, float, str, bool)) or v is None for v in data.values()
        ):
            return (
                "{ "
                + " ".join(f"{_nix_key(k)} = {_to_nix(v)};" for k, v in data.items())
                + " }"
            )

        lines = ["{\n"]
        for k, v in data.items():
            lines.append(f"{indent}  {_nix_key(k)} = {_to_nix(v, indent + '  ')};\n")
        lines.append(f"{indent}}}")
        return "".join(lines)
    return _nix_str(data)


def _declared(entry: dict) -> dict:
    """What a user would declare of an object the daemon returned."""
    return {
        key: value
        for key, value in entry.items()
        if value is not None and key not in _WRITTEN_BY_THE_DAEMON
    }


def _declared_profile(profile: dict) -> dict:
    declared = _declared(profile)
    if "speed_profile" in declared:
        declared["speed_profile"] = [
            {"temp": temp, "duty": duty} for temp, duty in declared["speed_profile"]
        ]
    return declared


def _declared_mode(mode: dict) -> dict:
    return {
        "uid": mode["uid"],
        "name": mode["name"],
        "device_settings": mode_channels(mode),
    }


@click.command("export-config")
@click.pass_context
def export_config(ctx):
    """Export current daemon state as a Nix attrset for Home Manager.

    The attrset is what `programs.coolercontrol` takes. A section the
    daemon refuses is emitted empty, marked in place, and reported on
    stderr with a non-zero exit — never left half-written.
    """
    import datetime

    base = ctx.obj["base"]
    now = datetime.datetime.now().isoformat()
    failures = []

    def get(path, note_indent="  "):
        try:
            return api("GET", path, base)
        except ApiError as e:
            failures.append(f"{path}: {_comment(e)}")
            click.echo(f"{note_indent}# {path} not exported: {_comment(e)}")
            return _UNAVAILABLE

    def get_list(path, key, note_indent="  "):
        resp = get(path, note_indent)
        return [] if resp is _UNAVAILABLE else resp[key]

    click.echo("# CoolerControl configuration export")
    click.echo(f"# Generated: {now}")
    click.echo(f"# Source: {base}")
    click.echo("#")
    click.echo("# Merge into programs.coolercontrol of the Home Manager module.")
    click.echo("\n{")

    # ── Devices (Hardware Reference) ──
    click.echo("  # ── Devices (Hardware Reference) ──")
    devices = get_list("/devices", "devices")
    for line in f"devices_info = {_to_nix(devices, '  ')};".splitlines():
        click.echo(f"  # {line}")
    click.echo("")

    # ── Per-Device Settings ──
    click.echo("  # ── Per-Device Settings ──")
    click.echo("  devices = {")
    device_keys = set()
    for dev in devices:
        uid = dev.get("uid")
        name = _unique_key(dev.get("name", uid), device_keys)

        channels = by_channel(get_list(f"/devices/{uid}/settings", "settings", "    "))
        click.echo(f"    {_nix_key(name)} = {{")
        click.echo(f"      uid = {_nix_str(uid)};")
        click.echo(f"      channels = {_to_nix(channels, '      ')};")
        click.echo("    };")
    click.echo("  };\n")

    # ── Profiles ──
    click.echo("  # ── Profiles (fan curves) ──")
    profiles = [_declared_profile(p) for p in get_list("/profiles", "profiles")]
    click.echo(f"  profiles = {_to_nix(profiles, '  ', key_field='name')};\n")

    # ── Functions ──
    click.echo("  # ── Functions ──")
    functions = [_declared(f) for f in get_list("/functions", "functions")]
    click.echo(f"  functions = {_to_nix(functions, '  ', key_field='name')};\n")

    # ── Modes ──
    click.echo("  # ── Modes ──")
    modes = [_declared_mode(m) for m in get_list("/modes", "modes")]
    click.echo(f"  modes = {_to_nix(modes, '  ', key_field='name')};\n")

    # ── Active Mode ──
    click.echo("  # ── Active Mode ──")
    active = get("/modes-active")
    active = None if active is _UNAVAILABLE else active["current_mode_uid"]
    click.echo(f"  activeMode = {_to_nix(active, '  ')};\n")

    # ── Custom Sensors ──
    click.echo("  # ── Custom Sensors ──")
    custom = [_declared(s) for s in get_list("/custom-sensors", "custom_sensors")]
    click.echo(f"  customSensors = {_to_nix(custom, '  ', key_field='id')};\n")

    # ── Alerts ──
    click.echo("  # ── Alerts ──")
    alerts_data = [_declared(a) for a in get_list("/alerts", "alerts")]
    click.echo(f"  alerts = {_to_nix(alerts_data, '  ')};\n")

    # ── Global Settings ──
    click.echo("  # ── Global Settings ──")
    settings = get("/settings")
    settings = {} if settings is _UNAVAILABLE else _declared(settings)
    click.echo(f"  settings = {_to_nix(settings, '  ')};\n")

    click.echo("}")

    if failures:
        for f in failures:
            click.echo(f"warning: {f}", err=True)
        ctx.exit(1)
