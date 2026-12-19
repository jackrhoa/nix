local root = vim.fn.expand('~/.config/nix-darwin')
if vim.fn.isdirectory(root) == 0 then
  root = vim.fn.expand('~/.config/nix')
end

local flake = ('(builtins.getFlake "%s")'):format(root)
local darwin = flake .. '.darwinConfigurations."M3-MacBook-Pro1"'
local nixos = flake .. '.nixosConfigurations."desktop"'
local host = vim.fn.has('mac') == 1 and darwin or nixos

return {
  cmd = { 'nixd' },
  filetypes = { 'nix' },
  root_markers = { 'flake.nix', '.git' },
  settings = {
    nixd = {
      nixpkgs = { expr = host .. '.pkgs' },
      options = {
        darwin = { expr = darwin .. '.options' },
        nixos = { expr = nixos .. '.options' },
        ['home-manager'] = { expr = host .. '.options.home-manager.users.type.getSubOptions []' },
      },
    },
  },
}
