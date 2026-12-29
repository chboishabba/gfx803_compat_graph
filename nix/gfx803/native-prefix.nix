# Build-only composed view: bootstrap compiler plus explicitly selected libraries.
{ pkgs, bootstrapPrefix, components }:
let
  owners = pkgs.writeText "gfx803-native-prefix-owners.json"
    (builtins.toJSON (pkgs.lib.mapAttrs (_: value: toString value) components));
in pkgs.runCommand "gfx803-native-component-prefix-candidate" {
  nativeBuildInputs = [ pkgs.python312 ];
  dontStrip = true;
  dontPatchELF = true;
} ''
  ${pkgs.python312}/bin/python ${../../scripts/gfx803_native_prefix.py} \
    --base "${bootstrapPrefix}" --components "${owners}" --out "$out"
''
