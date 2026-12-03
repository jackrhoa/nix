{ pkgs, ... }: {
  programs.zsh = {
      enable = true;
      history.share = false;
  };

  programs.zsh.shellAliases = {
    whatismyip = "curl ipinfo.io";
     
    ls = "eza --icons=auto --group-directories-first";
    ll = "eza -l --icons=auto --group-directories-first --git --header";
    la = "eza -la --icons=auto --group-directories-first --git";
    lt = "eza --tree --level=3 --icons=auto --group-directories-first --collapse 'node_modules'";

    cl = "claude";
    nv = "nvim";

    jackr = "noglob short";
    
    g = "git";
  };

  programs.zsh.shellAliases.nrs = 
    if pkgs.stdenv.hostPlatform.isDarwin
    then "sudo darwin-rebuild switch"
    else "sudo nixos-rebuild switch --flake ~/.config/nix#desktop";
}

