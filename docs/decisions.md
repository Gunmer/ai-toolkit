# Decisiones

Diferencias respecto al planteamiento inicial y su motivo. Todo lo de APM se ha comprobado con APM 0.42.0 (documentación en <https://microsoft.github.io/apm/>, `apm --help`, código fuente del tag `v0.42.0` y pruebas locales).

## APM

### `targets:` es una lista

El campo canónico es `targets:` (lista YAML). `target:` está obsoleto y declarar los dos es un error. Los paquetes usan `targets: [opencode, claude]`, etc.

### Los comandos se escriben como prompts

APM 0.42 no tiene la primitiva `.apm/commands/`: la ignora sin avisar. Los comandos (slash commands) se generan a partir de `.apm/prompts/<nombre>.prompt.md`:

| Target | Destino de un prompt |
| --- | --- |
| OpenCode | `.opencode/commands/<nombre>.md` |
| Claude Code | `.claude/commands/<nombre>.md` |
| Copilot | `.github/prompts/<nombre>.prompt.md` |
| Codex | no se despliega (ver abajo) |

Por eso los paquetes no tienen carpeta `.apm/commands/`: un comando se escribe como `.apm/prompts/<nombre>.prompt.md`. `tools/validate-skills.py` falla si alguien crea `.apm/commands/`.

### Codex no recibe prompts

Codex no tiene primitiva de prompts ni de comandos en APM (`apm install` avisa: *codex target does not support these primitives*). Un prompt de `work` solo llegará a Copilot.

**Alternativa recomendada**: si un flujo debe estar en Codex, escríbelo como skill (`.apm/skills/<nombre>/SKILL.md`). Las skills se despliegan en los cuatro targets.

### Carpetas de artefactos con `.gitkeep`

Cada paquete tiene las cinco primitivas de archivo que documenta APM 0.42 (*Write primitives*): `skills/`, `instructions/`, `agents/`, `prompts/` y `hooks/`, cada una con un `.gitkeep`. No hay `commands/` (ver arriba). Los servidores MCP no son carpeta: se declaran en `dependencies.mcp` del `apm.yml`.

`apm install` avisa de que se salta el `.gitkeep` de `agents/` (*Skipped non-agent asset in agents source tree*). Es inofensivo y desaparece en cuanto la carpeta tenga un agente; los `.gitkeep` se pueden borrar al añadir el primer artefacto.

La comprobación transitiva busca `lite` en el `apm.lock.yaml` del proyecto de prueba (con la sustitución local de `replace:`). Además, las snapshots de `personal` y `work` incluyen las skills desplegadas de `lite`, así que añadir una skill a `lite` cambia las snapshots de los tres paquetes.

El `.gitkeep` de `packages/lite/.apm/skills/` se conserva aunque haya skills: `just test-validators` lo usa para comprobar que el validador no lo trata como skill.

### Dónde despliega cada target

| Target | Skills | Prompts / comandos |
| --- | --- | --- |
| OpenCode | `.agents/skills/` | `.opencode/commands/` |
| Claude Code | `.claude/skills/` | `.claude/commands/` |
| Copilot | `.agents/skills/` | `.github/prompts/` |
| Codex | `.agents/skills/` | — |

### Dependencia de `lite`: remota con rango y `replace:` en los smoke tests

`personal` y `work` declaran `Gunmer/ai-toolkit/packages/lite#^0.1.0`.

- Rangos semver en dependencias git: soportados. Para una dependencia de subdirectorio, APM toma como `{name}` el último segmento de la ruta (`packages/lite` → `lite`) y prueba los patrones `v{version}`, `{name}--v{version}` y `{name}-v{version}`. Los tags `lite-vX.Y.Z` de release-please casan con el tercero.
- Se descartó la dependencia relativa `../lite`, aunque APM la resuelve bien en local y en remoto (al mismo commit del paquete padre), porque `apm pack` rechaza los paquetes con dependencias locales y no habría bundle de release. También ataría la versión de `lite` al commit de cada paquete en vez de a un rango.
- Los smoke tests no usan la red: el proyecto temporal declara una regla `replace:` que sustituye `https://github.com/Gunmer/ai-toolkit.git` + `packages/lite` por la copia local. `replace:` es una característica candidata (no ratificada) de OpenAPM y necesita la línea `$schema` del manifiesto; si una versión futura de APM la cambia, los smoke tests fallarán y lo mostrarán.
- Consecuencia: una instalación remota de `personal` o `work` necesita que exista un tag `lite-v0.1.x` o superior compatible. La primera release de los tres paquetes los crea.

### `apm install` acepta rutas locales

Sí (`apm install ./ruta` o una ruta absoluta en `dependencies.apm`). Los smoke tests instalan cada paquete por su ruta absoluta.

### `apm pack` necesita `dependencies:`

`apm pack` solo produce el bundle cuando el `apm.yml` declara `dependencies:`; sin ese bloque solo escribe los `plugin.json` de cada target. `lite` declara `dependencies: { apm: [] }` a propósito. Comprobado también con el paquete vacío: `apm pack` genera `lite-0.1.0.zip`. El workflow de release copia el paquete a un directorio temporal, ejecuta `apm install` y `apm pack --archive` (bundle de plugin de Claude en `.zip`, el formato por defecto de APM 0.42) y sube el `.zip` a la release.

## release-please

- Modo monorepo con un componente por paquete, `tag-separator: "-"` e `include-v-in-tag`: tags `lite-v0.1.0`, `personal-v0.1.0` y `work-v0.1.0` (comprobado con el código de release-please 17.13.0).
- `version` de cada `apm.yml` se actualiza con el updater `generic` y la anotación `# x-release-please-version`. El updater `yaml` reescribe el archivo completo con `js-yaml` y borraría los comentarios del manifiesto.
- Versión inicial: el manifiesto empieza en `0.0.0` y la config fija `initial-version: "0.1.0"`. Sin tags previos, la primera release PR propone `0.1.0` para cada paquete. Si el manifiesto empezara en `0.1.0`, release-please daría esa versión por publicada y la primera release sería `0.1.1` o `0.2.0`.
- `release-type: simple`: escribe `CHANGELOG.md` en cada paquete. No crea `version.txt` si no existe.
- `separate-pull-requests: true`: una release PR por paquete.

## Herramientas

- Las herramientas de Node (commitlint, markdownlint-cli2 y openspec) se instalan con el backend `npm:` de mise, sin `package.json`. Por eso `commitlint.config.mjs` define las reglas en línea en vez de usar `extends: @commitlint/config-conventional`.
- `tools/validate-skills.py` es un script PEP 723 que ejecuta `uv` (gestionado por mise) con dependencias fijadas y bloqueadas en `tools/validate-skills.py.lock`. Incluye `skills-ref` 0.1.1, el validador de referencia del estándar, que se ejecuta siempre. Su README avisa de que es una biblioteca de demostración.
- La especificación de Agent Skills fija `description` en 1-1024 caracteres, `name` en 1-64 caracteres sin `--` y recomienda un cuerpo de menos de 5000 tokens. El umbral de tokens se configura con `--max-tokens` o `SKILL_MAX_TOKENS`.
- `openspec schema validate <nombre>` valida schemas locales del proyecto en el que se ejecuta. `just validate-openspec` busca `packages/*/.apm/**/openspec/schemas/<nombre>/schema.yaml` y lo ejecuta desde el directorio padre de `openspec/`. Si no hay schemas, no falla.
- Las recetas y los hooks necesitan mise activado (`mise activate zsh`) o `mise exec -- ...`. `tools/smoke-install.sh` resuelve la ruta de `apm` con `mise which` porque los shims eligen versión según el directorio actual y el proyecto temporal no tiene `mise.toml`.
- `just smoke-update` es la receta de conveniencia para `--update`.

## Pendiente de verificar tras publicar en GitHub

- La instalación remota de `personal`/`work` con el rango `#^0.1.0` contra los tags reales, y el job `bundle` del workflow de release (necesitan que existan el repo y los tags).
- Dependabot: su documentación indica que actualiza pins de tag como `lite-v1.4.0`, pero no si mueve rangos como `#^0.1.0`, y que su APM empaquetado era anterior a la 0.37 (puede fallar con `lockfile_version: "4"`).
