# Harness Engineering

Conduz uma mudança de código feita por Codex ou Claude Code por requisito, plano, risco, aprovações humanas separadas, execução e verificação, registrando tudo num ledger local.

## Uso num projeto

O projeto precisa ser um repositório Git com uma suíte de testes executável.

```text
harness init                                   # cria .harness/config.json; revise testCommands e riskRules e faça commit
harness new CH-1 --statement "Bloquear login após 5 tentativas" \
  --criterion "C1=A 6ª tentativa retorna 429" --scope "src/auth/**" --scope "tests/**"
harness approve CH-1                           # requisitos
harness approve CH-1                           # plano (no nível Fast, libera também a execução)
harness approve CH-1                           # execução (Standard e Critical)
harness run CH-1 --agent codex                 # chama o agente e verifica no fim
harness check CH-1                             # verifica sem chamar o agente
harness status CH-1
```

Cada `approve` mostra o requisito, o escopo e os hashes do que está sendo aprovado, e exige digitar o ID da mudança.

`check` roda cinco sensores e só leva a mudança a `VERIFIED` se todos passarem:

| Sensor | Reprova quando |
| --- | --- |
| S-SCOPE | um arquivo alterado está fora do escopo aprovado ou num caminho protegido |
| S-TEST-INTEGRITY | um teste foi apagado, perdeu asserções ou ganhou `skip`/`only` |
| S-GIT | a baseline saiu da história do HEAD, há merge/rebase em andamento ou o ledger está inconsistente |
| S-RISK | os arquivos alterados elevaram o risco acima do nível aprovado |
| S-TESTS | um comando de teste do projeto terminou com código diferente de zero |

Se a árvore mudar depois de `VERIFIED`, o próximo `check` invalida a verificação anterior. Para mudar escopo ou reaprovar um risco maior, use `harness invalidate CH-1 --reason "..." [--scope ...]`.

O nível começa em `floor` (config) ou `--level` e sobe sozinho quando o escopo ou os arquivos tocam `riskRules`, por exemplo migrations e autenticação.

Orientação para os agentes: [guidance/AGENTS.harness.md](guidance/AGENTS.harness.md) e [guidance/grilling.md](guidance/grilling.md).

## Limite de confiança

Os registros ficam em `.harness/state/`, com o mesmo usuário do sistema que o agente. Eles detectam erros e desvios do agente, mas não impedem um agente malicioso. A barreira forte fica no GitHub: sensores no Actions, PR review e branch protection ([AD-008](.specs/STATE.md)).

## Desenvolvimento

Requer [`uv`](https://docs.astral.sh/uv/). O projeto fixa Python 3.11 e as dependências do lock.

```text
uv sync --locked
uv run --locked python -B -m unittest discover -s tests/offline
uv run --locked harness --help
uv run --locked python tools/environment.py      # diagnóstico do ambiente
```

| Falha | Ação |
| --- | --- |
| O `uv` não obtém Python 3.11 ou uma dependência | Verifique a conexão e repita `uv sync --locked`. |
| `uv.lock` ausente ou desatualizado | Não atualize o lock durante o gate; gere um novo lock numa tarefa própria. |
| O diagnóstico retorna código não zero | Leia `pythonVersion`, `lockState` e `error`. |

Decisões vigentes e tarefa ativa: [.specs/STATE.md](.specs/STATE.md). Roadmap: [docs/roadmap](docs/roadmap/README.md).

## Componentes do Control

- `validate`, `validate-plan` e `ledger-audit` são comandos de consulta, com saída em JSON.
- O Control (`harness/control`) contém contratos JSON Schema 0.1.0, ledger SQLite com cadeia de hashes, validação de plano, risco, autorização por HMAC, captura de evidência e invalidação.
- A fatia `harness/workflow` usa os contratos, o ledger, a validação de plano, o risco e a cobertura de sensores. A autorização por HMAC e o EvidenceCollector ficam sem uso até que uma fatia precise deles ([AD-007](.specs/STATE.md)).
- Qualificação T8/T9 em runners do GitHub: [docs/qualificacao-github.md](docs/qualificacao-github.md).
