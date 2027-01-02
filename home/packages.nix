{ pkgs, ... }:
{
  home.packages = with pkgs; [
    colima
    docker
    docker-compose
    docker-buildx
    nodejs_24
    python3
    pnpm
    ripgrep
    maven
    fd
    age
    age-plugin-yubikey
    yubikey-manager
    yubico-piv-tool
    zstd
    unzip
    openssl
    openssh
    eza-local 
    short
    wireshark
    gws
    google-cloud-sdk
    gh
    gh-stack
    dig
    nmap
    git-filter-repo
    awscli2
    ssm-session-manager-plugin # required for awscli2
  ] ++ [
    pkgs.unstable.vscode
    pkgs.unstable.terraform
    pkgs.unstable.codex
    pkgs.unstable.ffmpeg
    pkgs.unstable.exiftool
    pkgs.unstable.google-chrome
    pkgs.unstable.cf
    # pkgs.unstable.chromium
  ];

  xdg.dataFile."gh/extensions/gh-stack/gh-stack".source = "${pkgs.gh-stack}/bin/gh-stack";
}
