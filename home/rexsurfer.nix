{ pkgs, lib, config, rexsurfer, ... }:
let
  package = pkgs.stdenvNoCC.mkDerivation {
    pname = "rexsurfer";
    version = rexsurfer.shortRev;
    src = rexsurfer;

    buildInputs = [ pkgs.python3 ];
    dontBuild = true;

    installPhase = ''
      runHook preInstall
      install -Dm755 bin/rexsurfer-runner $out/bin/rexsurfer-runner
      install -Dm644 -t $out/share/rexsurfer lua/rexsurfer.lua lua/rexsurfer-watch.lua
      substituteInPlace $out/share/rexsurfer/rexsurfer.lua \
        --replace-fail "@runner@" "$out/bin/rexsurfer-runner"
      substituteInPlace $out/share/rexsurfer/rexsurfer-watch.lua \
        --replace-fail "@module@" "$out/share/rexsurfer/rexsurfer.lua"
      runHook postInstall
    '';
  };
  logFile = "${config.home.homeDirectory}/Library/Logs/rexsurfer.log";
in
{
  home.packages = [ package ];

  xdg.configFile."rex/rexsurfer.lua".source = "${package}/share/rexsurfer/rexsurfer.lua";

  launchd.agents.rexsurfer = {
    enable = true;
    config = {
      ProgramArguments = [
        (lib.getExe config.programs.rex.package)
        "--autostart=false"
        "do"
        "${package}/share/rexsurfer/rexsurfer-watch.lua"
        "--all"
      ];
      RunAtLoad = true;
      KeepAlive = true;
      ThrottleInterval = 30;
      ProcessType = "Background";
      StandardOutPath = logFile;
      StandardErrorPath = logFile;
    };
  };
}
