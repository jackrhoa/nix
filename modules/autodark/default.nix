{ pkgs, ... }:
let
  autodark = pkgs.stdenv.mkDerivation {
    pname = "autodark";
    version = "0.1.0";
    src = ./autodark.c;
    dontUnpack = true;
    buildPhase = ''
      $CC -O2 -Wall -o autodark $src -framework CoreFoundation -framework IOKit
    '';
    installPhase = ''
      install -Dm755 autodark $out/bin/autodark
    '';
    meta.platforms = pkgs.lib.platforms.darwin;
  };
in
{
  environment.systemPackages = [ autodark ];

  launchd.user.agents.autodark.serviceConfig = {
    ProgramArguments = [ "${autodark}/bin/autodark" "-d" "3" "-l" "8" "-i" "0.5" "-c" "2" ];
    RunAtLoad = true;
    KeepAlive = true;
    ProcessType = "Background";
    StandardOutPath = "/tmp/autodark.log";
    StandardErrorPath = "/tmp/autodark.log";
  };
}
