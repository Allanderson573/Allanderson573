# Segurança operacional — Banco de Gringotes

## Segredos e acesso

- Nunca versionar .env, token Discord, credenciais de banco ou chaves de backup.
- Nunca enviar tokens pelo chat, issue, pull request ou mensagem de log.
- Se um token for exposto, revogue-o no Developer Portal e gere outro imediatamente.
- Configure BOT_OWNER_ID com o ID numérico do proprietário global.
- Administradores de servidores Discord não recebem privilégios financeiros por serem administradores locais.
- Conceda ao bot somente as permissões Discord necessárias; evite o privilégio Administrator.

## Sincronização de comandos

O modo padrão é COMMAND_SYNC_MODE=guild, exigindo um GUILD_ID válido. Assim, comandos ficam limitados ao servidor de staging.

A sincronização global exige simultaneamente:
- COMMAND_SYNC_MODE=global
- ALLOW_GLOBAL_COMMAND_SYNC=true

O processo também recusa iniciar sem token e ID do proprietário válidos. Não habilite sincronização global durante testes.

## Proteção financeira

- Usar Nuques inteiros, nunca ponto flutuante.
- Manter cada mutação dentro de transação atômica.
- Usar chave de idempotência ou restrição única em toda ação repetível.
- Validar limites, destinatário, conta, taxa e saldo antes de confirmar.
- Não confirmar sucesso ao usuário antes do commit.
- Preservar extrato, auditoria e histórico de carreira.
- Não automatizar multas de empréstimo até existir política de taxa, vencimento, tolerância e cobrança aprovada.

## Banco e backups

- Manter o SQLite em disco local persistente, fora de diretórios públicos.
- Não executar múltiplas instâncias gravadoras sobre o mesmo arquivo.
- Em sistemas POSIX, backups gerados pelo bot recebem permissão de arquivo 0600.
- Cada backup é verificado quanto à integridade, ao esquema mínimo e à consistência de saldos, empréstimos, recompensas e carreiras.
- A CI executa CodeQL, Dependabot e auditoria de vulnerabilidades das dependências com pip-audit.
- Restauração exige bot desligado, arquivo verificado e confirmação explícita.
- Manter ao menos uma cópia externa, protegida e criptografada antes de produção.
- Testar a restauração em staging; nunca experimentar com a única cópia de produção.

## Resposta a incidentes

1. Desligar o processo afetado e impedir novas gravações.
2. Revogar tokens/credenciais potencialmente expostos.
3. Preservar logs, auditoria e cópias do banco sem sobrescrever evidências.
4. Identificar o último backup íntegro e verificar o escopo do incidente.
5. Restaurar somente em ambiente isolado e reconciliar saldos e empréstimos.
6. Comunicar os responsáveis e documentar causa, impacto e correção.
7. Retomar o serviço apenas após testes e autorização do proprietário.

## Limites conhecidos antes da produção

- Login e permissões Discord ainda precisam de staging real.
- SQLite atende uma instância; PostgreSQL é o próximo passo para escala horizontal.
- Backups locais precisam de cópia externa e teste operacional de recuperação.
- Monitoramento, alertas e plano de hospedagem persistente precisam ser definidos.
