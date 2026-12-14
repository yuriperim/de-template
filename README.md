# <nome do projeto>

<Descrição em 1–2 frases: que problema de negócio o projeto resolve.>

Pipelines de dados em **Python e Postgres**, desenvolvidos com agentes de código (Claude Code, Codex, Cursor e outros). O repositório já começa com as regras de trabalho dos agentes, as skills de cada etapa e o lint automático. A infraestrutura (onde e como os pipelines rodam) é decidida pelos requisitos, começando pelo mais simples: aplicação Python em container + banco de dados Postgres + cron job.

## Começando

Se existir um `TEMPLATE.md` na raiz, o projeto ainda não foi inicializado: comece por ele.

Pré-requisitos: `git`, [`uv`](https://docs.astral.sh/uv/) e Docker. O Python é instalado pelo uv; não é preciso instalá-lo à parte.

```bash
git clone <url-do-repositório> && cd <repositório>
uv sync                     # cria o .venv com as versões exatas do uv.lock (Python, ruff, sqlfluff, pytest)
uv tool install pre-commit && pre-commit install   # lint e varredura de segredos em todo commit
cp .env.example .env        # preencha com os valores locais; o .env nunca é versionado
```

O `pre-commit install` vale por clone e é feito desde a fase de exploração: é quando há `.env` local e menos cuidado, e o gitleaks impede que um segredo entre no histórico. O que muda por fase é o rigor de testes e robustez, não essa proteção.

A fase atual do projeto e o degrau de infraestrutura estão no topo do `AGENTS.md`. Eles definem quanto rigor de engenharia se espera do código.

## Como o trabalho flui

Cada demanda passa por quatro etapas. Cada uma é uma skill, e cada skill lê o que a anterior registrou em `docs/`:

1. **Requisitos**: a skill `requisitos-negocio` conduz uma entrevista e registra métricas, fontes, frescor e as *consultas de aceite* (as perguntas que os dados precisam responder) em `docs/requisitos/<dominio>.md`.
2. **Modelo de dados**: a skill `modelagem-dados` parte das consultas de aceite e gera as migrations em `migrations/` e o diagrama em `docs/modelo/`.
3. **Infraestrutura**: a skill `infra-dados` escolhe o menor degrau que atende aos requisitos e registra a decisão, com os gatilhos para evoluir, num ADR em `docs/decisoes/`.
4. **Código**: ao pedir a implementação (citando as consultas de aceite, por exemplo "implemente C1 e C2"), a skill `codigo-pipeline` é usada, e o código é revisado com o checklist do revisor antes de ser considerado pronto.

As skills podem ser chamadas pelo nome (`/requisitos-negocio` no Claude Code, `$requisitos-negocio` no Codex) ou acionadas por um pedido em linguagem natural ("vamos levantar os requisitos de <domínio>").

Ao mudar de fase (exploração → MVP → produção), atualize a linha "Fase atual" do `AGENTS.md`.

## Estrutura: padrões abertos primeiro

```
AGENTS.md                      # instruções do projeto (padrão AGENTS.md)
.agents/skills/                # skills (padrão Agent Skills, agentskills.io)
  requisitos-negocio/
  modelagem-dados/
  codigo-pipeline/             # + robustez-operacional.md
  infra-dados/
.agents/agents/
  revisor-pipeline.md          # revisor (convenção; não há padrão aberto para subagents)

CLAUDE.md      -> AGENTS.md            # symlink
.claude/skills -> ../.agents/skills    # symlink
.claude/agents -> ../.agents/agents    # symlink
.claude/settings.json          # só Claude Code: permissões e hooks
.claude/hooks/                 # só Claude Code: adaptadores finos

src/<projeto>/                 # código do projeto, com o nome do módulo (pacote instalado pelo uv sync)
migrations/                    # DDL numerado, aplicado pelo runner de migrations
pyproject.toml, uv.lock        # dependências e regras de lint ([tool.ruff], [tool.sqlfluff])
.pre-commit-config.yaml        # lint e varredura de segredos no commit
.github/workflows/ci.yml       # lint + testes no GitHub Actions
.env.example                   # variáveis de ambiente esperadas, sem valores
compose.yaml                   # Postgres local para desenvolvimento
docs/                          # requisitos, modelo (diagrama e grão), decisões (ADR)
```

O que é portável fica nos formatos abertos; os arquivos do Claude Code são symlinks para eles. Dois pontos continuam específicos de cada agente, porque **não existe padrão aberto** para eles:

- **Subagents**: `.agents/agents/revisor-pipeline.md` usa o frontmatter do Claude Code. Em outro agente, o corpo do arquivo serve como checklist de revisão (as skills e o `AGENTS.md` já dizem isso).
- **Hooks e permissões**: `.claude/settings.json` e `.claude/hooks/` são do Claude Code. Os hooks só chamam `ruff` e `sqlfluff` com as regras do `pyproject.toml`; em outro agente com hooks, o adaptador equivalente tem poucas linhas.

Quem lê o quê:

| Agente | Instruções | Skills |
|--------|-----------|--------|
| Codex, Cursor, Copilot, Gemini CLI e outros | `AGENTS.md` | `.agents/skills/` |
| Claude Code | `CLAUDE.md` (symlink) | `.claude/skills/` (symlink) |

## Symlinks

- Funcionam nativamente em macOS e Linux, e o git os versiona como symlinks.
- **Windows**: exige `git config core.symlinks true` e o Modo de Desenvolvedor (ou privilégio de administrador); sem isso, o clone cria arquivos de texto com o caminho. Alternativas: no Claude Code 2.1.277 ou mais recente, apague `CLAUDE.md`, porque ele lê o `AGENTS.md` sozinho quando não há `CLAUDE.md`; para as skills, crie uma junção com `mklink /J .claude\skills .agents\skills`.
- O pre-commit e o CI verificam se os três symlinks continuam apontando para o lugar certo.

## Verificação automática

As regras ficam num lugar só (`pyproject.toml`) e são aplicadas em camadas:

| Camada | Quando roda | Cobre | Imports não usados |
|--------|-------------|-------|--------------------|
| Hook de edição (Claude Code) | depois de cada edição do Claude | só o que o Claude edita | avisa, não remove |
| Hook de fim de resposta (Claude Code) | quando o Claude termina a resposta | `.py` alterados (via git) | remove |
| pre-commit | em cada `git commit` | todo código, inclusive edição manual; segredos (gitleaks) | remove |
| CI | em push e pull request | todo o repositório; não dá para pular | barra o merge |

As versões do ruff e do sqlfluff vêm só do `uv.lock`: os hooks do agente e o pre-commit usam o mesmo `.venv`.

O hook de edição não remove imports porque o agente costuma adicionar o import num passo e usá-lo no seguinte; removê-lo no meio quebraria o passo seguinte.

Quais camadas valem em cada fase está na tabela de `.agents/skills/codigo-pipeline/SKILL.md`. Na fase de produção, configure no GitHub a proteção da branch principal exigindo o check `ci`.

## Quando a infraestrutura evoluir

Se a skill `infra-dados` indicar uma ferramenta nova (orquestrador, warehouse, dbt), instale as skills oficiais dela no projeto (por exemplo, `dbt-labs/dbt-agent-skills`). Elas não se sobrepõem às deste repositório: estas registram os critérios de decisão do projeto; aquelas, o uso correto da ferramenta.

## Limites conhecidos

- O hook de segredos é uma rede de segurança para os caminhos comuns, não um sandbox. Se ele não conseguir rodar, não bloqueia nada; quem segura nesse caso é o `permissions.deny` do `.claude/settings.json`. A proteção real é não ter segredos de produção na máquina de desenvolvimento.
- As actions do CI (fixadas por SHA), o `rev:` do gitleaks e o `uv.lock` não se atualizam sozinhos. Se o projeto for durar, considere ativar o Renovate ou o Dependabot para receber essas atualizações como pull requests.
- Preços de infraestrutura não estão embutidos de propósito: a skill `infra-dados` pede consulta aos preços atuais.
