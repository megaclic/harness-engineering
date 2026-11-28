# Onda 2 Segundo lote

O lote cobre T5, T6 e T7 da Onda 2. A validação roda localmente com identidades, políticas, comandos e destinos de teste.

| Critério | Resultado esperado |
|---|---|
| AC-03, AC-05 · T5 | Conceder efeitos somente após ato verificável de operador habilitado, vinculado à solicitação exata. Conferir fase, escopo, época, prazo, revogação e risco na hora do efeito. Recusar escalonamentos e risco indeterminado até satisfazer as condições do Control. |
| AC-04 · T6 | Invalidar versões por dependência, preservar provas independentes do destino e retornar ao primeiro estágio afetado. Restaurar conteúdo não reativa os atos invalidados. |
| AC-06 · T7 | Capturar diretamente do backend o término e os fluxos do comando, vinculando contexto e snapshots. Aceitar fluxo vazio completo. Recusar prova incompleta, vencida por invalidação ou de outro candidato. |

T5 usa uma chave local por operador, provisionada fora do alcance do Agent, e autentica o ato sobre a solicitação exibida. T7 recebe um executor controlado que usa um identificador do catálogo. A separação por identidade do sistema e os executores em VM serão qualificados em T8 e T9.
