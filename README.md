# Banco de Gringotes

Bot de Discord em Python com economia inspirada no universo de Harry Potter.

## Recursos
- Saldo inicial de 100 Galeões no banco e carteira zerada.
- Banco e carteira separados.
- Depósitos, saques e transferências com taxa padrão de 5%.
- Empréstimos com juros simples padrão de 10%, configuráveis.
- Extrato e ajustes administrativos auditados.
- Valores guardados em Nuques inteiros: 1 Galeão = 17 Sicles = 493 Nuques.

## Instalação
1. Use Python 3.10 ou superior.
2. Execute: pip install -r requirements.txt
3. Copie .env.example para .env e preencha DISCORD_TOKEN.
4. Execute: python bot.py

O SQLite é criado automaticamente. Nunca publique seu token do Discord.
