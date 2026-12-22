# The flake outputs of the packaged app (KAN-1101). apply-agent/flake.nix merges them into its own:
#   nixpkgs.lib.recursiveUpdate { devShells = ...; } (import ./packaging/nix { inherit nixpkgs; })
{ nixpkgs }:
let
  inherit (nixpkgs) lib;
  system = "x86_64-linux";
  pkgs = import nixpkgs {
    inherit system;
    # These two only: `nix run` then needs no NIXPKGS_ALLOW_UNFREE and no --impure.
    config.allowUnfreePredicate =
      pkg:
      lib.elem (lib.getName pkg) [
        "google-chrome"
        "workit-auto-apply"
      ];
  };
  package = pkgs.callPackage ./package.nix { };
  module =
    install:
    import ./module.nix {
      defaultPackage = package;
      inherit install;
    };
in
{
  packages.${system} = {
    default = package;
    workit-auto-apply = package;
  };
  checks.${system}.stand-in = pkgs.callPackage ./check.nix { workit-auto-apply = package; };
  nixosModules.default = module (package: {
    environment.systemPackages = [ package ];
  });
  homeManagerModules.default = module (package: {
    home.packages = [ package ];
  });
}
