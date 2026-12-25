"""Daemon operations: handshake, health, shutdown, acknowledge, status."""

import sys

import click

from .api import api, device_statuses
from .auth import needs_password
from .output import BOLD, GREEN, RED, YELLOW, _c, _temp_color, fmt_json


@click.command()
@click.pass_context
def handshake(ctx):
    """Verify daemon connection (no auth required)."""
    from .api import ApiError

    try:
        result = api("GET", "/handshake", ctx.obj["base"])
        if result and result.get("shake"):
            click.echo("OK — coolercontrold is running")
        else:
            click.echo("WARN — coolercontrold responded but handshake failed", err=True)
            sys.exit(1)
    except ApiError:
        click.echo("FAIL — coolercontrold is not reachable", err=True)
        sys.exit(1)


@click.command()
@click.pass_context
def health(ctx):
    """Show daemon health status (version, uptime, memory)."""
    data = api("GET", "/health", ctx.obj["base"])
    if ctx.obj["json"]:
        fmt_json(data)
        return
    details = data["details"]
    click.echo(f"Status:    {_c(GREEN, data['status'])}")
    click.echo(f"Version:   {details['version']}")
    click.echo(f"PID:       {details['pid']}")
    click.echo(f"Uptime:    {details['uptime']}")
    click.echo(f"Memory:    {details['memory_mb']} MB")
    liq = details["liquidctl_connected"]
    click.echo(f"Liquidctl: {'connected' if liq else 'not connected'}")
    if details["errors"]:
        click.echo(f"Errors:    {_c(RED, str(details['errors']))}")
    if details["warnings"]:
        click.echo(f"Warnings:  {_c(YELLOW, str(details['warnings']))}")


@click.command()
@click.pass_context
@needs_password
def shutdown(ctx):
    """Shutdown the CoolerControl daemon."""
    api("POST", "/shutdown", ctx.obj["base"])
    click.echo("Daemon shutdown requested")


@click.command()
@click.pass_context
def acknowledge(ctx):
    """Acknowledge daemon log issues."""
    api("POST", "/acknowledge", ctx.obj["base"])
    click.echo("Log issues acknowledged")


@click.command()
@click.option("--device", "-d", "device_uid", help="Show status for a specific device")
@click.option(
    "--channel", "-c", help="Show status for a specific channel (requires --device)"
)
@click.pass_context
def status(ctx, device_uid: str | None, channel: str | None):
    """Show current status of all devices (temps, fans, loads).

    Use --device to filter by device, --device + --channel for a single channel.
    """
    base = ctx.obj["base"]
    if device_uid and channel:
        data = api("GET", f"/status/{device_uid}/channels/{channel}", base)
        fmt_json(data)
        return
    devices = device_statuses(base)
    if device_uid:
        devices = [device for device in devices if device["uid"] == device_uid]

    if ctx.obj["json"]:
        fmt_json(devices)
        return

    for device in devices:
        uid = device["uid"]
        click.echo(f"\n{'=' * 60}")
        click.echo(
            f"Device: {_c(BOLD, device['name'])} ({device['type']}) [{uid[:20]}]"
        )
        click.echo(f"{'=' * 60}")
        _print_status_entry(device["status"])


def _print_status_entry(entry):
    """Print a single status entry with temps and channels."""
    temps = entry.get("temps", [])
    channels = entry.get("channels", [])
    if temps:
        click.echo("  Temperatures:")
        for t in temps:
            temp_val = t.get("temp", 0)
            click.echo(f"    {t['name']:30s} {_temp_color(temp_val)}C")
    if channels:
        click.echo("  Channels:")
        for ch in channels:
            parts = []
            if ch.get("duty") is not None:
                parts.append(f"{ch['duty']:5.1f}%")
            if ch.get("rpm") is not None:
                parts.append(f"{ch['rpm']:5d} RPM")
            if ch.get("freq") is not None:
                parts.append(f"{ch['freq']} MHz")
            if ch.get("watts") is not None:
                parts.append(f"{ch['watts']:.1f}W")
            info = "  ".join(parts) if parts else "no data"
            click.echo(f"    {ch['name']:30s} {info}")
