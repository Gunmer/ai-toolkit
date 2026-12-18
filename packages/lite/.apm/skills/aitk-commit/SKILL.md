---
name: aitk-commit
description: Agrupa los cambios pendientes de un repositorio git en commits atómicos con mensajes Conventional Commits y los crea tras aprobar un plan. Úsala cuando el usuario pida commitear, hacer commit o guardar sus cambios en git.
---

# Commits atómicos con Conventional Commits

Convierte todos los cambios pendientes en una serie de commits atómicos: cada commit es un único cambio lógico, con sentido por sí solo y un mensaje Conventional Commits que respeta las convenciones del proyecto. El usuario aprueba el plan completo una vez; después se ejecuta entero.

## 1. Inventario

Ejecuta:

```sh
git status --porcelain=v1 --untracked-files=all
git diff
git diff --cached
git branch --show-current
```

Lee también el contenido de los archivos sin seguimiento. Anota el estado de la rama para el plan:

- `git branch --show-current` vacío: HEAD separado.
- Rama principal (`main`, `master` o la de `git symbolic-ref --short refs/remotes/origin/HEAD`).
- Merge, rebase, cherry-pick o revert en curso: existe alguna de las rutas `git rev-parse --git-path MERGE_HEAD`, `rebase-merge`, `rebase-apply`, `CHERRY_PICK_HEAD` o `REVERT_HEAD`.

Si no hay cambios, dilo y termina.

Completo cuando conoces el diff de cada archivo modificado, borrado, renombrado o sin seguimiento.

## 2. Convenciones del proyecto

Busca, por este orden, de dónde salen los types, los scopes y el formato:

1. Configuración de commitlint: `commitlint.config.{js,cjs,mjs,ts}`, `.commitlintrc*` o la clave `commitlint` de `package.json`. Reglas a extraer: `type-enum`, `scope-enum`, `scope-empty`, `header-max-length`, `subject-case`, `body-max-line-length`. Si usa `extends` sin reglas propias, aplica las de `@commitlint/config-conventional`.
2. `CONTRIBUTING.md` u otra guía de contribución que hable de commits.
3. Historial: `git log -n 30 --format='%s%n%b'`. Fíjate en los scopes habituales, el uso de mayúsculas y el **idioma** de las descripciones.

Valores por defecto para lo que el proyecto no defina:

- Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
- Scope opcional, en minúsculas, nombrando el módulo o área afectada.
- Cabecera de 72 caracteres como máximo.
- Idioma: el predominante en el historial; inglés si no hay historial.

Completo cuando tienes la lista de types, la regla de scopes, la longitud máxima de cabecera y el idioma.

## 3. Agrupación

Parte de cero: saca todo del stage para que la agrupación considere todos los cambios juntos, aunque el usuario hubiera preparado algo.

```sh
git reset -q                      # con commits previos
git rm -r --cached -q -- .        # repositorio sin ningún commit
```

Reglas:

- **Unidad mínima: el archivo completo.** Cada archivo va entero a un único commit. Un renombrado lleva su ruta de origen y de destino en el mismo grupo.
- **Un grupo = un cambio lógico**: una funcionalidad, una corrección, un refactor, una actualización de dependencias. Los tests y la documentación de un cambio van con ese cambio.
- **Orden por dependencias**: lo que otro commit necesita va antes (un refactor antes de la funcionalidad que lo usa).
- **Archivos sensibles fuera**: cualquier archivo que parezca contener secretos (`.env*`, `*.pem`, `*.key`, `*.p12`, `id_rsa*`, `credentials*`, `*secret*`, tokens o contraseñas visibles en el diff) queda excluido de todos los grupos y se señala en el plan. Los archivos sin seguimiento entran en la agrupación como cualquier otro.

Completo cuando cada archivo con cambios está en exactamente un grupo o en la lista de excluidos.

## 4. Mensajes

Formato:

```text
<type>(<scope>)!: <descripción>

<cuerpo>

BREAKING CHANGE: <qué cambia y cómo migrar>
```

- **Cabecera**: type y scope según las convenciones del paso 2; descripción en imperativo (`add`, `añade`), sin punto final, dentro del límite de longitud.
- **Cuerpo**: solo cuando aporta el porqué (motivo, contexto o efectos que el diff no cuenta). Separado por una línea en blanco y con líneas de 72 caracteres como máximo. Un cambio evidente lleva solo cabecera.
- **Breaking change**: si el commit elimina o cambia de forma incompatible una API pública, un formato, una configuración o un comportamiento del que dependen otros, añade `!` tras el scope y el footer `BREAKING CHANGE:`. Es el único footer que añade la skill.

## 5. Plan y aprobación

Presenta el plan y espera la aprobación del usuario antes de tocar el repositorio:

1. **Avisos**, si los hay: rama principal, HEAD separado u operación en curso del paso 1.
2. **Commits** en orden de ejecución: el mensaje completo y la lista de archivos de cada uno. Resalta los marcados como breaking change y pide confirmar expresamente esa marca, porque sube la versión major en herramientas como release-please o semantic-release.
3. **Excluidos**: los archivos sensibles y el motivo de cada uno.

Si el usuario pide cambios, rehaz el plan y vuelve a presentarlo completo. La aprobación cubre los avisos.

## 6. Ejecución

Para cada commit, en orden:

```sh
git add -A -- <archivos del grupo>
git commit -F - <<'MSG'
<mensaje>
MSG
```

Los hooks del proyecto se ejecutan siempre: nunca uses `--no-verify`. Si un hook o el commit fallan, detente en ese punto e informa de:

- el commit que falló y la salida del hook,
- los commits ya creados,
- los grupos pendientes.

Deja el repositorio tal cual y espera instrucciones.

Completo cuando `git log --oneline -n <N>` muestra los N commits del plan y `git status` solo lista los archivos excluidos.

## 7. Push

Muestra los commits creados y ofrece hacer push. Si el usuario acepta, ejecuta `git push` (o `git push -u origin <rama>` si la rama no tiene upstream); nunca `--force`. En HEAD separado no ofrezcas push: explica que antes hay que crear una rama.
