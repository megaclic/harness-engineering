# Onda 3 — Ambiente Reproduzível

## Problem Statement

O projeto declara dependências, mas ainda depende do Python encontrado no computador. Isso permitiu executar a suíte com Python 3.14 sem dependências e produziu resultados diferentes do runtime qualificado.

## Goals

- [ ] Preparar e testar o projeto com um único fluxo administrado por `uv`.
- [ ] Fixar Python 3.11 e todas as dependências usadas nos testes.
- [ ] Executar a suíte offline de forma equivalente em Windows e Linux.
- [ ] Eliminar a corrida de inicialização observada no sensor de encerramento no Windows.

## Out of Scope

| Feature | Reason |
| --- | --- |
| Alterar comportamento funcional do Control | Esta onda trata somente do ambiente de desenvolvimento. |
| Qualificar Python posterior ao 3.11 | Exige uma onda própria de compatibilidade. |
| Publicar pacote ou release | Pertence à Onda 7. |
| Alterar T8/T9 ou usar virtualização local | A qualificação hospedada já está encerrada. |

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --- | --- | --- | --- |
| Runtime qualificado | Python 3.11 | É o runtime usado pela qualificação aprovada e passa 80 testes. | yes |
| Gerenciador | `uv` | Administra Python, ambiente e lock sem instalação global manual. | yes |
| Falha de dependência externa | Falhar antes dos testes com erro do `uv` | Não há execução parcial segura sem ambiente completo. | yes |
| Repetição da preparação | Operação idempotente a partir do lock | Permite retomada e automação previsíveis. | yes |
| Autenticação e rate limit | N/A | A suíte offline não chama APIs autenticadas. | yes |
| Concorrência e ordenação | N/A | A preparação desta onda é um processo local único. | yes |
| Ciclo de vida do cache | Delegado ao `uv` | O cache não é estado de domínio do harness. | yes |
| Observabilidade | Código de saída e mensagem explícita | É suficiente para CLI e CI nesta onda. | yes |
| Estado funcional | N/A | A onda não altera transições do produto. | yes |

**Open questions:** none - all resolved or logged above.

## User Stories

### P1: Preparar ambiente reproduzível

**User Story**: As a developer or coding agent, I want one project command to prepare the qualified environment so that local Python installations do not change the result.

**Why P1**: Todos os gates locais dependem de um ambiente confiável.

**Acceptance Criteria**:

1. WHEN the preparation command runs on a supported clean machine THEN the system SHALL obtain Python 3.11 and install the exact locked dependencies.
2. WHEN the preparation command runs again without project changes THEN the system SHALL preserve the resolved runtime and dependency versions.
3. IF Python 3.11 or a locked dependency cannot be obtained THEN the system SHALL exit nonzero before running tests and identify the failed preparation step.
4. The project SHALL NOT require a globally configured Python executable or manual `PYTHONPATH`.

**Independent Test**: Preparar duas vezes um ambiente isolado e comparar runtime, dependências e códigos de saída.

### P1: Executar gates equivalentes

**User Story**: As a maintainer, I want local and hosted development gates to use the same locked command so that evidence is comparable.

**Why P1**: Um gate diferente pode ocultar regressões ou criar falsos resultados.

**Acceptance Criteria**:

1. WHEN the offline test command runs through the managed environment THEN the system SHALL execute at least the existing 80 tests with zero failures and zero skips.
2. WHEN the development CI runs on Windows and Linux THEN the system SHALL prepare from the same lock and execute the same offline test command.
3. IF any test, environment preparation, or lock consistency check fails THEN the CI SHALL fail closed.
4. The development CI SHALL use read-only repository permissions, persist no checkout credentials, reference no repository secrets, and perform no publication or approval action.
5. WHEN termination and recovery sensors run 20 consecutive times on Windows THEN the system SHALL complete all 20 runs without reading an empty or partial PID.
6. IF the child PID is not complete within the bounded startup interval THEN the system SHALL terminate the created process tree and fail with an explicit timeout error.

**Independent Test**: Executar o workflow nas duas imagens hospedadas e comparar comando, lock e resultado.

### P2: Diagnosticar o ambiente

**User Story**: As a user, I want a short diagnostic command and guide so that environment failures can be resolved without reading implementation files.

**Why P2**: Diagnóstico reduz suporte manual e torna o projeto auditável.

**Acceptance Criteria**:

1. WHEN the diagnostic command runs THEN the system SHALL report the resolved Python version, lock state and test command without exposing secrets.
2. IF the runtime or lock differs from the qualified state THEN the system SHALL identify the mismatch and exit nonzero.
3. The quick-start documentation SHALL state the preparation, test and diagnostic commands in one page.

**Independent Test**: Executar o diagnóstico em estado válido e com uma divergência isolada por caso.

## Edge Cases

- IF the lock is missing or stale THEN the system SHALL fail before the offline suite.
- IF the resolved Python version is not 3.11 THEN the system SHALL fail before the offline suite.
- IF one identity or lock binding differs while all other fields remain valid THEN the system SHALL reject that case independently.
- IF the child PID file exists but is empty or partial THEN the system SHALL keep waiting within the bounded interval instead of parsing it.

## Requirement Traceability

| Requirement ID | Story | Phase | Status |
| --- | --- | --- | --- |
| ENV-01 | P1: Preparar ambiente | Tasks · T1, T2 | In Progress: T1 complete |
| ENV-02 | P1: Repetir preparação | Tasks · T1, T2 | In Progress: T1 complete |
| ENV-03 | P1: Falhar na preparação | Tasks · T2 | Pending |
| ENV-04 | P1: Sem Python global | Tasks · T1 | Complete |
| ENV-05 | P1: Suíte offline | Tasks · T5 | Pending |
| ENV-06 | P1: CI equivalente | Tasks · T5 | Pending |
| ENV-07 | P1: CI fail-closed | Tasks · T5 | Pending |
| ENV-08 | P1: Limites do workflow | Tasks · T5 | Pending |
| ENV-09 | P2: Diagnóstico | Tasks · T3 | Pending |
| ENV-10 | P2: Divergência | Tasks · T3 | Pending |
| ENV-11 | P2: Guia curto | Tasks · T6 | Pending |
| ENV-12 | Edge cases isolados | Tasks · T2, T3 | Pending |
| ENV-13 | P1: Sensor estável | Tasks · T4, T5 | Pending |
| ENV-14 | P1: Timeout seguro | Tasks · T4 | Pending |

**Coverage:** 14 total, 14 mapped to tasks, 14 pending implementation.

## Success Criteria

- [ ] Um ambiente isolado executa a suíte sem Python global nem `PYTHONPATH` manual.
- [ ] Windows e Linux passam pelo mesmo lock e comando.
- [ ] Cada divergência de versão, lock e vínculo é rejeitada por um teste isolado.
- [ ] Encerramento e recuperação passam 20 vezes consecutivas no Windows sem corrida de PID.
