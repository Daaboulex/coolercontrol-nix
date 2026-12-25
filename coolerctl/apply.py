"""Bring the daemon to a declared state."""

import json
import time

import click

from .api import ApiError, api
from .state import by_channel, drift, find_mode, mode_channels

CHANNEL_ROUTES = {
    "speed_fixed": "manual",
    "profile_uid": "profile",
    "lighting": "lighting",
    "lcd": "lcd",
}


def _wait_for(base: str, seconds: int) -> None:
    deadline = time.monotonic() + seconds
    while True:
        try:
            api("GET", "/handshake", base)
            return
        except ApiError:
            if time.monotonic() >= deadline:
                raise ApiError(
                    f"coolercontrold at {base} did not answer within {seconds}s"
                ) from None
            time.sleep(1)


def _refuse_drift(current, declared) -> None:
    ignored = drift(current, declared)
    if ignored:
        raise ApiError(f"the daemon did not take {', '.join(ignored)}")


def _entries(base: str, path: str, key: str, identity: str) -> dict:
    return {entry[identity]: entry for entry in api("GET", path, base)[key]}


def _apply_entry(base: str, path: str, key: str, identity: str, wanted: dict) -> str:
    current = _entries(base, path, key, identity).get(wanted[identity])
    if current is not None and not drift(current, wanted):
        return "unchanged"
    api("POST" if current is None else "PUT", path, base, json=wanted)
    _refuse_drift(_entries(base, path, key, identity).get(wanted[identity]), wanted)
    return "created" if current is None else "updated"


def _overlay(under: dict, over: dict) -> dict:
    """Channel settings by device, where the second set wins on a channel both hold."""
    return {
        uid: under.get(uid, {}) | over.get(uid, {})
        for uid in under.keys() | over.keys()
    }


class _Channels:
    """Every channel some part of the state sets, and what each part wants of them."""

    def __init__(self, base: str, state: dict):
        self.base = base
        self.modes = state["modes"]
        self.plain = {d["uid"]: d["channels"] for d in state["devices"]}
        self.touched = self.plain
        for mode in self.modes:
            self.touched = _overlay(self.touched, mode["device_settings"])

    def differing(self, current: dict, wanted: dict):
        """The channels to set or, where nothing wants them any more, to reset."""
        for uid, channels in self.touched.items():
            for channel in channels:
                holds = current.get(uid, {}).get(channel)
                want = wanted.get(uid, {}).get(channel)
                if (want is None and holds) or (want and drift(holds or {}, want)):
                    yield uid, channel, want

    def running(self) -> dict:
        return {
            uid: by_channel(
                api("GET", f"/devices/{uid}/settings", self.base)["settings"]
            )
            for uid in self.touched
        }

    def run(self, wanted: dict) -> str:
        changed = list(self.differing(self.running(), wanted))
        for uid, channel, want in changed:
            path = f"/devices/{uid}/settings/{channel}"
            if want is None:
                api("PUT", f"{path}/reset", self.base)
                continue
            for field, value in want.items():
                body = value if isinstance(value, dict) else {field: value}
                api("PUT", f"{path}/{CHANNEL_ROUTES[field]}", self.base, json=body)
        left = [
            f"{uid} {channel}"
            for uid, channel, _ in self.differing(self.running(), wanted)
        ]
        if left:
            raise ApiError(f"the daemon did not take {', '.join(left)}")
        return "updated" if changed else "unchanged"

    def store(self, mode: dict) -> str:
        """Store a mode, which the daemon can only do with the settings it is running."""
        wanted = _overlay(self.plain, mode["device_settings"])
        known = find_mode(api("GET", "/modes", self.base)["modes"], mode)
        if known is None:
            self.run(wanted)
            api("POST", "/modes", self.base, json={"name": mode["name"]})
            return "created"
        renamed = known["name"] != mode["name"]
        if renamed:
            body = {"uid": known["uid"], "name": mode["name"]}
            api("PUT", "/modes", self.base, json=body)
        if any(self.differing(mode_channels(known), wanted)):
            self.run(wanted)
            api("PUT", f"/modes/{known['uid']}/settings", self.base)
            return "updated"
        return "renamed" if renamed else "unchanged"

    def activate(self, wanted: str) -> str:
        named = {"uid": wanted, "name": wanted}
        mode = find_mode(
            api("GET", "/modes", self.base)["modes"],
            find_mode(self.modes, named) or named,
        )
        if mode is None:
            raise ApiError("the daemon has no mode of that uid or name")
        active = api("GET", "/modes-active", self.base)["current_mode_uid"]
        if active == mode["uid"] and not any(
            self.differing(self.running(), mode_channels(mode))
        ):
            return "unchanged"
        api("POST", f"/modes-active/{mode['uid']}", self.base)
        return "activated"


def _apply_driver(base: str, device: dict) -> str:
    if "is_legacy690" in device:
        body = {"is_legacy690": device["is_legacy690"]}
        api("PATCH", f"/devices/{device['uid']}/asetek690", base, json=body)
    if "thinkpad_fan_control" in device:
        body = {"enable": device["thinkpad_fan_control"]}
        api("PUT", "/thinkpad-fan-control", base, json=body)
    return "sent"


def _apply_settings(base: str, wanted: dict) -> str:
    if not drift(api("GET", "/settings", base), wanted):
        return "unchanged"
    api("PATCH", "/settings", base, json=wanted)
    _refuse_drift(api("GET", "/settings", base), wanted)
    return "updated"


def _steps(base: str, state: dict):
    """Every declared object, each after the ones it names."""
    for path, key, identity, what in (
        ("/custom-sensors", "custom_sensors", "id", "custom sensor"),
        ("/functions", "functions", "uid", "function"),
        ("/profiles", "profiles", "uid", "profile"),
    ):
        for entry in state[key]:
            yield (
                f"{what} {entry[identity]}",
                lambda p=path, k=key, i=identity, e=entry: _apply_entry(
                    base, p, k, i, e
                ),
            )
    for device in state["devices"]:
        if "is_legacy690" in device or "thinkpad_fan_control" in device:
            yield f"driver of {device['uid']}", lambda d=device: _apply_driver(base, d)
    channels = _Channels(base, state)
    for mode in state["modes"]:
        yield f"mode {mode['name']}", lambda m=mode: channels.store(m)
    if "active_mode" in state:
        active = state["active_mode"]
        yield f"active mode {active}", lambda: channels.activate(active)
    else:
        yield "devices", lambda: channels.run(channels.plain)
    for alert in state["alerts"]:
        yield (
            f"alert {alert['uid']}",
            lambda a=alert: _apply_entry(base, "/alerts", "alerts", "uid", a),
        )
    if state["settings"]:
        yield "settings", lambda: _apply_settings(base, state["settings"])


@click.command("apply")
@click.argument("state_file", type=click.File())
@click.option("--wait", type=int, default=0, help="Seconds to wait for the daemon")
@click.pass_context
def apply_state(ctx, state_file, wait: int):
    """Apply the state the Home Manager module writes, and nothing it already has.

    Every object is read back afterwards. One the daemon refuses, or a field
    it does not keep, is reported and the rest is still applied.
    """
    base = ctx.obj["base"]
    _wait_for(base, wait)
    failed = False
    for what, step in _steps(base, json.load(state_file)):
        try:
            click.echo(f"{what}: {step()}")
        except ApiError as error:
            failed = True
            click.echo(f"{what}: {error.message}", err=True)
    if failed:
        ctx.exit(1)
