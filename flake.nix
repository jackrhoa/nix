{
  description = "Jack's nix config";

  inputs = {
    determinate = {
      url = "https://flakehub.com/f/DeterminateSystems/determinate/3";
    };
    nixpkgs-nixos.url = "github:NixOS/nixpkgs/nixos-26.11";
    nixpkgs-darwin.url = "github:NixOS/nixpkgs/nixpkgs-26.11";
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    nix-darwin = {
      url = "github:nix-darwin/nix-darwin/nix-darwin-26.11";
      inputs.nixpkgs.follows = "nixpkgs-darwin";
    };
    home-manager = {
      url = "github:nix-community/home-manager/release-26.11";
      inputs.nixpkgs.follows = "nixpkgs-nixos";
    };
    nixpkgs-ollama.url = "github:NixOS/nixpkgs/293d6abedf0478e681a4dfcfcb35b30fc796a32f";
    eza-local = {
      url = "github:jackrhoa/eza/main";
      inputs.nixpkgs.follows = "nixpkgs-unstable";
    };

    url-shortener = {
      url = "github:jackrhoa/url-shortener/main";
      inputs.nixpkgs.follows = "nixpkgs-darwin";
    };

    autodark = {
      url = "github:jackrhoa/autodark/main";
      inputs.nixpkgs.follows = "nixpkgs-darwin";
    };
    autodark-release = {
      url = "https://github.com/jackrhoa/autodark/releases/download/v0.3.0/autodark.zip";
      flake = false;
    };

    sops-nix = {
      url = "github:Mic92/sops-nix";
      inputs.nixpkgs.follows = "nixpkgs-darwin";
    };

    rex.url = "https://pkgs.superlogical.com/rex/nix/stable.tar.gz";
    rexsurfer = {
      url = "github:grahamc/rex-shellway-surfer";
      flake = false;
    };
  };

  outputs = { self, determinate, nixpkgs-nixos, nixpkgs-darwin, nixpkgs-unstable, nixpkgs-ollama, nix-darwin, home-manager, eza-local, url-shortener, autodark, autodark-release, rex, rexsurfer, sops-nix }:
    let
      hmConfig = user: hostModule: {
        home-manager.useGlobalPkgs = true;
        home-manager.useUserPackages = true;
        home-manager.backupFileExtension = "hm-bak";
        home-manager.sharedModules = [ rex.homeManagerModules.default ];
        home-manager.extraSpecialArgs = { inherit rexsurfer sops-nix; };
        home-manager.users.${user}.imports = [
          ./home
          hostModule
        ];
      };
      unstableOverlay = {
        nixpkgs.overlays = [
          (final: prev: {
            unstable = import nixpkgs-unstable {
              system = prev.stdenv.hostPlatform.system;
              config.allowUnfree = true;
            };
            ollama-pinned = import nixpkgs-ollama {
              system = prev.stdenv.hostPlatform.system;
              config.allowUnfree = true;
            };
          })
        ];
      };

      ezaLocalOverlay = {
        nixpkgs.overlays = [ eza-local.overlays.default ];
      };

      urlShortenerOverlay = {
        nixpkgs.overlays = [ url-shortener.overlays.default ];
      };

      autodarkRelease = { pkgs, ... }: {
        services.autodark.package = pkgs.runCommand "autodark-release" { meta.mainProgram = "autodark"; } ''
          mkdir -p $out/Applications $out/bin
          cp -R ${autodark-release} $out/Applications/autodark.app
          ln -s ../Applications/autodark.app/Contents/MacOS/autodark $out/bin/autodark
        '';
      };

      commonModules = [
        unstableOverlay
        ezaLocalOverlay
        urlShortenerOverlay
        ./modules/tailscale.nix
      ];

    in
    {
      darwinConfigurations."M3-MacBook-Pro1" = nix-darwin.lib.darwinSystem {
        modules = [
          ./hosts/macbook
          determinate.darwinModules.default
          autodark.darwinModules.default
          autodarkRelease
          home-manager.darwinModules.home-manager
          (hmConfig "jackrhoa" ./home/macbook.nix)
        ] ++ commonModules;
      };

      nixosConfigurations."desktop" = nixpkgs-nixos.lib.nixosSystem {
        modules = [
          ./hosts/desktop
          home-manager.nixosModules.home-manager
          (hmConfig "jack" ./home/desktop.nix)
        ] ++ commonModules;
      };
    };
}
