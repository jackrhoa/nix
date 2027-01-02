{ pkgs, ... }: {
  programs.zsh = {
      enable = true;
      history.share = false;
      initContent = ''
        nv() {
          local cd_file=$(mktemp)
          NVIM_CD_FILE=$cd_file nvim "$@"

          local last_dir=$(cat "$cd_file")
          rm -f "$cd_file"

          if [[ -d $last_dir ]]; then
            cd "$last_dir"
          fi
        }
      '';
  };

  programs.zsh.shellAliases = {
    whatismyip = "curl ipinfo.io";
     
    ls = "eza --icons=auto --group-directories-first";
    ll = "eza -l --icons=auto --group-directories-first --git --header";
    la = "eza -la --icons=auto --group-directories-first --git";
    lt = "eza --tree --level=3 --icons=auto --group-directories-first --collapse 'node_modules'";

    cl = "claude";

    jackr = "noglob short";
    
    g = "git";
  };

  programs.zsh.shellAliases.nrs = 
    if pkgs.stdenv.hostPlatform.isDarwin
    then "sudo darwin-rebuild switch"
    else "sudo nixos-rebuild switch --flake ~/.config/nix#desktop";

  programs.zsh.shellAliases.nrb =
    if pkgs.stdenv.hostPlatform.isDarwin
    then "darwin-rebuild build"
    else "nixos-rebuild build --flake ~/.config/nix#desktop";
}

