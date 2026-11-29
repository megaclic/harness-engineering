# Onda 3 — Ambiente Reproduzível — Design

**Spec**: `.specs/features/onda-3-foundation/spec.md`
**Status**: Approved

## Arquitetura

O projeto usará o fluxo nativo de projetos do `uv`. O `pyproject.toml` limita o runtime a Python 3.11, `.python-version` seleciona essa linha e `uv.lock` fixa a resolução completa. Preparação, teste e diagnóstico usam o mesmo lock.

```text
uv sync --locked
        │
        ├── .python-version + pyproject.toml + uv.lock
        │
        ├── uv run --locked python -B -m unittest discover -s tests/offline
        └── uv run --locked python tools/environment.py

GitHub development.yml
        ├── Windows hosted ─┐
        └── Linux hosted ───┴── mesmos comandos e mesmo lock

runner-qualification.yml ─────── T8/T9 permanecem separados
```

## Abordagens avaliadas

| Abordagem | Resultado | Decisão |
| --- | --- | --- |
| Comandos nativos do `uv` e diagnóstico Python pequeno | Um fluxo portátil, com pouca lógica própria | **Escolhida** |
| Wrappers PowerShell e shell | Comandos curtos, mas lógica duplicada por sistema | Rejeitada |
| Migrar T8/T9 para o novo workflow | Menos workflows, mas mistura regressão de desenvolvimento com qualificação encerrada | Rejeitada |

## Reuso

| Componente existente | Uso |
| --- | --- |
| `pyproject.toml` | Preservar metadados, dependências e entry point; restringir o runtime |
| `tests/offline/` | Manter `unittest`, descoberta e estilo dos 80 testes existentes |
| `harness/control/github_qualification.py` | Corrigir a espera pelo PID no sensor já qualificado |
| `tests/offline/test_github_qualification.py` | Provar arquivo ausente, vazio, parcial, válido e timeout seguro |
| `.github/workflows/runner-qualification.yml` | Referência de permissões mínimas, ações fixadas e runners hospedados |

## Componentes

### Contrato do ambiente

- **Local**: `pyproject.toml`, `.python-version`, `uv.lock`
- **Responsabilidade**: selecionar Python 3.11 e fixar dependências diretas, transitivas e de build.
- **Interface**: `uv sync --locked` prepara; `uv lock --check` valida.
- **Regra**: o lock não pode ser atualizado implicitamente por gates.

### Diagnóstico

- **Local**: `tools/environment.py`
- **Responsabilidade**: relatar versão resolvida, estado do lock e comando de teste.
- **Interface**: `uv run --locked python tools/environment.py`.
- **Saída**: JSON curto, sem ambiente, tokens, caminhos de cache ou outros valores sensíveis.
- **Falha**: código não zero e campo `error` para runtime ou lock divergente.

### Leitura segura do PID

- **Local**: `harness/control/github_qualification.py`
- **Responsabilidade**: esperar conteúdo ASCII decimal completo dentro de um prazo monotônico.
- **Interface interna**: função pequena que retorna o PID válido ou lança `QualificationError` por encerramento precoce ou timeout.
- **Limpeza**: `exercise_termination` sempre encerra a árvore criada antes de propagar a falha.
- **Estabilidade**: o modo de estresse executa encerramento e recuperação 20 vezes no Windows hospedado.

### CI de desenvolvimento

- **Local**: `.github/workflows/development.yml`
- **Responsabilidade**: preparar e testar em `windows-2025` e `ubuntu-24.04` com o mesmo lock e comando.
- **Limites**: `contents: read`, checkout sem credenciais, ações fixadas por commit, sem segredos, upload, publicação ou aprovação.
- **Separação**: não altera nem incorpora a qualificação T8/T9.

### Guia rápido

- **Local**: `README.md`
- **Responsabilidade**: concentrar preparação, teste, diagnóstico e correção de falhas em uma página.

## Tratamento de erros

| Cenário | Tratamento | Evidência |
| --- | --- | --- |
| Lock ausente ou desatualizado | `uv lock --check` e comandos `--locked` falham antes da suíte | Código não zero e mensagem do `uv` |
| Python fora de 3.11 | O contrato do projeto e o diagnóstico rejeitam | Versão esperada e observada |
| Dependência indisponível | `uv sync --locked` falha sem iniciar testes | Etapa de preparação identificada |
| PID vazio ou parcial | Continuar esperando dentro do prazo | Testes com estados isolados |
| PID não concluído | Encerrar a árvore e lançar timeout explícito | Teste de timeout e limpeza |
| Regressão em qualquer plataforma | Job falha fechado | Resultado do mesmo comando offline |

## Riscos e mitigações

| Risco | Local | Impacto | Mitigação |
| --- | --- | --- | --- |
| `requires-python = ">=3.11"` aceita runtimes não qualificados | `pyproject.toml:10` | Resultado varia por runtime | Restringir a `==3.11.*` e adicionar `.python-version` |
| O sensor converte o arquivo assim que ele existe | `harness/control/github_qualification.py:189` | `ValueError` intermitente no Windows | Validar conteúdo completo e esperar até o prazo |
| O workflow de qualificação instala sem lock | `.github/workflows/runner-qualification.yml:30` | T8/T9 não são o gate de desenvolvimento equivalente | Criar workflow de desenvolvimento separado; não requalificar T8/T9 nesta onda |
| Não há teste do estado vazio/parcial do PID | `tests/offline/test_github_qualification.py:111` | A corrida pode voltar | Cobrir cada estado isoladamente e repetir 20 vezes no Windows |
| Não há linter ou formatter configurado | `pyproject.toml` | O gate não cobre estilo automaticamente | Não inventar ferramenta nesta onda; usar compilação/importação e suíte completa |

## Decisões técnicas

| Decisão | Escolha | Razão |
| --- | --- | --- |
| Interface principal | Comandos nativos do `uv` | São portáveis e já implementam lock e ambiente |
| Linha do runtime | `==3.11.*` | Impede uso acidental de 3.12+ sem fixar uma revisão de patch eterna |
| CI | Workflow de desenvolvimento separado | Preserva a fronteira aprovada de T8/T9 |
| Diagnóstico | Script Python com JSON | Testável, curto e independente do shell |
| Prazo do PID | Relógio monotônico e polling limitado | Evita temporização acidental e espera infinita |

Nenhuma nova decisão de alcance geral é necessária. As decisões AD-001 a AD-005 permanecem ativas.
