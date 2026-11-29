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

### AD-006
- **Decision**: Até a v0.1 rodar de ponta a ponta em um projeto real, o desenvolvimento do próprio Harness segue o nível Standard: uma página de spec, construção em fatias verticais, testes e revisão. Design, tasks, validation, lessons e testes de mutação deixam de ser obrigatórios por feature.
- **Reason**: A regra "alteração do próprio Harness = Critical" pressupõe um Harness que aplique o rigor. Sem ele, o agente aplicava o ritual à mão: as Ondas 0 a 3 produziram cerca de 3.200 linhas de especificação para 1.264 linhas de código, sem fluxo utilizável.
- **Trade-off**: Menos rastreabilidade formal durante o bootstrap; o nível Critical volta a valer para o Harness depois da v0.1.
- **Scope**: Desenvolvimento do Harness até a v0.1.
- **Date**: 2026-11-28
- **Status**: active

### AD-007
- **Decision**: O roadmap volta à ordem da análise inicial: orquestrador e sensores P0 (Scope Guard, Test Integrity, Git Reconciliation) agora, piloto no Atlyvo em seguida, depois adaptadores e orientação. O roadmap das Ondas 4 a 8 fica substituído.
- **Reason**: Houve desvio não registrado. A Onda 2 original previa orquestrador e sensores, que não foram construídos. A Onda 3 original (skills) virou "ambiente reproduzível", e T8/T9 passaram de isolamento do agente para qualificação de runners. O piloto foi empurrado para a Onda 8.
- **Trade-off**: Partes do Control (HMAC, EvidenceCollector, invalidação) ficam sem uso até que a fatia precise delas.
- **Scope**: Roadmap.
- **Date**: 2026-11-28
- **Status**: active

### AD-008
- **Decision**: A barreira de confiança fica no GitHub: a evidência oficial vem do GitHub Actions, as aprovações de integração vêm de PR review com branch protection, e os sensores ficam protegidos por CODEOWNERS. Localmente, o ledger e as confirmações são rastreabilidade, não barreira.
- **Reason**: Um agente que roda com o mesmo usuário do sistema consegue ler chaves, injetar a confirmação e escrever no SQLite. A análise inicial já previa que um hook local não basta e que a proteção precisa existir no GitHub e nas credenciais.
- **Trade-off**: A garantia forte depende do GitHub; o fluxo local sozinho detecta erros do agente, mas não impede um agente malicioso.
- **Scope**: Evidência, aprovação e publicação.
- **Date**: 2026-11-28
- **Status**: active

### AD-009
- **Decision**: Os contratos ficam congelados na 0.1.0. Um schema só muda quando a fatia vertical precisar, dentro da própria fatia.
- **Reason**: São 18 tipos e 1.140 linhas de schema desenhados antes de qualquer uso; a própria Onda 1 indica que os formatos auxiliares exigem revisão antes da integração.
- **Trade-off**: Alguns registros ficam simplificados na fatia.
- **Scope**: `harness/control/schemas`.
- **Date**: 2026-11-28
- **Status**: active

### AD-010
- **Decision**: Cada onda termina com algo executável em um projeto real, não com um documento validado.
- **Reason**: A regra "não implementar antes da aprovação da especificação" gerou quatro ondas de especificação antes de qualquer uso.
- **Trade-off**: Especificações mais curtas e revisadas pela prática.
- **Scope**: Regra de avanço do roadmap.
- **Date**: 2026-11-28
- **Status**: active

## Handoff

- **Feature**: `.specs/features/v0.1-vertical-slice`
- **Phase / Task**: Build concluído; aguardando piloto
- **Completed**: AD-006 a AD-010; fatia `harness` com sensores P0 (112 testes); guidance; THIRD_PARTY_NOTICES; testes de ambiente offline
- **Next step**: piloto no Atlyvo com 3 a 5 demandas reais (AD-007); proteção do `main` no GitHub (AD-008)
- **Blockers**: acesso ao repositório do Atlyvo
- **Branch**: `claude/v0.1-vertical-slice`
