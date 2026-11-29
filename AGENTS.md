# Instruções do projeto

Leia `.specs/STATE.md` antes de começar: ele registra as decisões vigentes e a tarefa ativa.

## Como trabalhar aqui

- Nível Standard durante o bootstrap (AD-006): uma página de spec por feature, construção em fatias verticais, testes junto com o código e revisão no fim. Não crie design.md, tasks.md, validation.md, lessons ou testes de mutação por obrigação.
- Cada entrega precisa ser executável em um projeto real (AD-010). Prefira terminar uma fatia funcionando a especificar a próxima.
- Os contratos estão congelados na 0.1.0 (AD-009). Só altere um schema quando a fatia precisar.
- A confiança fica no GitHub (AD-008). Não construa mecanismos locais de segurança contra o próprio agente.

## Testes

```text
uv run --locked python -B -m unittest discover -s tests/offline
```

## Qualificação T8/T9

Use exclusivamente runners efêmeros hospedados pelo GitHub. Não crie nem administre VMs locais, runners próprios, Hyper-V, QEMU ou KVM. Detalhes em [docs/qualificacao-github.md](docs/qualificacao-github.md).
