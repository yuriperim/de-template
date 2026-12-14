---
name: codigo-pipeline
description: Escreve, altera ou refatora código de pipelines de dados (extração, transformação, carga, agendamento) com engenharia proporcional à fase do projeto, eficiência de memória e computação, robustez operacional e segurança. Use ao implementar ou mudar qualquer pipeline, job, script de carga ou transformação SQL.
---

# Código de pipeline

Antes de escrever, leia a **Fase atual** e o **Degrau de infra** no `AGENTS.md`. Eles definem quanto rigor aplicar. Leia também `docs/requisitos/` e `docs/modelo/` para implementar as definições que estão lá, sem reinventá-las.

## Engenharia por fase

|            | Exploração | MVP | Produção |
|------------|------------|-----|----------|
| Objetivo   | descobrir se funciona | rodar sozinho todo dia | rodar sem você |
| Estrutura  | um script; notebook ok | módulos por responsabilidade (abaixo); migrations aplicadas pelo `migrate` | módulos por responsabilidade; migrations aplicadas pelo `migrate` |
| Testes     | nenhum; valide olhando os dados | testes das transformações (pytest); 1 teste ponta a ponta com Postgres em container | testes das transformações (pytest); 1 teste ponta a ponta com Postgres em container; checagens de qualidade de dados dentro do pipeline |
| Robustez   | nenhuma exigência | idempotência; lock; exit code; logs estruturados | idempotência; lock; exit code; logs estruturados; dead man's switch; retry em I/O; timeouts; tabela de execuções |
| Segurança  | `.env` local fora do git | `.env` local fora do git; usuário de banco próprio com menor privilégio | usuário de banco próprio com menor privilégio; segredos injetados pelo ambiente (sem `.env` em produção); imagem não-root; dependências fixadas |
| Verificação automática | hooks do agente (lint a cada edição); pre-commit (lint e segredos em todo commit, inclusive edição manual) | hooks do agente; pre-commit | hooks do agente; pre-commit; CI barrando o merge (`.github/workflows/ci.yml`) |

Ao mudar de fase, o código **não é reescrito**: recebe o que a nova fase exige a mais.

## Estrutura (do MVP em diante)

```
src/<projeto>/
  config.py             # lê e valida variáveis de ambiente; falha cedo
  extract/<fonte>.py    # só busca dados; sem regra de negócio
  transform/            # funções puras; sem I/O
  load.py               # escrita idempotente
  ops.py                # lock, registro de execução, healthcheck, logs
  pipelines/<nome>.py   # compõe extract → transform → load numa função run()
  migrate.py            # aplica migrations/: python -m <projeto>.migrate
  __main__.py           # CLI: python -m <projeto> <pipeline> [--date AAAA-MM-DD]
migrations/             # DDL numerado, gerado pela skill modelagem-dados
sql/                    # transformações SQL versionadas
tests/
Dockerfile              # a partir do MVP, conforme o ADR de infra
```

**Regra central**: `pipelines/<nome>.run(logical_date)` não sabe quem o chamou. Cron, execução manual, backfill ou um orquestrador futuro chamam o mesmo entrypoint com os mesmos parâmetros. Isso torna barato subir de degrau: trocar o cron por um orquestrador vira escrever um arquivo de definição, não reescrever o pipeline.

## Contra overengineering (verifique antes de criar qualquer estrutura)

- Sem classes base, factories, registries ou "framework interno" para menos de 3 casos reais e presentes.
- Sem ORM ou repositório genérico em pipelines analíticos: SQL direto e parametrizado.
- Sem configuração para valores que não mudam entre ambientes.
- Sem paralelismo, cache ou async sem medição que mostre necessidade.
- Sem dependência nova quando a stdlib ou o que já está no projeto resolve.
- Uma função de 30 linhas legível não precisa virar cinco.

## Contra underengineering (do MVP em diante)

- Regra de negócio em um só lugar, nunca duplicada entre SQL e Python.
- Nada de credencial, caminho, data ou fuso hardcoded.
- Nada de `except Exception: pass`: erro não tratado derruba o job com exit code ≠ 0.
- Nenhuma carga duplica dados se rodar duas vezes.

## Eficiência

- **Conjuntos no banco**: joins, agregações e deduplicação ficam no Postgres. Python só para lógica que o SQL não expressa bem ou para chamadas externas.
- **Incremental por watermark** (`updated_at` ou id crescente) em vez de carga total quando a origem permitir. Guarde o watermark no banco (`ops.watermarks`), nunca em arquivo local, e atualize-o na mesma transação da carga.
- **Memória limitada**: processe em lotes (cursor server-side, `fetchmany`, paginação, geradores). Nunca materialize a fonte inteira em lista ou DataFrame sem conhecer o tamanho.
- **Carga em massa** com `COPY` (psycopg 3: `cursor.copy`). Para upsert, copie para uma tabela temporária e faça `INSERT ... ON CONFLICT` a partir dela.
- **Nada linha a linha**: nada de um `INSERT` ou uma chamada por registro dentro de loop quando existe operação em lote.
- **Paralelismo só para I/O** (várias APIs ou arquivos): `ThreadPoolExecutor` com número de workers explícito, respeitando o rate limit da origem. Não paralelize escritas na mesma tabela.
- **pandas só com motivo concreto**: para mover linhas entre sistemas, não é necessário.

## Robustez operacional

Padrões e trechos prontos em [robustez-operacional.md](robustez-operacional.md): idempotência, lock contra execução sobreposta, tabela de execuções, watermark, dead man's switch, retry, timeouts, logs estruturados, exit codes, checagens de qualidade, cron, releases e migrations. Leia esse arquivo ao implementar o entrypoint, a carga, o agendamento, o deploy ou o `migrate`.

## Segurança

- Segredos só via variáveis de ambiente: `.env` local no `.gitignore`, `.env.example` versionado sem valores.
- SQL sempre parametrizado (`%s` com parâmetros; `psycopg.sql.Identifier` para nomes dinâmicos). Nunca f-string ou concatenação com valor externo.
- Um usuário de banco por pipeline, com o mínimo: `SELECT` nas fontes, `INSERT`/`UPDATE`/`DELETE` nos destinos, sem DDL (DDL só via migrations, com outro usuário).
- Não logue connection strings, tokens nem payloads com PII.
- Dependências fixadas (`uv.lock` versionado; no Docker, `uv sync --locked --no-dev --no-editable`), imagem base com versão fixa, container sem root.
- TLS em conexões com bancos e APIs fora da rede local (`sslmode=require` ou mais forte).

## Ao terminar

1. Rode os testes (se a fase pedir) e o lint (`uvx pre-commit run --all-files`).
2. Revise com o checklist de `.agents/agents/revisor-pipeline.md`: como subagent `revisor-pipeline`, se o agente suportar; senão, numa etapa separada, relendo o código do zero contra o checklist. Trate os achados antes de declarar pronto.
3. Se o pipeline ou o modelo mudou, atualize `docs/` e os comandos no `AGENTS.md`.

## Deploy (do MVP em diante)

Os artefatos de deploy saem do ADR de infra vigente em `docs/decisoes/`, não de suposição. Ao entrar no MVP, implemente o que o ADR pede, tipicamente:

- `Dockerfile`: imagem base com versão fixa, `uv sync --locked --no-dev --no-editable`, `migrations/` copiado, usuário não-root;
- job de release no CI: build e push com a tag semântica da release (padrão 10 de [robustez-operacional.md](robustez-operacional.md));
- o passo de `migrate` antes de trocar a versão;
- crontab ou definição do agendador.

Sem ADR de infra, pergunte antes de escolher registry, agendador ou onde o job roda.
