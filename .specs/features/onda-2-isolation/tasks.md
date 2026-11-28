# T8 e T9 — runners hospedados

- [x] Selecionar runners efêmeros hospedados e excluir virtualização local e runners próprios do caminho de qualificação.
- [x] T8 — Qualificar o executor no runner Windows hospedado pelo GitHub.
  - [x] Implementar o workflow Windows e o sensor determinístico sem execução local.
  - [x] Fixar a imagem do runner e o commit avaliado.
  - [x] Executar sem segredos e com token somente leitura.
  - [x] Registrar isolamento, captura, encerramento e recuperação.
- [x] T9 — Qualificar o executor no runner Linux hospedado pelo GitHub.
  - [x] Implementar o workflow Linux e reutilizar o sensor determinístico sem WSL.
  - [x] Fixar a imagem do runner e o commit avaliado.
  - [x] Executar sem segredos e com token somente leitura.
  - [x] Registrar isolamento, captura, encerramento e recuperação.

T8 e T9 não dependem de Hyper-V, QEMU, KVM, WSL ou runners próprios. A aprovação humana de requisitos, planejamento e publicação permanece separada da execução. Os resultados devem identificar o workflow, o job, a imagem, o commit e os hashes dos artefatos de evidência.
