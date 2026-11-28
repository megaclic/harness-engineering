# Qualificação em runners hospedados pelo GitHub

T8 e T9 usam exclusivamente runners efêmeros hospedados pelo GitHub. O projeto não cria VMs locais, não administra hipervisores e não usa runners próprios.

## Decisão vigente

Em 2026-11-28, os runners hospedados foram selecionados como ambiente de qualificação de T8 e T9. O núcleo e a suíte offline continuam executáveis localmente, mas a qualificação de isolamento usa o GitHub como dependência externa.

## Fronteiras

- T8 executa em uma imagem Windows hospedada e fixada no workflow.
- T9 executa em uma imagem Ubuntu hospedada e fixada no workflow.
- O commit avaliado é fixado e registrado nas evidências.
- Jobs que executam código não confiável não recebem segredos.
- O `GITHUB_TOKEN` usa permissões somente leitura.
- Qualificação não publica releases, não aprova alterações críticas e não altera ambientes externos.
- Publicação permanece em um job e uma aprovação humana separados.

O runner hospedado é o limite descartável da execução. O workflow não depende de virtualização aninhada. Hyper-V, QEMU, KVM e WSL não fazem parte deste caminho.

## Evidências obrigatórias

Cada execução registra o identificador do workflow e do job, a imagem do runner, o commit, os comandos, códigos de saída, resultados dos sensores e hashes dos artefatos. A ausência de qualquer evidência obrigatória bloqueia a qualificação.

O workflow `runner-qualification` usa `windows-2025` para T8. As ações oficiais são fixadas por SHA, o checkout não persiste credenciais e o sensor recusa execução fora do contexto GitHub. A evidência T8 cobre captura exata de stdout e stderr, encerramento da árvore de processos e execução de recuperação após o encerramento.

O mesmo workflow usa `ubuntu-24.04` para T9. O job Linux executa em paralelo e produz evidência separada, com os mesmos controles e hashes. WSL não é aceito como substituto da execução hospedada.

O desenho do workflow deve preservar os níveis Fast, Standard e Critical, a intercambialidade entre Claude Code e Codex, os controles determinísticos, as quatro camadas e as aprovações humanas já decididas. A adoção do GitHub como ambiente de qualificação não transforma publicação em ação automática.
