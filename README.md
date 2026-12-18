# ai-toolkit

Monorepo para desarrollar, versionar y distribuir artefactos de agentes de código (skills, comandos y prompts; más adelante, schemas de OpenSpec) para **OpenCode, Claude Code, GitHub Copilot y Codex**.

La distribución se hace con [APM (Agent Package Manager)](https://github.com/microsoft/apm). Los paquetes de este repo son la fuente: cada proyecto que los instala con `apm install` genera la salida para sus harness. No hay carpeta `dist/` en el repo.

## 1. Qué contiene

| Paquete | Contenido | Targets | Depende de |
| --- | --- | --- | --- |
| `lite` | Artefactos comunes que reutilizan los otros dos | opencode, claude, copilot, codex | — |
| `personal` | Artefactos personales | opencode, claude | `lite` |
| `work` | Artefactos de trabajo | copilot, codex | `lite` |

Los paquetes están vacíos: cada uno tiene ya la carpeta de cada tipo de artefacto que admite APM, con un `.gitkeep`.

Cada paquete vive en `packages/<paquete>/` con su `apm.yml` y sus artefactos en `.apm/`:

```text
packages/<paquete>/
├── apm.yml
├── CHANGELOG.md
└── .apm/
    ├── skills/<nombre>/SKILL.md
    ├── prompts/<nombre>.prompt.md          # también genera los comandos
    ├── instructions/<nombre>.instructions.md
    ├── agents/<nombre>.agent.md
    └── hooks/<nombre>.json
```

Codex no recibe prompts ni comandos; ver [docs/decisions.md](docs/decisions.md).

## 2. Cómo instalar

En el `apm.yml` del proyecto que los usa:

```yaml
name: mi-proyecto
version: 1.0.0
targets: [claude, opencode]
dependencies:
  apm:
    # Versión fija
    - Gunmer/ai-toolkit/packages/personal#personal-v0.1.0
    # Rango SemVer: APM elige el tag personal-vX.Y.Z más alto compatible
    - Gunmer/ai-toolkit/packages/personal#^0.1.0
```

Usa solo una de las dos formas por paquete. Después:

```sh
apm install
```

También desde la línea de comandos: `apm install Gunmer/ai-toolkit/packages/work#^0.1.0 --target copilot`. `lite` se instala sola como dependencia de `personal` y `work`.

Cada release incluye además el bundle generado con `apm pack` (`<paquete>-<versión>.zip`), instalable con `apm install ./<paquete>-<versión>.zip`.

## 3. Desarrollo

Requisitos: [mise](https://mise.jdx.dev) activado en la shell (`eval "$(mise activate zsh)"`).

```sh
just setup   # instala las herramientas fijadas en mise.toml y los git hooks
just check   # validaciones + smoke tests (lo mismo que la CI)
```

Recetas útiles:

| Receta | Qué hace |
| --- | --- |
| `just validate` | Skills y prompts, schemas de OpenSpec, yamllint, markdownlint y gitleaks |
| `just smoke [paquete]` | Instala cada paquete con APM en un proyecto temporal y compara con su snapshot |
| `just smoke-update [paquete]` | Regenera las snapshots |

### Añadir una skill

1. Crea `packages/<paquete>/.apm/skills/<nombre>/SKILL.md`, con `<nombre>` en kebab-case.
2. Frontmatter obligatorio: `name` (igual que la carpeta) y `description` (qué hace y cuándo usarla, 1024 caracteres como máximo). El cuerpo no debe pasar de 5000 tokens.
3. `just validate-skills` y `just smoke-update <paquete>`. Revisa el diff de la snapshot antes de commitear.

### Añadir un comando o un prompt

Los dos se escriben igual: `packages/<paquete>/.apm/prompts/<nombre>.prompt.md` con `description` en el frontmatter. APM lo despliega como comando en OpenCode y Claude Code (`/<nombre>`) y como prompt en Copilot. No uses `.apm/commands/`: APM la ignora y el validador la rechaza.

### Snapshots

`tests/snapshots/<paquete>/<target>.txt` guarda el árbol de archivos que deja `apm install` para cada target, sin `apm_modules/`. Si un cambio altera ese árbol, `just smoke` falla y muestra el diff; si el cambio es intencionado, ejecuta `just smoke-update <paquete>` y commitea la snapshot nueva. El smoke test también comprueba que `lite` se resuelve como dependencia transitiva al instalar `personal` y `work`.

### Commits

[Conventional Commits](https://www.conventionalcommits.org) con scope obligatorio, que commitlint comprueba en el hook `commit-msg`:

```text
tipo(scope): resumen
```

Scopes: `lite`, `personal`, `work`, `tools`, `ci` y `docs`. Ejemplo: `feat(work): add release-notes prompt`. El hook `pre-commit` ejecuta gitleaks, yamllint, markdownlint y el validador de skills sobre los archivos staged.

## 4. Releases

[release-please](https://github.com/googleapis/release-please) gestiona las versiones en modo monorepo:

- Cada paquete es un componente con su versión SemVer, su `CHANGELOG.md` y sus tags `lite-vX.Y.Z`, `personal-vX.Y.Z` y `work-vX.Y.Z`.
- En cada push a `main`, release-please abre o actualiza una release PR por paquete con cambios. La versión se calcula a partir de los commits que tocan `packages/<paquete>/`: `fix` sube el patch, `feat` sube el minor y `!` o `BREAKING CHANGE` sube el major.
- Al fusionar la release PR se actualiza `version` en el `apm.yml` del paquete (línea marcada con `# x-release-please-version`), se crea el tag y la release de GitHub, y el workflow sube el bundle de `apm pack`.
- Las versiones iniciales son `0.1.0`: el manifiesto empieza en `0.0.0` y `initial-version` fija la primera release.

APM resuelve rangos como `#^1.2.0` contra estos tags: en una dependencia de subdirectorio usa el último segmento de la ruta como nombre (`packages/lite` → `lite-v*`).

## 5. Hoja de ruta

### Evals de comportamiento (promptfoo)

- Validar el formato no garantiza que una skill funcione: hacen falta evals.
- Usar `promptfoo` para definir casos por skill o prompt: una entrada y aserciones (debe contener, no debe hacer, cumple un formato).
- Ejecutarlas contra varios modelos, porque cada harness usa modelos distintos.
- Estructura propuesta: `evals/<paquete>/<artefacto>.yaml` y una receta `just eval [paquete]`. En CI, solo de forma manual o nocturna, por coste.

### Mantenimiento automático y catálogo

- **Dependabot o Renovate**: PRs automáticos cuando `lite` publica versión y la usan `personal` o `work`, o cuando sale una versión nueva de APM o de otras herramientas (Dependabot ya soporta APM).
- **Catálogo generado**: un script que lea el frontmatter de todas las skills, prompts y comandos y genere `CATALOG.md` (paquete, tipo, nombre, descripción), con un check en CI para que no se quede desactualizado.
- **Bucle de desarrollo rápido**: una receta `just dev <paquete> <ruta-proyecto>` que enlace los paquetes a un proyecto de prueba (instalación local de APM o symlinks) para probar cambios en OpenCode o Claude sin publicar versión.
