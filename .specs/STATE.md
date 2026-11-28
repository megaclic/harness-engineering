# STATE

## Decisions

### AD-001
- **Decision**: O harness usa Python, JSON e JSON Schema, organizado nas camadas Agent, Guidance, Control e Project.
- **Reason**: A separação mantém contratos portáveis e controles auditáveis sem acoplar o núcleo a um agente específico.
- **Trade-off**: A arquitetura exige contratos explícitos entre as quatro camadas.
- **Scope**: Todo o repositório.
- **Date**: 2026-11-28
- **Status**: active

### AD-002
- **Decision**: O produto preserva os níveis Fast, Standard e Critical, com controles determinísticos e Claude Code e Codex intercambiáveis.
- **Reason**: Os níveis graduam o rigor sem transformar um fornecedor de agente em dependência arquitetural.
- **Trade-off**: Cada integração deve respeitar os mesmos contratos e evidências.
- **Scope**: Fluxos de execução, políticas e integrações de agentes.
- **Date**: 2026-11-28
- **Status**: active

### AD-003
- **Decision**: Requisitos, planejamento, execução e publicação exigem aprovações humanas separadas.
- **Reason**: A separação impede que uma autorização ampla permita ações posteriores com maior impacto.
- **Trade-off**: O fluxo tem mais pontos de decisão humana.
- **Scope**: Todo fluxo controlado e toda publicação.
- **Date**: 2026-11-28
- **Status**: active

### AD-004
- **Decision**: T8 e T9 são qualificados somente em runners efêmeros hospedados pelo GitHub, sem runners próprios nem virtualização local.
- **Reason**: Os runners hospedados fornecem ambientes Windows e Linux descartáveis com evidência reproduzível, sem administrar hipervisores locais.
- **Trade-off**: A qualificação depende da disponibilidade do GitHub Actions.
- **Scope**: Qualificação de isolamento T8 e T9.
- **Date**: 2026-11-28
- **Status**: active

## Handoff

- **Feature**: baseline pós-merge
- **Phase / Task**: encerrada
- **Completed**: PR #1 integrado; T8/T9 aprovados; baseline local alinhada ao merge `6fb5da6`
- **In-progress** (file:line): none
- **Next step**: definir e aprovar a especificação da próxima onda antes de implementar.
- **Blockers**: objetivo da próxima onda ainda não definido
- **Uncommitted files**: none
- **Branch**: `codex/post-merge-baseline`
