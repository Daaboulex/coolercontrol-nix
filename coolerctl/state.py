"""The shape the Home Manager module and the daemon share."""


def drift(current, declared, at: str = "") -> list[str]:
    """Name every declared field the daemon holds another value for."""
    if isinstance(declared, dict) and isinstance(current, dict):
        return [
            field
            for key, value in declared.items()
            for field in drift(current.get(key), value, f"{at}.{key}")
        ]
    if (
        isinstance(declared, list)
        and isinstance(current, list)
        and len(declared) == len(current)
    ):
        return [
            field
            for n, value in enumerate(declared)
            for field in drift(current[n], value, f"{at}[{n}]")
        ]
    return [] if current == declared else [at.removeprefix(".") or "everything"]


def by_channel(settings: list[dict]) -> dict:
    """Turn the daemon's list of channel settings into one entry per channel."""
    return {
        entry["channel_name"]: {k: v for k, v in entry.items() if k != "channel_name"}
        for entry in settings
    }


def mode_channels(mode: dict) -> dict:
    """The channel settings a mode stores, by device."""
    return {uid: by_channel(settings) for uid, settings in mode["device_settings"]}


def find_mode(modes: list[dict], wanted: dict) -> dict | None:
    """Find a mode by its uid, and by its name where the daemon gave it another uid."""
    for field in ("uid", "name"):
        for mode in modes:
            if field in wanted and mode.get(field) == wanted[field]:
                return mode
    return None
