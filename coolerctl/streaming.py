"""SSE streaming and log viewing."""

import json

import click

from .api import api_raw, send


def _stream(base: str, events: str, label: str, parse_json: bool = True):
    """Print one kind of the daemon's Server-Sent Events as they arrive."""
    click.echo(f"Streaming {label} (Ctrl+C to stop)...", err=True)
    try:
        with send(
            "GET",
            "/sse",
            base,
            timeout=None,
            params={"events": events},
            headers={"Accept": "text/event-stream"},
            stream=True,
        ) as resp:
            for line in resp.iter_lines(decode_unicode=True):
                if line.startswith("data:"):
                    data = line[5:].strip()
                    click.echo(
                        json.dumps(json.loads(data), indent=2) if parse_json else data
                    )
    except KeyboardInterrupt:
        click.echo("\nStopped.", err=True)


@click.command("watch-status")
@click.pass_context
def watch_status(ctx):
    """Stream live status updates (temps, fan speeds) via SSE."""
    _stream(ctx.obj["base"], "status", "status updates")


@click.command("watch-logs")
@click.pass_context
def watch_logs(ctx):
    """Stream live log events via SSE."""
    _stream(ctx.obj["base"], "logs", "log events", parse_json=False)


@click.command("watch-alerts")
@click.pass_context
def watch_alerts(ctx):
    """Stream live alert events via SSE."""
    _stream(ctx.obj["base"], "alerts", "alert events")


@click.command("watch-modes")
@click.pass_context
def watch_modes(ctx):
    """Stream mode activation events via SSE."""
    _stream(ctx.obj["base"], "modes", "mode events")


@click.command("logs")
@click.option("--lines", "-n", type=int, default=50, help="Number of lines to show")
@click.pass_context
def show_logs(ctx, lines: int):
    """Show daemon logs."""
    log = api_raw("GET", "/logs", ctx.obj["base"])
    click.echo("\n".join(log.splitlines()[-lines:]))
