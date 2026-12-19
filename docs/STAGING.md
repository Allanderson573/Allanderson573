# Validação em servidor Discord de staging

Este procedimento usa um aplicativo Discord e um banco SQLite separados. Não use o token, servidor ou banco da produção.

## 1. Criar o ambiente de teste

1. Crie um aplicativo e um bot de teste no Discord Developer Portal.
2. Convide-o somente para um servidor de teste, com os escopos `bot` e `applications.commands`.
3. Conceda apenas as permissões necessárias para visualizar canais e enviar mensagens/embeds.
4. Copie `.env.example` para `.env` e configure os valores abaixo. Nunca envie o token ao GitHub, ao chat ou a terceiros.

```dotenv
DISCORD_TOKEN=TOKEN_DO_BOT_DE_TESTE
GUILD_ID=ID_DO_SERVIDOR_DE_TESTE
COMMAND_SYNC_MODE=guild
ALLOW_GLOBAL_COMMAND_SYNC=false
BOT_OWNER_ID=SEU_ID_DE_USUARIO
DATABASE_PATH=staging/gringotes-staging.sqlite3
BACKUP_DIR=staging/backups
BACKUP_RETENTION_DAYS=14
```

O diretório `staging/` deve permanecer fora do Git. O banco de teste não deve ser uma cópia gravável do banco de produção.

## 2. Instalar e iniciar manualmente

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m compileall -q .
python -m unittest discover -s tests -v
python bot.py
```

Com `COMMAND_SYNC_MODE=guild` e `GUILD_ID` definidos, os comandos são sincronizados apenas no servidor de teste. O modo `guild` é o padrão e falha fechado se o ID estiver ausente ou inválido. Não remova essa variável para o teste inicial.

A publicação global exige duas escolhas explícitas: `COMMAND_SYNC_MODE=global` e `ALLOW_GLOBAL_COMMAND_SYNC=true`. Não use essas opções no staging; elas só devem ser ativadas quando o proprietário aprovar a publicação global. O processo também recusa iniciar sem `DISCORD_TOKEN` e `BOT_OWNER_ID` válidos.

## 3. Roteiro funcional

- `/balance`: confirmar 100 Galeões no banco e carteira zerada na primeira utilização.
- `/deposit` e `/withdraw`: testar saldo insuficiente, valor inválido e transferência entre carteira/cofre.
- `/transfer`: testar taxa de 5%, destinatário bot, auto-transferência e saldo insuficiente.
- `/loan`: testar valor abaixo e acima do limite; a solicitação alta não pode creditar antes da aprovação.
- `/loanrequests`, `/approveloan`, `/rejectloan` e `/loanstatus`: validar o fluxo administrativo e a consulta do titular.
- `/repayloan`: testar pagamento parcial, quitação e tentativa de pagar mais que a dívida.
- `/dailyreward`, `/weeklyreward` e `/monthlyreward`: validar bloqueios de período e critérios de participação.
- `/work`, `/career`, `/promotion` e `/workhistory`: testar cooldown e progressão independente nos três departamentos.
- `/justifyabsence` e `/staffdiscipline`: validar justificativa, advertência, suspensão e reintegração.
- `/adjustbalance`, `/auditlog`, `/economyreport` e `/staffrecords`: confirmar que só o ID configurado em `BOT_OWNER_ID` tem acesso.
- `/backupdatabase`: gerar um arquivo e verificar se está íntegro.

Registre os resultados, o horário, a versão do commit e qualquer erro. Não teste ações destrutivas em dados reais.

## 4. Teste de restauração

Faça isso somente em staging:

1. Desligue o processo do bot.
2. Escolha um arquivo de backup verificado.
3. Execute:

```bash
python scripts/restore_backup.py staging/backups/ARQUIVO.sqlite3 --confirm
```

4. Inicie o bot novamente e confira saldos, empréstimos, extratos e carreiras.
5. Guarde o registro do teste de restauração.

A restauração substitui o banco configurado em `DATABASE_PATH`. Nunca execute o comando com o bot ligado.

## 5. Critérios para aprovar produção

- Todos os testes automatizados e CodeQL sem falhas.
- Fluxos funcionais e permissões conferidos em staging.
- Backup e restauração demonstrados em staging.
- Política de vencimento/multa de empréstimo formalmente decidida antes de ativar cobranças.
- Banco e backup de produção persistentes, protegidos e com cópia fora do host.
- Plano de monitoramento, recuperação e rollback documentado.
- Aprovação expressa do proprietário antes de qualquer publicação.
