# Grilling — antes de `harness new`

Use antes de registrar uma mudança. O objetivo é sair com um comando `harness new` completo, não com um documento.

## O que a IA investiga sozinha

Fatos verificáveis no código, comportamento atual do sistema e regras de negócio já documentadas. Não pergunte à pessoa o que o repositório responde.

## O que a pessoa decide

Nova regra de negócio, impacto financeiro, mudança de arquitetura e escopo. Para cada uma, apresente as alternativas com suas consequências, inclusive o que fica difícil de desfazer. Não apresente uma recomendação sem as consequências da alternativa rejeitada.

## Perguntas mínimas

1. Qual resultado observável prova que a mudança está pronta? Cada resposta vira um `--criterion ID=resultado`.
2. Quais arquivos ou pastas podem mudar? Vira `--scope`. Prefira o menor escopo que resolve.
3. A mudança toca autenticação, permissões, dinheiro, dados pessoais, migrations ou integrações externas? Se sim, use `--level Critical`.

## Saída

```text
harness new <ID> --statement "<requisito em uma frase>" \
  --criterion "C1=<resultado observável>" --criterion "C2=..." \
  --scope "<padrão>" [--level Standard|Critical]
```

Registre no PR as decisões tomadas, com quem decidiu e o motivo.
