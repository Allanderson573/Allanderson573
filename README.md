# Banco de Gringotes

Bot de Discord em Python com uma economia fictícia inspirada no universo bruxo de Harry Potter. O projeto tem uma única sede bancária e permanece em desenvolvimento até aprovação do Diretor-Geral.

## Recursos implementados
- Saldo inicial de 100 Galeões no banco e carteira zerada.
- Banco, carteira e poupança separados.
- Depósitos, saques e transferências com tarifa padrão de 5%, creditada à Tesouraria.
- Poupança com rendimento mensal padrão de 1%, condicionado à cobertura da Tesouraria.
- Departamento de Crédito com juros únicos de 10%, até três parcelas, multa de 5% por parcela vencida e aprovação híbrida.
- Limite de crédito calculado pelo histórico, com faixa automática até 50 Galeões e limite extraordinário de 200 Galeões sujeito à Diretoria.
- Tesouraria com reserva, aporte voluntário do Diretor-Geral e registros.
- Extrato e ajustes administrativos auditados.
- Valores guardados em Nuques inteiros: 1 Galeão = 17 Sicles = 493 Nuques.

## Comandos dos clientes
- `/balance`, `/deposit`, `/withdraw`, `/transfer`, `/statement`
- `/savings`, `/savings_deposit`, `/savings_withdraw`
- `/loan valor parcelas`, `/my_credit`, `/pay_loan`, `/credit_limit`

- `/daily_reward`, `/jobs`, `/choose_job`, `/work`\n- `/open_vault`, `/vaults`, `/vault_deposit`, `/vault_withdraw`\n\n## Comandos exclusivos do Diretor-Geral
- `/pending_loans` e `/decide_loan`
- `/treasury` e `/fund_treasury`
- `/adjust_balance`

O Diretor-Geral é identificado como proprietário do servidor Discord. Administradores auxiliares não aprovam empréstimos nem realizam ajustes extraordinários de saldo.

## Cofres pessoais\n- Cada cliente pode abrir até três cofres: padrão, reforçado ou encantado.\n- Cofres têm saldos separados, depósitos a partir da conta bancária e resgates de volta à conta.\n- Não há tarifas nem rendimento automático nos cofres nesta etapa.\n- Os saldos são privados e somente o proprietário pode movimentá-los.\n\n## Recompensas e profissões\n- Recompensa diária aleatória de 1 a 3 Galeões, com intervalo de 24 horas.\n- Profissões disponíveis: fabricante de varinhas, curandeiro, auror, herbologista, magizoologista e comerciante.\n- Salários por expediente variam de 2 a 5 Galeões, com intervalo de 20 horas.\n- Recompensas e salários são pagos pela Tesouraria; se não houver fundos, a operação não é realizada.\n\n## Regras do crédito
- Juros de 10% cobrados uma única vez sobre o principal.
- De uma a três parcelas com vencimentos em intervalos de 30 dias.
- Multa de 5% aplicada uma única vez à parcela vencida.
- A quitação antecipada é permitida.
- O pedido automático só é aprovado se estiver dentro do limite individual, não ultrapassar 50 Galeões e houver reserva suficiente.
- Pedidos maiores aguardam decisão do Diretor-Geral. Nenhum valor é liberado antes da aprovação.
- A Tesouraria precisa ter fundos para liberar qualquer empréstimo. O principal é debitado da reserva e os pagamentos retornam a ela.
- A cobrança automática aplica a multa e atualiza o contrato; não confisca dinheiro da carteira do cliente.

## Instalação
1. Use Python 3.10 ou superior.
2. Execute `pip install -r requirements.txt`.
3. Copie `.env.example` para `.env` e preencha `DISCORD_TOKEN`.
4. Opcionalmente configure `GUILD_ID`, `ADMIN_ROLE_ID`, `TRANSFER_FEE_PERCENT`, `LOAN_INTEREST_PERCENT` e `SAVINGS_RATE_BPS`.
5. Execute `python bot.py`.

O SQLite é criado automaticamente. Nunca publique seu token do Discord. A rotina automática depende do processo do bot permanecer em execução; para disponibilidade contínua será necessário configurar hospedagem externa.

## Testes
- `python -m unittest discover -s tests -v`
- `python -m compileall -q .`

O GitHub Actions executa esses comandos a cada atualização da branch de desenvolvimento.

## Estado
O bot ainda não está online nem pronto para produção. Antes de abrir o banco, devem ser concluídos testes de integração e concorrência, backup/restauração, validação de permissões, painel administrativo e configuração de hospedagem. A branch principal não deve ser alterada sem autorização.
