# Piloto — Atlyvo

Projeto Flutter em `C:\dev\REA\Analisar\PersonalFit\recriar\personal_fit`. Linha de base em 2026-11-28: 59 testes passando (35 s) e `flutter analyze` sem problemas (77 s).

## Preparação

- O projeto não tinha Git. Foi criado um repositório local, sem remoto, com `tool/test_accounts.json` (senhas de contas de teste) e `android/app/google-services.json` fora do histórico.
- `harness init` com `flutter test` e `flutter analyze` como comandos de verificação, e regras de risco para Firestore, autenticação e conta, financeiro, saúde e build.
- O Codex não está instalado na máquina; o agente do piloto é o Claude Code (`claude -p --output-format json`, que informa tokens e custo).

## Demandas

| ID | Origem | Nível | Estado |
| --- | --- | --- | --- |
| PILOT-1 | ROADMAP-PENDENCIAS §9: extrair a decisão de `ProgressShareService.sync` para função pura e testar | Fast | aguardando aprovação humana |

As demais pendências abertas do roadmap dependem de decisão de produto (loja, plano Blaze, iOS, pontos automáticos, imagens) e precisam de escolha humana antes de virar demanda.

## Lições até aqui

| # | Achado | Ação |
| --- | --- | --- |
| 1 | Test Integrity não reconhecia o `skip:` do Dart (`test(..., skip: true)`) | Padrões de Dart acrescentados, com teste |
| 2 | Um escopo `test/**` elevava a mudança para Standard porque `test/health_format_test.dart` casa com a regra de saúde | Arquivos de teste deixam de contar para as regras de risco; Test Integrity continua cobrindo-os |
| 3 | O agente que conduz o piloto não consegue aprovar as etapas nem ignorar a proteção do `main`: o classificador do Claude Code bloqueou as duas ações como perda de supervisão | Confirma a separação entre quem executa e quem aprova. As aprovações do piloto ficam com a pessoa |

## Medições

A preencher por demanda: tokens e custo do agente, tempo até VERIFIED, número de aprovações e tempo humano, sensores reprovados e alterações fora de escopo.
