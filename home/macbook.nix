{ pkgs, config, ... }: {
  my.signingKeyName = "github_signing_key2";

  imports = [
    ./tmux.nix
    ./ghostty.nix
    ./maccy.nix
    ./sops.nix
    ./restic.nix
    # ./rexsurfer.nix
  ];

  programs.zsh = {
    enable = true;
    initContent = builtins.readFile ./zshrc;
  };

  programs.rex.enable = true;
  programs.rex.sshGuard = false;

  home.file.".ssh/libykcs11.dylib".source = "${pkgs.yubico-piv-tool}/lib/libykcs11.dylib";

  home.packages = [ 
    pkgs.unstable.swiftbar
    pkgs.tor
    pkgs.cmux
    pkgs.unstable.secretive
    pkgs.unstable.chatgpt
    (pkgs.ugrep.override { createGrepReplacementLinks = true; })
    ];

  programs.zsh.shellAliases = {
    # tailscale = "/Applications/Tailscale.app/Contents/MacOS/Tailscale";
    vim = "ECHO 'no. use NVIM'";
    
    # alias for decrypting files using age and Yubikey 1
    # takes 2 arg: file to decrypt and decrypted output file
    # outputs decrupted output file 
    ykd = "$HOME/LocalDocuments/scripts/age-plugin-yk-decrypt.sh";

    # alias for encrypting files using age and Yubikey 1
    # takes 1 arg: file to encrypt
    # output: file.age (encrypted version)
    yke = "$HOME/LocalDocuments/scripts/age-plugin-yk-encrypt.sh";
  };
  home.sessionPath = [
    "/etc/profiles/per-user/${config.home.username}/bin"
    "${config.home.homeDirectory}/.local/bin"
  ];

}
