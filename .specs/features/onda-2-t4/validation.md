## Validation — PASS

T4 produziu avaliações determinísticas, manteve o maior piso aplicável e emitiu `Critical` com `blocking: true` quando faltou um resultado obrigatório. A regressão final passou e detectou as cinco mutações.

- **Data** 2026-11-27, America/Sao_Paulo.
- **Escopo** T4 e a parte de classificação de AC-05. T5 aplica a autorização de risco e bloqueia os efeitos nas transições correspondentes.
- **Base** `52777427375d21d7654ca8c87ae13e8e9d404704`.
- **Head** `dd2b5946f1cd641442bf2ad4e2b03b6f3b777f64`, incluindo a implementação `9707330` e a revisão das asserções.
- **Revisão** Verificação independente da implementação.

### Critérios de aceitação

| Resultado esperado | Evidência |
|---|---|
| Entrada igual produz o mesmo `RiskAssessment` com a política vinculada pelo hash exato. | `tests/offline/test_risk.py:28` compara o registro inteiro após a reordenação de resultados e referências. A linha 31 exige o tipo, o ID e o SHA-256 da política. As linhas 33–34 verificam a ordem dos sinais e suas referências de insumo. |
| O piso central prevalece sobre o piso efetivo menor e o piso efetivo maior prevalece sobre o central. | `tests/offline/test_risk.py:37` exige `Standard` e `tests/offline/test_risk.py:39` exige `Critical`. |
| Um sinal positivo escala de `Fast` a `Critical`. O nível se mantém na mesma época e pode voltar a `Fast` na seguinte. | `tests/offline/test_risk.py:43`, `tests/offline/test_risk.py:45`, `tests/offline/test_risk.py:46` e `tests/offline/test_risk.py:47` verificam a sequência exata de níveis. |
| Resultado obrigatório ausente ou indeterminado gera sinal `unknown`, nível `Critical` e `blocking: true`. Resultado opcional indeterminado permanece no registro. | `tests/offline/test_risk.py:53` exige `("Critical", True)` nas duas entradas, e a linha 54 exige `unknown`. A linha 56 exige `("Critical", False)` após resolver o sinal obrigatório. `tests/offline/test_risk.py:61` e `tests/offline/test_risk.py:62` exigem `("Fast", False)` com o sinal opcional `unknown`. |
| Cada ponto de controle seleciona as regras da fase correta. Ausência de regras aplicáveis gera erro explícito. | `tests/offline/test_risk.py:74` exige os IDs de `plan`, `execution` ou `publication` para cada um dos cinco pontos de controle. `tests/offline/test_risk.py:83` exige `RiskError` com `no applicable`. |
| Avaliação anterior fora do escopo ou de época futura e resultado inválido são rejeitados. | `tests/offline/test_risk.py:89` exige `RiskError` em cada um dos contextos inválidos. A linha 91 exige erro para resultado fora do contrato. |

### Testes de regressão

| Comando | Ambiente | Resultado |
|---|---|---|
| `python -B -m unittest tests.offline.test_risk` | Windows nativo, verificação independente | 8 aprovados, 0 falhas, 0 ignorados. |
| `python -B -m unittest discover -s tests/offline` | Windows nativo, verificação independente | 45 aprovados, 0 falhas, 0 ignorados. |
| `python -B -m unittest discover -s tests/offline` | Ubuntu via WSL, verificação da implementação | 45 aprovados, 0 falhas, 0 ignorados. |

A base tinha 37 testes. O diff acrescentou oito testes, preservou as asserções existentes e passou em `git diff --check`.

### Mutações de comportamento

Cada mutação foi aplicada a uma cópia descartável do head sob `work`. A suíte focada rodou em cada cópia. O repositório permaneceu limpo antes e depois da remoção das cópias.

| Mudança | Evidência |
|---|---|
| Tratar resultado obrigatório ausente como `clear` em `harness/control/risk.py:66`. | Detectada em `tests/offline/test_risk.py:53` e `tests/offline/test_risk.py:62`. |
| Ignorar o piso central em `harness/control/risk.py:48`. | Detectada em `tests/offline/test_risk.py:37`. |
| Ignorar o nível anterior na mesma época em `harness/control/risk.py:58`. | Detectada em `tests/offline/test_risk.py:46` e `tests/offline/test_risk.py:56`. |
| Ignorar o piso de uma regra com resultado `matched` em `harness/control/risk.py:68`. | Detectada em `tests/offline/test_risk.py:30` e `tests/offline/test_risk.py:45`. |
| Selecionar regras de planejamento na pré-verificação em `harness/control/risk.py:9`. | Detectada no cenário `pre-verification` em `tests/offline/test_risk.py:73`. A mutação rejeitou a regra de `execution` antes da comparação da linha 74. |

**Total** 5 detectadas, 0 sobreviventes. Na implementação inicial, 4 de 5 mutações foram detectadas. A que sobreviveu mudava a fase da pré-verificação. O novo teste distingue as três fases e cobre todos os cinco pontos de controle.
