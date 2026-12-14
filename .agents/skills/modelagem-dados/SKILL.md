---
name: modelagem-dados
description: Desenha ou altera o modelo de dados a partir das consultas de aceite em docs/requisitos/, gerando migrations DDL em migrations/, diagrama em docs/modelo/ e decisões em docs/decisoes/. Use ao criar ou mudar tabelas, definir grão, chaves, histórico de dimensões, índices ou particionamento.
---

# Modelagem orientada a consultas

Princípio: o modelo existe para responder às consultas de aceite de forma **correta, simples e barata**. Comece por elas, nunca pelas fontes.

## Antes de modelar

- Leia `docs/requisitos/`. Sem consultas de aceite, pare e sugira `requisitos-negocio`.
- Se houver acesso às fontes, **perfile antes de decidir** (cardinalidade, nulos, duplicatas da chave natural, faixa de datas, volume). Não suponha a qualidade dos dados.
- Leia o modelo existente, se houver: `docs/modelo/modelo.md` dá o grão e a intenção; `migrations/` dá o esquema real. Altere-o, não crie um paralelo. Se os dois divergirem, aponte a divergência antes de continuar.

## Passos

1. **Decomponha cada consulta de aceite**: que medidas agrega, por quais cortes, com que filtro (normalmente tempo) e em que nível de detalhe.
2. **Defina o grão** de cada tabela fato numa frase: "uma linha por <ocorrência do processo de negócio>", no nível mais detalhado que as consultas de aceite exigem. Se duas consultas pedem grãos diferentes, são duas tabelas (fato + agregado, ou duas fatos), nunca uma tabela com grão misto.
3. **Escolha o padrão pelo consumo** e justifique em uma linha:
   - *Estrela* (fatos + dimensões): padrão para BI, self-service e várias perguntas.
   - *Tabela larga desnormalizada*: um consumidor, perguntas estáveis, ou ferramenta que lida mal com joins.
   - *Normalizado*: quando o destino também é escrito por uma aplicação transacional.
4. **Camadas**, como schemas no mesmo Postgres:
   - `raw`: cópia fiel da origem + `_loaded_at`, `_source`, `_batch_id`. Permite reprocessar sem voltar à origem.
   - `staging`: tipos corretos, nomes padronizados, deduplicação. Sem regra de negócio.
   - `marts`: modelo de consumo, com as regras de negócio.
   - `ops`: controle operacional (execuções, watermarks). Ver a skill `codigo-pipeline`.
   - Na fase de exploração, `raw` + `marts` podem bastar. Registre se pular `staging`.
5. **Chaves**: preserve sempre a chave natural com `UNIQUE`; é ela que garante a idempotência do upsert. Use surrogate key (`bigint generated always as identity`) em dimensões com histórico (SCD2) ou com chave natural composta ou instável.
6. **Histórico de dimensões**: SCD1 (sobrescreve) por padrão. SCD2 só quando uma consulta de aceite precisa do valor que o atributo tinha na data do evento, e não do valor atual ("<medida> por <atributo da dimensão> vigente na data do evento").
7. **Tipos**: `numeric(p,s)` para dinheiro, `timestamptz` para instantes, `date` para datas de calendário, `text` em vez de `varchar(n)` arbitrário, `boolean` para flags.
8. **Desempenho no Postgres (degrau 1)**:
   - Índices derivados dos filtros e joins das consultas de aceite. Não indexe "por precaução": cada índice custa em toda escrita.
   - B-tree na coluna de data mais filtrada; BRIN para tabelas grandes, append-only e ordenadas por tempo.
   - Particionamento declarativo só com dezenas de milhões de linhas ou necessidade de descartar períodos antigos. Abaixo disso, não.
   - Agregados ou visões materializadas só se uma consulta de aceite estiver lenta **com dados reais**, medido com `EXPLAIN (ANALYZE, BUFFERS)`.
9. **Nomes**: `snake_case`; tabelas `fct_<processo>` e `dim_<entidade>`; colunas `*_id`, `*_at` (timestamptz), `*_date` (date), `is_*`/`has_*`; unidade no nome quando ambígua (`amount_brl`, `duration_s`).
10. **Dados pessoais**: marque colunas com PII via `COMMENT ON COLUMN`. Não leve PII aos marts se nenhuma consulta de aceite precisar. Se houver restrição de acesso, separe em schema próprio com `GRANT` restrito.

## Validação antes de entregar

- [ ] Cada consulta de aceite foi escrita em SQL contra o modelo e roda (com dados de exemplo, se ainda não houver dados reais).
- [ ] Nenhuma consulta exige mais de ~3 joins ou repete regra de negócio na própria query.
- [ ] O grão de cada fato é garantido por uma constraint `UNIQUE`.
- [ ] Cada métrica tem uma única definição, em um único lugar.
- [ ] Nada no modelo deixa de ser usado por alguma consulta de aceite (corte ou marque Futuro).

## Saída

- `migrations/NNN_<descricao>.sql`: migrations numeradas (001, 002…), só para frente. Uma migration já aplicada nunca é editada: a correção é uma migration nova. Elas são aplicadas pelo runner de `codigo-pipeline/robustez-operacional.md` (padrão 11).
- `docs/modelo/modelo.md`: diagrama Mermaid `erDiagram`, o grão de cada tabela e as consultas de aceite em SQL.
- ADR em `docs/decisoes/` (modelo: `docs/decisoes/0000-template.md`) para escolhas não óbvias, como padrão, SCD2 ou particionamento, com a alternativa descartada.

## Mudanças em modelo existente

- **Aditivas** (coluna nova nullable, tabela nova, índice novo): nova migration, sem risco.
- **Destrutivas** (renomear, remover, mudar tipo ou grão): antes, procure consumidores (`grep` em `sql/` e `src/`) e pergunte sobre dashboards e consultas externas. Prefira expandir e depois contrair: cria o novo, migra os consumidores e só então remove o antigo.
