# Recetas del repo. Requiere mise activado (`mise activate zsh`) o `mise exec -- just ...`.

set shell := ["bash", "-euo", "pipefail", "-c"]

packages := "lite personal work"

# Lista las recetas
default:
    @just --list

# Instala las herramientas fijadas en mise.toml y los git hooks
setup:
    mise install
    lefthook install

# Ejecuta todos los validadores
validate: validate-skills test-validators validate-openspec lint-yaml lint-markdown secrets

# Frontmatter, nombres y tamaño en tokens de skills y prompts (rutas opcionales)
validate-skills *paths:
    uv run --script --locked tools/validate-skills.py {{ paths }}

# Comprueba que el validador rechaza lo que debe rechazar
test-validators:
    @echo "== name distinto de la carpeta debe fallar"
    (uv run --script --locked tools/validate-skills.py tests/fixtures/name-mismatch/.apm || true) | grep -q "no coincide con la carpeta"
    @echo "== cuerpo por encima del umbral de tokens debe fallar"
    (uv run --script --locked tools/validate-skills.py --max-tokens 5 tests/fixtures/token-limit/.apm || true) | grep -q "tokens (máximo 5)"
    @echo "== un .gitkeep en skills/ no es una skill"
    uv run --script --locked tools/validate-skills.py packages/lite/.apm/skills/.gitkeep >/dev/null
    @echo "OK   el validador rechaza los casos inválidos y acepta los válidos"

# Valida los schemas de OpenSpec de packages/*/.apm/**/openspec/schemas/<nombre>/
validate-openspec:
    #!/usr/bin/env bash
    set -euo pipefail
    found=0
    while IFS= read -r schema; do
      found=1
      dir="$(dirname "$schema")"
      (cd "$dir/../../.." && openspec schema validate "$(basename "$dir")")
    done < <(find packages -path '*/.apm/*' -path '*/openspec/schemas/*/schema.yaml' | sort)
    [[ $found == 1 ]] || echo "OK   no hay schemas de OpenSpec que validar"

# yamllint sobre apm.yml, workflows y configuración
lint-yaml:
    yamllint --strict .

# markdownlint sobre todos los .md (los CHANGELOG los genera release-please)
lint-markdown:
    markdownlint-cli2 "**/*.md" "#**/CHANGELOG.md" "#**/apm_modules/**"

# gitleaks sobre el árbol de trabajo
secrets:
    gitleaks dir --no-banner --redact --config .gitleaks.toml .

# Smoke tests de instalación con APM (todos los paquetes si no se indica uno)
smoke package="" *flags:
    for p in {{ if package == "" { packages } else { package } }}; do tools/smoke-install.sh {{ flags }} "$p"; done

# Regenera las snapshots de los smoke tests
smoke-update package="":
    just smoke "{{ package }}" --update

# Lo que ejecuta la CI
check: validate smoke
