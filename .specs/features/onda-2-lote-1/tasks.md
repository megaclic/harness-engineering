# Onda 2 Primeiro lote

`python -B -m unittest discover -s tests/offline` é o gate de regressão. Os testes focados de cada tarefa integram o mesmo commit que o código e o registro de conclusão.

- [x] T1 — Contratos locais e hashes. `tests.offline.test_contracts`. 8 testes aprovados.
- [x] T2 — Validação semântica. `tests.offline.test_plan_validation`. 13 testes aprovados, 21 no gate cumulativo.
- [x] T3 — Registro transacional. `tests.offline.test_ledger`. 11 testes aprovados, 32 no gate cumulativo.
- [x] T1 revisão — Cobertura do catálogo e resolução de referências verificadas na abertura do pacote.
- [x] T3 revisão — Origem, sequência e hash anterior testados separadamente. 34 testes no gate cumulativo.
- [x] T2 e T3 revisão — Regressões por ID de referência incorreto, etapa indevida e elo de histórico quebrado. 37 testes no gate cumulativo.
