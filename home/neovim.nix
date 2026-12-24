{ pkgs, ... }: {
  home.packages = with pkgs; [
    nixd
    lua-language-server
    vtsls
    tinymist
    clang-tools
    jdt-language-server
    basedpyright
  ];
  
  programs.neovim = {
    enable = true;
    package = pkgs.unstable.neovim-unwrapped;
    plugins = with pkgs.vimPlugins; [ gitsigns-nvim oil-nvim ];
    initLua = builtins.readFile ./nvim/init.lua;
    defaultEditor = true;
  };

  xdg.configFile."nvim/lsp".source = ./nvim/lsp;
  xdg.configFile."nvim/lua".source = ./nvim/lua;

}
