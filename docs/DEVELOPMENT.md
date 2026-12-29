# Development

```bash
git clone https://github.com/Daaboulex/coolercontrol-nix
cd coolercontrol-nix
nix develop
nix fmt
nix flake check --no-build
nix build .#coolercontrol-gui
nix build .#coolercontrol-ui-data
nix build .#coolercontrold
./result/bin/coolercontrold --help
```

| Command | What it does |
|---|---|
| `nix develop` | Enters the dev shell and installs the pre-commit hooks |
| `nix fmt` | Formats the flake, the module and the Home Manager module |
| `nix flake check --no-build` | Evaluation check |
| `nix build .#coolercontrol-gui` | Builds the full desktop app |
| `nix build .#coolercontrol-ui-data` | Builds the Vue web UI bundle |
| `nix build .#coolercontrold` | Builds the daemon only |

`nix build .#coolerctl` builds the CLI and runs its test suite.

## Layout

The packages, the overlay, both modules and the checks are wired together in
[`flake.nix`](../flake.nix).

| File | What it holds |
|---|---|
| [`coolercontrold.nix`](../coolercontrold.nix) | The daemon |
| [`coolercontrol-ui-data.nix`](../coolercontrol-ui-data.nix) | The web UI bundle |
| [`coolercontrol-gui.nix`](../coolercontrol-gui.nix) | The desktop app |
| [`coolerctl/`](../coolerctl/package.nix) | The CLI and its tests |
| [`module.nix`](../module.nix) | The NixOS module |
| [`hm-module.nix`](../hm-module.nix) | The Home Manager module |
| [`tests/`](../tests/daemon.nix) | The checks that start the daemon or read upstream's API document |

## Checks

- `declared-state-reaches-the-fan` starts the packaged daemon in the build with
  a made-up fan controller and applies [`tests/declared.nix`](../tests/declared.nix):
  the fan has to reach the declared duty, a second run has to change nothing, a
  duty set by hand has to be brought back, and a field the daemon drops has to
  be reported.
- `coolerctl-matches-the-api-document` holds every request of `coolerctl` to
  upstream's OpenAPI document, and proves that an exported configuration applied
  again changes nothing. A new command needs an entry in
  [`test_api_document.py`](../coolerctl/test_api_document.py).
- `nixpkgs-module-takes-these-packages` evaluates nixpkgs' own module with the
  overlay and fails when it installs another CoolerControl.
- `amdgpu-library-resolves` fails when nothing in the daemon's RUNPATH provides
  `libdrm_amdgpu.so.1`.
- `gpu-stress-libraries-resolve` does the same for `libvulkan.so.1` and
  `libEGL.so.1`.
- `module-eval-nixos` and `module-eval-hm` evaluate the two modules with their
  options set.
- `vm-service` boots a virtual machine with the NixOS module and every option
  of it set. The daemon has to answer with the setting from `configFile` and
  keep a setting changed since through a restart. By name:
  `nix build -L .#vm.service`.
- `vm-plugin` boots the same machine and has the daemon run a plugin as the
  user made for plugins. It runs only where the machine has KVM: the daemon
  gives `systemctl` ten seconds to start a plugin, and an emulated processor
  does not hold that. By name: `nix build -L .#vm.plugin`.

The CLI's own tests run when it is built. `export-config.golden` is what
`coolerctl export-config` prints for the replies in `replies.json`. It has an
extension the formatter does not match, since `nix fmt` would rewrite it.

## Upstream and updates

| | |
|---|---|
| Project | [coolercontrol/coolercontrol](https://gitlab.com/coolercontrol/coolercontrol) |
| License | GPL-3.0-or-later |
| Tracked | GitLab tags |

The tracked upstream version lives in [`flake.nix`](../flake.nix), next to the
source hash and the two dependency hashes. [`.github/update.json`](../.github/update.json)
names them (`hash`, `npmDepsHash`, `cargoHash`), and the packaging standard's
update workflow bumps them on each new GitLab tag.
