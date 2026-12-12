# Requisitos — <domínio>

- **Versão**: 1 · **Data**: AAAA-MM-DD · **Status**: rascunho | fechado
- **Responsável pelo negócio**: <nome/área> · **Responsável técnico**: <nome>

## 1. Contexto
<Problema, decisão apoiada, usuários, como é feito hoje e o que dói.>

## 2. Métricas

| ID | Métrica | Definição exata | Inclui / exclui | Unidade e fuso | Prioridade |
|----|---------|-----------------|-----------------|----------------|------------|
| M1 | <nome da métrica> | <fórmula: o que se soma ou conta> | <o que entra e o que fica de fora; qual data define o período> | <unidade/moeda>; <fuso> | Essencial |

## 3. Consultas de aceite

| ID | Consulta | Métricas | Cortes | Janela | Frescor | Prioridade |
|----|----------|----------|--------|--------|---------|------------|
| C1 | <métrica> por <dimensão> e <período> | M1 | <dimensão>, <período> | <N> meses | até <horário> de D+1 | Essencial |

## 4. Dimensões (cortes)
<Para cada dimensão: significado, valores possíveis e se importa o valor que ela tinha na época do evento, ou só o valor atual.>

## 5. Fontes

| Fonte | Acesso | Dono técnico | Atualização na origem | Histórico | Volume/dia | Qualidade conhecida |
|-------|--------|--------------|-----------------------|-----------|------------|---------------------|

## 6. Frescor, volume e consumo
- Frescor exigido e impacto de atraso:
- Volume atual, crescimento e retenção:
- Consumidores, ferramentas e concorrência:

## 7. Dados pessoais e acesso
<PII envolvida, base legal, quem acessa o quê, mascaramento, retenção/eliminação.>

## 8. Restrições
<Orçamento mensal, prazo, time de manutenção, infra existente, compliance.>

## 9. Fora de escopo
<O que foi explicitamente deixado de fora desta versão.>

## 10. Em aberto
- [ABERTO: <pergunta> — <quem pode responder>]
