# Robustez operacional — degrau 1 (aplicação Python em container + banco de dados Postgres + cron job)

Padrões para um job que roda sozinho e falha de forma **visível** e **recuperável**. A coluna "Fase" diz a partir de quando cada um é esperado. Os trechos usam psycopg 3 e stdlib; adapte, sem copiar o que a fase atual não pede.

| Padrão | Fase |
|--------|------|
| 1. Data lógica + idempotência | MVP |
| 2. Lock contra sobreposição | MVP |
| 3. Exit codes e entrypoint | MVP |
| 4. Logs estruturados | MVP |
| 5. Tabela de execuções e watermark | Produção (watermark: assim que houver carga incremental) |
| 6. Dead man's switch | Produção |
| 7. Retry com backoff | Produção |
| 8. Timeouts | Produção |
| 9. Checagens de qualidade | Produção |
| 10. Agendamento com cron e releases | MVP |
| 11. Migrations | MVP |

Os nomes entre `<...>` são marcadores: substitua pelos nomes do modelo em `docs/modelo/`. Os trechos mostram o padrão, não tabelas reais deste projeto.

## 1. Data lógica e idempotência

- Todo pipeline recebe uma **data lógica** (`--date`). Por padrão, D-1 no fuso do negócio. Nunca use `now()` dentro da transformação: o resultado precisa depender só dos parâmetros.
- **Backfill** é um loop sobre datas lógicas chamando o mesmo `run()`.
- Duas formas de escrita idempotente:

**Upsert pela chave natural** (cargas incrementais):
```sql
INSERT INTO marts.<tabela_fato> (<chave_natural>, <demais_colunas>)
SELECT <chave_natural>, <demais_colunas>
FROM staging.<tabela_origem>
WHERE _batch_id = %(batch_id)s
ON CONFLICT (<chave_natural>) DO UPDATE
SET <coluna> = EXCLUDED.<coluna>;  -- uma atribuição por coluna que não é chave
```

**Substituição da janela** (agregados por período), numa única transação:
```python
with conn.transaction():
    conn.execute("DELETE FROM marts.<tabela_agregada> WHERE <coluna_data> = %s", (logical_date,))
    conn.execute(INSERT_AGREGADO, {"data": logical_date})
```

## 2. Lock contra execução sobreposta

Advisory lock do Postgres: funciona igual se o job mudar de máquina ou de runner, e é liberado automaticamente se a conexão cair.

```python
import zlib


def acquire_lock(conn, pipeline: str) -> bool:
    key = zlib.crc32(pipeline.encode())
    return conn.execute("SELECT pg_try_advisory_lock(%s)", (key,)).fetchone()[0]
```

Se não conseguir o lock: registre "execução anterior ainda em andamento" e saia com código 0. Uma execução travada é tratada pelo timeout (padrão 8), não pela seguinte.

## 3. Exit codes e entrypoint

Exit code 0 só em sucesso; qualquer falha termina com código diferente de zero. O entrypoint concentra o ciclo de vida, e o pipeline fica limpo:

```python
# src/<projeto>/__main__.py
import argparse
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import ops
from .config import settings
from .pipelines import PIPELINES  # dict literal: {"<pipeline>": <modulo>.run, ...}


def default_logical_date() -> date:
    return datetime.now(ZoneInfo(settings.business_tz)).date() - timedelta(days=1)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pipeline", choices=PIPELINES)
    parser.add_argument("--date", type=date.fromisoformat, default=None)
    args = parser.parse_args()
    logical_date = args.date or default_logical_date()

    log = ops.get_logger(pipeline=args.pipeline, logical_date=str(logical_date))
    with ops.connect() as conn:
        if not ops.acquire_lock(conn, args.pipeline):
            log.warning("execução anterior em andamento; saindo")
            return 0
        ops.ping("/start")
        run_id = ops.start_run(conn, args.pipeline, logical_date)
        try:
            rows = PIPELINES[args.pipeline](conn, logical_date)
        except Exception as exc:
            log.exception("falha no pipeline")
            ops.finish_run(conn, run_id, "failed", error=repr(exc)[:2000])
            ops.ping("/fail")
            return 1
        ops.finish_run(conn, run_id, "success", rows_written=rows)
        ops.ping("")
        log.info("concluído", extra={"rows": rows})
        return 0


if __name__ == "__main__":
    sys.exit(main())
```

`ops.connect()` abre a conexão em `autocommit=True`; cada pipeline delimita as próprias escritas com `with conn.transaction():`. Assim, uma falha no meio do pipeline desfaz só a transação dele, e o registro da falha em `ops.pipeline_runs` ainda consegue ser gravado (e a linha `running` fica visível enquanto o job roda).

No MVP, `start_run`, `finish_run` e `ping` podem não existir ainda; o esqueleto (lock + try/except + exit code) já vale.

## 4. Logs estruturados

Uma linha JSON por evento, em stdout, com contexto fixo (pipeline, data lógica, run_id). Sem bibliotecas extras:

```python
# src/<projeto>/ops.py
import json
import logging
import sys

from .config import settings


class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "msg": record.getMessage(),
            **getattr(record, "ctx", {}),
            **{k: v for k, v in record.__dict__.items() if k in ("rows", "step", "duration_s")},
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


class _ContextAdapter(logging.LoggerAdapter):
    # Mescla o contexto fixo com o extra de cada chamada (o padrão sobrescreveria).
    def process(self, msg, kwargs):
        kwargs["extra"] = {"ctx": self.extra, **kwargs.get("extra", {})}
        return msg, kwargs


def get_logger(**ctx) -> logging.LoggerAdapter:
    logger = logging.getLogger("pipeline")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(settings.log_level)  # LOG_LEVEL: DEBUG, INFO, WARNING...
    return _ContextAdapter(logger, ctx)
```

Registre início e fim de cada etapa, com linhas processadas e duração. Nunca registre segredos nem payloads com PII.

## 5. Tabela de execuções e watermark

Este DDL entra como uma migration em `migrations/` (padrão 11), como qualquer outra tabela. O `migrate` já cria o schema `ops`.

```sql
CREATE SCHEMA IF NOT EXISTS ops;

CREATE TABLE ops.pipeline_runs (
    run_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pipeline      text        NOT NULL,
    logical_date  date        NOT NULL,
    started_at    timestamptz NOT NULL DEFAULT now(),
    finished_at   timestamptz,
    status        text        NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    rows_written  bigint,
    error         text
);
CREATE INDEX ON ops.pipeline_runs (pipeline, started_at DESC);

CREATE TABLE ops.watermarks (
    source      text PRIMARY KEY,
    value       text NOT NULL,          -- timestamp ou id, serializado
    updated_at  timestamptz NOT NULL DEFAULT now()
);
```

- `pipeline_runs` responde, sem infra extra, "rodou? quanto tempo levou? quantas linhas?". Execuções em `running` há muito tempo indicam um processo morto.
- Atualize o watermark **na mesma transação** da carga. Se a carga falhar, o watermark não avança e a próxima execução retoma do ponto certo.

## 6. Dead man's switch

O alerta mais importante é o de **job que não rodou**: cron parado, máquina desligada, container que nem subiu. Um serviço de heartbeat (healthchecks.io, ou a versão self-hosted) alerta quando o ping de sucesso não chega no período esperado.

```python
# src/<projeto>/ops.py (continuação)
import urllib.request


def ping(suffix: str = "") -> None:
    """suffix: "" (sucesso), "/start" ou "/fail". Nunca derruba o job."""
    url = settings.healthcheck_url
    if not url:
        return
    try:
        urllib.request.urlopen(f"{url}{suffix}", timeout=5)
    except OSError:
        get_logger().warning("healthcheck indisponível")
```

Esse é o único `except` que engole o erro, e é de propósito: monitoramento não pode derrubar o pipeline.

## 7. Retry com backoff

Só para falhas **transitórias de I/O**: timeout, conexão recusada, HTTP 429 e 5xx. Nunca para erro de dados, HTTP 4xx (exceto 429) ou bug.

```python
import random
import time


def with_retry(fn, *, attempts=4, base_s=2.0, retry_on=(TimeoutError, ConnectionError)):
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except retry_on:
            if attempt == attempts:
                raise
            time.sleep(base_s * 2 ** (attempt - 1) + random.uniform(0, 1))
```

Se o projeto já usa `tenacity`, prefira-a. Não a adicione só para isso.

## 8. Timeouts

- **Rede**: toda chamada HTTP com timeout explícito (`requests.get(url, timeout=30)`).
- **Banco**: `statement_timeout` por sessão, de acordo com a consulta mais lenta esperada: `psycopg.connect(dsn, options="-c statement_timeout=600000")`.
- **Job inteiro**: `timeout` no comando do cron (padrão 10), para que uma execução travada morra e gere alerta em vez de bloquear as seguintes.

## 9. Checagens de qualidade (após a carga, antes do sucesso)

Asserts em SQL derivados dos requisitos. A falha de uma checagem crítica derruba o job.

```python
CHECKS = {
    "carga não vazia": "SELECT count(*) > 0 FROM marts.<tabela_fato> WHERE <coluna_data>::date = %(d)s",
    "<coluna> preenchida": (
        "SELECT count(*) = 0 FROM marts.<tabela_fato> WHERE <coluna_data>::date = %(d)s AND <coluna> IS NULL"
    ),
}

for nome, sql in CHECKS.items():
    if not conn.execute(sql, {"d": logical_date}).fetchone()[0]:
        raise RuntimeError(f"checagem falhou: {nome}")
```

Filtre sempre pela data lógica: a checagem custa o mesmo todo dia, em vez de crescer com a tabela. Não cheque o que uma constraint já garante: o grão é garantido pela `UNIQUE` exigida em `modelagem-dados`, e uma coluna sempre obrigatória leva `NOT NULL`. Checagem é para o que o esquema não expressa, como uma coluna que pode ser nula na origem mas não deveria vir nula para o dia carregado.

Comece com poucas checagens, ligadas ao que quebraria uma consulta de aceite. Volume dentro de uma faixa esperada (comparado à média recente) é a próxima checagem a adicionar.

## 10. Agendamento com cron e releases

Cron no host chamando o container, com imagem de versão fixa:

```cron
# m h dom mon dow
CRON_TZ=<fuso do negócio, ex.: America/Sao_Paulo>
15 6 * * * timeout 2h docker run --rm --env-file /etc/<projeto>/env <registry>/<projeto>:<versão> <pipeline> >> /var/log/<projeto>/<pipeline>.log 2>&1
```

- A data lógica padrão é calculada pela aplicação (D-1 no fuso do negócio), então o crontab não precisa manipular datas (no crontab, `%` teria de ser escapado).
- Fuso explícito: `CRON_TZ` vale para o cronie (comum em RHEL/Fedora); no Debian/Ubuntu, confirme o fuso do servidor (`timedatectl`) ou ajuste o horário. A aplicação usa o próprio `BUSINESS_TZ`, independente do servidor.
- Nunca use a tag `latest`: a versão no crontab é a versão em produção. Deploy é atualizar a tag.
- O arquivo de env fica fora do repositório, com permissão `600`.
- Configure `logrotate` para `/var/log/<projeto>/`.

**Releases** (versionamento semântico, tags imutáveis):

- Uma release é uma tag git `vX.Y.Z`. O job de release do CI faz build e push de `<registry>/<projeto>:X.Y.Z` e falha se a tag for diferente da versão do `pyproject.toml` (`uv version --short`). Commits entre releases não publicam imagem.
- O registry precisa ter **imutabilidade de tags** ativada: uma tag publicada nunca aponta para outra imagem. Se uma release sair errada, a correção é uma nova versão de patch. Confirme que o registry escolhido oferece isso e registre no ADR de infra.
- O que cada parte da versão significa num projeto de dados:
  - **major**: mudança destrutiva no contrato dos marts (remover ou renomear coluna, mudar tipo ou grão), ou seja, a fase de contração do expandir e contrair;
  - **minor**: pipeline, tabela ou coluna nova;
  - **patch**: correção sem mudança de esquema.
- Deploy: rodar o `migrate` (padrão 11) com a imagem nova e, só depois, trocar a versão no crontab.

## 11. Migrations

O esquema é alterado só por arquivos SQL numerados em `migrations/` (`001_<descricao>.sql`, `002_...`), gerados pela skill `modelagem-dados`. Só para frente: corrigir uma migration aplicada é escrever outra. Um runner pequeno, sem dependência nova, registra o que já foi aplicado.

Na fase de exploração o runner ainda não existe: aplique os arquivos em ordem com `psql -v ON_ERROR_STOP=1 -f <arquivo>` contra o banco local. Ao entrar no MVP, recrie o banco local e passe a usar o `migrate`, para que `ops.schema_migrations` registre tudo desde a 001.

```python
# src/<projeto>/migrate.py — rode com: python -m <projeto>.migrate
import hashlib
import sys
import zlib
from pathlib import Path

from . import ops

MIGRATIONS_DIR = Path("migrations")
NO_TRANSACTION = "-- no-transaction"
RECORD = "INSERT INTO ops.schema_migrations (version, checksum) VALUES (%s, %s)"


def checksum(sql: str) -> str:
    # Ignora espaços e caixa: reformatar com o sqlfluff não conta como alteração.
    return hashlib.sha256("".join(sql.lower().split()).encode()).hexdigest()


def migrate(conn) -> list[str]:
    """Aplica em ordem as migrations pendentes. Espera conexão em autocommit."""
    conn.execute("SET statement_timeout = 0")  # DDL em tabela grande pode passar do limite dos pipelines
    if not conn.execute("SELECT pg_try_advisory_lock(%s)", (zlib.crc32(b"migrate"),)).fetchone()[0]:
        raise RuntimeError("outro migrate em andamento")
    conn.execute("CREATE SCHEMA IF NOT EXISTS ops")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS ops.schema_migrations ("
        " version text PRIMARY KEY, checksum text NOT NULL,"
        " applied_at timestamptz NOT NULL DEFAULT now())"
    )
    applied = dict(conn.execute("SELECT version, checksum FROM ops.schema_migrations").fetchall())
    done = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        sql = path.read_text(encoding="utf-8")
        digest = checksum(sql)
        if path.name in applied:
            if applied[path.name] != digest:
                raise RuntimeError(f"{path.name} mudou depois de aplicada; escreva uma migration nova")
            continue
        if sql.lstrip().startswith(NO_TRANSACTION):
            conn.execute(sql)  # um único comando, ex.: CREATE INDEX CONCURRENTLY
            conn.execute(RECORD, (path.name, digest))
        else:
            with conn.transaction():  # o arquivo inteiro e o registro, tudo ou nada
                conn.execute(sql)
                conn.execute(RECORD, (path.name, digest))
        done.append(path.name)
    return done


if __name__ == "__main__":
    with ops.connect() as conn:
        for name in migrate(conn):
            print(f"aplicada: {name}")
    sys.exit(0)
```

- Rode com o **usuário de DDL** (o mesmo `DATABASE_URL`, com outro valor no ambiente do migrate), nunca com o usuário do pipeline.
- Qualquer erro derruba o comando com exit code ≠ 0, e a migration que falhou é desfeita por inteiro. As anteriores continuam aplicadas.
- Arquivo que começa com `-- no-transaction` roda fora de transação e deve ter **um único comando**, porque o Postgres trata vários comandos enviados juntos como uma transação implícita.
- Na imagem, copie `migrations/` para o diretório de trabalho: o `migrate` da release usa os arquivos da própria release.
- **Trocar este runner** por uma ferramenta exige ADR. Gatilhos: down migrations obrigatórias, vários serviços no mesmo banco, dependências entre mudanças. Opções: dbmate (binário único, SQL puro), Sqitch, Flyway. O Alembic exige o esquema declarado em Python (SQLAlchemy), que viraria uma segunda fonte de verdade ao lado do DDL; faz sentido se o time já usa SQLAlchemy.
