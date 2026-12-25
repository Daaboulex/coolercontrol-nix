"""Authentication and token management."""

import base64
import functools
import os

import click

from .api import TOKEN_PATH, ApiError, _load_token, api, send
from .output import fmt_json


def _basic(password: str) -> dict:
    credentials = base64.b64encode(f"CCAdmin:{password}".encode()).decode()
    return {"Authorization": f"Basic {credentials}"}


def _login(base: str, password: str) -> None:
    try:
        send("POST", "/login", base, headers=_basic(password))
    except ApiError as error:
        raise ApiError(f"Login failed, check your password: {error.message}") from None


def _save_token(token: str) -> None:
    os.makedirs(os.path.dirname(TOKEN_PATH), exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    with os.fdopen(os.open(TOKEN_PATH, flags, 0o600), "w") as f:
        f.write(token)
    os.chmod(TOKEN_PATH, 0o600)


def needs_password(command):
    """Log in before a call the daemon takes from a login session and never from a token."""

    @click.option(
        "--password", "-p", prompt=True, hide_input=True, help="Admin password"
    )
    @functools.wraps(command)
    def logged_in(*args, password: str, **kwargs):
        _login(click.get_current_context().obj["base"], password)
        return command(*args, **kwargs)

    return logged_in


@click.group()
def auth():
    """Manage authentication."""


@auth.command("login")
@click.pass_context
@needs_password
def auth_login(ctx):
    """Login and save a bearer token for future CLI use."""
    created = api(
        "POST",
        "/tokens",
        ctx.obj["base"],
        json={"label": "coolerctl", "write_access": True},
    )
    _save_token(created["token"])
    click.echo(f"Logged in — token saved to {TOKEN_PATH}")


@auth.command("verify")
@click.pass_context
def auth_verify(ctx):
    """Check that the daemon accepts the saved token."""
    api("GET", "/health", ctx.obj["base"])
    click.echo("The daemon accepts the token")


@auth.command("set-password")
@click.option(
    "--current-password",
    "-c",
    prompt="Current password",
    hide_input=True,
    help="Current admin password",
)
@click.option(
    "--new-password",
    "-p",
    prompt="New password",
    hide_input=True,
    confirmation_prompt=True,
    help="New admin password",
)
@click.pass_context
def auth_set_password(ctx, current_password: str, new_password: str):
    """Set the daemon admin password."""
    base = ctx.obj["base"]
    _login(base, current_password)
    send(
        "POST",
        "/set-passwd",
        base,
        headers=_basic(new_password),
        json={"current_password": current_password},
    )
    click.echo("Password set")


@auth.command("token")
@click.argument("token_value")
def auth_set_token(token_value: str):
    """Set a bearer token directly (from CoolerControl UI)."""
    _save_token(token_value)
    click.echo(f"Token saved to {TOKEN_PATH}")


@auth.command("status")
def auth_status():
    """Check if a token is configured."""
    token = _load_token()
    if token:
        click.echo(f"Token configured ({len(token)} chars)")
    else:
        click.echo("No token configured")


@auth.command("clear")
def auth_clear():
    """Remove saved token."""
    if os.path.isfile(TOKEN_PATH):
        os.remove(TOKEN_PATH)
        click.echo("Token removed")
    else:
        click.echo("No token to remove")


# ── Tokens group ──


@click.group()
def tokens():
    """Manage API access tokens. The daemon asks for the admin password each time."""


@tokens.command("list")
@click.pass_context
@needs_password
def tokens_list(ctx):
    """List all access tokens."""
    data = api("GET", "/tokens", ctx.obj["base"])
    if ctx.obj["json"]:
        fmt_json(data)
        return
    if not data["tokens"]:
        click.echo("No tokens found")
    for t in data["tokens"]:
        expires = t["expires_at"] or "never"
        click.echo(
            f"  {t['id']:40s} {t['label']:20s} created={t['created_at']}  expires={expires}"
        )


@tokens.command("create")
@click.option("--label", "-l", default="coolerctl", help="Token label/name")
@click.option("--expires", help="Expiration timestamp (ISO 8601)")
@click.pass_context
@needs_password
def tokens_create(ctx, label: str, expires: str | None):
    """Create a new access token."""
    payload = {"label": label, "write_access": True}
    if expires:
        payload["expires_at"] = expires
    data = api("POST", "/tokens", ctx.obj["base"], json=payload)
    if ctx.obj["json"]:
        fmt_json(data)
        return
    click.echo(f"Token created: {data['token']}")
    click.echo("Save this token — it will not be shown again.")


@tokens.command("delete")
@click.argument("token_id")
@click.pass_context
@needs_password
def tokens_delete(ctx, token_id: str):
    """Delete an access token."""
    api("DELETE", f"/tokens/{token_id}", ctx.obj["base"])
    click.echo(f"Deleted token: {token_id}")
