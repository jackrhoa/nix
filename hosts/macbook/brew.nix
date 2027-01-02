{ ... }: {
  homebrew = {
    enable = true;

    masApps = {
      "Bitwarden" = 1352778147;
      "DaVinci Resolve" = 571213070;
      "Keynote" = 361285480;
      "iMovie" = 408981434;
      "Microsoft Excel" = 462058435;
      "Microsoft Outlook" = 985367838;
      "Microsoft Word" = 462054704;
      "Tailscale" = 1475387142;
      "Wipr" = 1662217862;
      "Xcode" = 497799835;
      "CSE" = 6445840140;
    };

    casks = [
      "firefox"
      "netnewswire"
      "signal"
      "tor-browser"
      "spotify"
      "wifiman"
      "claude-duet"
      "claude"
      "brave-browser"
      "element"
      "yubico-authenticator"
      "rex-app"
      "zoom"
    ];

    onActivation = {
      autoUpdate = false;
      upgrade = false;
      cleanup = "check";
    };

  };
}
