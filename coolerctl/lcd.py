"""LCD screen image management."""

import click

from .api import api, send, send_image


@click.group()
def lcd():
    """Manage LCD screen images."""


@lcd.command("download-image")
@click.argument("device_uid")
@click.argument("channel")
@click.argument("output", type=click.File("wb"))
@click.pass_context
def lcd_download_image(ctx, device_uid: str, channel: str, output):
    """Save the image the screen shows now to a file."""
    image = send(
        "GET", f"/devices/{device_uid}/settings/{channel}/lcd/images", ctx.obj["base"]
    )
    output.write(image.content)
    click.echo(f"Saved the image of {channel} to {output.name}")


@lcd.command("upload-image")
@click.argument("device_uid")
@click.argument("channel")
@click.argument("image_path", type=click.Path(exists=True))
@click.pass_context
def lcd_upload_image(ctx, device_uid: str, channel: str, image_path: str):
    """Show an image on an LCD screen."""
    send_image(
        "PUT",
        f"/devices/{device_uid}/settings/{channel}/lcd/images",
        image_path,
        ctx.obj["base"],
    )
    click.echo(f"Uploaded image to {channel} on {device_uid}")


@lcd.command("set-shutdown-image")
@click.argument("device_uid")
@click.argument("channel")
@click.argument("image_path", type=click.Path(exists=True))
@click.pass_context
def lcd_set_shutdown_image(ctx, device_uid: str, channel: str, image_path: str):
    """Set the image displayed when the daemon shuts down."""
    send_image(
        "PUT",
        f"/devices/{device_uid}/settings/{channel}/lcd/shutdown-image",
        image_path,
        ctx.obj["base"],
    )
    click.echo(f"Set shutdown image for {channel} on {device_uid}")


@lcd.command("clear-shutdown-image")
@click.argument("device_uid")
@click.argument("channel")
@click.pass_context
def lcd_clear_shutdown_image(ctx, device_uid: str, channel: str):
    """Clear the LCD shutdown image."""
    api(
        "DELETE",
        f"/devices/{device_uid}/settings/{channel}/lcd/shutdown-image",
        ctx.obj["base"],
    )
    click.echo(f"Cleared shutdown image for {channel} on {device_uid}")
