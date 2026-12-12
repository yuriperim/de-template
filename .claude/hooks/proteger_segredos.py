"""PreToolUse: impede o Claude de ler ou alterar arquivos de segredos.

Rede de segurança, não sandbox: cobre os caminhos comuns (ferramentas de arquivo e
comandos de leitura no shell). Exit 2 bloqueia a chamada e devolve o motivo ao Claude.
"""

import json
import re
import sys

# .env, .env.local, .env.prod... (mas não .env.example / .env.sample / .env.template)
ENV_FILE = r"\.env(?:\.(?!example\b|sample\b|template\b)[\w.-]+)?"
SENSITIVE_PATH = re.compile(
    rf"(?:^|/)(?:{ENV_FILE}|secrets/.*|[^/]*\.pem|[^/]*\.key|id_rsa[^/]*|credentials[^/]*\.json)$"
)
# Comandos de shell que expõem conteúdo de arquivo sensível
READ_CMDS = r"(?:cat|less|more|head|tail|grep|rg|sed|awk|bat|cp|mv|source|\.|xxd|strings)"
SENSITIVE_IN_CMD = re.compile(
    rf"(?:^|[;&|]|\s){READ_CMDS}\s+(?:[^;&|]*?[\s/'\"])?{ENV_FILE}(?=$|[\s;&|'\"])"
    r"|(?:^|[;&|]|\s)(?:printenv|env)\s*(?:$|[;&|])"
)


def main() -> int:
    data = json.load(sys.stdin)
    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input", {}) or {}

    if tool == "Bash":
        command = tool_input.get("command", "")
        if SENSITIVE_IN_CMD.search(command):
            print(
                "Bloqueado: o comando leria segredos (.env ou variáveis de ambiente). "
                "Use .env.example para saber quais variáveis existem.",
                file=sys.stderr,
            )
            return 2
        return 0

    path = tool_input.get("file_path", "") or ""
    if SENSITIVE_PATH.search(path.replace("\\", "/")):
        print(
            f"Bloqueado: {path} contém segredos. Use .env.example para nomes de variáveis.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
