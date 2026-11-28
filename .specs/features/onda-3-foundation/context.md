# Onda 3 — Contexto

**Gathered:** 2026-11-28
**Spec:** `.specs/features/onda-3-foundation/spec.md`
**Status:** Ready for approval

## Limite

Esta onda torna o ambiente reproduzível. Ela não altera os contratos ou o comportamento funcional do harness.

## Decisões

- `uv` administra o runtime e as dependências.
- Python 3.11 é a única versão qualificada nesta onda.
- O usuário não precisa instalar ou manter Python globalmente.
- A suíte offline roda localmente; T8/T9 continuam somente nos runners hospedados.
- CI de desenvolvimento e qualificação T8/T9 permanecem workflows separados.
- Nenhum workflow publica, aprova ou recebe segredos.
- A corrida observada na leitura do arquivo de PID no Windows será corrigida nesta onda.

## Discrição técnica

Nomes exatos dos comandos auxiliares e organização interna do workflow podem seguir os padrões mais simples do repositório, desde que os critérios da especificação sejam preservados.

## Adiado

- Suporte qualificado a versões posteriores do Python.
- Empacotamento para distribuição, reservado à Onda 7.
- Compatibilidade funcional com Python 3.14 além de impedir seu uso acidental.
