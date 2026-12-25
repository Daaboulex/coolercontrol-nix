"""Mode management (profile combinations)."""

import click

from .api import ApiError, api
from .output import BOLD, _c, fmt_json


@click.group()
def modes():
    """Manage modes (combinations of profiles applied together)."""


@modes.command("list")
@click.pass_context
def modes_list(ctx):
    """List all modes."""
    data = api("GET", "/modes", ctx.obj["base"])
    if ctx.obj["json"]:
        fmt_json(data)
        return
    for m in data["modes"]:
        click.echo(f"  {_c(BOLD, m['name'])}")
        click.echo(f"    UID:      {m['uid']}")
        click.echo(f"    Devices:  {len(m['device_settings'])}")
        click.echo()


@modes.command("show")
@click.argument("mode_uid")
@click.pass_context
def modes_show(ctx, mode_uid: str):
    """Show details of a specific mode."""
    data = api("GET", f"/modes/{mode_uid}", ctx.obj["base"])
    fmt_json(data)


@modes.command("active")
@click.pass_context
def modes_active(ctx):
    """Show the active mode."""
    data = api("GET", "/modes-active", ctx.obj["base"])
    if ctx.obj["json"]:
        fmt_json(data)
        return
    click.echo(f"  Active: {data['current_mode_uid'] or 'none'}")


@modes.command("activate")
@click.argument("mode_uid")
@click.pass_context
def modes_activate(ctx, mode_uid: str):
    """Activate a mode."""
    api("POST", f"/modes-active/{mode_uid}", ctx.obj["base"])
    click.echo(f"Activated mode: {mode_uid}")


@modes.command("create")
@click.argument("name")
@click.pass_context
def modes_create(ctx, name: str):
    """Create a mode from the settings the daemon has applied now."""
    api("POST", "/modes", ctx.obj["base"], json={"name": name})
    click.echo(f"Created mode: {name}")


@modes.command("update")
@click.argument("mode_uid")
@click.option("--name", required=True, help="New name")
@click.pass_context
def modes_update(ctx, mode_uid: str, name: str):
    """Rename a mode."""
    api("PUT", "/modes", ctx.obj["base"], json={"uid": mode_uid, "name": name})
    click.echo(f"Updated mode: {mode_uid}")


@modes.command("delete")
@click.argument("mode_uid")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt")
@click.pass_context
def modes_delete(ctx, mode_uid: str, yes: bool):
    """Delete a mode."""
    if not yes:
        click.confirm(f"Delete mode {mode_uid}?", abort=True)
    api("DELETE", f"/modes/{mode_uid}", ctx.obj["base"])
    click.echo(f"Deleted mode: {mode_uid}")


@modes.command("duplicate")
@click.argument("mode_uid")
@click.pass_context
def modes_duplicate(ctx, mode_uid: str):
    """Duplicate a mode."""
    api("POST", f"/modes/{mode_uid}/duplicate", ctx.obj["base"])
    click.echo(f"Duplicated mode: {mode_uid}")


@modes.command("set-settings")
@click.argument("mode_uid")
@click.pass_context
def modes_set_settings(ctx, mode_uid: str):
    """Store the settings the daemon has applied now in a mode."""
    api("PUT", f"/modes/{mode_uid}/settings", ctx.obj["base"])
    click.echo(f"Updated device settings for mode: {mode_uid}")


@modes.command("order")
@click.argument("uids", nargs=-1, required=True)
@click.pass_context
def modes_order(ctx, uids: tuple):
    """Set mode display order. Pass UIDs in desired order."""
    known = [m["uid"] for m in api("GET", "/modes", ctx.obj["base"])["modes"]]
    for uid in uids:
        if uid not in known:
            raise ApiError(f"Mode {uid} not found")
    ordered = [*uids, *(uid for uid in known if uid not in uids)]
    api("POST", "/modes/order", ctx.obj["base"], json={"mode_uids": ordered})
    click.echo(f"Mode order updated ({len(uids)} positioned)")
