# Harness Engineering

Primeiro lote do Control local em Python. Os contratos JSON independem do diretório de trabalho e são carregados do pacote pelo identificador declarado.

## Preparação

Em um ambiente virtual Python 3.11 ou superior, instale o projeto com `python -m pip install .`. Depois de preparar as dependências, validar e executar os testes não exige rede, serviços externos ou credenciais.

```text
python -m harness validate caminho/do/registro.json
python -m harness validate-plan plano.json registros.json politica.json
python -m harness ledger-audit registro.sqlite projeto mudança
python -m unittest discover -s tests/offline
```

`validate` retorna o tipo e o SHA-256 do registro canônico em JSON. Saída 1 indica entrada, schema ou arquivo inválido. Os schemas empacotados correspondem aos dois arquivos 0.1.0 da Onda 1 e são reutilizados sem alterações.

`validate-plan` recebe o plano, um array JSON contendo o conjunto de requisitos, cada requisito referenciado e a baseline, e a política selecionada para a consulta. Retorna os hashes do plano e da política e os IDs de critérios cobertos. É uma consulta de consistência local.

`ledger-audit` é somente leitura e verifica a cadeia de uma mudança. A biblioteca `Ledger` grava estados em SQLite local. Cada etapa após `INIT` exige que o chamador confiável forneça a condição que determina o destino, e a CLI só oferece consulta. O registro identifica replays pelo ID do evento e conteúdo sem os carimbos de envelope `id`, `sequence`, `previousSha256` e `at`. Mantenha o banco em diretório controlado pelo Harness. A implementação da identidade humana e do isolamento tem gates próprios no plano do MVP.

[Escopo e critérios](.specs/features/onda-2-lote-1/spec.md) · [Tarefas](.specs/features/onda-2-lote-1/tasks.md)

`harness.control.risk.assess_risk` calcula um registro de risco a partir da política e dos resultados de regras fornecidos pelo Control. Um sinal obrigatório ausente ou indeterminado retorna Critical com bloqueio. O nível máximo se mantém na mesma época. [Escopo e critérios do risco](.specs/features/onda-2-t4/spec.md)

O lote T5–T7 acrescenta confirmação local autenticada por chave de operador, registro SQLite de dependências invalidadas e captura de resultados de um backend controlado. As APIs recebem contexto confiável do Control, incluindo chaves, política, validade e catálogo de comandos. As chaves devem ser provisionadas e guardadas fora do alcance do Agent. A qualificação das identidades do sistema e dos executores pertence a T8 e T9. [Escopo e critérios](.specs/features/onda-2-lote-2/spec.md)

A qualificação de T8 e T9 usa exclusivamente runners efêmeros hospedados pelo GitHub. O projeto não cria nem administra VMs locais, runners próprios, Hyper-V, QEMU ou KVM. O [procedimento de qualificação](docs/qualificacao-github.md) e as [instruções do projeto](AGENTS.md) definem essa fronteira para Codex, Claude Code e VS Code.
