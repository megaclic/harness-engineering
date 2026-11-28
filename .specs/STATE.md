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

### AD-005
- **Decision**: O produto inicial é uma ferramenta local de CLI para uma pessoa, com fluxo completo e adaptadores intercambiáveis para Codex e Claude Code.
- **Reason**: Um produto local reduz a superfície operacional e permite provar o fluxo completo antes de serviço web, GUI ou colaboração.
- **Trade-off**: Interface gráfica, serviço e uso multiusuário ficam fora da primeira versão.
- **Scope**: Roadmap até a primeira auditoria completa.
- **Date**: 2026-11-28
- **Status**: active

## Handoff

- **Feature**: `.specs/features/onda-3-foundation`
- **Phase / Task**: Specify — aguardando aprovação
- **Completed**: roadmap modular criado; escopo do produto registrado; especificação da Onda 3 preparada
- **In-progress** (file:line): none
- **Next step**: ler e aprovar `.specs/features/onda-3-foundation/spec.md`; depois criar o design da Onda 3.
- **Blockers**: aprovação da especificação da Onda 3
- **Uncommitted files**: none
- **Branch**: `codex/post-merge-baseline`
