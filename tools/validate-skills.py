#!/usr/bin/env -S uv run --script --locked
# /// script
# requires-python = ">=3.13"
# dependencies = [
#   "pyyaml==6.0.5",
#   "tiktoken==0.14.0",
#   "skills-ref==0.1.1",
# ]
# ///
"""Valida los artefactos de los paquetes APM del repo.

SKILL.md (especificación de Agent Skills, https://agentskills.io/specification):
  - frontmatter YAML presente y válido;
  - `name` en kebab-case (1-64 caracteres, sin `--`) e igual al nombre de la carpeta;
  - `description` no vacía y de 1024 caracteres como máximo;
  - `compatibility`, si existe, de 500 caracteres como máximo;
  - cuerpo de N tokens como máximo (cl100k_base; --max-tokens o SKILL_MAX_TOKENS, 5000 por defecto);
  - validador de referencia `skills-ref`.

Prompts (.apm/prompts/*.prompt.md; APM genera con ellos los comandos):
  - frontmatter YAML válido con `description` no vacía.

Además rechaza `.apm/commands/`, que APM 0.42 ignora sin avisar.

Sin argumentos revisa packages/*/.apm. Con rutas (p. ej. los archivos staged)
revisa solo los artefactos afectados por esas rutas.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import tiktoken
import yaml
from skills_ref import validate as skills_ref_validate

REPO_ROOT = Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
NAME_MAX = 64
DESCRIPTION_MAX = 1024
COMPATIBILITY_MAX = 500
DEFAULT_MAX_TOKENS = 5000


def split_frontmatter(text: str) -> tuple[dict | None, str, str | None]:
    """Devuelve (frontmatter, cuerpo, error)."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return None, text, "falta el frontmatter YAML (la primera línea debe ser '---')"
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            raw, body = "".join(lines[1:i]), "".join(lines[i + 1 :])
            try:
                data = yaml.safe_load(raw)
            except yaml.YAMLError as exc:
                return None, body, f"frontmatter YAML inválido: {exc}"
            if not isinstance(data, dict):
                return None, body, "el frontmatter debe ser un mapa YAML"
            return data, body, None
    return None, text, "el frontmatter no está cerrado con '---'"


def check_description(meta: dict, errors: list[str]) -> None:
    desc = meta.get("description")
    if not isinstance(desc, str) or not desc.strip():
        errors.append("`description` falta o está vacía")
    elif len(desc) > DESCRIPTION_MAX:
        errors.append(f"`description` tiene {len(desc)} caracteres (máximo {DESCRIPTION_MAX})")


def check_skill(skill_md: Path, encoder, max_tokens: int) -> list[str]:
    meta, body, err = split_frontmatter(skill_md.read_text(encoding="utf-8"))
    if err or meta is None:
        return [err or "frontmatter vacío"]
    errors: list[str] = []
    folder = skill_md.parent.name
    name = meta.get("name")
    if not isinstance(name, str) or not name:
        errors.append("`name` falta o está vacío")
    else:
        if len(name) > NAME_MAX or not NAME_RE.match(name):
            errors.append(f"`name` '{name}' no es kebab-case válido (a-z, 0-9 y '-', máximo {NAME_MAX})")
        if name != folder:
            errors.append(f"`name` '{name}' no coincide con la carpeta '{folder}'")
    check_description(meta, errors)
    compat = meta.get("compatibility")
    if compat is not None and (not isinstance(compat, str) or not 1 <= len(compat) <= COMPATIBILITY_MAX):
        errors.append(f"`compatibility` debe tener entre 1 y {COMPATIBILITY_MAX} caracteres")
    tokens = len(encoder.encode(body))
    if tokens > max_tokens:
        errors.append(f"el cuerpo tiene {tokens} tokens (máximo {max_tokens})")
    for problem in skills_ref_validate(skill_md.parent):
        errors.append(f"skills-ref: {problem}")
    return errors


def check_prompt(prompt_md: Path) -> list[str]:
    meta, _, err = split_frontmatter(prompt_md.read_text(encoding="utf-8"))
    if err or meta is None:
        return [err or "frontmatter vacío"]
    errors: list[str] = []
    check_description(meta, errors)
    return errors


def apm_dir_of(path: Path) -> Path | None:
    for parent in [path, *path.parents]:
        if parent.name == ".apm":
            return parent
    return None


def collect(paths: list[Path]) -> tuple[set[Path], set[Path], set[Path]]:
    """Clasifica las rutas en (skills, prompts, carpetas commands)."""
    skills: set[Path] = set()
    prompts: set[Path] = set()
    commands: set[Path] = set()
    for path in paths:
        path = path.resolve()
        apm = apm_dir_of(path)
        if apm is None:
            continue
        rel = path.relative_to(apm).parts
        if not rel:
            skills.update(apm.glob("skills/*/SKILL.md"))
            prompts.update(apm.glob("prompts/**/*.prompt.md"))
            if (apm / "commands").exists():
                commands.add(apm / "commands")
        elif rel[0] == "skills":
            if len(rel) == 1:
                skills.update(apm.glob("skills/*/SKILL.md"))
            elif (apm / "skills" / rel[1]).is_dir():
                # Solo las carpetas son skills; archivos sueltos como .gitkeep no.
                skills.add(apm / "skills" / rel[1] / "SKILL.md")
        elif rel[0] == "prompts" and path.name.endswith(".prompt.md"):
            prompts.add(path)
        elif rel[0] == "commands":
            commands.add(apm / "commands")
    return skills, prompts, commands


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", type=Path, help="archivos o carpetas a revisar")
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=int(os.environ.get("SKILL_MAX_TOKENS", DEFAULT_MAX_TOKENS)),
        help="máximo de tokens del cuerpo de una skill (por defecto 5000 o SKILL_MAX_TOKENS)",
    )
    args = parser.parse_args()

    targets = args.paths or sorted(REPO_ROOT.glob("packages/*/.apm"))
    skills, prompts, commands = collect(targets)
    encoder = tiktoken.get_encoding("cl100k_base")

    failures = 0
    checked = 0

    def report(path: Path, errors: list[str]) -> None:
        nonlocal failures, checked
        checked += 1
        try:
            shown = path.relative_to(REPO_ROOT)
        except ValueError:
            shown = path
        if errors:
            failures += 1
            for e in errors:
                print(f"FAIL {shown}: {e}")
        else:
            print(f"OK   {shown}")

    for skill_md in sorted(skills):
        if not skill_md.is_file():
            report(skill_md, ["la carpeta de la skill no contiene SKILL.md"])
        else:
            report(skill_md, check_skill(skill_md, encoder, args.max_tokens))
    for prompt in sorted(prompts):
        if prompt.is_file():
            report(prompt, check_prompt(prompt))
    for cmd_dir in sorted(commands):
        if cmd_dir.exists():
            report(cmd_dir, ["APM no despliega .apm/commands/: usa .apm/prompts/<nombre>.prompt.md"])

    print(f"{checked} artefacto(s) revisado(s), {failures} con errores")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
