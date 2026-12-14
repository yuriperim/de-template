---
name: infra-dados
description: Conduz a decisão de infraestrutura de um projeto de dados a partir dos requisitos, escolhendo o degrau mínimo suficiente e registrando em ADR os gatilhos objetivos para evoluir. Use ao discutir onde e como rodar pipelines, banco, agendamento, ambientes, deploy, custos, ou ao avaliar ferramentas como orquestradores, warehouses ou plataformas.
---

# Infraestrutura como função de decisão

**Entrada**: `docs/requisitos/` (volume, frescor, consumo, dados pessoais, orçamento, time).

**Saída**: o menor degrau que atende aos requisitos, as decisões dentro dele e os gatilhos **mensuráveis** para subir, registrados num ADR.

Regra: comece no degrau 1 e só suba quando um requisito concreto obrigar. Cite o requisito. "Pode ser que um dia precise" não é gatilho; é um item para a seção de gatilhos do ADR.

## Como conduzir

1. Leia os requisitos e liste os que afetam infra. Sem requisitos, sugira `requisitos-negocio` antes (ou registre as premissas explicitamente como `[PREMISSA]`).
2. Pergunte o que faltar, uma pergunta por vez:
   - A empresa já usa alguma nuvem ou tem servidores próprios?
   - Quem vai cuidar da operação (patches, incidentes)? Há plantão?
   - Exigências de compliance (dados no Brasil, auditoria)?
   - De onde vêm os dados: sistema transacional em produção? Há réplica de leitura?
3. Proponha o degrau e as decisões abaixo, com o raciocínio ligado aos requisitos.
4. **Custos**: dê uma estimativa mensal por item **somente com base em preços consultados** (pesquise na web ou peça a calculadora do provedor). Não invente preços. Sem acesso, liste os itens de custo e deixe os valores como `[CONSULTAR]`.
5. Registre o ADR em `docs/decisoes/` (modelo: `docs/decisoes/0000-template.md`) e atualize o "Degrau de infra atual" no `AGENTS.md`.
6. Na seção "Artefatos de implementação" do ADR, liste os artefatos de deploy que a decisão exige (Dockerfile, job de release, passo de `migrate`, crontab ou definição do agendador). Quem os implementa é a skill `codigo-pipeline`, a partir do MVP. Não os escreva nesta skill nem antes da fase pedir.

## Degrau 1 — aplicação Python em container + banco de dados Postgres + cron job (padrão)

**Atende**: batch diário ou horário; volume que o Postgres processa em segundos ou poucos minutos com índices adequados (tipicamente até dezenas de GB); poucos pipelines com dependências lineares; um time pequeno.

**Decisões a tomar neste degrau**:

- **Onde roda o job**: uma VM pequena (cron no host + `docker run`) costuma ser o mais simples e barato; o custo é cuidar do SO e dos patches. Alternativa: serviço gerenciado de container agendado (já é o degrau 2).
- **Postgres**: gerenciado (backup, PITR e upgrades resolvidos) sempre que o dado importa. Postgres na mesma VM do job só na exploração.
- **Isolamento da origem**: nunca rode carga analítica no primário de um sistema transacional. Extraia de uma réplica de leitura, ou extraia de forma incremental e leve.
- **Backup**: defina retenção e **teste a restauração**. Backup nunca restaurado não conta.
- **Ambientes**, conforme a fase do projeto:
  - fase de exploração: apenas o ambiente local (`docker compose`);
  - fase de MVP: ambiente local e ambiente de produção;
  - fase de produção: ambiente local, ambiente de produção e, se mudanças de modelo forem frequentes ou arriscadas, ambiente de homologação (cópia do ambiente de produção para testar migrations e backfills antes de aplicá-los). Sem esse risco, dispense a homologação e teste as migrations localmente contra um backup restaurado de produção.
- **Observabilidade sem stack própria**: logs JSON (arquivo + logrotate, ou o serviço de logs do provedor), dead man's switch e `ops.pipeline_runs` (ver skill `codigo-pipeline`).
- **Segredos**: arquivo de env com permissão `600` fora do repositório, ou o secret manager do provedor.
- **Deploy**: uma tag git `vX.Y.Z` dispara no CI o build e o push da imagem com a mesma versão, num registry com **tags imutáveis** (confirme que o registry oferece). Na VM, roda-se o `migrate` com a imagem nova e atualiza-se a versão no crontab. Detalhes no padrão 10 de `codigo-pipeline/robustez-operacional.md`. Sem Kubernetes.
- **IaC**: opcional com um ambiente; recomendado a partir de dois (Terraform ou OpenTofu).
- **Acesso ao banco**: usuários separados para migrations (DDL), para cada pipeline (DML mínimo) e para consumo (somente leitura nos marts).

**Antes de subir de degrau, esgote o degrau 1**: índices certos, agregados ou visões materializadas medidos com dados reais, réplica de leitura para consumo, e mais CPU/RAM (escala vertical costuma ser a evolução mais barata).

## Degrau 2 — Agendador gerenciado no lugar do cron

**Gatilhos**: não se quer manter uma VM só para o cron; precisa de retry e histórico de execuções sem construí-los; o time não quer cuidar de SO.

**Opções**: Cloud Run Jobs + Cloud Scheduler, ECS Scheduled Tasks, Azure Container Apps Jobs, GitHub Actions agendado (cargas pequenas e não críticas). O container e o entrypoint continuam os mesmos.

## Degrau 3 — Orquestrador

**Gatilhos**: muitos pipelines (por exemplo, mais de ~10) com dependências entre si; backfills frequentes; necessidade de ver estado e lineage num só lugar; várias pessoas operando.

**Opções**: Dagster ou Prefect antes do Airflow (rodam num único container; o Dagster é orientado a assets, o que combina com modelagem orientada a tabelas). Airflow quando já é o padrão da empresa, quando há muitos times e DAGs, ou com serviço gerenciado disponível (MWAA, Cloud Composer, Astronomer), trocando trabalho de provisionamento por custo fixo.

## Degrau 4 — Warehouse ou plataforma (BigQuery, Snowflake, Databricks…)

**Gatilhos**: consultas de aceite lentas mesmo depois de esgotar o degrau 1, com dados reais; varreduras amplas sobre centenas de GB ou mais; muitos consumidores concorrentes; vários times com necessidade de governança e catálogo; ML e engenharia de dados no mesmo lugar.

**Riscos de custo a modelar antes de decidir**: computação ociosa (clusters e warehouses ligados sem uso: exija auto-suspend ou auto-terminate), compute interativo usado para jobs agendados, recursos superdimensionados para pouco dado, consultas sem filtro de partição em modelos de cobrança por volume lido.

## Formato da recomendação

1. Requisitos que pesaram (com IDs de `docs/requisitos/`).
2. Degrau recomendado e por que o anterior não basta (ou "degrau 1: nenhum requisito exige mais").
3. Decisões dentro do degrau (lista acima, só as relevantes).
4. Custo mensal estimado por item (com a fonte de cada preço) ou `[CONSULTAR]`.
5. Gatilhos mensuráveis para revisar, por exemplo: "p95 da consulta C1 > 10 s com índices", "mais de 10 pipelines com dependências", "frescor exigido < 15 min".
