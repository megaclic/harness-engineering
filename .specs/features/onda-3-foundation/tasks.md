# Onda 3 — Ambiente Reproduzível — Tarefas

## Protocolo de execução obrigatório

Executar estas tarefas com o processo `tlc-spec-driven`. Cada tarefa inclui testes, gate, atualização de rastreabilidade e um commit Conventional Commit atômico. Não fazer push, PR, merge ou publicação.

**Design**: `.specs/features/onda-3-foundation/design.md`
**Status**: Done

## Test Coverage Matrix

> Gerada a partir de `AGENTS.md`, `pyproject.toml`, `.github/workflows/runner-qualification.yml`, cinco amostras de `tests/offline/` e da especificação. Não há meta de cobertura nem linter configurado; aplicam-se os critérios e edge cases da especificação.

| Camada | Tipo exigido | Expectativa | Local | Comando |
| --- | --- | --- | --- | --- |
| Runtime, lock e configuração | integração | Preparação repetida, lock válido, Python 3.11 e falhas antes dos testes | `tests/offline/test_environment.py` | `uv run --locked python -B -m unittest tests.offline.test_environment` |
| Diagnóstico de ambiente | integração | Estado válido e cada divergência de runtime/lock isolada | `tests/offline/test_environment.py` | `uv run --locked python -B -m unittest tests.offline.test_environment` |
| Sensor de processo | integração | Arquivo ausente, vazio, parcial e válido; encerramento precoce; timeout com limpeza; 20 ciclos no Windows | `tests/offline/test_github_qualification.py` | `uv run --locked python -B -m unittest tests.offline.test_github_qualification` |
| Política do CI | unitário | Windows e Linux, comandos idênticos, lock obrigatório e cada limite de segurança rejeitado isoladamente | `tests/offline/test_environment.py` | `uv run --locked python -B -m unittest tests.offline.test_environment` |
| Documentação | revisão documental | Comandos, limites e links conferidos contra design e workflow | `README.md` | Gate de build |

## Gate Check Commands

| Nível | Quando | Comando |
| --- | --- | --- |
| Bootstrap | Antes de existir `uv.lock` | `uv run --python 3.11 --no-project python -B -m unittest tests.offline.test_environment` |
| Ambiente | Runtime ou lock | `uv lock --check && uv sync --locked && uv run --locked python -B -m unittest tests.offline.test_environment` |
| Rápido | Alteração no diagnóstico ou sensor | `uv run --locked python -B -m unittest tests.offline.test_environment tests.offline.test_github_qualification` |
| Completo | Alteração de integração ou workflow | `uv run --locked python -B -m unittest discover -s tests/offline` |
| Build | Fim de fase ou configuração | `uv lock --check && uv sync --locked && uv run --locked python -B -m unittest discover -s tests/offline` |

O projeto não configura linter, formatter ou type checker. Nenhuma ferramenta nova será adicionada apenas para preencher esse gate.

## Execution Plan

As fases e tarefas são sequenciais.

### Phase 1: Contrato reproduzível

```text
T1 -> T2
```

### Phase 2: Diagnóstico e estabilidade

```text
T3 -> T4
```

### Phase 3: Integração e guia

```text
T5 -> T6 -> T7
```

## Task Breakdown

### Phase 1: Contrato reproduzível

### T1: Fixar a linha do runtime

**Status**: Complete

**What**: Definir Python 3.11 como único runtime aceito e selecionado pelo projeto.
**Where**: `pyproject.toml`
**Depends on**: None
**Reuses**: Metadados e dependências atuais do projeto.
**Requirement**: ENV-01, ENV-02, ENV-04

**Tools**: edição local e `uv`.

**Done when**:

- [ ] `requires-python` aceita somente `3.11.*`.
- [ ] `.python-version` seleciona `3.11` sem exigir Python global.
- [ ] `tests/offline/test_environment.py` prova seleção de 3.11 e rejeição de runtime divergente.
- [ ] O gate de build passa com 80 ou mais testes, zero falhas e zero skips.

**Tests**: integração
**Gate**: bootstrap
**Commit**: `build(env): pin qualified Python 3.11 runtime`

### T2: Travar a resolução completa

**Status**: Complete

**What**: Gerar e versionar o lock universal do projeto a partir do contrato aprovado.
**Where**: `uv.lock`
**Depends on**: T1
**Reuses**: Dependências fixadas em `pyproject.toml`.
**Requirement**: ENV-01, ENV-02, ENV-03, ENV-12

**Tools**: `uv lock` e edição local.

**Done when**:

- [ ] O lock inclui dependências diretas, transitivas e de build.
- [ ] `uv lock --check` aceita o estado versionado.
- [ ] Duas preparações consecutivas preservam runtime e versões resolvidas.
- [ ] Lock ausente ou desatualizado falha antes da suíte em teste isolado.
- [ ] `tests/offline/test_environment.py` cobre repetição, ausência e desatualização do lock nesta tarefa.
- [ ] O gate de build passa com 80 ou mais testes, zero falhas e zero skips.

**Tests**: integração
**Gate**: environment
**Commit**: `build(env): lock reproducible dependencies with uv`

### Phase 2: Diagnóstico e estabilidade

### T3: Adicionar diagnóstico do ambiente

**Status**: Complete

**What**: Criar o diagnóstico JSON e seus testes de estado válido e divergências isoladas.
**Where**: `tools/environment.py`
**Depends on**: T2
**Reuses**: `uv lock --check`, `sys.version_info` e padrão de subprocessos dos testes offline.
**Requirement**: ENV-09, ENV-10, ENV-12

**Tools**: edição local e `uv`.

**Done when**:

- [ ] A saída informa versão Python, estado do lock e comando de teste sem expor ambiente ou segredos.
- [ ] Runtime divergente e lock ausente/desatualizado falham separadamente com mensagem explícita.
- [ ] `tests/offline/test_environment.py` cobre todos os resultados definidos.
- [ ] O gate rápido passa com a contagem esperada sem remover ou pular testes.

**Tests**: integração
**Gate**: environment
**Commit**: `feat(env): add reproducibility diagnostic`

### T4: Tornar a leitura de PID determinística

**Status**: Complete

**What**: Esperar um PID ASCII completo com prazo limitado, limpeza da árvore e modo de repetição do sensor.
**Where**: `harness/control/github_qualification.py`
**Depends on**: T3
**Reuses**: `QualificationError`, `_process_alive`, `exercise_termination` e testes existentes.
**Requirement**: ENV-13, ENV-14

**Tools**: edição local e `uv`.

**Done when**:

- [ ] Arquivos ausente, vazio e parcial continuam em espera dentro do prazo.
- [ ] Conteúdo decimal completo é aceito sem atraso adicional.
- [ ] Encerramento precoce e timeout geram erros distintos e explícitos.
- [ ] A árvore criada é encerrada também no caminho de timeout.
- [ ] O comando de estresse executa encerramento e recuperação pelo número solicitado.
- [ ] `tests/offline/test_github_qualification.py` cobre cada condição isoladamente.
- [ ] O gate rápido passa com a contagem esperada sem remover ou pular testes.

**Tests**: integração
**Gate**: quick
**Commit**: `fix(qualification): wait for complete child pid`

### Phase 3: Integração e guia

### T5: Adicionar CI de desenvolvimento equivalente

**Status**: Complete

**What**: Executar o mesmo lock e comando offline em runners hospedados Windows e Linux, incluindo 20 ciclos do sensor no Windows.
**Where**: `.github/workflows/development.yml`
**Depends on**: T2, T4
**Reuses**: Imagens, permissões mínimas e checkout fixado do workflow de qualificação.
**Requirement**: ENV-05, ENV-06, ENV-07, ENV-08, ENV-13

**Tools**: edição local e `uv`.

**Done when**:

- [ ] Windows 2025 e Ubuntu 24.04 usam a mesma versão fixa do `uv`, o mesmo lock e o mesmo comando offline.
- [ ] O workflow executa `uv lock --check` e falha fechado em preparação, lock ou testes.
- [ ] O job Windows executa 20 ciclos consecutivos de encerramento e recuperação.
- [ ] Permissões são somente leitura; checkout não persiste credenciais; não há segredos, upload, publicação ou aprovação.
- [ ] O workflow T8/T9 continua separado e sem mudanças de escopo.
- [ ] Testes de política rejeitam cada violação isoladamente.
- [ ] O gate completo passa com 80 ou mais testes, zero falhas e zero skips.

**Tests**: unitário
**Gate**: environment
**Commit**: `ci(dev): run locked offline gate on hosted runners`

### T6: Publicar o início rápido do ambiente

**Status**: Complete

**What**: Documentar preparação, teste, diagnóstico e solução das falhas previstas em uma página.
**Where**: `README.md`
**Depends on**: T5
**Reuses**: Seção de preparação existente e comandos aprovados nas tarefas anteriores.
**Requirement**: ENV-11

**Tools**: edição local.

**Done when**:

- [ ] A página mostra os três comandos canônicos e não pede Python global nem `PYTHONPATH`.
- [ ] A solução de falhas cobre obtenção do runtime/dependências, lock divergente e diagnóstico não zero.
- [ ] Links deixam explícita a separação entre CI de desenvolvimento e qualificação T8/T9.
- [ ] O gate de build passa com 80 ou mais testes, zero falhas e zero skips.

**Tests**: revisão documental
**Gate**: build
**Commit**: `docs(env): add uv quick start and troubleshooting`

### T7: Fechar a política de ordenação do CI

**Status**: Complete
**What**: Provar que preparação precede testes e que nenhuma etapa pode ignorar falhas.
**Where**: `tools/environment.py`
**Depends on**: T6
**Reuses**: Validador e testes de política criados em T5.
**Requirement**: ENV-03, ENV-07

**Tools**: edição local e `uv`.

**Done when**:

- [ ] O validador exige lock check, sync e testes nessa ordem.
- [ ] `continue-on-error` é rejeitado em qualquer etapa.
- [ ] As duas violações são testadas isoladamente.
- [ ] O gate de ambiente passa sem falhas ou skips.

**Tests**: unitário
**Gate**: environment
**Commit**: `test(ci): enforce fail-closed step ordering`

## Phase Execution Map

```text
Phase 1: T1 -> T2
Phase 2: T3 -> T4
Phase 3: T5 -> T6 -> T7
```

Dependências entre fases: T3 depende de T2; T5 depende de T2 e T4. A execução permanece estritamente sequencial no agente principal.

## Task Granularity Check

| Tarefa | Unidade | Estado |
| --- | --- | --- |
| T1 | Contrato do runtime | ✅ Coesa |
| T2 | Lock universal | ✅ Atômica |
| T3 | Componente de diagnóstico com testes co-localizados | ✅ Coesa |
| T4 | Leitor de PID e sensor com testes co-localizados | ✅ Coesa |
| T5 | Workflow de desenvolvimento com teste de política | ✅ Coesa |
| T6 | Página de início rápido | ✅ Atômica |
| T7 | Ordenação fail-closed do workflow | ✅ Coesa |

## Diagram-Definition Cross-Check

| Tarefa | Depends on | Diagrama | Estado |
| --- | --- | --- | --- |
| T1 | None | início | ✅ |
| T2 | T1 | T1 → T2 | ✅ |
| T3 | T2 | dependência entre fases | ✅ |
| T4 | T3 | T3 → T4 | ✅ |
| T5 | T2, T4 | dependências entre fases | ✅ |
| T6 | T5 | T5 → T6 | ✅ |
| T7 | T6 | T6 → T7 | ✅ |

## Test Co-location Validation

| Tarefa | Camada | Matriz exige | Tarefa declara | Estado |
| --- | --- | --- | --- | --- |
| T1 | Runtime/configuração | integração | integração | ✅ |
| T2 | Lock/configuração | integração | integração | ✅ |
| T3 | Diagnóstico | integração | integração | ✅ |
| T4 | Sensor de processo | integração | integração | ✅ |
| T5 | Política do CI | unitário | unitário | ✅ |
| T6 | Documentação | revisão documental | revisão documental | ✅ |
| T7 | Política do CI | unitário | unitário | ✅ |

## Rastreabilidade planejada

| Requisito | Tarefas |
| --- | --- |
| ENV-01 | T1, T2 |
| ENV-02 | T1, T2 |
| ENV-03 | T2, T7 |
| ENV-04 | T1 |
| ENV-05 | T5 |
| ENV-06 | T5 |
| ENV-07 | T5, T7 |
| ENV-08 | T5 |
| ENV-09 | T3 |
| ENV-10 | T3 |
| ENV-11 | T6 |
| ENV-12 | T2, T3 |
| ENV-13 | T4, T5 |
| ENV-14 | T4 |

## Ferramentas de execução

Usar somente edição local, Git e `uv`. Não há MCP obrigatório. Não usar subagentes, virtualização local, runners próprios ou publicação remota.
