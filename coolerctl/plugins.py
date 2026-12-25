"""Plugin management. The daemon takes these calls with the admin password only."""

import click

from .api import api, api_raw, send
from .auth import needs_password
from .output import BOLD, _c, fmt_json


@click.group()
def plugins():
    """Manage CoolerControl plugins."""


@plugins.command("list")
@click.pass_context
@needs_password
def plugins_list(ctx):
    """List installed plugins."""
    data = api("GET", "/plugins", ctx.obj["base"])
    if ctx.obj["json"]:
        fmt_json(data)
        return
    if not data["plugins"]:
        click.echo("No plugins installed")
    for p in data["plugins"]:
        click.echo(f"  {_c(BOLD, p['id'])}")
        click.echo(f"    Type:    {p['service_type']}")
        click.echo(f"    Version: {p['version'] or 'none given'}")
        click.echo(f"    Enabled: {not p['disabled']}")
        click.echo()


@plugins.command("config")
@click.argument("plugin_id")
@click.pass_context
@needs_password
def plugins_config(ctx, plugin_id: str):
    """Show configuration for a plugin."""
    click.echo(api_raw("GET", f"/plugins/{plugin_id}/config", ctx.obj["base"]))


@plugins.command("update-config")
@click.argument("plugin_id")
@click.argument("config_file", type=click.File("rb"))
@click.pass_context
@needs_password
def plugins_update_config(ctx, plugin_id: str, config_file):
    """Update plugin configuration from a file."""
    send(
        "PUT",
        f"/plugins/{plugin_id}/config",
        ctx.obj["base"],
        data=config_file.read(),
        headers={"Content-Type": "text/plain; charset=utf-8"},
    )
    click.echo(f"Plugin {plugin_id} config updated")


@plugins.command("ui-check")
@click.argument("plugin_id")
@click.pass_context
@needs_password
def plugins_ui_check(ctx, plugin_id: str):
    """Check if a plugin has a UI component."""
    fmt_json(api("GET", f"/plugins/{plugin_id}/ui", ctx.obj["base"]))


@plugins.command("ui-file")
@click.argument("plugin_id")
@click.argument("file_name")
@click.pass_context
@needs_password
def plugins_ui_file(ctx, plugin_id: str, file_name: str):
    """Retrieve a plugin UI file."""
    click.echo(api_raw("GET", f"/plugins/{plugin_id}/ui/{file_name}", ctx.obj["base"]))


@plugins.command("lib")
@click.pass_context
def plugins_lib(ctx):
    """Retrieve the CoolerControl plugin UI library (JavaScript)."""
    click.echo(api_raw("GET", "/plugins/lib/cc-plugin-lib.js", ctx.obj["base"]))
