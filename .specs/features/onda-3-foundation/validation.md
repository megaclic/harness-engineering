# Onda 3 — Ambiente Reproduzível — Validação

**Date**: 2026-11-28
**Spec**: `.specs/features/onda-3-foundation/spec.md`
**Diff range**: `c3b6ee0..4101d58`
**Verifier**: releitura independente no agente principal; o modo econômico aprovado proíbe subagentes

## Veredito

**PASS**. Os 14 requisitos têm evidência, 96 testes passaram sem falhas ou skips e 4/4 mutações foram detectadas.

## Task Completion

| Task | Status | Notes |
| --- | --- | --- |
| T1 | ✅ Done | Runtime 3.11 fixado |
| T2 | ✅ Done | Lock universal versionado |
| T3 | ✅ Done | Diagnóstico determinístico |
| T4 | ✅ Done | PID atômico, timeout e 20 ciclos |
| T5 | ✅ Done | CI hospedado Windows/Linux |
| T6 | ✅ Done | Guia rápido e falhas |
| T7 | ✅ Done | Ordenação fail-closed reforçada durante validação |

## Spec-Anchored Acceptance Criteria

| Requirement | Spec-defined outcome | Evidence | Result |
| --- | --- | --- | --- |
| ENV-01 | Preparar Python 3.11 e dependências fixas | `tests/offline/test_environment.py:56` — `self.assertEqual(sync.returncode, 0, sync.stderr)`; `:67` — `self.assertTrue(versions[0].startswith("3.11."), versions[0])` | ✅ PASS |
| ENV-02 | Repetição preserva runtime e lock | `tests/offline/test_environment.py:65` — `self.assertEqual(after, before)`; `:66` — `self.assertEqual(versions[0], versions[1])` | ✅ PASS |
| ENV-03 | Preparação falha antes dos testes e identifica a etapa | `tests/offline/test_environment.py:75` — `self.assertNotEqual(result.returncode, 0)`; `:157` — `self.assertTrue(policy["preparationBeforeTests"])`; `:158` — `self.assertTrue(policy["failClosed"])` | ✅ PASS |
| ENV-04 | Nenhum Python global ou `PYTHONPATH` manual | `tests/offline/test_environment.py:31` — `self.assertEqual(project["project"]["requires-python"], "==3.11.*")`; `:35` — `self.assertEqual(selected, "3.11")` | ✅ PASS |
| ENV-05 | Suíte offline executa 80+ testes sem falha ou skip | gate final: `96 tests`, `OK`; comando fixado em `tests/offline/test_environment.py:152` | ✅ PASS |
| ENV-06 | Windows e Linux usam mesmo lock e comando | `tests/offline/test_environment.py:149` — imagens exatas; `:152` — comando exato | ✅ PASS |
| ENV-07 | CI falha fechado em lock, ambiente ou testes | `tests/offline/test_environment.py:157` e `:158`; violações isoladas rejeitadas em `:188` | ✅ PASS |
| ENV-08 | CI somente leitura, sem credenciais, segredos ou publicação | `tests/offline/test_environment.py:150` e `:159`–`:161` | ✅ PASS |
| ENV-09 | Diagnóstico relata versão, lock e comando | `tests/offline/test_environment.py:98`–`:102` | ✅ PASS |
| ENV-10 | Divergência é identificada e retorna não zero | `tests/offline/test_environment.py:108`–`:116`; `:138`–`:139` | ✅ PASS |
| ENV-11 | Guia curto contém preparação, teste e diagnóstico | `README.md:10`, `README.md:16`, `README.md:22` | ✅ PASS |
| ENV-12 | Cada divergência é rejeitada isoladamente | `tests/offline/test_environment.py:70`–`:88`, `:106`–`:139`, `:163`–`:188` | ✅ PASS |
| ENV-13 | Encerramento e recuperação completam 20 ciclos no Windows | `tests/offline/test_github_qualification.py:89`–`:91`; sensor real retornou `{"status":"pass","iterations":20,"completed":20}` | ✅ PASS |
| ENV-14 | PID incompleto espera; timeout limpa árvore e falha explicitamente | `tests/offline/test_github_qualification.py:41`–`:43`, `:52`–`:56`, `:75`–`:80` | ✅ PASS |

**Status**: ✅ 14/14 requisitos cobertos; nenhum gap de precisão.

## Edge Cases

- [x] Lock ausente ou desatualizado falha antes da suíte.
- [x] Runtime fora de Python 3.11 falha antes da suíte.
- [x] Divergências de runtime, lock e política são isoladas por caso.
- [x] PID ausente, vazio ou parcial continua esperando dentro do prazo.

## Gate Check

- **Command**: `uv lock --check && uv sync --locked && uv run --locked python -B -m unittest discover -s tests/offline`
- **Result**: 96 passed, 0 failed, 0 skipped, 37.657s
- **Test count before feature**: 80
- **Test count after feature**: 96
- **Delta**: +16

## Discrimination Sensor

As mutações rodaram em worktrees temporárias. A árvore real permaneceu limpa antes e depois.

| Mutation | Location | Fault | Result |
| --- | --- | --- | --- |
| M1 | `tools/environment.py:83` | Inverteu a aceitação de Python 3.11 | ✅ Killed |
| M2 | `harness/control/github_qualification.py:180` | Aceitou PID decimal sem terminador | ✅ Killed |
| M3 | `.github/workflows/development.yml:44` | Removeu `--locked` do teste | ✅ Killed |
| M4 | `.github/workflows/development.yml:43` | Adicionou `continue-on-error: true` | ✅ Killed |

**Sensor depth**: lightweight, quatro mutações nos maiores riscos.
**Result**: 4/4 killed — PASS.

## Code Quality

| Principle | Status |
| --- | --- |
| Mudanças mínimas e sem escopo extra | ✅ |
| Sem abstrações desnecessárias | ✅ |
| Arquivos limitados à Onda 3 | ✅ |
| Padrões `unittest` e CLI existentes preservados | ✅ |
| Resultados das asserções correspondem à especificação | ✅ |
| Cada teste novo mapeia a requisito, edge case ou critério de tarefa | ✅ |
| Diretrizes seguidas: `AGENTS.md`, `pyproject.toml`, workflows existentes | ✅ |

## Validation Correction

A primeira releitura verificava presença de comandos, mas não provava a ordem fail-closed. T7 adicionou a exigência `lock check → sync → testes`, rejeitou `continue-on-error` e passou novamente pelo gate e pelo sensor M4.

## Summary

**Overall**: ✅ Ready

**Spec-anchored check**: 14/14 requisitos com resultado correspondente.
**Sensor**: 4/4 mutações detectadas.
**Gate**: 96 testes passaram.
**Remote state**: nenhum push, PR, merge ou publicação executado.
