# Onda 2 Primeiro lote

`python -B -m unittest discover -s tests/offline` é o gate de regressão. Os testes focados de cada tarefa integram o mesmo commit que o código e o registro de conclusão.

- [x] T1 — Contratos locais e hashes. `tests.offline.test_contracts`. 8 testes aprovados.
- [ ] T2 — Validação semântica. `tests.offline.test_plan_validation`
- [ ] T3 — Registro transacional. `tests.offline.test_ledger`
