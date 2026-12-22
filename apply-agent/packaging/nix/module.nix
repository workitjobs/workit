# programs.workit-auto-apply, for NixOS and for Home Manager: `install` puts the package in either one's own list.
{ defaultPackage, install }:
{ config, lib, ... }:
let
  cfg = config.programs.workit-auto-apply;
in
{
  options.programs.workit-auto-apply = {
    enable = lib.mkEnableOption "WorkIt Auto Apply, and its workit-auto-apply:// sign-in link";
    package = lib.mkOption {
      type = lib.types.package;
      default = defaultPackage;
      defaultText = lib.literalExpression "the flake's own package";
      description = "The WorkIt Auto Apply package to install.";
    };
  };
  config = lib.mkIf cfg.enable (install cfg.package);
}
