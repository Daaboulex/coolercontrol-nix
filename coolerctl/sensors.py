"""Custom (virtual) sensor management."""

import json

import click

from .api import api
from .output import BOLD, _c, fmt_json


@click.group("custom-sensors")
def custom_sensors():
    """Manage custom (virtual) sensors."""


@custom_sensors.command("list")
@click.pass_context
def custom_sensors_list(ctx):
    """List all custom sensors."""
    data = api("GET", "/custom-sensors", ctx.obj["base"])
    if ctx.obj["json"]:
        fmt_json(data)
        return
    if not data["custom_sensors"]:
        click.echo("No custom sensors configured")
        return
    for s in data["custom_sensors"]:
        click.echo(f"  {_c(BOLD, s['id'])} ({s['cs_type']}, {s['metric']})")
        if "mix_function" in s:
            click.echo(f"    Mix function: {s['mix_function']}")
        if "file_path" in s:
            click.echo(f"    File: {s['file_path']}")
        for src in s.get("sources", []):
            read = src.get("temp_source") or src["channel_source"]
            name = read.get("temp_name") or read["channel_name"]
            click.echo(
                f"    Source: {name} @ {read['device_uid'][:16]} (weight: {src['weight']})"
            )
        click.echo()


@custom_sensors.command("show")
@click.argument("sensor_id")
@click.pass_context
def custom_sensors_show(ctx, sensor_id: str):
    """Show details of a specific custom sensor."""
    data = api("GET", f"/custom-sensors/{sensor_id}", ctx.obj["base"])
    fmt_json(data)


@custom_sensors.command("create")
@click.argument("sensor_id")
@click.option(
    "--function",
    "-f",
    "mix_function",
    type=click.Choice(["Min", "Max", "Delta", "Avg", "WeightedAvg", "Sum"]),
    default="Max",
    help="How the sources become one temperature",
)
@click.option(
    "--source",
    "-s",
    multiple=True,
    required=True,
    help="Source as device_uid:temp_name or device_uid:temp_name:weight (can repeat)",
)
@click.pass_context
def custom_sensors_create(ctx, sensor_id: str, mix_function: str, source: tuple):
    """Create a sensor that mixes other temperatures."""
    sources = []
    for s in source:
        device_uid, _, rest = s.partition(":")
        temp_name, _, weight = rest.partition(":")
        if not temp_name or not (weight or "1").isdigit():
            raise click.BadParameter(
                f"Source must be device_uid:temp_name[:weight], got: {s}"
            )
        sources.append(
            {
                "weight": int(weight or 1),
                "temp_source": {"device_uid": device_uid, "temp_name": temp_name},
            }
        )
    api(
        "POST",
        "/custom-sensors",
        ctx.obj["base"],
        json={
            "id": sensor_id,
            "cs_type": "Mix",
            "mix_function": mix_function,
            "sources": sources,
        },
    )
    click.echo(f"Created custom sensor: {sensor_id}")


@custom_sensors.command("update")
@click.argument("json_file", type=click.Path(exists=True))
@click.pass_context
def custom_sensors_update(ctx, json_file: str):
    """Update a custom sensor from a JSON file."""
    with open(json_file) as f:
        payload = json.load(f)
    api("PUT", "/custom-sensors", ctx.obj["base"], json=payload)
    click.echo("Custom sensor updated")


@custom_sensors.command("delete")
@click.argument("sensor_id")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt")
@click.pass_context
def custom_sensors_delete(ctx, sensor_id: str, yes: bool):
    """Delete a custom sensor."""
    if not yes:
        click.confirm(f"Delete custom sensor {sensor_id}?", abort=True)
    api("DELETE", f"/custom-sensors/{sensor_id}", ctx.obj["base"])
    click.echo(f"Deleted custom sensor: {sensor_id}")
