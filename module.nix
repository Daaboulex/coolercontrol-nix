{
  config,
  lib,
  pkgs,
  ...
}:

let
  cfg = config.programs.coolercontrol;
  pluginUser = "cc-plugin-user";
in
{
  # why: nixpkgs declares the same options, and this module holds all of them and more
  disabledModules = [ "programs/coolercontrol.nix" ];

  imports = [
    (lib.mkAliasOptionModule
      [ "programs" "coolercontrol" "guiPackage" ]
      [ "programs" "coolercontrol" "gui" "package" ]
    )
  ];

  options.programs.coolercontrol = {
    enable = lib.mkEnableOption "CoolerControl cooling device management";

    package = lib.mkOption {
      type = lib.types.package;
      default = pkgs.coolercontrol.coolercontrold;
      defaultText = lib.literalExpression "pkgs.coolercontrol.coolercontrold";
      description = "The coolercontrold package to use.";
    };

    gui = {
      enable = lib.mkOption {
        type = lib.types.bool;
        default = true;
        description = "Whether to install the desktop app.";
      };

      package = lib.mkOption {
        type = lib.types.package;
        default = pkgs.coolercontrol.coolercontrol-gui;
        defaultText = lib.literalExpression "pkgs.coolercontrol.coolercontrol-gui";
        description = "The CoolerControl GUI package to use.";
      };
    };

    cli = {
      enable = lib.mkOption {
        type = lib.types.bool;
        default = true;
        description = "Whether to install the coolerctl CLI tool.";
      };

      package = lib.mkOption {
        type = lib.types.package;
        default = pkgs.coolercontrol.coolerctl;
        defaultText = lib.literalExpression "pkgs.coolercontrol.coolerctl";
        description = "The coolerctl CLI package to use.";
      };
    };

    plugins.enable = lib.mkEnableOption "the `${pluginUser}` system user and group that unprivileged CoolerControl plugins run as";

    configFile = lib.mkOption {
      type = lib.types.nullOr lib.types.path;
      default = null;
      description = "A config.toml copied into the daemon's configuration directory once, on a machine where the daemon has not written its own yet. The daemon owns the file from then on; a change here reaches only a machine that has none.";
    };
  };

  config = lib.mkIf cfg.enable {
    environment.systemPackages =
      lib.optional cfg.gui.enable cfg.gui.package ++ lib.optional cfg.cli.enable cfg.cli.package;

    systemd = {
      packages = [ cfg.package ];
      tmpfiles.rules = lib.mkIf (cfg.configFile != null) [
        "d /var/lib/coolercontrol - - - -"
        "C /var/lib/coolercontrol/config.toml 0644 root root - ${cfg.configFile}"
      ];
      services.coolercontrold = {
        wantedBy = [ "multi-user.target" ];
        path = [
          pkgs.which
          pkgs.stress-ng
        ];
        # why: the daemon writes a unit per plugin, and /etc/systemd/system is read-only here
        environment.CC_SERVICE_DIR = "/run/systemd/system";
        serviceConfig.StateDirectory = "coolercontrol";
      };
    };

    users = lib.mkIf cfg.plugins.enable {
      users.${pluginUser} = {
        isSystemUser = true;
        group = pluginUser;
        description = "CoolerControl unprivileged plugin user";
      };
      groups.${pluginUser} = { };
    };
  };
}
