{ pkgs, lib, config, sops-nix, ... }:
let
  keyFile = "${config.xdg.configHome}/sops/age/keys.txt";

  sshKeys = [
    "agent_vps_do_yubi1"
    "cs_portal"
    "deploy_vps"
    "desktop-rasp-lite-key"
    "do_vps"
    "git_key"
    "git_key_yubi2"
    "github_auth_key"
    "github_signing_key"
    "github_signing_key2"
    "haos_yubi1"
    "haos_yubi2"
    "homelab_dropbear"
    "id_ed25519"
    "nix-builder-nixos"
    "nixos-desktop-agent"
    "nixos-desktop-ts"
    "nixos-desktop-ts-yubi2"
    "user_vps_do_yubi1"
    "user_vps_do_yubi2"
  ];

  sshFiles = sshKeys ++ map (k: "${k}.pub") sshKeys;

  sshSecret = name: lib.nameValuePair "ssh/${name}" {
    path = "${config.home.homeDirectory}/.ssh/${name}";
    mode = if lib.hasSuffix ".pub" name then "0444" else "0400";
  };
in
{
  imports = [ sops-nix.homeManagerModules.sops ];

  home.packages = [ pkgs.sops ];
  home.sessionVariables.SOPS_AGE_KEY_FILE = keyFile;

  sops = {
    age.keyFile = keyFile;
    defaultSopsFile = ../secrets/macbook.yaml;
    secrets = lib.listToAttrs (map sshSecret sshFiles);
  };
}
