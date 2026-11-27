# Onda 2, T5 a T7: validação

**Result**: PASS no escopo local das APIs confiáveis do Control. O gate cumulativo passou em 68 testes. O sensor final eliminou 15 de 15 mutações, sem sobreviventes.

- **Data:** 2026-11-27.
- **Spec:** `.specs/features/onda-2-lote-2/spec.md`.
- **Verificador:** subagente independente, diferente do autor. Nenhuma alteração de implementação ou commit feito pelo verificador.
- **Diff inicial:** `50fcca4..b58c582`.
- **Diff final verificado:** `50fcca4..f51adf211b10d7097d453e251ff701cdd4a19f95`.
- **Correções reavaliadas:** `b4333d9`, `5653986`, `f51adf2`.

## Conclusão e limites

T5 autentica a decisão sobre a cópia exata exibida e confere o contexto recebido do Control na utilização. T6 mantém invalidação transitiva e tombstones duráveis. T7 captura resultados do backend fornecido pelo Control, preserva snapshots e exige procedência, integridade, contexto e validade na utilização.

Este PASS considera chaves de operadores, política, contexto atual, catálogo, callbacks de autorização/validade, grafo de dependências e backend fornecidos pelo Control confiável. Não qualifica isolamento de identidades do sistema, guarda operacional de segredos, máquinas virtuais ou execução real de comandos em VM. Esses limites estão expressos no spec; T8/T9 continuam futuros. Os testes usam confirmações e backend locais de teste. Não houve UAT visual, publicação externa ou execução de comandos arbitrários. O sensor é manual e dirigido ao risco; não constitui enumeração exaustiva de mutantes.

## Tarefas e gate

| Tarefa | Estado | Evidência |
|---|---|---|
| T5, AC-03 e AC-05 | PASS | 8 testes em `tests/offline/test_authorization.py` |
| T6, AC-04 | PASS | 4 testes em `tests/offline/test_invalidation.py` |
| T7, AC-06 | PASS | 11 testes em `tests/offline/test_evidence.py` |

Com o Python de `../../work/harness-venv/Scripts/python.exe`:

- `-B -m unittest tests.offline.test_authorization tests.offline.test_invalidation tests.offline.test_evidence`: **23 passaram, 0 falharam, 0 ignorados**, em 6,410 s.
- Gate de `tasks.md`, `-B -m unittest discover -s tests/offline`: **68 passaram, 0 falharam, 0 ignorados**, em 25,532 s, executado pelo verificador no Windows sobre `f51adf2`.
- O orquestrador também informou **68/68 no Windows e 68/68 no Ubuntu WSL**, no mesmo commit. A execução WSL não foi repetida por este verificador.
- Integridade: eram 45 testes antes de T5–T7, 60 no primeiro commit completo e 68 após as correções. Nenhum teste foi eliminado, enfraquecido ou ignorado; os oito novos casos acrescentam regressões para os problemas identificados.

## Critérios ancorados no spec

Os resultados abaixo foram derivados dos quatro IDs de aceitação do spec. As subdivisões tornam explícitos os resultados verificáveis de cada ID.

| Critério | Resultado exigido | Evidência `file:line` e asserção | Resultado |
|---|---|---|---|
| AC-03, ato humano e pedido exato | Retornar digest somente com recibo autenticado; recusar recibo falso, pedido alterado e cancelamento | `tests/offline/test_authorization.py:51`, `assertEqual(require_authorization(...), digest(self.request))`; `:53`, `:55`, `:57`, `assertRaisesRegex(...)` | PASS |
| AC-03, estabilidade do pedido exibido | Alterar o objeto original durante a confirmação não muda o conteúdo assinado | `tests/offline/test_authorization.py:80`, `assertRaisesRegex(AuthorizationError, "receipt")`; `:82`, `assertEqual(require_authorization(original,...), digest(original))`; implementação `harness/control/authorization.py:58` | PASS |
| AC-03, operador, fase, época, escopo, vínculo e revogação | Recusar cada contexto divergente, incluindo operações e destinos independentemente | `tests/offline/test_authorization.py:62`, tabela de mudanças; `:71`, `assertRaises(AuthorizationError)` | PASS |
| AC-03, prazo | Aceitar instante inicial; recusar antes da emissão e na expiração | `tests/offline/test_authorization.py:99`, `assertEqual(...)`; `:101`, `assertRaisesRegex(..., "validity")` | PASS |
| AC-03, publicação | Recusar autorização com dois destinos; aceitar um destino exato | `tests/offline/test_authorization.py:90`, `assertRaisesRegex(..., "one exact target")`; `:94`, `assertEqual(...)` | PASS |
| AC-03, efeito na transição | Recusar referência errada e recibo ausente; manter DRAFT após recusa; avançar com recibo válido | `tests/offline/test_authorization.py:135`, `assertRaisesRegex(..., "outside the request")`; `:141`, `assertRaisesRegex(..., "receipt")`; `:144`, `assertEqual(...["state"], "DRAFT")`; `:147`, `assertEqual(...["state"], "REQUIREMENTS_APPROVED")` | PASS |
| AC-05, escalonamento e risco indeterminado | Aceitar risco igual, exigir nova confirmação para risco maior, bloquear risco atual ou aprovado marcado como bloqueante | `tests/offline/test_authorization.py:107`, `assertEqual(...)`; `:110`, `assertRaises(AuthorizationError)`; `:114`, nova confirmação aceita; `:120`, `assertRaisesRegex(..., "risk blocks")` | PASS |
| AC-04, dependências e primeiro estágio | Invalidar raiz, dependente e dependente transitivo; retornar DRAFT | `tests/offline/test_invalidation.py:21`, `assertEqual(result, {"invalidated": sorted([root, plan, auth]), "returnTo": "DRAFT"})`; `:23`, `assertRaises(InvalidationError)` para cada versão | PASS |
| AC-04, prova independente do destino | Invalidar release e retornar VERIFIED sem invalidar a prova | `tests/offline/test_invalidation.py:30`, `assertEqual(result, {"invalidated": [release], "returnTo": "VERIFIED"})`; `:31`, `assertEqual(require_valid(proof), fixture)` | PASS |
| AC-04, restauração e reinício | Reabrir store não reativa conteúdo invalidado; nova versão pode ser registrada | `tests/offline/test_invalidation.py:37`, `:39`, `assertRaises(InvalidationError)`; `:43`, `assertEqual(require_valid(new_sha), fresh)` | PASS |
| AC-04, integridade do grafo | Registro idempotente; recusar estágio diferente, dependência ausente e outro escopo | `tests/offline/test_invalidation.py:47`, `assertEqual(register(...), root)`; `:48`, `:51`, `:53`, `assertRaises...` | PASS |
| AC-06, captura e fluxo vazio | Aceitar ambos os fluxos completos vazios com hash SHA-256 exato e contexto vinculado | `tests/offline/test_evidence.py:39`, `assertEqual(stdoutSha256, "e3b0...b855")`; `:40`, `assertEqual(self.green(record), digest(record))`; `:41`, `:42`, snapshots e inputs exatos | PASS |
| AC-06, incompletude e término | Timeout, captura incompleta e exit code 1 não produzem prova verde | `tests/offline/test_evidence.py:45`, casos `CommandResult`; `:51`, `assertRaisesRegex(..., "incomplete or not green")` | PASS |
| AC-06, procedência e contexto | Recusar outro candidato, comando, inputs e registro forjado | `tests/offline/test_evidence.py:56`, casos independentes; `:61`, `assertRaises(EvidenceError)`; `:63`, `assertRaisesRegex(..., "stored captured")` | PASS |
| AC-06, invalidação na utilização | Recusar cada input e o candidato invalidado, com hashes distintos | `tests/offline/test_evidence.py:70`, `assertRaisesRegex(..., "invalid dependency")`; `:75`, iteração de dependências; `:79`, mesma recusa para cada uma | PASS |
| AC-06, snapshots antes/depois | Captura não pode esconder alteração por alias; mudança somente no snapshot final também bloqueia | `tests/offline/test_evidence.py:87`, `assertNotEqual(record["before"], record["after"])`; `:88` e `:100`, `assertRaisesRegex(..., "another candidate")`; implementação `harness/control/evidence.py:60` | PASS |
| AC-06, integridade de ambos os fluxos | Recusar adulteração de stderr e stdout independentemente | `tests/offline/test_evidence.py:107` e `:123`, `assertRaisesRegex(..., "digest")` | PASS |
| AC-06, catálogo, autorização e tentativa | Comando fora do catálogo, autorização negada e repetição de tentativa não chamam backend | `tests/offline/test_evidence.py:93`, `:113`, `:115`, `assertRaisesRegex(...)`; `:95` e `:117`, `assertEqual(calls, [])` | PASS |

Não foi identificada lacuna de precisão impeditiva dentro do escopo declarado. Os quatro IDs estão cobertos. Os 23 testes correspondem aos critérios acima ou às condições de integridade necessárias a eles.

## Sensor de discriminação

Mutações ocorreram somente em cópias descartáveis de `harness`, schemas e testes dentro de `../../work`. Cada execução usou `-B -m unittest tests.offline.test_<módulo>` contra a cópia. Antes e depois de cada caso, o arquivo foi restaurado na cópia. Falhas foram asserções comportamentais, não erros de sintaxe. Logs e descrições exatas estão em `../../work/verify-t5-t7-final/mutations.json` e nos arquivos `.log` correspondentes.

| Mutação | Código final | Falha injetada | Resultado final |
|---|---|---|---|
| A1 | `harness/control/authorization.py:101` | Ignorar autenticação do recibo | Eliminada |
| A2 | `harness/control/authorization.py:116` | Conferir somente targets, omitindo operations | Eliminada |
| A3 | `harness/control/authorization.py:108` | Aceitar autorização no instante exato de expiração | Eliminada |
| A4 | `harness/control/authorization.py:134` | Ignorar blocking do risco originalmente aprovado | Eliminada |
| A5 | `harness/control/authorization.py:120` | Omitir restrição de um destino na publicação | Eliminada |
| A6 | `harness/control/authorization.py:146` | Omitir vínculo da transição à referência da solicitação | Eliminada |
| I1 | `harness/control/invalidation.py:67` | Invalidar somente a raiz, omitindo dependentes | Eliminada |
| I2 | `harness/control/invalidation.py:45` | Permitir registrar novamente conteúdo com tombstone | Eliminada |
| E1 | `harness/control/evidence.py:48` | Omitir recusa de comando fora do catálogo | Eliminada |
| E2 | `harness/control/evidence.py:112` | Omitir comparação do snapshot final com candidato | Eliminada |
| E3 | `harness/control/evidence.py:118` | Conferir validade somente do primeiro input | Eliminada |
| E4 | `harness/control/evidence.py:110` | Conferir hash somente de stdout, ignorando stderr | Eliminada |
| E5 | `harness/control/evidence.py:107` | Aceitar exit code positivo como verde | Eliminada |
| A7 | `harness/control/authorization.py:58` | Remover cópia do pedido antes de exibir e assinar | Eliminada |
| E6 | `harness/control/evidence.py:60` | Guardar referência mutável para snapshot inicial | Eliminada |

**Profundidade:** caminho crítico de autorização e integridade, 15 mutações dirigidas, abrangendo os três módulos. **Resultado final: 15 injetadas, 15 eliminadas, 0 sobreviventes.**

No primeiro sensor sobre `b58c582`, 13 mutações produziram **5 eliminadas e 8 sobreviventes**: A2, A4, A5, A6, E1, E2, E3 e E4. Isso foi tratado como FAIL de discriminação. O autor acrescentou regressões específicas; todas as oito foram eliminadas na repetição final. A revisão também reproduziu alteração do pedido durante a confirmação e alteração de snapshot por referência compartilhada. As correções congelam os dados antes da interação e do efeito; A7 e E6 comprovam as respectivas regressões. O total das duas rodadas é 28 tentativas; os oito resultados sobreviventes pertencem exclusivamente à versão anterior e foram resolvidos.

As duas cópias descartáveis foram removidas. O estado real permaneceu vazio em `git status --porcelain` no início e no fim do sensor final, antes de criar este relatório. O HEAD permaneceu `f51adf2`. Nenhum `git stash` foi usado. Os logs e `isolation-check.txt` foram preservados em `../../work/verify-t5-t7-final/`; a rodada inicial permanece documentada em `../../work/verify-t5-t7/`.

## Qualidade e encaminhamento

A revisão cobriu todos os arquivos do diff, os contratos e a integração de guard com Ledger. As alterações usam os padrões existentes de contratos locais, bytes canônicos, SQLite e unittest. As mudanças corretivas são locais ao comportamento solicitado. Não foram introduzidas APIs externas, abstrações sem uso ou mudanças alheias ao escopo. Todos os testes mapeiam aos critérios ou à integridade necessária aos mesmos. Não existem rotas HTTP novas neste lote.

Não há correção pendente no escopo T5–T7. AC-03, AC-04, AC-05 e AC-06 ficam verificados dentro dos limites registrados. A separação de identidades e a qualificação dos executores continuam sob T8/T9. A destilação de lições dos problemas resolvidos foi encaminhada ao orquestrador; este verificador escreveu somente `validation.md` no repositório.
