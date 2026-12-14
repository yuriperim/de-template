# Inicialização do projeto

Este repositório foi criado a partir de um template e ainda não foi inicializado. Siga os passos abaixo (ou peça ao agente: "inicialize o projeto seguindo o TEMPLATE.md") e, ao final, apague este arquivo.

## 1. Defina

- **Nome do projeto** (livre, ex.: Meu Projeto)
- **Nome do pacote**: letras minúsculas, dígitos e `-` (ex.: `meu-projeto`)
- **Nome do módulo**: o nome do pacote com `-` trocado por `_` (ex.: `meu_projeto`)
- **Descrição**: 1–2 frases sobre o problema de negócio
- **Fase atual**: exploração, MVP ou produção
- **URL do repositório**

## 2. Substitua

| Arquivo | O que trocar | Pelo quê |
|---|---|---|
| `README.md` | título, descrição, `<url-do-repositório>` e `<repositório>` | nome do projeto, descrição, URL, nome do repositório |
| `AGENTS.md` | título e descrição | nome do projeto, descrição |
| `AGENTS.md` | `<projeto>` no comando "Rodar local" | nome do módulo |
| `AGENTS.md` | "Fase atual" | fase escolhida |
| `pyproject.toml` | campo `name` | nome do pacote |
| `src/nome_do_projeto/` | nome da pasta (renomeie com `git mv`) | nome do módulo |
| `.env.example` e `compose.yaml` | nome do banco: em `DATABASE_URL` e em `POSTGRES_DB` (opcional; troque nos dois ou em nenhum) | nome do módulo |
| `LICENSE` | titular e ano, ou o arquivo inteiro | seu nome e o ano atual; em projeto privado, de cliente ou de empregador, apague o arquivo ou troque pela licença adequada |

O nome da pasta em `src/` não é estético: o build (`uv_build`) procura o módulo exatamente em `src/<nome do pacote com - trocado por _>/` e o `uv sync` falha se não o encontrar.

Não substitua o `<projeto>` dentro de `.agents/skills/`: ali é um marcador genérico.

## 3. Finalize

```bash
uv sync                      # cria o .venv e atualiza o uv.lock com o nome novo
uv tool install pre-commit && pre-commit install   # lint e segredos já no commit de inicialização
git rm TEMPLATE.md
git add -A && git commit -m "Inicializa o projeto a partir do template"
```

O `uv.lock` vem versionado do template, com as versões testadas. O `uv sync` acima só troca o nome do projeto nele; para trazer as ferramentas às versões mais novas, rode `uv lock --upgrade` antes do commit.
