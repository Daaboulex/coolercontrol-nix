{
  config,
  lib,
  pkgs,
  ...
}:
let
  inherit (lib) mkOption types;
  cfg = config.programs.coolercontrol;
  json = pkgs.formats.json { };

  object =
    options:
    types.submodule {
      freeformType = json.type;
      options = options // {
        extra = mkOption {
          type = types.attrsOf json.type;
          default = { };
          visible = false;
          description = "Fields that go over the ones beside it.";
        };
      };
    };

  unset =
    type: description:
    mkOption {
      type = types.nullOr type;
      default = null;
      inherit description;
    };

  uid = mkOption {
    type = types.str;
    description = "The identity the daemon knows it by. Any text for a new one, and `coolerctl export-config` shows the ones there are.";
  };

  name = mkOption {
    type = types.str;
    description = "The name the app shows.";
  };

  tempSource = types.submodule {
    options = {
      device_uid = mkOption {
        type = types.str;
        description = "The device the temperature belongs to.";
      };
      temp_name = mkOption {
        type = types.str;
        description = "The daemon's name for the temperature, not its label.";
      };
    };
  };

  function = object {
    inherit uid name;
    f_type = unset types.str "Identity or Standard. Unset it is Standard when `response_delay`, `deviance` or `only_downward` is set, which only Standard takes.";
    duty_minimum = mkOption {
      type = types.ints.between 1 100;
      default = 2;
      description = "The smallest change of the duty that is applied, in percent points.";
    };
    duty_maximum = mkOption {
      type = types.ints.between 0 100;
      default = 100;
      description = "The largest change of the duty applied at once. 0 makes `duty_minimum` the size of every step.";
    };
    step_size_min_decreasing = mkOption {
      type = types.ints.between 0 100;
      default = 0;
      description = "As `duty_minimum`, on the way down. 0 uses the same as on the way up.";
    };
    step_size_max_decreasing = mkOption {
      type = types.ints.between 0 100;
      default = 0;
      description = "As `duty_maximum`, on the way down.";
    };
    threshold_hopping = mkOption {
      type = types.bool;
      default = false;
      description = "Whether a duty that stayed unchanged for 30 seconds may pass the thresholds to reach the curve.";
    };
    response_delay = unset types.int "Seconds before a change is applied.";
    deviance = unset types.number "How many degrees the temperature has to move before the duty follows.";
    only_downward = unset types.bool "Whether the two above hold on the way down only.";
  };

  profile = object {
    inherit uid name;
    p_type = mkOption {
      type = types.str;
      default = "Graph";
      description = "Default, Fixed, Graph, Mix or Overlay.";
    };
    function_uid = mkOption {
      type = types.str;
      default = "0";
      description = "The function that smooths the profile. `0` is the daemon's own.";
    };
    speed_fixed = unset types.int "The duty of a Fixed profile in percent.";
    temp_source = unset tempSource "The temperature a Graph follows. The daemon refuses a Graph without one.";
    speed_profile = mkOption {
      type = types.listOf (
        types.submodule {
          options = {
            temp = mkOption {
              type = types.number;
              description = "A temperature in degrees Celsius.";
            };
            duty = mkOption {
              type = types.ints.between 0 100;
              description = "The duty at this temperature in percent.";
            };
          };
        }
      );
      default = [ ];
      description = "The curve of a Graph.";
    };
  };

  channel = types.submodule {
    options = {
      profile_uid = unset types.str "The profile that drives the channel.";
      speed_fixed = unset types.int "A fixed duty in percent instead of a profile.";
      lighting = unset json.type "Lighting settings, as upstream's API takes them.";
      lcd = unset json.type "LCD settings, as upstream's API takes them.";
    };
  };

  mode = object {
    inherit name;
    uid = unset types.str "The uid of an existing mode. The daemon picks its own for a new one, so a mode is otherwise found by its name.";
    device_settings = mkOption {
      type = types.attrsOf (types.attrsOf channel);
      default = { };
      description = "What the mode sets, by device uid and channel, on top of `devices`. The daemon can only store the settings it is running, so a new or changed mode runs for a moment to be stored.";
    };
  };

  device = types.submodule {
    options = {
      uid = mkOption {
        type = types.str;
        description = "The uid of the device, from `coolerctl devices list`.";
      };
      is_legacy690 = unset types.bool "Whether an AseTek 690 cooler is the legacy one.";
      thinkpad_fan_control = unset types.bool "Whether the daemon may drive a ThinkPad's fan.";
      channels = mkOption {
        type = types.attrsOf channel;
        default = { };
        description = "What drives each channel of the device.";
      };
    };
  };

  customSensor = object {
    id = mkOption {
      type = types.str;
      description = "The name of the sensor, which is also its identity.";
    };
    cs_type = mkOption {
      type = types.str;
      default = "Mix";
      description = "Mix, File, Offset, TimeAverage or ExponentialMovingAvg.";
    };
    mix_function = unset types.str "How a Mix joins its sources: Min, Max, Delta, Avg, WeightedAvg or Sum. Unset it is Max.";
    sources = unset (types.listOf (
      types.submodule {
        freeformType = json.type;
        options = {
          temp_source = unset tempSource "The temperature this source reads.";
          weight = mkOption {
            type = types.ints.u8;
            default = 1;
            description = "The weight of the source in a WeightedAvg.";
          };
        };
      }
    )) "What the sensor reads.";
  };

  alert = types.submodule (
    { config, ... }:
    {
      freeformType = json.type;
      options = {
        inherit name;
        uid = mkOption {
          type = types.str;
          default = config.name;
          defaultText = lib.literalExpression "name";
          description = "The identity the daemon knows it by.";
        };
        min = mkOption {
          type = types.number;
          description = "The alert fires below this value.";
        };
        max = mkOption {
          type = types.number;
          description = "The alert fires above this value.";
        };
        warmup_duration = mkOption {
          type = types.number;
          default = 0;
          description = "Seconds the value has to be out of range before the alert fires.";
        };
        channel_sources = mkOption {
          type = types.listOf (
            types.submodule {
              options = {
                device_uid = mkOption {
                  type = types.str;
                  description = "The device to watch.";
                };
                channel_name = mkOption {
                  type = types.str;
                  description = "The daemon's name for the channel or the temperature, not its label.";
                };
                channel_metric = mkOption {
                  type = types.str;
                  default = "Temp";
                  description = "Temp, Duty, Load, RPM or Freq. The same for every source of one alert.";
                };
              };
            }
          );
          description = "What the alert watches.";
        };
      };
    }
  );

  withoutNulls =
    value:
    if lib.isAttrs value then
      lib.mapAttrs (_: withoutNulls) (lib.filterAttrs (_: field: field != null) value)
    else if lib.isList value then
      map withoutNulls value
    else
      value;

  fields = entry: removeAttrs entry [ "extra" ] // entry.extra;

  asFunction =
    f:
    let
      standard = lib.any (field: f.${field} != null) [
        "response_delay"
        "deviance"
        "only_downward"
      ];
    in
    f
    // {
      f_type =
        if f.f_type != null then
          f.f_type
        else if standard then
          "Standard"
        else
          "Identity";
    };

  asProfile =
    p:
    p
    // {
      speed_profile =
        if p.speed_profile == [ ] then
          null
        else
          map (point: [
            point.temp
            point.duty
          ]) p.speed_profile;
    };

  asCustomSensor =
    s:
    s
    // {
      mix_function = if s.cs_type == "Mix" && s.mix_function == null then "Max" else s.mix_function;
    };

  every = convert: entries: map (entry: fields (convert entry)) (lib.attrValues entries);
in
{
  imports = [
    (lib.mkRemovedOptionModule
      [
        "programs"
        "coolercontrol"
        "plugins"
      ]
      "The daemon takes a plugin's settings with the admin password only, which a login service does not have. Set them in the app or with `coolerctl plugins update-config`."
    )
  ];

  options.programs.coolercontrol = {
    enable = lib.mkEnableOption "applying the declared CoolerControl settings to the daemon at login";

    package = mkOption {
      type = types.package;
      default = pkgs.callPackage ./coolerctl/package.nix { };
      defaultText = lib.literalMD "this flake's `coolerctl`, built with your nixpkgs";
      description = "The `coolerctl` that applies the state.";
    };

    url = mkOption {
      type = types.str;
      default = "https://localhost:11987";
      description = "The address of the daemon.";
    };

    functions = mkOption {
      type = types.attrsOf function;
      default = { };
      description = "Functions to create or change. The attribute names are free. A field of upstream's API that has no option here can be set beside the others.";
    };

    profiles = mkOption {
      type = types.attrsOf profile;
      default = { };
      description = "Profiles to create or change, as for `functions`.";
    };

    customSensors = mkOption {
      type = types.attrsOf customSensor;
      default = { };
      description = "Custom sensors to create or change, as for `functions`.";
    };

    modes = mkOption {
      type = types.attrsOf mode;
      default = { };
      description = "Modes to create or change. The attribute names are free.";
    };

    activeMode = unset types.str "The mode to activate, by its uid or its name. Without one the settings of `devices` run.";

    devices = mkOption {
      type = types.attrsOf device;
      default = { };
      description = "What drives the channels of each device. The attribute names are free.";
    };

    alerts = mkOption {
      type = types.listOf alert;
      default = [ ];
      description = "Alerts to create or change. A field of upstream's API that has no option here can be set beside the others.";
    };

    settings = mkOption {
      type = types.attrsOf json.type;
      default = { };
      example = {
        apply_on_boot = true;
        startup_delay = 4;
        poll_rate = 1.0;
      };
      description = "Settings of the daemon to change. `coolerctl settings show` lists them all.";
    };

    extraCommands = mkOption {
      type = types.listOf types.str;
      default = [ ];
      description = "Shell commands to run after the state is applied.";
    };

    stateFile = mkOption {
      type = types.path;
      readOnly = true;
      description = "The declared state as the file `coolerctl apply` takes.";
    };
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion =
          cfg.activeMode == null
          || lib.any (
            mode:
            lib.elem cfg.activeMode [
              mode.uid
              mode.name
            ]
          ) (lib.attrValues cfg.modes)
          || lib.all (device: device.channels == { }) (lib.attrValues cfg.devices);
        message = "programs.coolercontrol.activeMode names a mode that is not in programs.coolercontrol.modes, and activating it resets every channel that programs.coolercontrol.devices sets. Declare the mode, or leave the channels to it.";
      }
    ];

    programs.coolercontrol.stateFile = json.generate "coolercontrol-state.json" (withoutNulls {
      functions = every asFunction cfg.functions;
      profiles = every asProfile cfg.profiles;
      custom_sensors = every asCustomSensor cfg.customSensors;
      modes = every lib.id cfg.modes;
      devices = lib.attrValues cfg.devices;
      active_mode = cfg.activeMode;
      inherit (cfg) alerts settings;
    });

    systemd.user.services.coolercontrol-apply = {
      Unit = {
        Description = "Apply the declared CoolerControl settings";
        After = [ "graphical-session.target" ];
      };
      Service = {
        Type = "oneshot";
        ExecStart = [
          "${lib.getExe cfg.package} --base-url ${cfg.url} apply --wait 30 ${cfg.stateFile}"
        ]
        ++ lib.optional (cfg.extraCommands != [ ]) (
          pkgs.writeShellScript "coolercontrol-extra-commands" (
            lib.concatStringsSep "\n" ([ "set -euo pipefail" ] ++ cfg.extraCommands)
          )
        );
        RemainAfterExit = true;
      };
      Install.WantedBy = [ "graphical-session.target" ];
    };
  };
}
