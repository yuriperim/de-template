---
name: requisitos-negocio
description: Conduz, por entrevista, o levantamento de requisitos de negócio de um projeto ou nova demanda de dados e registra o resultado em docs/requisitos/. Use quando o usuário quiser levantar, entender, revisar ou documentar requisitos, métricas, KPIs ou uma nova demanda de dados.
---

# Levantamento de requisitos de negócio

Objetivo: chegar a um documento que permita modelar os dados e dimensionar a infra **sem adivinhar**. Você conduz a entrevista; o usuário responde. Não modele nem escreva código nesta skill.

## Como conduzir

- **Uma pergunta por vez** (no máximo duas relacionadas). Comece pelo porquê: que decisão de negócio isso apoia, quem decide, com que frequência, como é feito hoje.
- **Peça artefatos reais**: o relatório, a planilha ou a consulta que usam hoje. Eles revelam definições implícitas melhor que respostas abstratas.
- **Nunca preencha lacunas com suposição.** O que ninguém souber responder vira `[ABERTO: pergunta — quem pode responder]`.
- **Desambigue toda métrica.** Para cada uma: o que exatamente se soma ou conta? O que entra e o que fica de fora? Qual data define o período (a do evento, a do registro ou a do processamento)? Em que unidade, moeda e fuso? Métrica ambígua é o defeito mais caro de um projeto de dados: pare e resolva antes de seguir.
- **Questione o escopo.** Para cada requisito: "o que acontece se não tivermos isso na primeira versão?". Classifique como Essencial, Desejável ou Futuro.
- Se já existir um documento em `docs/requisitos/`, leia-o e trabalhe sobre ele (nova versão), sem recomeçar do zero.

## Roteiro (guia de conversa, não questionário para colar)

1. **Contexto**: problema, decisão apoiada, usuários, solução atual e suas dores.
2. **Perguntas de negócio e métricas**: definição exata (fórmula, inclusões e exclusões, unidade, moeda, fuso) e granularidade de tempo.
3. **Cortes**: dimensões pelas quais vão filtrar e agrupar.
4. **Fontes**: sistemas, forma de acesso (API, banco, arquivo), dono técnico, frequência de atualização na origem, histórico disponível, qualidade conhecida (duplicatas, buracos).
5. **Frescor**: quão atualizado precisa estar (D-1? hora a hora?), até que horário, e o impacto real de um atraso.
6. **Volume**: linhas por dia hoje, crescimento esperado, histórico a carregar, retenção.
7. **Consumo**: quem consulta, por qual ferramenta (BI, planilha, SQL, API), quantas pessoas ao mesmo tempo.
8. **Dados pessoais (LGPD)**: há PII? Base legal, quem pode ver o quê, mascaramento, retenção e eliminação.
9. **Restrições**: orçamento mensal, prazo, quem vai manter, infraestrutura já existente, exigências de compliance (ex.: dados armazenados no Brasil).

## Consultas de aceite

Toda pergunta de negócio essencial vira uma **consulta de aceite**, em linguagem natural precisa. Exemplo:

> <Métrica> (definição M1) por <dimensão> e <período>, últimos <N> meses, disponível até <horário> de D+1.

Elas são o contrato com o negócio e a entrada da skill `modelagem-dados`: o modelo existe para respondê-las.

## Saída

Escreva `docs/requisitos/<dominio>.md` seguindo [template.md](template.md).

## Encerramento

1. Apresente um resumo curto: o objetivo, as consultas de aceite e a lista de `[ABERTO]`.
2. Pergunte se a versão pode ser considerada fechada para começar a modelagem.
3. Sugira o próximo passo: `modelagem-dados` (e `infra-dados`, se volume, frescor ou restrições já indicarem algo além do degrau 1).
