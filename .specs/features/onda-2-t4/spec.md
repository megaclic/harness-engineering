# Onda 2 Classificador de risco

Quando o Control fornecer a política efetiva, o mínimo da política central fixada e os resultados de suas regras, o classificador deve devolver um `RiskAssessment` determinístico. Ele aplica o maior piso entre o central, o da política efetiva, os resultados positivos aplicáveis e o nível já atingido na mesma época.

Quando faltar um resultado obrigatório, ou ele for indeterminado, o classificador deve emitir o sinal `unknown` e retornar `Critical` com `blocking: true`. Resultados opcionais desconhecidos ficam visíveis no registro. Um ponto de controle sem regras aplicáveis gera erro explícito, pois o contrato requer pelo menos um sinal.

O Control fornece o nível central e a última avaliação confirmada. O classificador valida seu escopo e usa a fase `plan` no planejamento, `execution` na execução e verificação, e `publication` na publicação. As autorizações associadas ao risco são responsabilidade de T5. A validação de entradas usa os contratos fixados na Onda 1.
