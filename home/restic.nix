{ pkgs, config, ... }:
let
  bucket = "mbp-restic-backup";
  logFile = "${config.home.homeDirectory}/Library/Logs/restic-r2.log";

  resticR2Backup = pkgs.writeShellApplication {
    name = "restic-r2-backup";
    text = ''
      PATH="${config.home.profileDirectory}/bin:$PATH"
      echo "=== Backup attempt: $(date) ==="
      restic-r2 backup "$HOME/ResticDocuments"
    '';
  };

  resticR2View = pkgs.writers.writePython3Bin "restic-r2-view" {
    libraries = [ pkgs.python3Packages.textual ];
    flakeIgnore = [ "E501" ];
  } (builtins.readFile ./restic/view.py);

  r3 = pkgs.writeShellApplication {
    name = "r3";
    text = ''
      if [ "''${1:-}" = view ]; then
        exec ${resticR2View}/bin/restic-r2-view
      fi
      exec restic-r2 "$@"
    '';
  };
in
{
  home.packages = [ r3 ];

  sops.secrets = {
    "restic/account_id" = { };
    "restic/password" = { };
    "restic/access_key_id" = { };
    "restic/secret_access_key" = { };
  };

  sops.templates."restic-r2.env".content = ''
    AWS_ACCESS_KEY_ID=${config.sops.placeholder."restic/access_key_id"}
    AWS_SECRET_ACCESS_KEY=${config.sops.placeholder."restic/secret_access_key"}
    AWS_DEFAULT_REGION=auto
  '';

  sops.templates."restic-r2-repository".content =
    "s3:https://${config.sops.placeholder."restic/account_id"}.r2.cloudflarestorage.com/${bucket}";

  services.restic = {
    enable = true;
    backups.r2 = {
      repositoryFile = config.sops.templates."restic-r2-repository".path;
      passwordFile = config.sops.secrets."restic/password".path;
      environmentFile = config.sops.templates."restic-r2.env".path;
    };
  };

  launchd.agents.restic-r2 = {
    enable = true;
    config = {
      ProgramArguments = [ "${resticR2Backup}/bin/restic-r2-backup" ];
      StartCalendarInterval = [ { Minute = 20; } ];
      StandardOutPath = logFile;
      StandardErrorPath = logFile;
    };
  };
}
