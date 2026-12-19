# Banco de Gringotes

Bot global de Discord em Python, com economia mágica inspirada no universo de Harry Potter.

## Economia e regras atuais

- Saldo inicial: 100 Galeões no banco; carteira começa zerada.
- 1 Galeão = 17 Sicles = 493 Nuques.
- Depósitos e saques entre banco e carteira.
- Transferências com taxa padrão de 5%.
- Empréstimos com juros de 10% cobrados uma única vez; limite padrão de aprovação automática de 500 Galeões, configurável.
- Banco e carteira armazenam valores inteiros em Nuques.
- Recompensas são creditadas na mesma conta bancária e registradas no extrato.
- A economia e os rankings são globais: o titular mantém a mesma conta em todos os servidores.

## Comandos de barra implementados

**91 comandos estão registrados no código** (isso não significa que já foram publicados/sincronizados no Discord).

### Economia e administração financeira — 14
- `/balance` — consulta banco e carteira.
- `/deposit` — deposita da carteira no banco.
- `/withdraw` — saca do banco para a carteira.
- `/transfer` — transfere para outro usuário.
- `/loan` — solicita empréstimo; valores até o limite configurado são aprovados automaticamente.
- `/loanrequests` — lista solicitações pendentes (proprietário global).
- `/approveloan` — aprova uma solicitação (proprietário global).
- `/rejectloan` — recusa uma solicitação (proprietário global).
- `/repayloan` — paga empréstimo.
- `/loanstatus` — consulta dívida ou solicitação atual.
- `/statement` — consulta as últimas movimentações.
- `/adjustbalance` — ajuste administrativo, restrito ao proprietário global.
- `/auditlog` — consulta os últimos ajustes financeiros.
- `/economyreport` — relatório consolidado da economia global.

### Carreiras — 8
- `/careers` — apresenta os três departamentos.
- `/career` — mostra cargo, XP, expedientes e situação em um departamento.
- `/work` — realiza expediente em um departamento.
- `/promotion` — verifica requisitos e solicita promoção.
- `/workhistory` — consulta histórico profissional.
- `/staffdiscipline` — adverte, suspende, reintegra ou demite por departamento; proprietário global.
- `/justifyabsence` — registra justificativa temporária de ausência.
- `/staffrecords` — consulta o histórico profissional de um titular; proprietário global.

### Recompensas — 4
- `/rewards` — apresenta regras e valores das recompensas.
- `/dailyreward` — resgate diário com sequência consecutiva.
- `/weeklyreward` — resgate semanal após o mínimo de participações diárias.
- `/monthlyreward` — resgate mensal após o mínimo de participações diárias.

### Perfil, patrimônio e rankings — 6
- `/profile` — painel privado com contas, dívidas, patrimônio e resumo profissional.
- `/networth` — calcula patrimônio líquido (banco + carteira − dívidas ativas).
- `/richest` — ranking global dos dez maiores patrimônios líquidos.
- `/workrank` — ranking global de experiência e expedientes nas três carreiras.
- `/careerboard` — quadro de mérito por departamento, considerando vínculos ativos.
- `/myloans` — histórico dos empréstimos e solicitações do titular.

### Manutenção — 1
- `/backupdatabase` — gera e disponibiliza backup verificado; proprietário global.

### Administração global — 1
- `/adminpanel` — painel privado do proprietário com visão consolidada de contas, saldos, crédito, mercado, estoque oficial, atendimento e movimentações.
- `/setbotcolor` — define uma única cor hexadecimal persistente para todos os painéis.
- `/resetbotcolor` — remove a cor global e restaura os padrões individuais.

### Comércio mágico — 10
- `/shop` — apresenta o catálogo oficial de Gringotes e o acesso ao mercado entre jogadores.
- `/sellitem` — publica um anúncio global com item, descrição e preço definido pelo vendedor.
- `/marketplace` — lista anúncios ativos da economia global.
- `/buylisting` — compra um anúncio; pagamento e transferência do item são atômicos.
- `/cancellisting` — permite ao vendedor retirar o próprio anúncio.
- `/inventory` — consulta os itens recebidos em compras no mercado ou na loja oficial.
- `/catalogadd` — proprietário global cadastra produto, preço em Galeões e estoque inicial.
- `/catalogstock` — proprietário global repõe o estoque de um produto.
- `/catalogremove` — proprietário global desativa um produto sem apagar o histórico.
- `/buyshopitem` — compra produto oficial com quantidade e débito atômico.
- `/useitem` — consome um produto funcional do inventário e aplica seu efeito em uma carreira ativa.

As compras entre jogadores debitam o comprador e creditam o vendedor na mesma transação SQLite, registram os dois lados no extrato e impedem a venda duplicada do mesmo anúncio. A loja oficial usa catálogo separado, estoque, preço em Galeões, compra atômica, inventário e registro no extrato. Cadastro, reposição e desativação geram trilha administrativa. Três consumíveis são cadastrados automaticamente uma única vez: Poção de Recuperação (+10 de desempenho), Elixir de Aprendizagem (+100 XP) e Ampulheta de Turno (remove a espera do próximo expediente). O titular compra com `/buyshopitem`, consulta `/inventory` e utiliza com `/useitem`, selecionando um dos três departamentos. O item só é consumido quando o efeito é aplicado com sucesso; a utilização também é registrada no histórico profissional e no extrato. Não foi criada taxa de mercado, pois ainda não há uma taxa definida pelo proprietário.

### Atendimento — 5
- `/openrequest` — abre protocolo privado com assunto e descrição.
- `/myrequests` — acompanha os próprios protocolos e respostas.
- `/pendingrequests` — proprietário global consulta a fila de atendimento.
- `/answerrequest` — proprietário global registra uma resposta.
- `/closerequest` — titular encerra a própria solicitação; proprietário pode encerrar qualquer protocolo.

O sistema limita cada titular a cinco solicitações abertas/em atendimento, mantém histórico e impede respostas a protocolos encerrados.

## Três carreiras oficiais

1. Departamento Bancário.
2. Departamento de Manutenção.
3. Departamento de Serviços.

As carreiras são independentes: a mesma pessoa pode evoluir nas três. Os salários são pagos por expediente válido, há cooldown configurável por departamento e as promoções exigem XP, quantidade mínima de expedientes e desempenho. Os rankings somam a experiência das três carreiras, sem misturar os vínculos individuais. Sem expediente por 7 dias, há advertência automática; após 14 dias, suspensão automática. Uma justificativa de 1 a 14 dias pode ser registrada a cada 30 dias.

## Recompensas

Os resgates usam períodos UTC para manter o mesmo calendário em todos os servidores:
- Diária: uma vez por dia UTC; sequência consecutiva com bônus limitado.
- Semanal: uma vez por semana ISO, após pelo menos três resgates diários na semana.
- Mensal: uma vez por mês UTC, após pelo menos dez resgates diários no mês.
- Cada resgate usa restrição única no banco e transação atômica, impedindo pagamentos duplicados mesmo em chamadas simultâneas.
- Valores e requisitos podem ser configurados por variáveis de ambiente.

## Patrimônio e rankings

O patrimônio líquido atualmente considera somente os ativos financeiros existentes (banco e carteira) menos o saldo de empréstimos ativos. Os rankings são globais e somente de consulta. Cofres remunerados, propriedades, cartões, seguros e leilões ainda não fazem parte do cálculo. O mercado e inventário básicos já estão implementados; valores de itens não entram no patrimônio líquido.

## Personalização dos painéis

O proprietário pode definir uma cor única e persistente para todos os painéis com `/setbotcolor` (hexadecimal RGB, por exemplo `#DAA520`) e restaurar os padrões com `/resetbotcolor`. A escolha fica salva no SQLite e é carregada na inicialização. Sem uma cor global, cada painel usa as variáveis `*_PANEL_COLOR` do `.env` e seu fallback seguro. O intervalo entre expedientes também é configurável por `CAREER_COOLDOWN_HOURS`.

## Backups e recuperação

O bot cria um backup SQLite verificado ao ficar pronto e repete a operação a cada 24 horas. O padrão mantém 14 dias de cópias em `backups/`; o proprietário também pode solicitar uma cópia por `/backupdatabase`. O diretório é ignorado pelo Git. Para restaurar, desligue o bot e use `python scripts/restore_backup.py CAMINHO_DO_BACKUP --confirm`; a rotina valida integridade e substitui o banco configurado em `DATABASE_PATH`. Faça isso primeiro em staging. Nunca restaure com o bot ligado.

## Segurança de operações

Depósitos, saques, transferências, empréstimos, pagamentos e ajustes usam o ID único da interação do Discord como chave de idempotência. Uma repetição da mesma interação não executa o débito ou crédito novamente.

## Empréstimos e auditoria

O padrão é aprovar automaticamente solicitações de até 500 Galeões. Valores maiores ficam pendentes e só o proprietário global pode aprovar ou recusar com `/approveloan` ou `/rejectloan`; `/loanrequests` lista a fila. O relatório `/economyreport` mostra oferta monetária, empréstimos ativos e taxas acumuladas. `/auditlog` apresenta ajustes administrativos registrados.

## Segurança administrativa

A economia é global. Por isso, ser administrador de um servidor Discord não concede automaticamente poder para ajustar saldos. Configure `BOT_OWNER_ID` com o ID numérico do proprietário para habilitar ajustes financeiros, análise de empréstimos, relatórios, auditoria, administração e consulta de carreiras e download de backups. Sem esse valor, essas ações permanecem bloqueadas.

## Instalação

1. Use Python 3.10 ou superior.
2. Instale as dependências: `pip install -r requirements.txt`.
3. Copie `.env.example` para `.env`.
4. Configure `DISCORD_TOKEN` e `BOT_OWNER_ID` com valores válidos.
5. Para staging, configure `GUILD_ID`, mantenha `COMMAND_SYNC_MODE=guild` e `ALLOW_GLOBAL_COMMAND_SYNC=false`.
6. Execute `python bot.py` somente em ambiente de teste, depois de configurar todos os valores obrigatórios.

A sincronização de comandos é restrita a um servidor por padrão. A sincronização global exige `COMMAND_SYNC_MODE=global` e `ALLOW_GLOBAL_COMMAND_SYNC=true`, além de token e proprietário válidos. Isso evita publicar comandos globais por acidente.

Nunca publique o token do Discord. O arquivo `.env` e os bancos SQLite são ignorados pelo Git.

## Planejamento e estado

Consulte [docs/ROADMAP.md](docs/ROADMAP.md) para fases e regras pendentes, [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) para limites do banco e migração de escala, [docs/SECURITY.md](docs/SECURITY.md) para segurança operacional e [docs/STAGING.md](docs/STAGING.md) para o roteiro de teste funcional e restauração.

**Estado de validação:** a revisão anterior de 44 comandos concluiu a suíte de testes e CodeQL com sucesso. Esta revisão adiciona catálogo oficial, estoque, compras e novos testes automatizados; seus resultados de CI ainda precisam concluir. Ainda faltam inicialização com credenciais reais, sincronização e testes funcionais em um servidor Discord de staging, ensaio operacional de restauração e avaliação de escala. O bot não foi iniciado nem publicado. A branch `main` não é alterada.


## Governança, reputação e mundo mágico — primeira etapa

A extensão `commands/governance.py` acrescenta 13 comandos:
- `/centralbank` — indicadores de oferta monetária, titulares, dívida e taxas contabilizadas; somente leitura.
- `/councilreport` — relatório reservado ao proprietário do Conselho Econômico.
- `/reputation` e `/reputationadjust` — consulta e ajuste justificado de reputação, com auditoria e limites.
- `/reportcase` e `/casefile` — denúncia privada e consulta do próprio protocolo.
- `/investigationlist` e `/investigationupdate` — fila reservada e atualização fundamentada de casos.
- `/prophet` e `/publishnews` — leitura e publicação de matérias do Profeta Diário.
- `/seasonstatus`, `/seasonjoin` e `/seasoncreate` — temporadas globais com inscrição única por titular.

Os relatos são alegações, não provas de culpa. O denunciante só consulta seus próprios protocolos; a fila e as decisões são reservadas ao proprietário global. Casos encerrados não podem ser reabertos pelo comando de atualização. Ajustes de reputação são limitados a dez pontos por operação e sempre auditados. Temporadas não distribuem recompensas automaticamente; valores e critérios precisam ser aprovados e configurados separadamente.

Esta primeira etapa não implementa ainda o fluxo completo de tribunal com defesa e recurso, nem o mercado imobiliário, cartório contratual ou apólices. Esses módulos permanecem em desenvolvimento planejado e não devem ser considerados disponíveis.


### Registro imobiliário mágico — primeira entrega

A extensão `commands/estate.py` acrescenta cinco comandos:
- `/properties` — catálogo global de imóveis com preço e situação de titularidade.
- `/myproperties` — consulta privada das escrituras do titular.
- `/propertyadd` — cadastro administrativo com nome, descrição e preço definido pelo proprietário.
- `/propertyremove` — desativação de anúncio sem apagar a escritura ou o histórico.
- `/buyproperty` — aquisição com débito bancário, registro de titularidade e lançamento no extrato na mesma transação atômica.

Cada imóvel possui um único titular. A chave da interação protege contra compra repetida e concorrência. Não há taxa de transferência, aluguel, valorização ou imposto imobiliário inventado; revenda e contratos de locação dependem da próxima etapa.


### Cartório de Contratos — primeira entrega

A extensão `commands/contracts.py` acrescenta oito comandos:
- `/contractcreate` — cria proposta bilateral com termos e prazo.
- `/contractinbox` — lista propostas recebidas.
- `/contractaccept` e `/contractreject` — somente a parte destinatária pode aceitar ou recusar.
- `/contractcomplete` — cada parte confirma seu próprio cumprimento; a conclusão exige as duas confirmações.
- `/contractdispute` — qualquer parte pode abrir disputa fundamentada durante um contrato ativo.
- `/contractresolve` — decisão administrativa restrita ao proprietário global.
- `/contractlist` — consulta privada do histórico de contratos do titular.

O sistema não movimenta Galeões nem cria caução/escrow, multas ou juros. O prazo é registrado para acompanhamento, mas alertas e sanções automáticas ainda não estão habilitados. Toda criação, aceite, recusa, confirmação, disputa e decisão gera auditoria.


### Tribunal Financeiro — recursos

O fluxo de denúncias agora permite que o denunciante apresente um recurso fundamentado contra um caso encerrado. O proprietário global pode aceitar o recurso e reabrir a investigação ou rejeitá-lo mantendo a decisão original. Cada protocolo aceita um único recurso, e envio/decisão ficam auditados. O painel administrativo contabiliza recursos pendentes.


### Torneios e temporadas

A temporada ativa agora permite inscrição, lançamento administrativo e auditado de pontos, classificação dos dez primeiros e encerramento automático após a data final quando consultada ou quando uma nova temporada é criada. Os pontos são lançados apenas em participantes inscritos, sem premiação automática. Os critérios de pontuação e recompensas continuam sob controle administrativo.


### Seguradora Mágica — primeira entrega

A extensão `commands/insurance.py` oferece oito comandos: `/insuranceplans`, `/insurancecreate`, `/insurancefund`, `/policybuy`, `/mypolicies`, `/claimopen`, `/claimlist` e `/claimdecide`.

Os prêmios, limites de cobertura e prazos são definidos pelo proprietário ao cadastrar cada plano. A compra debita o prêmio e o credita ao fundo de seguros na mesma transação. O proprietário pode aportar recursos próprios à reserva. Sinistros exigem análise administrativa e só podem ser pagos quando a reserva possui saldo suficiente; a indenização é limitada à cobertura restante da apólice. Não há taxa ou cobertura padrão inventada.
