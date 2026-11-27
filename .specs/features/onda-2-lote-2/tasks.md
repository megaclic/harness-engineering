# Onda 2 T5 a T7

Gate cumulativo com `python -B -m unittest discover -s tests/offline`.

- [x] T5 — Canal humano e autorização de escopo. Cinco testes focados aprovados.
- [x] T6 — Invalidação de aprovações e evidências. Quatro testes focados aprovados.
- [x] T7 — Captura de comandos e prova por tentativa. Seis testes focados aprovados.

Após a revisão, T5 tem oito testes focados, T6 tem quatro e T7 tem onze. O gate final tem 68 testes aprovados no Windows e no Ubuntu via WSL. A revisão independente detectou 15 de 15 falhas simuladas no código final. [Relatório](validation.md)
