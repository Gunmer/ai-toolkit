#!/usr/bin/env bash
# Instala un paquete del repo con APM en un proyecto temporal, por cada uno de
# sus targets, y compara el árbol de archivos resultante con su snapshot.
#
# Uso: tools/smoke-install.sh [--update] <paquete>
#   --update  reescribe tests/snapshots/<paquete>/<target>.txt en vez de comparar
set -euo pipefail

update=false
if [[ "${1:-}" == "--update" ]]; then
  update=true
  shift
fi
pkg="${1:?uso: tools/smoke-install.sh [--update] <paquete>}"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
pkg_dir="$repo_root/packages/$pkg"
snap_dir="$repo_root/tests/snapshots/$pkg"
[[ -f "$pkg_dir/apm.yml" ]] || { echo "error: no existe $pkg_dir/apm.yml" >&2; exit 2; }

# Ruta absoluta de apm resuelta desde el repo: los shims de mise eligen versión
# según el directorio actual y el proyecto temporal no tiene mise.toml.
apm_bin="$(cd "$repo_root" && { mise which apm 2>/dev/null || command -v apm; })"

# Targets declarados en el apm.yml del paquete, según APM.
targets="$(cd "$pkg_dir" && "$apm_bin" targets --json | python3 -c '
import json, sys
print(" ".join(t["target"] for t in json.load(sys.stdin)
               if t["status"] == "active" and t["source"] == "apm.yml"))')"
[[ -n "$targets" ]] || { echo "error: $pkg no declara targets en apm.yml" >&2; exit 2; }

# Los paquetes dependen de lite por su ruta remota; el proyecto de prueba la
# sustituye por la copia local con `replace:` para probar el estado actual.
lite_remote_git="https://github.com/Gunmer/ai-toolkit.git"
lite_remote_path="packages/lite"

# ¿Debe aparecer lite como dependencia transitiva?
expect_lite=false
if [[ "$pkg" != "lite" ]] && grep -q "Gunmer/ai-toolkit/$lite_remote_path" "$pkg_dir/apm.yml"; then
  expect_lite=true
fi

work_root="$(mktemp -d)"
trap 'rm -rf "$work_root"' EXIT
failed=0

for target in $targets; do
  project="$work_root/$target"
  mkdir -p "$project"
  git -C "$project" init -q
  cat >"$project/apm.yml" <<YAML
\$schema: https://microsoft.github.io/apm/specs/schemas/manifest-source-replacements-v1.schema.json
name: smoke-$pkg
version: 0.0.0
targets: [$target]
dependencies:
  apm:
    - $pkg_dir
replace:
  - for:
      git: $lite_remote_git
      path: $lite_remote_path
    with:
      path: $repo_root/$lite_remote_path
YAML
  if ! (cd "$project" && "$apm_bin" install >"$work_root/$target.log" 2>&1); then
    echo "FAIL $pkg/$target: apm install falló" >&2
    cat "$work_root/$target.log" >&2
    failed=1
    continue
  fi

  tree="$work_root/$target.txt"
  (cd "$project" && find . \( -path ./.git -o -path ./apm_modules \) -prune -o -type f -print \
    | sed 's|^\./||' | LC_ALL=C sort) >"$tree"

  # Lite resuelta como dependencia transitiva (desde la copia local del repo).
  if $expect_lite && ! { grep -q "^  virtual_path: $lite_remote_path\$" "$project/apm.lock.yaml" \
      && grep -q "^      path: $repo_root/$lite_remote_path\$" "$project/apm.lock.yaml"; }; then
    echo "FAIL $pkg/$target: lite no aparece como dependencia transitiva en apm.lock.yaml" >&2
    failed=1
  fi

  snapshot="$snap_dir/$target.txt"
  if $update; then
    mkdir -p "$snap_dir"
    cp "$tree" "$snapshot"
    echo "UPDATED $snapshot"
  elif [[ ! -f "$snapshot" ]]; then
    echo "FAIL $pkg/$target: no existe la snapshot $snapshot (usa --update)" >&2
    failed=1
  elif ! diff -u "$snapshot" "$tree"; then
    echo "FAIL $pkg/$target: el árbol instalado difiere de la snapshot" >&2
    failed=1
  else
    echo "OK   $pkg/$target"
  fi
done

exit "$failed"
