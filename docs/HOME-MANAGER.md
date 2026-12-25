# Home Manager module

Declares CoolerControl's functions, profiles, custom sensors, modes, alerts and settings in Nix, and applies them to the daemon at login.

## Setup

```nix
{
  home-manager.sharedModules = [ inputs.coolercontrol.homeModules.default ];
}
```

- The daemon runs as a system service, so `programs.coolercontrol.enable = true` belongs in the NixOS configuration too.
- The module needs a token. `coolerctl auth login` saves one to `~/.config/coolerctl/token`. Run it again after a password change. `COOLERCONTROL_TOKEN` is read when there is no saved token.

## What happens at login

`coolercontrol-apply.service` runs `coolerctl apply` on the declared state.

- It waits up to 30 seconds for the daemon at `programs.coolercontrol.url`.
- It sends only what differs. A login that changes nothing writes nothing.
- It reads every object back. One the daemon refuses, or a field it does not keep, is named in the log. The rest is still applied, and the service fails.
- What you do not declare stays as it is. An object you remove from Nix stays in the daemon until you delete it there.

## Example

```nix
{
  programs.coolercontrol = {
    enable = true;

    functions.smooth = {
      uid = "smooth";
      name = "Smooth";
      response_delay = 3;
      deviance = 2.0;
    };

    profiles.silent = {
      uid = "silent";
      name = "Silent";
      function_uid = "smooth";
      temp_source = {
        device_uid = "<device uid>";
        temp_name = "temp1";
      };
      speed_profile = [
        { temp = 30; duty = 25; }
        { temp = 70; duty = 70; }
        { temp = 85; duty = 100; }
      ];
    };

    devices.board = {
      uid = "<device uid>";
      channels.fan1.profile_uid = "silent";
    };
  };
}
```

[`tests/declared.nix`](../tests/declared.nix) uses every kind of object. A check applies it to the real daemon on every change.

`coolerctl --json devices list` shows each device's uid and the names of its channels and temperatures.

## Fields

- [OPTIONS.md](OPTIONS.md) lists the options. A field of upstream's API that has no option can be set beside the others, as `mix_function_type` in the tested example.
- `uid` is yours to choose for a new function, profile or alert. An existing object with that uid is changed.
- A mode has no uid until the daemon gives it one, so it is found by its name.

## Modes

The daemon stores a mode only from the settings it is running.

- A new or changed mode therefore runs for a moment while it is stored. An unchanged one is left alone.
- A mode holds the channels of `devices` and its own on top.
- `activeMode` runs one of them at login. Without it the channels of `devices` run.

## Start from what you have

```bash
coolerctl export-config > coolercontrol.nix
```

The file is what the module takes:

```nix
{
  programs.coolercontrol = import ./coolercontrol.nix // { enable = true; };
}
```

## What it cannot declare

Plugins. The daemon takes their settings with the admin password only, never with a token. Set them in the app or with `coolerctl plugins update-config`.

## When it fails

```bash
systemctl --user status coolercontrol-apply
journalctl --user -u coolercontrol-apply -e
systemctl --user restart coolercontrol-apply
```

| The log says | Do |
|---|---|
| `API error 401` | Run `coolerctl auth login`. |
| `did not answer within 30s` | Check `systemctl status coolercontrold`. |
| `the daemon did not take <field>` | The daemon does not know the field, or changed its value. Look for a typing error. |
| Any other `API error` | The daemon's own reason follows it. |
