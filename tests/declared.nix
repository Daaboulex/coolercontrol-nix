let
  device_uid = "8de6ce6bf21da2316d951a87dbf19be32ac1a53bdea47462a5e3663c1159bb49";
  temp_source = {
    inherit device_uid;
    temp_name = "temp1";
  };
in
{
  functions = {
    smooth = {
      uid = "smooth";
      name = "Smooth";
      duty_minimum = 1;
    };
    slow = {
      uid = "slow";
      name = "Someone's slow one";
      response_delay = 3;
      deviance = 2.5;
      only_downward = true;
    };
  };

  profiles = {
    curve = {
      uid = "curve";
      name = "Curve";
      function_uid = "smooth";
      inherit temp_source;
      speed_profile = [
        {
          temp = 30;
          duty = 20;
        }
        {
          temp = 45;
          duty = 60;
        }
        {
          temp = 80;
          duty = 100;
        }
      ];
    };
    half = {
      uid = "half";
      name = "Half";
      p_type = "Fixed";
      speed_fixed = 50;
    };
    louder = {
      uid = "louder";
      name = "Louder of two";
      p_type = "Mix";
      mix_function_type = "Max";
      member_profile_uids = [
        "curve"
        "half"
      ];
    };
  };

  customSensors = {
    hottest = {
      id = "hottest";
      sources = [ { inherit temp_source; } ];
    };
    file = {
      id = "file";
      cs_type = "File";
      file_path = "/build/sensor";
    };
  };

  modes = {
    loud = {
      name = "Loud";
      device_settings.${device_uid}.fan1.speed_fixed = 100;
    };
    quiet = {
      name = "Quiet";
      device_settings.${device_uid}.fan1.profile_uid = "curve";
    };
  };
  activeMode = "Quiet";

  devices.board = {
    uid = device_uid;
    channels.fan2.speed_fixed = 40;
  };

  alerts = [
    {
      name = "Too hot";
      min = 0;
      max = 95;
      warmup_duration = 5;
      desktop_notify_audio = true;
      channel_sources = [
        {
          inherit device_uid;
          channel_name = "temp1";
        }
      ];
    }
  ];

  settings = {
    startup_delay = 4;
    poll_rate = 1.0;
  };
}
