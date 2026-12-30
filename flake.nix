{
  description = "CoolerControl — monitor and control your cooling devices on NixOS";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-parts.url = "github:hercules-ci/flake-parts";
    git-hooks = {
      url = "github:cachix/git-hooks.nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    home-manager = {
      url = "github:nix-community/home-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    std = {
      url = "github:Daaboulex/nix-packaging-standard/release";
      inputs.nixpkgs.follows = "nixpkgs";
      inputs.git-hooks.follows = "git-hooks";
    };
  };

  outputs =
    inputs@{ flake-parts, self, ... }:
    let
      # Upstream version, source, and per-language dependency hashes.
      # The standard's package-update workflow bumps these on each new GitLab tag
      # (.github/update.json names them: hash, npmDepsHash, cargoHash).
      version = "5.2.1";
      mkSrc =
        p:
        p.fetchFromGitLab {
          owner = "coolercontrol";
          repo = "coolercontrol";
          rev = version;
          hash = "sha256-fL5JFYPZxCNuwL3yaBjReE9fV+v7es4GPmqzaYYP190=";
        };
      npmDepsHash = "sha256-SZi3ctWUZYV3y6DorwZl9c7irNBZtn5Jm/aJTsNWsEw=";
      cargoHash = "sha256-YtoqMGPJ3dwvt5FxVdMn//xHgVmkZwSTqXZW08GgOwQ=";
    in
    flake-parts.lib.mkFlake { inherit inputs; } {
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];

      imports = [
        inputs.std.flakeModules.base
        {
          perSystem.std.option-reference = {
            "NixOS module" = ./module.nix;
            "Home Manager module" = ./hm-module.nix;
          };
        }
      ];

      # why: nixpkgs' module read `pkgs.coolercontrol` until its 5.2.1 and reads the top level since
      flake.overlays.default = final: _prev: {
        inherit (final.coolercontrol) coolercontrold coolercontrol-gui;
        coolercontrol =
          let
            src = mkSrc final;
            coolercontrol-ui-data = final.callPackage ./coolercontrol-ui-data.nix {
              inherit version src npmDepsHash;
            };
          in
          {
            inherit coolercontrol-ui-data;
            coolercontrold = final.callPackage ./coolercontrold.nix {
              inherit
                version
                src
                cargoHash
                coolercontrol-ui-data
                ;
            };
            coolercontrol-gui = final.callPackage ./coolercontrol-gui.nix { inherit version src; };
            coolerctl = final.callPackage ./coolerctl/package.nix { };
          };
      };
      flake.nixosModules.default = import ./module.nix;
      flake.homeModules.default = import ./hm-module.nix;

      perSystem =
        {
          system,
          pkgs,
          self',
          ...
        }:
        let
          src = mkSrc pkgs;
          everyOption.programs.coolercontrol = {
            enable = true;
            plugins.enable = true;
            configFile = ./tests/config.toml;
          };
          stateFile =
            settings:
            (inputs.home-manager.lib.homeManagerConfiguration {
              inherit pkgs;
              modules = [
                self.homeModules.default
                {
                  home = {
                    username = "ci";
                    homeDirectory = "/home/ci";
                    stateVersion = "24.05";
                  };
                  programs.coolercontrol = settings // {
                    enable = true;
                  };
                }
              ];
            }).config.programs.coolercontrol.stateFile;
        in
        {
          packages.coolercontrol-ui-data = pkgs.callPackage ./coolercontrol-ui-data.nix {
            inherit version src npmDepsHash;
          };
          # The daemon embeds the built web UI, so it consumes ui-data directly.
          packages.coolercontrold = pkgs.callPackage ./coolercontrold.nix {
            inherit version src cargoHash;
            inherit (self'.packages) coolercontrol-ui-data;
          };
          packages.coolercontrol-gui = pkgs.callPackage ./coolercontrol-gui.nix { inherit version src; };
          checks.gui-starts-bare = inputs.std.lib.guiStartsBare {
            inherit pkgs;
            app = self'.packages.coolercontrol-gui;
            absent."libwidevinecdm.so" = "Chromium plays copy-protected video with it, and the app plays none";
          };
          packages.coolerctl = pkgs.callPackage ./coolerctl/package.nix { };
          packages.default = self'.packages.coolercontrold;

          checks.coolerctl-matches-the-api-document = pkgs.callPackage ./tests/api-document.nix {
            inherit src;
            exportedState = stateFile (import ./coolerctl/export-config.golden);
          };

          checks.declared-state-reaches-the-fan = pkgs.callPackage ./tests/daemon.nix {
            inherit (self'.packages) coolercontrold coolerctl;
            stateFile = stateFile (import ./tests/declared.nix);
          };

          # The daemon reaches libdrm through libdrm_amdgpu_sys, which dlopens
          # libdrm_amdgpu.so.1, so nothing links it and buildInputs alone leaves
          # it unresolvable: AMD detection degrades and an RDNA3/4 card is never
          # identified, with only a warning in the log to say so.
          checks.gpu-stress-libraries-resolve =
            pkgs.runCommand "gpu-stress-libraries-resolve"
              {
                nativeBuildInputs = [ pkgs.patchelf ];
                daemon = self'.packages.coolercontrold;
              }
              ''
                bin="$daemon/bin/.coolercontrold-wrapped"
                [ -f "$bin" ] || bin="$daemon/bin/coolercontrold"
                rpath=$(patchelf --print-rpath "$bin")
                for lib in libvulkan.so.1 libEGL.so.1; do
                  found=""
                  for dir in ''${rpath//:/ }; do
                    [ -e "$dir/$lib" ] && found="$dir"
                  done
                  if [ -z "$found" ]; then
                    echo "::error::the GPU stress test dlopens $lib and nothing in the daemon's RUNPATH provides it, so it finds no GPU when run as a service"
                    exit 1
                  fi
                done
                touch "$out"
              '';
          checks.amdgpu-library-resolves =
            pkgs.runCommand "amdgpu-library-resolves"
              {
                nativeBuildInputs = [ pkgs.patchelf ];
                daemon = self'.packages.coolercontrold;
              }
              ''
                bin="$daemon/bin/.coolercontrold-wrapped"
                [ -f "$bin" ] || bin="$daemon/bin/coolercontrold"
                if [ ! -f "$bin" ]; then
                  echo "::error::no coolercontrold binary at $daemon/bin to inspect"
                  exit 1
                fi

                found=""
                for dir in $(patchelf --print-rpath "$bin" | tr ':' ' '); do
                  if [ -e "$dir/libdrm_amdgpu.so.1" ]; then
                    found="$dir"
                  fi
                done

                if [ -z "$found" ]; then
                  echo "::error::the daemon dlopens libdrm_amdgpu.so.1 and nothing in its RUNPATH provides it, so AMD detection degrades and an RDNA3/4 card is never identified"
                  exit 1
                fi

                touch "$out"
              '';

          checks.module-eval-nixos = inputs.std.lib.nixosModuleCheck {
            inherit (inputs) nixpkgs;
            inherit system;
            overlays = [ self.overlays.default ];
            module = ./module.nix;
            config = everyOption;
          };
          std.vm.service = {
            emulate = true;
            pkgs = pkgs.extend self.overlays.default;
            nodes.machine.imports = [
              ./module.nix
              everyOption
            ];
            testScript = ''
              import json


              def settings():
                  machine.wait_for_unit("coolercontrold.service")
                  machine.wait_until_succeeds("coolerctl handshake")
                  return json.loads(machine.succeed("coolerctl --json settings show"))


              with subtest("the daemon starts from the declared config file"):
                  machine.wait_for_unit("coolercontrold.service")
                  machine.wait_until_succeeds("coolerctl auth login --password coolAdmin")
                  first = settings()
                  assert first["startup_delay"] == 4, first

              with subtest("a reboot keeps what was changed since"):
                  settings()
                  machine.succeed("coolerctl settings update --startup-delay 2")
                  machine.shutdown()
                  later = settings()
                  assert later["startup_delay"] == 2, later
            '';
          };
          # why: the daemon gives systemctl ten seconds to start a plugin, which an emulated processor does not hold
          std.vm.plugin = {
            pkgs = pkgs.extend self.overlays.default;
            nodes.machine.imports = [
              ./module.nix
              everyOption
            ];
            testScript =
              let
                plugin = (pkgs.formats.toml { }).generate "manifest.toml" {
                  id = "probe";
                  type = "integration";
                  executable = pkgs.lib.getExe' pkgs.coreutils "sleep";
                  args = [ "infinity" ];
                };
              in
              ''
                machine.wait_for_unit("coolercontrold.service")
                machine.wait_until_succeeds("coolerctl handshake")
                machine.succeed(
                    "install -Dm644 ${plugin} /var/lib/coolercontrol/plugins/probe/manifest.toml",
                    "systemctl restart coolercontrold",
                )
                machine.wait_for_unit("cc-plugin-probe.service")
                owner = machine.succeed("stat -c %U /proc/$(systemctl show -P MainPID cc-plugin-probe)").strip()
                assert owner == "cc-plugin-user", owner
              '';
          };
          checks.nixpkgs-module-takes-these-packages =
            let
              inherit (inputs.nixpkgs) lib;
              machine = lib.nixosSystem {
                modules = [
                  {
                    nixpkgs.hostPlatform = system;
                    nixpkgs.overlays = [ self.overlays.default ];
                    programs.coolercontrol.enable = true;
                    system.stateVersion = lib.trivial.release;
                  }
                ];
              };
              ours = machine.pkgs.coolercontrol;
              has = list: package: lib.any (p: p.outPath == package.outPath) list;
            in
            pkgs.runCommand "nixpkgs-module-takes-these-packages"
              {
                daemon = has machine.config.systemd.packages ours.coolercontrold;
                gui = has machine.config.environment.systemPackages ours.coolercontrol-gui;
              }
              ''
                if [ "$daemon$gui" != 11 ]; then
                  echo "::error::nixpkgs' programs.coolercontrol module does not take its packages from this overlay"
                  exit 1
                fi
                touch "$out"
              '';
          checks.module-eval-hm = inputs.std.lib.homeModuleCheck {
            inherit (inputs) nixpkgs home-manager;
            inherit system;
            module = ./hm-module.nix;
            config.programs.coolercontrol = import ./tests/declared.nix // {
              enable = true;
              extraCommands = [ "true" ];
            };
          };
        };
    };
}
