# LESSONS - auto-maintained by scripts/lessons.py

> Machine-owned. Do NOT hand-edit. Changes are overwritten on the next `lessons.py` write.
> Canonical state lives in `.specs/lessons.json`. Edit lessons only via the script.
> promote_threshold=2 distinct features · window_days=45 · quarantine_threshold=2

## Confirmed (load these at Specify/Design)

Corroborated across multiple features. Safe to apply as guidance.

### L-002 - Teste cada condição de identidade e de encadeamento com uma alteração isolada por caso.
- signal: `surviving_mutant` · recurrence: 2 feature(s) · scope: `control` · harmful: 0
- features: onda-2-lote-1, onda-2-lote-2
- evidence: M4, M6, M7, M8 e M11 em validation.md (control) (+1 more)
- last seen: 2026-11-27T19:56:06Z

## Candidates (under observation - do NOT load as guidance yet)

Seen once or not yet corroborated. Tracked, not trusted.

### L-001 - Verifique todos os tipos e referências do pacote local de schemas na abertura.
- signal: `ac_gap` · recurrence: 1 feature(s) · scope: `contracts` · harmful: 0
- features: onda-2-lote-1
- evidence: CORE-01, M12 e M13 em validation.md (contracts)
- last seen: 2026-11-27T18:31:36Z

### L-003 - Use regras distintas por fase para detectar erros no mapeamento dos pontos de controle.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `risk` · harmful: 0
- features: onda-2-t4
- evidence: harness/control/risk.py:9, relatório de validação de T4 (risk)
- last seen: 2026-11-27T18:45:12Z

### L-004 - Congele as entradas mutáveis antes de exibir uma confirmação ou capturar o estado anterior.
- signal: `ac_gap` · recurrence: 1 feature(s) · scope: `control` · harmful: 0
- features: onda-2-lote-2
- evidence: validation.md A7 e E6 (control)
- last seen: 2026-11-27T19:56:05Z

## Quarantined (failed when applied - ignore)

A confirmed lesson that recurred alongside failure. Kept for the maintainer to review.

_none_
