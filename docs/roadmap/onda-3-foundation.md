# Onda 3 — Ambiente reproduzível

## Resultado

Qualquer pessoa ou agente prepara e verifica o projeto com `uv`, sem administrar uma instalação global de Python.

## Entregas

- Python 3.11 fixado como runtime qualificado.
- Dependências travadas e instalação reproduzível.
- Comandos únicos para preparar, testar e diagnosticar.
- CI offline em Windows e Linux, separada da qualificação T8/T9.
- Documentação curta de início e solução de falhas.

## Gate de saída

- Ambiente novo executa 80 ou mais testes sem configuração manual de `PYTHONPATH`.
- Windows e Linux executam a mesma suíte a partir do lock.
- Falhas de versão ou dependência terminam com diagnóstico explícito.
- Sensor de encerramento aguarda o PID completo e não depende de temporização acidental.
- O workflow não publica, aprova nem usa segredos.
- Encerramento e recuperação passam em 20 execuções consecutivas no Windows.

## Leitura ativa

Especificação para aprovação: [`.specs/features/onda-3-foundation/spec.md`](../../.specs/features/onda-3-foundation/spec.md).

Após a Onda 3: [Onda 4 — Fluxo vertical](onda-4-workflow.md).
