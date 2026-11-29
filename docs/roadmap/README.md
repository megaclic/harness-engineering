# Roadmap do Harness Engineering

Realinhado à análise inicial em 2026-11-28 ([AD-007](../../.specs/STATE.md)). O roadmap anterior das Ondas 4 a 8 está no histórico do Git.

| Etapa | Resultado executável | Estado |
| --- | --- | --- |
| Onda 3 | Ambiente reproduzível com `uv` | concluída |
| v0.1 | `harness` conduz uma mudança: requisito, plano, risco, aprovações, execução do agente, sensores P0 e ledger | em andamento |
| Piloto | 3 a 5 demandas reais no Atlyvo, medindo tokens, tempo de intervenção humana e alterações fora de escopo | próxima |
| Confiança no GitHub | Sensores no Actions, branch protection, CODEOWNERS dos sensores | após o piloto, ou antes se o piloto exigir |
| Orientação e adaptadores | Grilling, instruções comuns para Codex e Claude Code, testes comportamentais | conforme o piloto |

## Regra de avanço

Cada etapa termina com algo executável em um projeto real ([AD-010](../../.specs/STATE.md)). Durante o bootstrap, o Harness é desenvolvido no nível Standard ([AD-006](../../.specs/STATE.md)): uma página de spec, fatias verticais, testes e revisão.
