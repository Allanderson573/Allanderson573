# Banco de Gringotes

Bot global de Discord em Python para administrar uma única economia fictícia compartilhada entre todos os servidores onde estiver instalado. Contas, Galeões, cofres e contratos pertencem ao cliente global; canais e configurações comunitárias podem variar por servidor. O projeto permanece em desenvolvimento até autorização expressa do Diretor-Geral.

## Serviços implementados

- Conta bancária e carteira separadas, com saldo inicial de 100 Galeões no banco.
- Depósitos, saques e transferências; tarifa padrão de 5% destinada à Tesouraria.
- Poupança com rendimento mensal padrão de 1%, condicionado à disponibilidade integral da Tesouraria.
- Cofres pessoais padrão, reforçados e encantados; até três por cliente.
- Loja mágica com catálogo, compras transacionais e inventário individual.
- Empregos mágicos, salários por expediente e recompensa diária.
- Crédito com juros únicos de 10%, até três parcelas, multa única de 5% por parcela vencida e aprovação híbrida.
- Tesouraria com aportes, reservas e registros.
- Extrato, ajustes administrativos auditados e ledger de partidas balanceadas.
- Controles persistentes de manutenção seletiva e pausa geral de emergência.

Todos os valores são armazenados como Nuques inteiros: 1 Galeão = 17 Sicles = 493 Nuques.

## Comandos dos clientes

- Banco: `/balance`, `/deposit`, `/withdraw`, `/transfer`, `/statement`.
- Poupança: `/savings`, `/savingsdeposit`, `/savingswithdraw`.
- Crédito: `/loan`, `/mycredit`, `/payloan`, `/creditlimit`.
- Economia: `/dailyreward`, `/jobs`, `/choosejob`, `/work`.
- Cofres: `/openvault`, `/vaults`, `/vaultdeposit`, `/vaultwithdraw`.
- Comércio: `/shop`, `/buyitem`, `/inventory`.

## Comandos exclusivos do Diretor-Geral

- Crédito e Tesouraria: `/pendingloans`, `/decideloan`, `/treasury`, `/fundtreasury`.
- Administração financeira: `/adjustbalance`, `/ledgercheck` (auditoria de partidas contábeis).
- Manutenção seletiva: `/modulecontrol`.
- Pausa geral: `/emergencystop`.
- Consulta de controles: `/bankcontrols`.

O Diretor-Geral é identificado globalmente pelo ID numérico configurado em `DIRECTOR_USER_ID`, independentemente de quem seja proprietário ou administrador do servidor Discord atual. Se a variável estiver ausente ou inválida, os comandos exclusivos da Diretoria negam acesso. As operações de administração e manutenção são registradas em auditoria. Administradores auxiliares não recebem autoridade automaticamente.

## Controles de segurança

- Cada departamento pode ser colocado em manutenção ou reativado pelo Diretor-Geral.
- A pausa geral de emergência bloqueia novas operações financeiras protegidas.
- Os controles são persistidos no SQLite e as alterações registram responsável, estado anterior, novo estado, justificativa e horário.
- Os módulos verificam os controles durante a transação, e não apenas na interface do Discord.
- Operações financeiras usam transações SQLite e lançamentos no ledger.
- Multas de crédito têm registro próprio e proteção contra aplicação duplicada.


## Trava de inicialização

O projeto não conecta ao Discord nem sincroniza comandos por padrão. `ENABLE_BOT` assume `false`; somente defina `ENABLE_BOT=true` após autorização expressa do Diretor-Geral e depois de concluir homologação, credenciais e infraestrutura. Ter `DISCORD_TOKEN` configurado, por si só, não inicia o bot.

## Instalação e configuração

1. Use Python 3.10 ou superior.
2. Execute `pip install -r requirements.txt`.
3. Copie `.env.example` para `.env` e configure `DISCORD_TOKEN` e `DIRECTOR_USER_ID` (ID numérico Discord do Diretor-Geral global).
4. Opcionalmente configure `GUILD_ID`, `TRANSFER_FEE_PERCENT`, `LOAN_INTEREST_PERCENT` e `SAVINGS_RATE_BPS`. `GUILD_ID` controla sincronização de comandos de teste; não cria uma economia separada.
5. Execute `python bot.py`.

O banco SQLite é criado automaticamente. Nunca publique o token do Discord. As rotinas automáticas dependem do bot permanecer em execução; disponibilidade 24 horas exige hospedagem apropriada.

## Testes

```bash
python -m unittest discover -s tests -v
python -m compileall -q .
```

O GitHub Actions executa os testes e a compilação na branch de desenvolvimento.


## Arquitetura global

Consulte [`docs/ARQUITETURA_GLOBAL.md`](docs/ARQUITETURA_GLOBAL.md) para identidade bancária global, separação entre dados financeiros e configurações por servidor, autorização da Diretoria, regras de economia compartilhada e caminho de escala para PostgreSQL.

## Plano de evolução integral

Consulte [`docs/PLANO_DE_EVOLUCAO_INTEGRAL.md`](docs/PLANO_DE_EVOLUCAO_INTEGRAL.md) para a estratégia de melhorias em segurança, economia, automação, experiência, administração e novos serviços, com prioridades e critérios de conclusão.

## Guia de experiência e comandos

Consulte [`docs/GUIA_DE_COMANDOS_E_EXPERIENCIA.md`](docs/GUIA_DE_COMANDOS_E_EXPERIENCIA.md) para o padrão de mensagens, melhorias propostas para cada comando, ideias de evolução e prioridades de execução.


## Auditoria integral e plano de execução

Consulte [`docs/AUDITORIA_INTEGRAL_E_PLANO_DE_EXECUCAO.md`](docs/AUDITORIA_INTEGRAL_E_PLANO_DE_EXECUCAO.md) para a matriz completa de revisão de comandos, finanças, segurança, dados, automações, experiência, infraestrutura, testes e critérios de conclusão.

## Estado do projeto

O bot permanece offline e não está liberado para produção. Ainda são necessários testes ampliados de concorrência e integração, revisão de todas as operações financeiras, backup e restauração, revisão final de permissões, documentação de implantação e hospedagem. A branch principal não deve ser alterada sem autorização.

### Mercado Bruxo
- `/marketplace`: veja anúncios ativos.
- `/sellitem`: reserve artigos do inventário e publique um anúncio.
- `/buylisting`: compre um anúncio; o pagamento é transferido ao vendedor.
- `/cancellisting`: cancele seu anúncio e recupere os artigos reservados.

O mercado não permite comprar o próprio anúncio, vender itens que não possui ou concluir duas compras do mesmo anúncio. O módulo pode ser suspenso pela Diretoria usando o controle de departamentos.

### Propriedades Bruxas
- `/properties`: catálogo de imóveis.
- `/buyproperty`: aquisição debitada da conta bancária.
- `/myproperties`: consulta das escrituras registradas.

Cada cliente pode adquirir uma unidade de cada tipo. A compra é transacional e registrada no livro-razão; não há venda ou aluguel automático nesta primeira versão.

### Patrimônio e classificação
- `/richest`: classificação dos dez maiores patrimônios.
- `/networth`: patrimônio individual somando banco, carteira, poupança, cofres e valor de aquisição de imóveis.

### Progressão
- `/profile`: nível e experiência calculados pelo histórico real de atividades.
- `/achievements`: marcos desbloqueados por atividades, empregos, cofres, propriedades e crédito.
- A experiência é derivada do livro de transações; não existe comando para fabricar XP.

### Salão de Leilões
- `/auctionhouse`: veja os leilões ativos.
- `/createauction`: reserve artigos do inventário e abra um leilão por 1 a 168 horas.
- `/bidauction`: faça um lance com valor reservado em custódia.
- `/settleauction`: liquide manualmente um leilão encerrado.
- Um processo automático verifica leilões vencidos a cada cinco minutos. Lances superados são devolvidos; o vencedor recebe os artigos e o vendedor recebe o pagamento.

### Missões Diárias
- `/quests`: veja atividades diárias e o estado de cada missão.
- `/claimquest`: resgate XP somente após a atividade correspondente estar registrada.
- Cada missão só pode ser resgatada uma vez por dia. O XP é somado ao perfil e não cria dinheiro na economia.

### Atendimento dos Duendes
- `/openrequest`: abra uma solicitação privada por categoria, assunto e descrição.
- `/myrequests`: acompanhe respostas e situação dos seus pedidos.
- `/closerequest`: encerre uma solicitação própria.
- `/pendingrequests`, `/answerrequest`: ferramentas exclusivas do Diretor-Geral; respostas podem ser enviadas por mensagem privada e ficam salvas no histórico.
- Limite de três solicitações simultâneas por cliente, com bloqueio de novas solicitações durante manutenção do departamento.

### Administração e comunicação
- `/adminpanel`: painel privado com indicadores agregados, tesouraria, atendimentos, auditoria, estado dos departamentos e integridade contábil.
- `/prophet`: boletim público com estatísticas agregadas das últimas 24 horas, sem expor saldos ou movimentações individuais.

### Backups e monitoramento
- O banco SQLite recebe uma cópia consistente na inicialização e, depois, a cada 24 horas.
- A retenção local padrão é de 14 dias; configure `BACKUP_DIR` e `BACKUP_RETENTION_DAYS` no ambiente.
- Os arquivos de backup ficam fora do Git e recebem permissões restritas quando o sistema operacional permite.
- O monitoramento verifica a integridade do SQLite e o equilíbrio do livro-razão a cada 15 minutos.
- `/healthcheck` e o painel administrativo mostram os indicadores de integridade apenas ao Diretor-Geral.
- Backups locais não substituem cópias externas: a hospedagem de produção ainda precisa de armazenamento externo, monitoramento de processo e política de recuperação testada.

### Eventos e torneios
- `/createevent`: Diretor-Geral cria um evento com data ISO 8601 e fuso horário explícito, descrição e limite de participantes.
- `/events`: consulte o calendário público.
- `/joinevent` e `/leaveevent`: gerencie sua inscrição enquanto as inscrições estiverem abertas.
- `/closeevent`: Diretor-Geral encerra as inscrições.
- Inscrições são transacionais, limitadas pela capacidade e impedem duplicidade. O módulo pode ser colocado em manutenção separadamente.

### Verificação operacional
- `/healthcheck`: Diretor-Geral verifica SQLite, contas, movimentações e divergências do livro-razão.
- `/adminpanel`: inclui o estado de saúde do banco de dados.

### Reputação comercial
- `/reviewtrade`: avalie uma negociação concluída no Mercado Bruxo.
- `/reputation`: consulte a média e comentários recentes de um cliente.
- Apenas comprador e vendedor de um anúncio concluído podem avaliar a contraparte; cada participante pode avaliar cada negócio uma única vez.
- Avaliações não podem ser editadas nem removidas por comandos, reduzindo manipulação e avaliações repetidas.

### Impostos mágicos
- `/taxstatus`: consulte as taxas vigentes.
- `/taxconfig`: Diretor-Geral configura taxas para vendas no mercado e em leilões usando pontos-base (100 pontos-base = 1%).
- As taxas começam em **0%**, portanto não alteram os valores atuais até decisão explícita da Diretoria.
- A cobrança é calculada sobre o valor bruto da venda, descontada do vendedor e creditada à Tesouraria no mesmo evento contábil. Comprador continua pagando o valor anunciado/lance.
- Toda alteração fica auditada e só vale para transações futuras; não existe cobrança retroativa.

### Hospedagem com Docker
- O repositório inclui `Dockerfile` e `docker-compose.yml`, com usuário sem privilégios, reinicialização automática, volumes persistentes e verificação de saúde do SQLite.
- Configure `.env` com `DISCORD_TOKEN` e `GUILD_ID`; nunca publique esse arquivo.
- Inicie com `docker compose up -d --build` e acompanhe com `docker compose logs -f gringotes`.
- Os volumes `gringotes-data` e `gringotes-backups` preservam dados entre atualizações do container. `docker compose down -v` apaga esses volumes e deve ser evitado.
- Para funcionamento 24/7, escolha uma hospedagem que mantenha containers ativos e volumes persistentes. Planos gratuitos podem suspender serviços; o repositório não consegue garantir disponibilidade do provedor.
- O deploy ainda não foi executado. É necessário configurar o token e escolher/autorizar a hospedagem.

### Cartão virtual interno
- `/issuecard`: emita um cartão virtual vinculado à conta bancária.
- `/mycard`: consulte estado, limite e utilização diária.
- `/lockcard` e `/unlockcard`: bloqueie ou reative o cartão.
- `/cardlimit`: configure um limite diário de 0 a 100 Galeões.
- `/cardbuy`: compre artigos da loja debitando a conta bancária, com limite diário e lançamento contábil.
- O cartão é exclusivo da economia do Discord: não possui número de pagamento real, não processa compras externas e não armazena dados de cartão bancário verdadeiro.

### Seguro patrimonial
- `/insuranceconfig`: Diretor-Geral define percentual do prêmio, percentual de cobertura e validade da apólice.
- `/insuranceinfo`: consulte as condições vigentes.
- `/insureproperty` e `/mypolicies`: contrate e consulte apólices para imóveis próprios.
- `/fileclaim`: solicite indenização; o pedido fica pendente e não gera pagamento automático.
- `/pendingclaims` e `/decideclaim`: Diretor-Geral analisa, aprova ou recusa sinistros.
- O sistema inicia desativado até a Diretoria definir as condições. Indenizações exigem saldo suficiente na Tesouraria, ficam no livro-razão e cada apólice só pode receber uma indenização aprovada.

### Recuperação de backup
- Pare o bot antes de restaurar.
- Execute `python restore_backup.py backups/ARQUIVO.sqlite3`; confirme digitando `RESTORE`.
- A ferramenta valida a cópia, preserva o banco anterior em um arquivo `.pre-restore-*.sqlite3` e só então substitui o banco.
- Em Docker, execute dentro do container com o volume montado e informe `--database /app/data/gringotes.db`.
