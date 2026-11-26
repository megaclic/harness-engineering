# Onda 2 Primeiro lote

O escopo autorizado cobre T1 a T3 do plano da Onda 2. Os contratos 0.1.0 da Onda 1 são a fonte estrutural. Correções de escopo exigem decisão registrada.

| ID | Comportamento exigido | Referência |
|---|---|---|
| CORE-01 | Quando receber um JSON, o Control deve rejeitar chaves duplicadas, validar um dos 18 tipos com o schema local, validar datas e calcular SHA-256 sobre bytes JCS. Se faltar schema ou ele estiver inválido, o Control deve indicar erro. | T1, AC-01 |
| CORE-02 | Quando verificar um plano, o Control deve resolver as referências por tipo, ID, hash, projeto e mudança. Deve rejeitar critério sem cobertura, comando desconhecido, dependência futura ou inexistente, fase não contígua e ciclo. Para um sensor, deve comparar os IDs do relatório com os IDs esperados fornecidos pelo Control. | T2, AC-01, AC-02 |
| CORE-03 | Quando receber uma transição, o registro deve validar sua origem, destino e posição na cadeia. Deve gravá-la de forma indivisível com a cabeça do histórico, rejeitar concorrência obsoleta e devolver a transição já gravada para replay idêntico. Deve reconstruir somente o estado confirmado após interrupção, rejeitar histórico inconsistente e exigir precondição confiável para transições com efeitos. | T3, AC-08 |

A comparação local do plano e a inspeção de registro são consultas. Autenticação humana, classificação de risco, execução e publicação pertencem aos lotes posteriores.
