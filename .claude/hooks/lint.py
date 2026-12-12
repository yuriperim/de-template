"""PostToolUse (Claude Code): corrige e verifica o arquivo que o Claude acabou de editar.

Python: ruff format + ruff check --fix, sem remover imports não usados (F401): o Claude
costuma adicionar o import num passo e usá-lo no seguinte. A remoção acontece no hook Stop.
SQL: sqlfluff fix + sqlfluff lint. Ferramenta ausente = ignorada.
Exit 2 devolve ao Claude o que sobrou (o que exige julgamento) para ele corrigir.
As regras ficam no pyproject.toml, as mesmas usadas pelo pre-commit e pelo CI.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)  # noqa: S603


def tool(name: str) -> list[str] | None:
    """Comando da ferramenta: .venv do projeto (uv), depois PATH, depois uvx."""
    venv = Path(".venv/bin") / name
    if venv.exists():
        return [str(venv)]
    if shutil.which(name):
        return [name]
    if shutil.which("uvx"):
        return ["uvx", name]
    return None


def main() -> int:
    data = json.load(sys.stdin)
    path = (data.get("tool_input", {}) or {}).get("file_path", "")

    if path.endswith(".py") and (ruff := tool("ruff")):
        run([*ruff, "format", "--quiet", path])
        result = run([*ruff, "check", "--fix", "--unfixable", "F401", "--quiet", path])
    elif path.endswith(".sql") and (sqlfluff := tool("sqlfluff")):
        run([*sqlfluff, "fix", "--quiet", "--disable-progress-bar", path])
        result = run([*sqlfluff, "lint", "--disable-progress-bar", path])
    else:
        return 0

    if result.returncode != 0:
        output = f"{result.stdout}{result.stderr}"
        print(f"Lint encontrou problemas em {path}:\n{output}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
