// Conventional Commits con scope obligatorio y limitado a las áreas del repo.
// Reglas en línea (sin `extends`) para no necesitar un package.json.
export default {
  rules: {
    "header-max-length": [2, "always", 100],
    "type-empty": [2, "never"],
    "type-case": [2, "always", "lower-case"],
    "type-enum": [
      2,
      "always",
      ["build", "chore", "ci", "docs", "feat", "fix", "perf", "refactor", "revert", "style", "test"],
    ],
    "scope-empty": [2, "never"],
    "scope-case": [2, "always", "lower-case"],
    "scope-enum": [2, "always", ["lite", "personal", "work", "tools", "ci", "docs"]],
    "subject-empty": [2, "never"],
    "subject-full-stop": [2, "never", "."],
    "body-leading-blank": [1, "always"],
    "footer-leading-blank": [1, "always"],
  },
};
