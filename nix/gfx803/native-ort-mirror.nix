# Original ORT archive hashes; use local URLs, not pre-expanded SOURCE_DIR
# overrides (which bypass upstream patch commands). Unselected providers
# fail closed if activated. The Linux candidate selection is not yet built.
{ pkgs, sourcePlan, extraNames ? [] }:
let
  lib = pkgs.lib;
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  inv = builtins.fromJSON (builtins.readFile ./ort-dependency-inputs.json);
  names = lib.unique ([ "abseil_cpp" "re2" "protobuf" "date" "mp11" "json"
    "pytorch_cpuinfo" "microsoft_gsl" "safeint" "flatbuffers" "onnx" "pybind11"
    "dlpack" "googletest" "google_benchmark" "mimalloc" "cxxopts" "tensorboard"
    "fp16" "fxdiv" "psimd" "pthreadpool" "googlexnnpack" ] ++ extraNames);
  entries = lib.filter (e: lib.elem e.name names) inv.entries;
  selected = pkgs.writeText "gfx803-ort-selected.json" (builtins.toJSON names);
  archive = e: pkgs.fetchurl {
    inherit (e) url sha1;
    name = builtins.baseNameOf e.url;
  };
in
assert plan.sources.ORT_VERSION.rev == inv.revision;
assert builtins.length entries == builtins.length names;
assert !(lib.elem "eigen" names);
pkgs.runCommand "gfx803-ort-original-archive-mirror" { nativeBuildInputs = [ pkgs.coreutils ]; } ''
  mkdir -p "$out"
  cp ${selected} "$out/selected.json"
  ${lib.concatMapStringsSep "\n" (e:
    let rel = lib.removePrefix "https://" e.url;
    in ''
      mkdir -p "$out/${builtins.dirOf rel}"
      ln -s "${archive e}" "$out/${rel}"
    '') entries}
''
