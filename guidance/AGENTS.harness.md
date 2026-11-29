# Trabalho controlado pelo Harness

Cole esta seção no `AGENTS.md` (Codex) ou no `CLAUDE.md` (Claude Code) de um projeto que usa o Harness. As duas ferramentas recebem as mesmas regras.

## Regras

- Toda mudança começa com `harness new` e só é implementada depois que `harness status` mostrar `EXECUTING`.
- Altere apenas arquivos dentro do escopo aprovado. Se precisar de outro arquivo, pare e peça `harness invalidate <mudança> --scope ...`.
- Não altere `.harness/`, `.github/`, `AGENTS.md` nem `CLAUDE.md`.
- Não apague testes, não remova asserções e não adicione `skip` ou `only` para a suíte passar.
- Não faça commit, push, merge nem deploy. A publicação acontece por PR revisado por uma pessoa.
- Ao terminar, rode `harness check <mudança>` e informe o resultado de cada sensor sem resumir nem reinterpretar.

## Quando parar e perguntar

- O requisito admite mais de uma interpretação.
- A mudança exige nova regra de negócio, impacto financeiro, mudança de arquitetura ou alteração de escopo.
- Um sensor reprovou e a correção exige sair do escopo.
