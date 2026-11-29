# Piloto — Atlyvo

Projeto Flutter em `C:\dev\REA\Analisar\PersonalFit\recriar\personal_fit`. Linha de base em 2026-11-28: 59 testes passando (35 s) e `flutter analyze` sem problemas (77 s).

## Preparação

- O projeto não tinha Git. Foi criado um repositório local, sem remoto, com `tool/test_accounts.json` (senhas de contas de teste) e `android/app/google-services.json` fora do histórico.
- `harness init` com `flutter test` e `flutter analyze` como comandos de verificação, e regras de risco para Firestore, autenticação e conta, financeiro, saúde e build.
- O Codex não está instalado na máquina; o agente do piloto é o Claude Code (`claude -p --output-format json`, que informa tokens e custo).

## Demandas

| ID | Origem | Nível | Estado |
| --- | --- | --- | --- |
| PILOT-1 | ROADMAP-PENDENCIAS §9: extrair a decisão de `ProgressShareService.sync` para função pura e testar | Fast | VERIFIED; commit humano `5832986` |
| PILOT-2 | Técnica, sem decisão de produto: extrair do `HealthService` a janela de sono, a combinação dormindo/na cama e a normalização de SpO2 e gordura para funções puras e testar | Standard (regra `health-data`, calculado pelo harness) | VERIFIED; commit humano `12b5897` |
| PILOT-3 | Técnica: extrair da agenda o agrupamento das aulas por dia e a classificação hoje/amanhã/outro, com `now` injetável | Fast | VERIFIED; diff aguardando commit humano |

As demais pendências abertas do roadmap dependem de decisão de produto (loja, plano Blaze, iOS, pontos automáticos, imagens) e precisam de escolha humana antes de virar demanda.

## Lições até aqui

| # | Achado | Ação |
| --- | --- | --- |
| 1 | Test Integrity não reconhecia o `skip:` do Dart (`test(..., skip: true)`) | Padrões de Dart acrescentados, com teste |
| 2 | Um escopo `test/**` elevava a mudança para Standard porque `test/health_format_test.dart` casa com a regra de saúde | Arquivos de teste deixam de contar para as regras de risco; Test Integrity continua cobrindo-os |
| 3 | O agente que conduz o piloto não consegue aprovar as etapas nem ignorar a proteção do `main`: o classificador do Claude Code bloqueou as duas ações como perda de supervisão | Confirma a separação entre quem executa e quem aprova. As aprovações do piloto ficam com a pessoa |
| 4 | Depois da primeira aprovação, a pessoa entendeu que a execução estava liberada; a saída só dizia "próximo passo: harness approve" | `status` e `approve` passam a listar quantas aprovações faltam e o que cada uma libera |
| 5 | O agente avisou que não conseguiu rodar `flutter test`, `flutter analyze` nem `git status` na sessão headless; o critério C3 foi comprovado pelo S-TESTS do harness, não pela palavra do agente | Confirma a decisão de não usar autoavaliação do agente como evidência |
| 6 | Nas duas demandas o agente gastou turnos tentando rodar `flutter test`, `flutter analyze`, `git status` e ler `.harness/` (6 permissões negadas na PILOT-2) | O prompt passa a dizer que o Harness roda a verificação e que essas tentativas serão negadas; `run` registra `permission_denials` para medir o efeito na próxima demanda |
| 7 | `harness --json run` misturava a saída JSON do agente com o resultado do harness (dois documentos no stdout), e `--json` só funcionava antes do subcomando | A saída do agente vai para `logs/agent.stdout`; o resultado traz `agent.exitCode`, `agent.log` e `agent.metrics` (turnos, tempo, custo, negações). `--json` também vale depois do subcomando |
| 8 | Com o prompt da lição 6, as permissões negadas caíram de 6 para 4, mas o agente ainda tentou rodar `flutter test`/`analyze` três vezes. Texto no prompt não basta | Proposta pendente de decisão: liberar só `flutter test` e `flutter analyze` ao agente (`--allowedTools` no `agents.claude` do projeto). Ele passa a corrigir falhas antes de terminar, e o S-TESTS continua sendo a evidência |
| 9 | Na PILOT-3 o agente identificou e relatou uma diferença de comportamento que o requisito proibia: `inDays` erra num dia de 23 h (início de horário de verão); a comparação por data de calendário acerta. Sem efeito nos fusos do Brasil | Nenhum sensor pega isso; só a revisão humana do relato e do diff. Mantida como correção |

## Medições

| Métrica | PILOT-1 | PILOT-2 | PILOT-3 |
| --- | --- | --- | --- |
| Agente | Claude Code headless (Sonnet 5.5, com Haiku 5.5 auxiliar) | Claude Code headless (Sonnet 5.5, Haiku 5.5 auxiliar) | Igual |
| Turnos / tempo do agente | 21 turnos, 48 s | 20 turnos, 49 s | 19 turnos, 51 s; 4 permissões negadas (eram 6) |
| Custo do agente | US$ 0,40 | US$ 0,43 | US$ 0,33 |
| Tokens | 6.220 de saída; 701.614 lidos do cache; 67.433 gravados em cache; 26 de entrada sem cache | 6.739 de saída; 682.422 lidos do cache; 74.493 gravados em cache; 24 de entrada sem cache | 6.777 de saída; 820.616 lidos do cache; 45.296 gravados em cache; 26 de entrada sem cache |
| Tempo do `harness run` | 225 s (agente 48 s; verificação com `flutter test` e `flutter analyze` no restante) | 219 s | 163 s |
| Atos humanos | 2 aprovações (01:59:52 e 02:00:57 UTC), mais 1 interação extra causada pela lição 4 | 3 aprovações (Standard), sem interação extra | 2 aprovações, sem interação extra |
| Sensores | 5/5 PASS na primeira verificação | 5/5 PASS na primeira verificação | 5/5 PASS na primeira verificação |
| Alterações fora de escopo | 0 (3 arquivos, todos no escopo) | 0 (3 arquivos, todos no escopo) | 0 (3 arquivos, todos no escopo) |
| Revisão independente | Comportamento equivalente ao original; os 4 casos de C2 testados, mais 2. Detalhe: o getter `prune` só é usado pelos testes | Comportamento equivalente; todos os casos de C2 testados (13 testes). Sem ressalvas | Agrupamento equivalente; classificação do dia corrigida no caso de horário de verão (lição 9), idêntica no Brasil. 11 testes |

A comparação com o fluxo habitual (sem harness) foi dispensada pela pessoa responsável em 2026-11-29. Sem ela, o piloto mede o custo e o comportamento do harness, mas não o ganho em relação ao fluxo anterior.
