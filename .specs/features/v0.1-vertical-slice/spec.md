# v0.1 — Fatia vertical

Nível Standard (AD-006). Uma página.

## Resultado

Uma pessoa conduz uma mudança num repositório Git real com um único comando `harness`, usando Codex ou Claude Code como implementador:

```text
harness init                      # cria .harness/config.json no projeto
harness new CH-1 --statement "..." --criterion "C1=..." --scope "src/**"
harness approve CH-1              # requisitos
harness approve CH-1              # plano (no nível Fast, também libera a execução)
harness approve CH-1              # execução (Standard e Critical)
harness run CH-1 --agent codex    # chama o agente e verifica no fim
harness check CH-1                # verifica sem chamar o agente
harness status CH-1
```

## Critérios

| ID | Critério |
| --- | --- |
| V-01 | `new` exige árvore limpa e fixa a baseline no commit atual. |
| V-02 | Cada `approve` mostra o que aprova (hash dos registros) e exige digitar o ID da mudança. Aprovações fora de ordem são recusadas pelo ledger existente. |
| V-03 | O plano é validado por `validate_plan` e o risco por `assess_risk`, ambos do Control existente. |
| V-04 | Scope Guard: arquivo alterado fora do escopo aprovado ou em caminho protegido reprova. |
| V-05 | Test Integrity: teste apagado, menos asserções ou novo marcador de skip/only reprova. |
| V-06 | Git Reconciliation: baseline fora da história do HEAD, merge/rebase em andamento ou ledger inconsistente reprova. |
| V-07 | Risco pós-mudança acima do aprovado reprova e exige nova aprovação. |
| V-08 | Os comandos de teste do projeto rodam; saída diferente de zero reprova; stdout/stderr ficam em log com hash. |
| V-09 | Cada sensor gera Evidence do tipo sensor; a passagem para VERIFIED usa `require_sensor_coverage`. |
| V-10 | Se a árvore muda depois de VERIFIED, o próximo `check` invalida a verificação anterior antes de reverificar. |
| V-11 | `run` monta o prompt com requisito, critérios, escopo e proibições, e chama o agente configurado. |

## Fora do escopo

Publicação, que acontece por PR no GitHub (AD-008). HMAC, EvidenceCollector e invalidação por dependência. Grilling.

## Limites conhecidos

Os registros locais ficam em `.harness/state/` com o mesmo usuário do agente. Eles detectam erros do agente, mas não impedem um agente malicioso (AD-008). Test Integrity é heurístico (expressões regulares por linguagem).
