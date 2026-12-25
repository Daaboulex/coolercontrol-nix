{
  runCommand,
  bubblewrap,
  jq,
  coolercontrold,
  coolerctl,
  stateFile,
}:
runCommand "declared-state-reaches-the-fan"
  {
    nativeBuildInputs = [
      bubblewrap
      jq
      coolercontrold
      coolerctl
    ];
    inherit stateFile;
    board = "8de6ce6bf21da2316d951a87dbf19be32ac1a53bdea47462a5e3663c1159bb49";
  }
  ''
    fail() {
      echo "::error::$1"
      tail -n 40 daemon.log
      exit 1
    }
    expect_pwm() {
      for _ in $(seq 40); do
        [ "$(cat "$hwmon/$1")" = "$2" ] && return
        sleep 0.5
      done
      fail "$3: $1 is $(cat "$hwmon/$1"), wanted $2"
    }

    export HOME=$PWD/home XDG_RUNTIME_DIR=$PWD/run CC_CONFIG_DIR=$PWD/state CC_DATA_DIR=$PWD/state
    hwmon=$PWD/sys/class/hwmon/hwmon0
    mkdir -p "$HOME" "$XDG_RUNTIME_DIR" "$CC_CONFIG_DIR" "$hwmon"
    echo nct6799 >"$hwmon/name"
    echo 45000 | tee "$hwmon/temp1_input" sensor
    for fan in 1 2; do
      echo 900 >"$hwmon/fan''${fan}_input"
      echo 0 >"$hwmon/pwm$fan"
      echo 5 >"$hwmon/pwm''${fan}_enable"
    done

    bwrap --unshare-user --uid 0 --gid 0 --die-with-parent \
      --dev-bind /dev /dev --bind /proc /proc --ro-bind /nix /nix --ro-bind /bin /bin --ro-bind /etc /etc \
      --bind "$NIX_BUILD_TOP" "$NIX_BUILD_TOP" --bind /tmp /tmp --bind "$PWD/sys" /sys \
      coolercontrold >daemon.log 2>&1 &

    for _ in $(seq 120); do
      coolerctl handshake >/dev/null 2>&1 && break
      sleep 0.5
    done
    coolerctl auth login --password coolAdmin || fail "the daemon takes no login"
    grep -q 'stress-ng found at' daemon.log || fail "the daemon finds no stress-ng for its stress tests"
    coolerctl --json devices list | jq -e --arg uid "$board" 'any(.devices[]; .uid == $uid)' >/dev/null ||
      fail "the daemon gives the test's fan controller another uid than tests/declared.nix names"

    coolerctl apply "$stateFile" || fail "the declared state was not applied"
    expect_pwm pwm1 153 "45 degrees on the declared curve is 60 percent"
    expect_pwm pwm2 102 "the declared fixed duty is 40 percent"
    echo 80000 >"$hwmon/temp1_input"
    expect_pwm pwm1 255 "80 degrees on the declared curve is 100 percent"

    coolerctl apply "$stateFile" | tee again
    ! grep -v ': unchanged$' again || fail "applying the same state again changed something"

    coolerctl --json modes list | jq -e '
      [.modes[] | {(.name): [.device_settings[][1][] | {(.channel_name): (.speed_fixed // .profile_uid)}] | add}] | add
      == {"Loud": {"fan1": 100, "fan2": 40}, "Quiet": {"fan1": "curve", "fan2": 40}}' >/dev/null ||
      fail "a stored mode does not hold its own channels on top of the declared devices"

    coolerctl devices set-manual "$board" fan1 10
    expect_pwm pwm1 26 "a duty set by hand is 10 percent"
    coolerctl apply "$stateFile" || fail "the state was not applied again"
    expect_pwm pwm1 255 "the declared mode is active again"

    jq '.functions[0].no_such_field = 1' "$stateFile" >unknown.json
    ! coolerctl apply unknown.json 2>refusal || fail "a field the daemon drops passed as applied"
    grep -q 'the daemon did not take no_such_field' refusal || fail "the dropped field is not named"

    coolerctl export-config >exported.nix || fail "the state cannot be exported"
    touch "$out"
  ''
