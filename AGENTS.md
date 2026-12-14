# Projeto: <nome do projeto>

> Se existir `TEMPLATE.md` na raiz, o projeto ainda não foi inicializado: siga esse arquivo antes de qualquer outra tarefa.

<descrição em 1–2 frases: que problema de negócio o projeto resolve>

## Fase atual: exploração
<!-- exploração | MVP | produção. Define o nível de engenharia esperado (tabela em .agents/skills/codigo-pipeline/SKILL.md). Atualize ao mudar de fase. -->

## Degrau de infra atual: 1 (aplicação Python em container + banco de dados Postgres + cron job)
<!-- Só suba de degrau com um ADR em docs/decisoes/ que cite o requisito que obriga. -->

## Fluxo de trabalho
1. Requisitos → `docs/requisitos/` (skill `requisitos-negocio`)
2. Modelo de dados → `docs/modelo/` e `migrations/` (skill `modelagem-dados`)
3. Infraestrutura → `docs/decisoes/` (skill `infra-dados`)
4. Código → `src/`, `sql/` e, do MVP em diante, os artefatos de deploy definidos no ADR de infra (skill `codigo-pipeline`), revisado com o checklist de `.agents/agents/revisor-pipeline.md` antes de ser considerado pronto: como subagent, se o agente suportar; senão, numa revisão separada, relendo o código do zero.

As skills seguem o padrão aberto Agent Skills e ficam em `.agents/skills/`.

Cada etapa lê a saída da anterior. Se ela não existir, pergunte antes de supor.

## Princípios
- **Mínimo de código com responsabilidades separadas**: I/O nas bordas (extração e carga), transformação no meio (SQL ou funções puras), configuração em variáveis de ambiente.
- **Engenharia proporcional à fase atual.** Abstração só na 3ª repetição real. Função antes de classe. Nada de configuração para o que não varia. Nada construído para uma fase futura.
- **O pipeline não sabe quem o agenda**: o mesmo entrypoint roda via cron, manualmente, em backfill ou num orquestrador futuro. É isso que torna barato subir de degrau.
- **Processe perto dos dados**: o que o Postgres faz em SQL fica em SQL.
- **Toda escrita é idempotente**: rodar duas vezes tem o mesmo efeito que rodar uma.
- **Falhas são visíveis**: erro derruba o job com exit code ≠ 0. Nunca engula exceções.
- **Segurança**: segredos só em variáveis de ambiente (nunca em código, log ou commit); SQL sempre parametrizado; menor privilégio no banco.
- **Não invente regra de negócio**: pergunte, ou marque `[ABERTO]` no documento.
- **Dependência nova exige justificativa** (o que a stdlib ou o projeto não resolve).

## Dependências: uv
- `pyproject.toml` declara as dependências; `uv.lock` é versionado e é a versão em uso.
- Adicionar: `uv add <pacote>` (ferramenta de desenvolvimento: `uv add --dev <pacote>`). Nunca edite o `uv.lock` à mão nem use `pip install` no projeto.
- No Dockerfile, instale com `uv sync --locked --no-dev --no-editable` (o pacote é copiado para o ambiente; a imagem final não depende de `src/`).

## Comandos
<!-- Preencha conforme o projeto evoluir -->
- Rodar local: `docker compose up -d --wait db && uv run python -m <projeto> <pipeline> --date AAAA-MM-DD`
- Testes: `uv run pytest`
- Lint (o mesmo que roda no commit e no CI): `uvx pre-commit run --all-files`
