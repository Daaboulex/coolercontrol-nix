# Options

Every option the modules of this flake declare. This file is generated from the module sources: change a description there, then run `nix run .#std-write-option-reference`.

## Home Manager module

Declared in [hm-module.nix](../hm-module.nix).

### `programs.coolercontrol.enable`

Whether to enable applying the declared CoolerControl settings to the daemon at login.

Type: `boolean`. Default: `false`.

### `programs.coolercontrol.package`

The `coolerctl` that applies the state.

Type: `package`. Default: this flake's `coolerctl`, built with your nixpkgs.

### `programs.coolercontrol.activeMode`

The mode to activate, by its uid or its name. Without one the settings of `devices` run.

Type: `null or string`. Default: `null`.

### `programs.coolercontrol.alerts`

Alerts to create or change. A field of upstream's API that has no option here can be set beside the others.

Type: `list of (open submodule of (JSON value))`. Default: `[ ]`.

### `programs.coolercontrol.alerts.*.channel_sources`

What the alert watches.

Type: `list of (submodule)`.

### `programs.coolercontrol.alerts.*.channel_sources.*.channel_metric`

Temp, Duty, Load, RPM or Freq. The same for every source of one alert.

Type: `string`. Default: `"Temp"`.

### `programs.coolercontrol.alerts.*.channel_sources.*.channel_name`

The daemon's name for the channel or the temperature, not its label.

Type: `string`.

### `programs.coolercontrol.alerts.*.channel_sources.*.device_uid`

The device to watch.

Type: `string`.

### `programs.coolercontrol.alerts.*.max`

The alert fires above this value.

Type: `signed integer or floating point number`.

### `programs.coolercontrol.alerts.*.min`

The alert fires below this value.

Type: `signed integer or floating point number`.

### `programs.coolercontrol.alerts.*.name`

The name the app shows.

Type: `string`.

### `programs.coolercontrol.alerts.*.uid`

The identity the daemon knows it by.

Type: `string`. Default: `name`.

### `programs.coolercontrol.alerts.*.warmup_duration`

Seconds the value has to be out of range before the alert fires.

Type: `signed integer or floating point number`. Default: `0`.

### `programs.coolercontrol.customSensors`

Custom sensors to create or change, as for `functions`.

Type: `attribute set of (open submodule of (JSON value))`. Default: `{ }`.

### `programs.coolercontrol.customSensors.<name>.cs_type`

Mix, File, Offset, TimeAverage or ExponentialMovingAvg.

Type: `string`. Default: `"Mix"`.

### `programs.coolercontrol.customSensors.<name>.id`

The name of the sensor, which is also its identity.

Type: `string`.

### `programs.coolercontrol.customSensors.<name>.mix_function`

How a Mix joins its sources: Min, Max, Delta, Avg, WeightedAvg or Sum. Unset it is Max.

Type: `null or string`. Default: `null`.

### `programs.coolercontrol.customSensors.<name>.sources`

What the sensor reads.

Type: `null or (list of (open submodule of (JSON value)))`. Default: `null`.

### `programs.coolercontrol.customSensors.<name>.sources.*.temp_source`

The temperature this source reads.

Type: `null or (submodule)`. Default: `null`.

### `programs.coolercontrol.customSensors.<name>.sources.*.temp_source.device_uid`

The device the temperature belongs to.

Type: `string`.

### `programs.coolercontrol.customSensors.<name>.sources.*.temp_source.temp_name`

The daemon's name for the temperature, not its label.

Type: `string`.

### `programs.coolercontrol.customSensors.<name>.sources.*.weight`

The weight of the source in a WeightedAvg.

Type: `8 bit unsigned integer; between 0 and 255 (both inclusive)`. Default: `1`.

### `programs.coolercontrol.devices`

What drives the channels of each device. The attribute names are free.

Type: `attribute set of (submodule)`. Default: `{ }`.

### `programs.coolercontrol.devices.<name>.channels`

What drives each channel of the device.

Type: `attribute set of (submodule)`. Default: `{ }`.

### `programs.coolercontrol.devices.<name>.channels.<name>.lcd`

LCD settings, as upstream's API takes them.

Type: `null or JSON value`. Default: `null`.

### `programs.coolercontrol.devices.<name>.channels.<name>.lighting`

Lighting settings, as upstream's API takes them.

Type: `null or JSON value`. Default: `null`.

### `programs.coolercontrol.devices.<name>.channels.<name>.profile_uid`

The profile that drives the channel.

Type: `null or string`. Default: `null`.

### `programs.coolercontrol.devices.<name>.channels.<name>.speed_fixed`

A fixed duty in percent instead of a profile.

Type: `null or signed integer`. Default: `null`.

### `programs.coolercontrol.devices.<name>.is_legacy690`

Whether an AseTek 690 cooler is the legacy one.

Type: `null or boolean`. Default: `null`.

### `programs.coolercontrol.devices.<name>.thinkpad_fan_control`

Whether the daemon may drive a ThinkPad's fan.

Type: `null or boolean`. Default: `null`.

### `programs.coolercontrol.devices.<name>.uid`

The uid of the device, from `coolerctl devices list`.

Type: `string`.

### `programs.coolercontrol.extraCommands`

Shell commands to run after the state is applied.

Type: `list of string`. Default: `[ ]`.

### `programs.coolercontrol.functions`

Functions to create or change. The attribute names are free. A field of upstream's API that has no option here can be set beside the others.

Type: `attribute set of (open submodule of (JSON value))`. Default: `{ }`.

### `programs.coolercontrol.functions.<name>.deviance`

How many degrees the temperature has to move before the duty follows.

Type: `null or signed integer or floating point number`. Default: `null`.

### `programs.coolercontrol.functions.<name>.duty_maximum`

The largest change of the duty applied at once. 0 makes `duty_minimum` the size of every step.

Type: `integer between 0 and 100 (both inclusive)`. Default: `100`.

### `programs.coolercontrol.functions.<name>.duty_minimum`

The smallest change of the duty that is applied, in percent points.

Type: `integer between 1 and 100 (both inclusive)`. Default: `2`.

### `programs.coolercontrol.functions.<name>.f_type`

Identity or Standard. Unset it is Standard when `response_delay`, `deviance` or `only_downward` is set, which only Standard takes.

Type: `null or string`. Default: `null`.

### `programs.coolercontrol.functions.<name>.name`

The name the app shows.

Type: `string`.

### `programs.coolercontrol.functions.<name>.only_downward`

Whether the two above hold on the way down only.

Type: `null or boolean`. Default: `null`.

### `programs.coolercontrol.functions.<name>.response_delay`

Seconds before a change is applied.

Type: `null or signed integer`. Default: `null`.

### `programs.coolercontrol.functions.<name>.step_size_max_decreasing`

As `duty_maximum`, on the way down.

Type: `integer between 0 and 100 (both inclusive)`. Default: `0`.

### `programs.coolercontrol.functions.<name>.step_size_min_decreasing`

As `duty_minimum`, on the way down. 0 uses the same as on the way up.

Type: `integer between 0 and 100 (both inclusive)`. Default: `0`.

### `programs.coolercontrol.functions.<name>.threshold_hopping`

Whether a duty that stayed unchanged for 30 seconds may pass the thresholds to reach the curve.

Type: `boolean`. Default: `false`.

### `programs.coolercontrol.functions.<name>.uid`

The identity the daemon knows it by. Any text for a new one, and `coolerctl export-config` shows the ones there are.

Type: `string`.

### `programs.coolercontrol.modes`

Modes to create or change. The attribute names are free.

Type: `attribute set of (open submodule of (JSON value))`. Default: `{ }`.

### `programs.coolercontrol.modes.<name>.device_settings`

What the mode sets, by device uid and channel, on top of `devices`. The daemon can only store the settings it is running, so a new or changed mode runs for a moment to be stored.

Type: `attribute set of attribute set of (submodule)`. Default: `{ }`.

### `programs.coolercontrol.modes.<name>.device_settings.<name>.<name>.lcd`

LCD settings, as upstream's API takes them.

Type: `null or JSON value`. Default: `null`.

### `programs.coolercontrol.modes.<name>.device_settings.<name>.<name>.lighting`

Lighting settings, as upstream's API takes them.

Type: `null or JSON value`. Default: `null`.

### `programs.coolercontrol.modes.<name>.device_settings.<name>.<name>.profile_uid`

The profile that drives the channel.

Type: `null or string`. Default: `null`.

### `programs.coolercontrol.modes.<name>.device_settings.<name>.<name>.speed_fixed`

A fixed duty in percent instead of a profile.

Type: `null or signed integer`. Default: `null`.

### `programs.coolercontrol.modes.<name>.name`

The name the app shows.

Type: `string`.

### `programs.coolercontrol.modes.<name>.uid`

The uid of an existing mode. The daemon picks its own for a new one, so a mode is otherwise found by its name.

Type: `null or string`. Default: `null`.

### `programs.coolercontrol.profiles`

Profiles to create or change, as for `functions`.

Type: `attribute set of (open submodule of (JSON value))`. Default: `{ }`.

### `programs.coolercontrol.profiles.<name>.function_uid`

The function that smooths the profile. `0` is the daemon's own.

Type: `string`. Default: `"0"`.

### `programs.coolercontrol.profiles.<name>.name`

The name the app shows.

Type: `string`.

### `programs.coolercontrol.profiles.<name>.p_type`

Default, Fixed, Graph, Mix or Overlay.

Type: `string`. Default: `"Graph"`.

### `programs.coolercontrol.profiles.<name>.speed_fixed`

The duty of a Fixed profile in percent.

Type: `null or signed integer`. Default: `null`.

### `programs.coolercontrol.profiles.<name>.speed_profile`

The curve of a Graph.

Type: `list of (submodule)`. Default: `[ ]`.

### `programs.coolercontrol.profiles.<name>.speed_profile.*.duty`

The duty at this temperature in percent.

Type: `integer between 0 and 100 (both inclusive)`.

### `programs.coolercontrol.profiles.<name>.speed_profile.*.temp`

A temperature in degrees Celsius.

Type: `signed integer or floating point number`.

### `programs.coolercontrol.profiles.<name>.temp_source`

The temperature a Graph follows. The daemon refuses a Graph without one.

Type: `null or (submodule)`. Default: `null`.

### `programs.coolercontrol.profiles.<name>.temp_source.device_uid`

The device the temperature belongs to.

Type: `string`.

### `programs.coolercontrol.profiles.<name>.temp_source.temp_name`

The daemon's name for the temperature, not its label.

Type: `string`.

### `programs.coolercontrol.profiles.<name>.uid`

The identity the daemon knows it by. Any text for a new one, and `coolerctl export-config` shows the ones there are.

Type: `string`.

### `programs.coolercontrol.settings`

Settings of the daemon to change. `coolerctl settings show` lists them all.

Type: `attribute set of (JSON value)`. Default: `{ }`.

Example:

```nix
{
  apply_on_boot = true;
  poll_rate = 1.0;
  startup_delay = 4;
}
```

### `programs.coolercontrol.stateFile`

The declared state as the file `coolerctl apply` takes.

Type: `absolute path`. Read only.

### `programs.coolercontrol.url`

The address of the daemon.

Type: `string`. Default: `"https://localhost:11987"`.

## NixOS module

Declared in [module.nix](../module.nix).

### `programs.coolercontrol.enable`

Whether to enable CoolerControl cooling device management.

Type: `boolean`. Default: `false`.

### `programs.coolercontrol.package`

The coolercontrold package to use.

Type: `package`. Default: `pkgs.coolercontrol.coolercontrold`.

### `programs.coolercontrol.cli.enable`

Whether to install the coolerctl CLI tool.

Type: `boolean`. Default: `true`.

### `programs.coolercontrol.cli.package`

The coolerctl CLI package to use.

Type: `package`. Default: `pkgs.coolercontrol.coolerctl`.

### `programs.coolercontrol.configFile`

A config.toml copied into the daemon's configuration directory once, on a machine where the daemon has not written its own yet. The daemon owns the file from then on; a change here reaches only a machine that has none.

Type: `null or absolute path`. Default: `null`.

### `programs.coolercontrol.gui.enable`

Whether to install the desktop app.

Type: `boolean`. Default: `true`.

### `programs.coolercontrol.gui.package`

The CoolerControl GUI package to use.

Type: `package`. Default: `pkgs.coolercontrol.coolercontrol-gui`.

### `programs.coolercontrol.guiPackage`

Alias of {option}`programs.coolercontrol.gui.package`.

Type: `package`.

### `programs.coolercontrol.plugins.enable`

Whether to enable the `cc-plugin-user` system user and group that unprivileged CoolerControl plugins run as.

Type: `boolean`. Default: `false`.
