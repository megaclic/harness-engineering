## Validation — PASS

Os três requisitos do primeiro lote têm evidência direta. O teste de regressão passou no Windows e no Ubuntu via WSL. As 16 mutações foram detectadas.

- **Data** 2026-11-27, America/Sao_Paulo.
- **Escopo** T1 a T3 de `.specs/features/onda-2-lote-1/spec.md`. A auditoria de publicação com efeitos integra um lote posterior.
- **Base** `bb41804ab3d381e257f6d571aac2707944587301`, commit inicial que introduziu T1. Revisei T1 no commit inicial e T2, T3 e as correções no intervalo `bb41804..ade64cd`.
- **Head** `ade64cdcac4ba65ab32ec74dc23aba5b17a26f65`.
- **Revisão** Verificação independente da implementação.

### Critérios de aceitação

| Critério | Resultado esperado e evidência |
|---|---|
| CORE-01 · T1, AC-01 | 18 tipos válidos carregados localmente. `tests/offline/test_contracts.py:22` exige 18 tipos distintos. A proteção contra rede na linha 23 acompanha `assertEqual(contracts.validate(record), digest(record))` na linha 27. Os SHA-256 de cada arquivo de schema empacotado foram iguais aos dos arquivos da Onda 1. |
| CORE-01 · T1, AC-01 | Rejeita chave duplicada em objeto aninhado e data inexistente. `tests/offline/test_contracts.py:53` exige `ContractError` no JSON ambíguo. A asserção da linha 40 exige `ContractError` para 31 de novembro e para falhas estruturais. As linhas 47–49 exigem bytes JCS exatos, SHA-256 desses bytes e igualdade do hash após reordenação. |
| CORE-01 · T1, AC-01 | A abertura falha se o schema local estiver ausente, malformado, com dialeto incorreto, com tipo ausente ou com referência irresolúvel. `tests/offline/test_contracts.py:62`, `tests/offline/test_contracts.py:69` e `tests/offline/test_contracts.py:93` exigem `ContractError`. O último teste cobre referência interna e entre arquivos. |
| CORE-02 · T2, AC-01 | Resolve tipo, ID, hash, projeto e mudança. `tests/offline/test_plan_validation.py:38` exige os hashes do plano e da política e `criterionIds == ["C1"]`. As linhas 106, 110, 115 e 120 exigem rejeição de hash errado, mudança errada, outro projeto e ID errado com hash correto. A prova independente pelo mesmo ponto de entrada obteve `Plan $.baseline.kind: 'ProjectSnapshot' was expected` para tipo de baseline incorreto, conforme `harness/control/schemas/contracts-0.1.0.json:172`. |
| CORE-02 · T2, AC-01 e AC-02 | Aceita dependência de fase anterior e rejeita dependência futura, inexistente, ciclo e salto de fase. `tests/offline/test_plan_validation.py:38`, `tests/offline/test_plan_validation.py:45`, `tests/offline/test_plan_validation.py:51`, `tests/offline/test_plan_validation.py:56` e `tests/offline/test_plan_validation.py:61`. As linhas 86, 89, 92, 97 e 101 exigem rejeição de critério ausente ou desconhecido e comando fora do catálogo. |
| CORE-02 · T2, AC-01 | Sensor obrigatório aceita exatamente os IDs esperados pelo Control. `tests/offline/test_plan_validation.py:149` exige `frozenset({"C1"})`. As linhas 151, 154, 159 e 163 exigem erro para IDs incorretos em cada lista, cobertura vazia e ausência de veredicto PASS. |
| CORE-03 · T3, AC-08 | Exige origem, destino, sequência, hash anterior e condição fornecida pelo Control. `tests/offline/test_ledger.py:96` exige rejeição de `DRAFT → PUBLISHED`. As linhas 100–111 perturbam origem, sequência e hash anterior separadamente e exigem erro com cabeça intacta. A linha 116 exige rejeição de `APPROVE_PLAN` a partir de `DRAFT`. As linhas 123 e 125 exigem erro com condição de transição ausente ou divergente. |
| CORE-03 · T3, AC-08 | Uma gravação concorrente vence. A repetição recupera o registro original e o hash. `tests/offline/test_ledger.py:159` e `tests/offline/test_ledger.py:160` exigem uma aceitação e uma rejeição por cabeça obsoleta. `tests/offline/test_ledger.py:135` exige o registro original, seu SHA-256 e `replayed == True`. A linha 138 exige erro para o mesmo ID com conteúdo divergente. |
| CORE-03 · T3, AC-08 | Após interrupção, reconstrói a cabeça anterior se a gravação ainda não foi confirmada e a nova cabeça se já foi confirmada. `tests/offline/test_ledger.py:172` exige o código de saída do processo interrompido e a linha 173 compara as cabeças exatas com `assert_head`, definido na linha 73. `tests/offline/test_ledger.py:180`, `tests/offline/test_ledger.py:185`, `tests/offline/test_ledger.py:192` e `tests/offline/test_ledger.py:205` exigem a rejeição de corpo incoerente, cabeça divergente, corpo de tipo errado e elo anterior inválido com os hashes do registro e da cabeça coerentes. |
| Consultas locais | `tests/offline/test_plan_validation.py:138` verifica o resultado da CLI de plano e a linha 141 exige saída 1 para entrada inválida. `tests/offline/test_ledger.py:229` compara o resultado da CLI com a cabeça da auditoria e a linha 233 confirma que consultar um banco ausente não o cria. |

### Testes de regressão

Comando `python -B -m unittest discover -s tests/offline`.

| Ambiente | Resultado |
|---|---|
| Windows nativo, base `bb41804` | 8 aprovados, 0 falhas, 0 ignorados. |
| Windows nativo, head `ade64cd` | 37 aprovados, 0 falhas, 0 ignorados. |
| Ubuntu via WSL, head `ade64cd` | 37 aprovados, 0 falhas, 0 ignorados. |

A base é o primeiro commit do repositório. O aumento medido foi de 29 testes. A revisão do diff não encontrou remoção nem enfraquecimento das asserções existentes. `git diff --check bb41804..ade64cd` passou.

### Mutações de comportamento

Cada mudança foi aplicada a uma cópia descartável do head sob `work`, seguida pela suíte completa de 37 testes. As cópias foram removidas. `git status --porcelain=v1 --untracked-files=all` ficou vazio antes e depois das mutações.

| ID | Mudança e local | Teste que a detectou |
|---|---|---|
| M1 | Deixar passar chave duplicada em `harness/control/contracts.py:38`. | `tests/offline/test_contracts.py:51` |
| M2 | Omitir verificação de calendário em `harness/control/contracts.py:130`. | `tests/offline/test_contracts.py:29` |
| M3 | Ignorar hash na resolução em `harness/control/plan_validation.py:49` e `harness/control/plan_validation.py:52`. | `tests/offline/test_plan_validation.py:104` |
| M4 | Ignorar ID na resolução em `harness/control/plan_validation.py:49` e `harness/control/plan_validation.py:52`. | `tests/offline/test_plan_validation.py:118` |
| M5 | Comparar só a contagem de IDs em `harness/control/plan_validation.py:110`. | `tests/offline/test_plan_validation.py:146` |
| M6 | Ignorar origem diferente do estado atual em `harness/control/ledger.py:51`. | `tests/offline/test_ledger.py:100` |
| M7 | Ignorar sequência em `harness/control/ledger.py:49`. | `tests/offline/test_ledger.py:100` |
| M8 | Ignorar hash anterior em `harness/control/ledger.py:49`. | `tests/offline/test_ledger.py:100` e `tests/offline/test_ledger.py:195` |
| M9 | Aceitar ausência da precondição confiável em `harness/control/ledger.py:152`. | `tests/offline/test_ledger.py:120` |
| M10 | Confirmar a gravação antes do ponto de queda em `harness/control/ledger.py:165`. | `tests/offline/test_ledger.py:163` |
| M11 | Conferir apenas o destino de um evento com origem fixa em `harness/control/ledger.py:54`. | `tests/offline/test_ledger.py:113` |
| M12 | Aceitar catálogo de tipos incompleto em `harness/control/contracts.py:113`. | `tests/offline/test_contracts.py:72` |
| M13 | Suprimir verificação antecipada de referências do schema em `harness/control/contracts.py:123`. | `tests/offline/test_contracts.py:72` |
| M14 | Omitir verificação do encadeamento ao reconstituir o histórico em `harness/control/ledger.py:119`. | `tests/offline/test_ledger.py:195` |
| M15 | Aceitar conteúdo divergente para ID repetido em `harness/control/ledger.py:146`. | `tests/offline/test_ledger.py:129` |
| M16 | Aceitar dependência de fase posterior em `harness/control/plan_validation.py:75`. | `tests/offline/test_plan_validation.py:42` |

**Total** 16 detectadas, 0 sobreviventes no head validado.

### Achados da primeira rodada

Em `5a0b453`, 6 de 11 mutações foram detectadas. Sobreviveram M4, M6, M7, M8 e M11. A abertura do catálogo também aceitou um tipo ausente ou uma referência pendente quando o registro consultado usava outro tipo. Um dialeto desconhecido escapou como `UnknownDialect`. As correções de abertura e os novos testes em `88cc60e` e `ade64cd` fecharam esses achados.
