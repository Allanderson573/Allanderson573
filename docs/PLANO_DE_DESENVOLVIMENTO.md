# Banco de Gringotes — Plano de desenvolvimento

Este documento organiza a expansão do bot. O projeto permanece em desenvolvimento e **não deve ser colocado online** até que os testes e a configuração sejam aprovados.

## Regras já definidas
- Saldo inicial: 100 Galeões na conta bancária.
- Carteira inicial: 0.
- Transferências entre bruxos: taxa de 5%.
- Conversão: 1 Galeão = 17 Sicles = 493 Nuques; 1 Sicle = 29 Nuques.
- Valores financeiros armazenados como Nuques inteiros.
- Juros de empréstimo atualmente configurados em 10%; revisar limites, prazos e multas antes de ativar o sistema avançado.

## Funcionalidades escolhidas

1. **Poupança:** depósitos, resgates, saldo separado e juros periódicos configuráveis.
2. **Empregos mágicos:** catálogo de profissões, requisitos, expediente e pagamento.
3. **Recompensa diária:** resgate com intervalo controlado, histórico e prevenção de repetição.
4. **Ranking:** classificação por patrimônio, com regras claras sobre quais contas entram no cálculo.
5. **Loja mágica:** catálogo de produtos, estoque, preços e compras.
6. **Propriedades:** compra, venda e administração de casas, terrenos e estabelecimentos.
7. **Empréstimos avançados:** limite por usuário, prazo, juros, parcelas e multas configuráveis.
8. **Cofres pessoais:** armazenamento separado e regras de acesso.
9. **Transferências:** confirmação, taxa de 5%, recibos, histórico e proteção contra auto transferência.
10. **Painel administrativo:** configurações, auditoria, ajustes e ferramentas de moderação econômica.
11. **Níveis:** XP, progressão e desbloqueios.
12. **Missões:** tarefas, objetivos, prazo e recompensas.

## Ordem de implementação

### Etapa 1 — Fundação financeira
- Criar ledger de lançamentos para que toda entrada, saída e taxa tenha contrapartida.
- Criar tesouraria do banco para receber taxas e pagamentos, sem dinheiro desaparecer.
- Separar banco, carteira, poupança e cofres.
- Padronizar transações atômicas e validação de saldos.
- Garantir idempotência e proteção contra comandos repetidos.

### Etapa 2 — Economia diária
- Recompensa diária.
- Empregos e salários.
- Ranking de patrimônio.

### Etapa 3 — Comércio e patrimônio
- Loja, inventário e compras.
- Propriedades, compra e venda.

### Etapa 4 — Progressão
- XP e níveis.
- Missões e recompensas.

### Etapa 5 — Crédito e administração
- Empréstimos com prazos e multas.
- Painel administrativo e auditoria ampliada.

## Estrutura de dados planejada
- accounts: banco e carteira por usuário.
- savings: saldo e configurações de poupança.
- vaults: cofres pessoais e seus saldos.
- ledger_entries: lançamentos contábeis imutáveis.
- transactions: recibos e histórico legível.
- treasury: saldo do banco e destino de taxas/pagamentos.
- jobs, job_shifts: profissões e períodos trabalhados.
- daily_claims: controle de recompensas.
- shop_items, inventory, purchases: loja e itens.
- properties, property_ownership: imóveis.
- loans, loan_installments: empréstimos e parcelas.
- user_progress: XP e níveis.
- missions, user_missions: missões e progresso.
- admin_audit: trilha de auditoria administrativa.

## Decisões que devem ser configuráveis
Não fixar valores sem validação do administrador do servidor: recompensa diária, salários, juros da poupança, periodicidade dos juros, limites de empréstimo, prazo, multa, catálogo, preços, XP e recompensas de missões.

## Critérios mínimos antes de colocar online
- Testes de depósito, saque, transferência, taxas, poupança, empréstimos e compras.
- Testes simultâneos para impedir saldo negativo e duplicação de recompensas.
- Migrações de banco de dados sem apagar dados existentes.
- Permissões administrativas verificadas no servidor.
- Token apenas em variável de ambiente; nunca no Git.
- Backup e instruções de restauração do SQLite.
