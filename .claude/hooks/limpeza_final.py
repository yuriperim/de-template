"""Stop (Claude Code): ao fim da resposta, limpa os arquivos Python alterados.

Aqui a edição em passos já terminou, então é seguro aplicar todas as correções, inclusive
remover imports não usados (F401). Se ainda restar algo que exige julgamento, devolve ao
Claude uma única vez (stop_hook_active evita laço).
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120)  # noqa: S603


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


def changed_python_files() -> list[str]:
    """Arquivos .py modificados ou novos segundo o git (vazio fora de um repositório)."""
    result = run(["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"])
    if result.returncode != 0:
        return []
    files, entries = [], iter(result.stdout.split("\0"))
    for entry in entries:
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        if status[0] in "RC":
            next(entries, None)  # renomeação: a entrada seguinte é o caminho antigo
        if "D" not in status and path.endswith(".py"):
            files.append(path)
    return files


def main() -> int:
    data = json.load(sys.stdin)
    files = changed_python_files()
    ruff = tool("ruff")
    if not files or not ruff:
        return 0

    run([*ruff, "check", "--fix", "--quiet", *files])
    run([*ruff, "format", "--quiet", *files])
    result = run([*ruff, "check", "--quiet", *files])

    if result.returncode != 0 and not data.get("stop_hook_active"):
        output = f"{result.stdout}{result.stderr}"
        print(f"Lint ainda aponta problemas que exigem ajuste:\n{output}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
