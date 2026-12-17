# Banco de Gringotes — Plano integrado de desenvolvimento

O projeto permanece em desenvolvimento e **não deve ser colocado online** até que os testes, a configuração e a aprovação do administrador sejam concluídos.

## Regras já definidas
- Saldo inicial: 100 Galeões na conta bancária.
- Carteira inicial: 0.
- Transferências entre bruxos: taxa de 5%.
- Conversão: 1 Galeão = 17 Sicles = 493 Nuques; 1 Sicle = 29 Nuques.
- Valores financeiros armazenados como Nuques inteiros.
- Juros de empréstimo atualmente configurados em 10%; limites, prazos, parcelas e multas ainda precisam de configuração.
- Nenhuma taxa, imposto ou pagamento pode desaparecer: todo movimento deve ter origem e destino contábil.

## Catálogo de funcionalidades — 24 sistemas

### Banco e serviços financeiros
1. **Poupança:** depósitos, resgates, saldo separado e juros periódicos configuráveis.
2. **Cofres pessoais e especiais:** cofres com categorias, níveis de segurança, capacidade e benefícios. Os cofres especiais podem exigir nível, missão ou pagamento; as regras não podem bloquear indevidamente o acesso ao dinheiro.
3. **Transferências:** envio entre bruxos, taxa de 5%, confirmação, recibos, histórico e proteção contra auto transferência.
4. **Cartão bancário:** cartão virtual do servidor, vinculado à conta, com ativação, bloqueio, limites e histórico. Não armazenar dados reais de cartões.
5. **Empréstimos avançados:** limite por usuário, prazo, juros, parcelas, vencimentos e multas configuráveis.

### Economia e tributação
6. **Empregos mágicos:** catálogo de profissões, requisitos, expediente e pagamento.
7. **Recompensa diária:** resgate com intervalo controlado, histórico e prevenção de repetição.
8. **Impostos mágicos:** taxas configuráveis por tipo de operação, com transparência, recibo e destino para a tesouraria. Não aplicar cobrança retroativa.
9. **Ranking:** classificação por patrimônio, com regra explícita sobre quais saldos e ativos entram no cálculo.

### Comércio e patrimônio
10. **Loja mágica:** catálogo, estoque, preços e compras.
11. **Mercado entre jogadores:** anúncios, ofertas, compra, cancelamento, expiração e liquidação segura.
12. **Leilões:** lances, prazo, incremento mínimo, encerramento automático e liquidação protegida contra lances inválidos.
13. **Propriedades:** compra, venda e administração de casas, terrenos e estabelecimentos.
14. **Seguro patrimonial:** apólices para itens e propriedades elegíveis, prêmio, cobertura, validade, franquia e análise de sinistros. Regras e limites devem ser públicos.

### Progressão e comunidade
15. **Níveis:** XP, progressão e desbloqueios.
16. **Missões:** tarefas, objetivos, prazo e recompensas.
17. **Conquistas:** medalhas por atividades verificáveis, sem premiar ações repetidas abusivamente.
18. **Sistema de reputação:** avaliações vinculadas a negócios concluídos, limites contra avaliações falsas e mecanismo de contestação.
19. **Atendimento dos duendes:** central de ajuda com serviços, consultas e encaminhamento para a equipe; ações sensíveis exigem confirmação e permissão.
20. **Profeta Diário:** boletim automático com eventos, novidades e estatísticas agregadas, sem expor dados bancários privados.
21. **Eventos e torneios:** inscrições, regras, calendário, pontuação e premiações controladas.

### Segurança e administração
22. **Sistema de segurança:** alertas, bloqueio temporário, confirmação de ações sensíveis, limites de uso, prevenção de fraude e trilha de auditoria.
23. **Painel administrativo:** configurações, permissões, economia, relatórios, auditoria e ferramentas de moderação.
24. **Relatórios econômicos administrativos:** painéis privados com receitas, despesas, taxas, impostos, atividade comercial e indicadores agregados; evitar exposição de dados individuais sem necessidade.

## Como os sistemas se integram

- **Ledger e tesouraria são o núcleo:** transferências, salários, recompensas, compras, impostos, juros, seguros, empréstimos e premiações geram lançamentos rastreáveis.
- **Inventário é compartilhado:** loja, mercado, leilões, propriedades e seguros consultam a mesma fonte de propriedade dos itens e ativos.
- **Identidade e permissões são centralizadas:** cartão, atendimento dos duendes, painel e segurança usam o mesmo sistema de autorização.
- **Progressão é baseada em eventos confirmados:** missões, XP, níveis e conquistas são atualizados após operações efetivamente concluídas.
- **Reputação depende de negócios concluídos:** compras canceladas ou lances não liquidados não geram avaliações.
- **Profeta Diário usa dados agregados:** publica movimentações gerais e eventos, nunca extratos, saldos individuais ou informações privadas.
- **Eventos e torneios usam a tesouraria:** prêmios são reservados e pagos uma única vez, com registro.
- **Seguro protege ativos registrados:** apólices verificam propriedade e histórico para evitar cobertura duplicada ou fraude.
- **Impostos e taxas têm destino definido:** cada cobrança aparece no recibo e é creditada na conta contábil correspondente.

## Ordem recomendada de implementação

### Etapa 1 — Fundação financeira e segurança
- Criar ledger de lançamentos imutáveis e tesouraria.
- Separar banco, carteira, poupança e cofres.
- Padronizar transações atômicas, idempotência e prevenção de saldo negativo.
- Criar permissões, auditoria, limites de uso e confirmações para ações sensíveis.
- Planejar migrações do SQLite sem apagar dados existentes.

### Etapa 2 — Economia básica
- Recompensa diária, empregos e salários.
- Impostos configuráveis e relatórios.
- Ranking de patrimônio e extrato ampliado.

### Etapa 3 — Cofres e serviços bancários
- Cofres especiais.
- Poupança e juros.
- Cartão virtual com bloqueio, limites e histórico.
- Atendimento dos duendes integrado aos serviços e permissões.

### Etapa 4 — Loja, mercado e leilões
- Inventário compartilhado e loja.
- Mercado entre jogadores com escrow: reservar dinheiro/itens durante a negociação.
- Leilões com reserva de lance, prazo e liquidação única.
- Reputação apenas após negócios concluídos.

### Etapa 5 — Patrimônio e seguros
- Propriedades e titularidade.
- Apólices, prêmios, coberturas e sinistros com auditoria.

### Etapa 6 — Progressão e comunidade
- XP, níveis, missões e conquistas.
- Eventos e torneios com premiação controlada.
- Profeta Diário com dados públicos agregados.

### Etapa 7 — Crédito avançado e painel final
- Empréstimos com prazos, parcelas, limites e multas.
- Painel administrativo completo, relatórios e ferramentas de segurança.
- Testes integrados de toda a economia.

## Estrutura de dados planejada
- accounts: banco e carteira por usuário.
- ledger_accounts, ledger_entries: plano de contas e lançamentos financeiros imutáveis.
- treasury: tesouraria e saldos de destino de taxas/impostos.
- savings, vaults: poupança e cofres.
- transactions: recibos e histórico legível.
- jobs, job_shifts, daily_claims: empregos e recompensas.
- tax_rules, tax_records: regras e cobranças de impostos.
- shop_items, inventory, purchases: loja e inventário.
- market_listings, market_orders: anúncios e negociações.
- auctions, auction_bids: leilões e lances.
- properties, property_ownership: imóveis.
- insurance_policies, insurance_claims: apólices e sinistros.
- virtual_cards, card_events: cartões virtuais e eventos de segurança.
- loans, loan_installments: empréstimos e parcelas.
- user_progress, missions, user_missions, achievements: progressão.
- reputation_reviews: avaliações verificadas.
- events, tournaments, registrations, prizes: eventos e torneios.
- support_tickets: atendimentos encaminhados à equipe.
- news_posts: boletins do Profeta Diário.
- security_events, admin_audit: segurança e auditoria.
- guild_settings, roles_permissions: configurações e permissões do servidor.

## Configurações que precisam de aprovação
Definir antes de ativar cada módulo: juros da poupança e periodicidade; recompensas e salários; impostos e isenções; limites e tarifas do cartão; limites, juros e prazos de empréstimo; preços, estoque e taxas do mercado; regras de leilão; critérios de reputação; coberturas e prêmios de seguro; XP, níveis, missões e prêmios de eventos.

## Critérios mínimos antes de colocar online
- Testes de depósito, saque, transferência, taxa, imposto, juros, compra, venda, leilão, empréstimo e seguro.
- Testes concorrentes para impedir saldo negativo, duplicação de recompensas, lances e pagamentos.
- Testes de permissões para comandos administrativos e atendimento.
- Privacidade: extratos e dados financeiros individuais apenas para o titular e equipe autorizada.
- Migrações reversíveis ou com backup, sem apagar dados existentes.
- Token apenas em variável de ambiente; nunca no Git.
- Backup e instruções de restauração do SQLite.
- Nenhum serviço externo ou publicação automática ativado sem autorização do administrador.


## Administração, autonomia e manutenção — regras aprovadas

### Administração
- O proprietário do projeto/servidor é o **administrador principal**, com autoridade máxima sobre configurações, economia, permissões, manutenção e auditoria.
- Poderão existir **administradores auxiliares**, mas todas as permissões serão concedidas individualmente pelo administrador principal.
- As permissões auxiliares devem ser granulares (por exemplo: atendimento, moderação, consulta de relatórios ou gestão de eventos), sem conceder acesso total por padrão.
- Administradores auxiliares não podem elevar as próprias permissões, conceder a si mesmos novos acessos, alterar o administrador principal nem remover/bloquear o proprietário.
- Ações administrativas relevantes devem registrar autor, data, ação, valores anteriores e novos valores, motivo e resultado.
- O administrador principal poderá revogar permissões auxiliares imediatamente.

### Autonomia configurável
- O comportamento padrão será **automático**, conforme regras e limites previamente configurados.
- O painel administrativo permitirá escolher, por módulo, entre:
  - **Automático:** o sistema executa operações válidas conforme as regras ativas.
  - **Semiautomático:** o sistema calcula e prepara a operação, aguardando aprovação quando a regra exigir.
  - **Manual:** o sistema não executa a operação até uma ação autorizada da administração.
  - **Desativado:** o módulo não aceita novas operações, respeitando a segurança de operações já iniciadas.
- A mudança de modo deve ser feita pelo painel, sem alteração de código, e ficar registrada na auditoria.
- Exemplos de módulos configuráveis: salários, recompensa diária, juros da poupança, impostos, cobranças de empréstimos, multas, leilões, eventos e seguros.
- A autonomia nunca pode ultrapassar limites financeiros, permissões, regras de saldo, validações ou proteções contra duplicidade.

### Aprovação de alto impacto
- Operações rotineiras e previamente autorizadas podem ocorrer automaticamente.
- Operações de alto impacto devem exigir aprovação explícita do administrador principal antes de serem efetivadas.
- Exemplos: criação ou destruição administrativa de moeda, ajustes extraordinários de saldo, alterações relevantes nas regras econômicas, movimentações extraordinárias da tesouraria, reversões financeiras e ações administrativas irreversíveis.
- A lista de operações que exigem aprovação deve ser configurável; limites monetários e critérios exatos serão definidos antes da implementação.
- Pedidos de aprovação devem mostrar resumo, valor, contas/usuários afetados, motivo e consequências; registrar aprovação, recusa ou expiração.
- Uma operação pendente não pode movimentar dinheiro ou itens. A aprovação deve ser validada novamente no momento da execução para evitar mudanças de saldo, permissões ou condições.
- Administradores auxiliares não podem aprovar operações reservadas ao administrador principal.

### Manutenção seletiva
- O administrador principal poderá pausar e reativar módulos individualmente, sem desligar todo o bot.
- A manutenção poderá ser aplicada, por exemplo, a transferências, empréstimos, poupança, loja, mercado, leilões, empregos, recompensas, impostos, eventos, torneios e seguros.
- Módulos não afetados continuam disponíveis, desde que não dependam do módulo pausado.
- Ao pausar um módulo, novas operações serão bloqueadas com uma mensagem clara; operações já iniciadas devem ser concluídas com segurança ou canceladas/liberadas sem perda de fundos ou itens.
- O painel deve mostrar o estado de cada módulo, motivo da pausa, responsável e horário da alteração.
- Deve existir também uma **pausa geral de emergência** para interromper imediatamente novas movimentações financeiras em caso de suspeita de falha ou fraude, preservando saldos e registros.
- A retomada deve verificar operações pendentes e consistência dos saldos antes de reabrir o módulo.

### Painel administrativo
O comando administrativo abrirá áreas separadas para:
1. Visão geral e estado dos módulos.
2. Economia e regras financeiras.
3. Autonomia por módulo.
4. Aprovações pendentes.
5. Permissões dos administradores auxiliares.
6. Manutenção seletiva e pausa de emergência.
7. Relatórios econômicos.
8. Segurança, auditoria e histórico de alterações.

### Regras de implementação e testes
- Permissões devem ser verificadas no servidor em cada comando/ação; ocultar botões não é proteção suficiente.
- Mudanças de configuração devem ser persistidas no banco de dados e aplicadas sem reiniciar o bot sempre que tecnicamente seguro.
- Operações pendentes devem usar identificadores únicos, expiração e proteção contra execução duplicada.
- Testar tentativas de escalada de privilégio por auxiliares, aprovação por pessoa não autorizada, pausa durante transações, retomada com operações pendentes e falhas no meio de pagamentos.
- O modo automático não elimina auditoria: toda operação financeira deve gerar lançamentos no ledger e recibo rastreável.


## Emissão e distribuição de Galeões pelo banco — regra aprovada

- A criação e distribuição de moeda será realizada pelo próprio Banco de Gringotes, por meio de operações automáticas autorizadas e regras configuradas no painel.
- O banco poderá emitir recompensas para atividades como salários, recompensa diária, missões, eventos e torneios, desde que cada programa esteja habilitado e tenha valor, frequência, limites e orçamento definidos.
- A emissão será registrada no ledger com origem contábil própria (emissão monetária), destino, quantidade, motivo, módulo responsável, data e identificador único.
- Transferências entre jogadores, depósitos, saques e pagamentos com dinheiro já existente apenas movimentam moeda; não criam Galeões novos.
- Taxas, impostos, juros e multas devem ter destinos contábeis explícitos. Não serão tratados automaticamente como moeda nova.
- O painel deve exibir total emitido, total em circulação, saldos da tesouraria, entradas e saídas por origem, além de relatórios por período.
- Para evitar inflação descontrolada, cada fonte de emissão terá limites e orçamento configuráveis. Ao atingir o limite, o sistema deve bloquear ou encaminhar a emissão para aprovação, conforme o modo de autonomia.
- Emissões extraordinárias, ajustes de saldo que criem moeda e alterações dos limites globais exigem aprovação do administrador principal.
- O sistema deve impedir emissões duplicadas em tentativas repetidas, falhas ou execuções concorrentes.
- O saldo inicial de 100 Galeões na conta bancária de cada novo jogador deve ser contabilizado como emissão inicial, com registro e regra de elegibilidade.
- Os valores dos limites, orçamentos e metas de circulação ainda serão definidos antes da ativação da economia.


## Modelo econômico escolhido — economia híbrida

O modelo oficial de emissão e distribuição de Galeões será **híbrido**, priorizando automação com controle administrativo e prevenção da inflação.

- Atividades comuns (salários, recompensa diária, missões, eventos e torneios) poderão distribuir Galeões automaticamente, desde que estejam habilitadas e respeitem orçamento, frequência, limites por usuário e limite global configurados.
- Cada fonte de emissão terá orçamento próprio e período de renovação configurável. O painel mostrará orçamento disponível, utilizado e restante.
- Ao atingir um limite, a emissão será interrompida ou encaminhada para aprovação, conforme a regra definida para aquela atividade. O sistema nunca ultrapassará o limite silenciosamente.
- O administrador principal poderá autorizar emissões extraordinárias, definir exceções e ajustar orçamentos e limites globais. Essas ações exigem confirmação explícita e registro de auditoria.
- Administradores auxiliares não poderão autorizar emissões extraordinárias nem alterar limites globais, salvo futura delegação expressa e limitada pelo administrador principal; por padrão, essas ações ficam reservadas ao principal.
- O painel econômico apresentará moeda total emitida, moeda em circulação, tesouraria, emissão por atividade, orçamento e consumo por período, além de alertas de concentração ou crescimento acelerado.
- Relatórios e alertas devem apoiar decisões administrativas, sem alterar automaticamente regras econômicas.
- Os valores iniciais dos orçamentos, limites por jogador, limites globais e períodos de renovação permanecem pendentes de configuração antes da ativação.
- A economia deve ser testada com simulações de uso normal, alta demanda, tentativas de abuso e esgotamento de orçamento antes de entrar em produção.



## Implementação inicial da poupança automática — dezembro de 2026

### Decisões operacionais adotadas
- Poupança comum integrada à conta bancária do cliente.
- Depósitos e resgates gratuitos, movimentando dinheiro já existente entre conta bancária e poupança.
- Rendimento padrão de 1% ao mês, calculado em Nuques inteiros.
- Crédito de rendimento mensal, com no máximo um processamento por competência (mês UTC).
- O rendimento só será pago quando a Tesouraria tiver fundos suficientes para cobrir integralmente todos os rendimentos calculados no ciclo. Se faltar saldo, o ciclo não será parcialmente pago e poderá ser reavaliado após nova capitalização da Tesouraria.
- As tarifas de transferência de 5% passam a ser creditadas na Tesouraria, em vez de desaparecerem.
- A rotina automática verifica o ciclo diariamente; a chave única do mês impede pagamento duplicado após reinícios.
- A poupança não cria moeda. Juros pagos são uma despesa da Tesouraria e um crédito na poupança do cliente.

### Comandos iniciais implementados
- /poupanca: consulta saldo e condições.
- /depositar_poupanca: transfere da conta bancária para a poupança.
- /resgatar_poupanca: transfere da poupança para a conta bancária.
- /saldo: passa a exibir banco, carteira e poupança.
- /transferir: informa a tarifa e direciona a arrecadação à Tesouraria.

### Proteções técnicas
- Tabelas criadas com CREATE TABLE IF NOT EXISTS, sem apagar os dados existentes.
- Operações de poupança e transferência usam transações SQLite com BEGIN IMMEDIATE.
- Saldos não podem ficar negativos.
- O processamento mensal é idempotente por competência.
- Rendimentos são calculados e pagos em lote, apenas se houver cobertura integral na Tesouraria.
- Registros de transações e lançamentos contábeis são mantidos para auditoria.

### Limitações ainda abertas antes da produção
- A rotina automática depende do bot estar executando; não é serviço hospedado nem garantia de disponibilidade 24/7.
- A taxa de 1% é o padrão inicial de desenvolvimento e deverá ser exposta em configuração administrativa antes da produção.
- Ainda faltam testes automatizados, gestão de configurações no painel, alertas no Discord e relatórios completos da Tesouraria.
- O módulo de empréstimos existente ainda não implementa parcelas, vencimentos, multa, aprovação híbrida nem bloqueio por inadimplência; essas regras estão aprovadas no planejamento, mas não devem ser consideradas implementadas.


## Departamento de Crédito — implementação inicial
- Juros únicos de 10%; até três parcelas, com vencimentos em ciclos de 30 dias.
- Multa única de 5% sobre a parcela vencida, aplicada por rotina automática diária.
- Limite calculado pelo histórico: 10 Galeões de base, +15 por contrato quitado e +5% das entradas verificadas, limitado a 200 Galeões.
- Aprovação automática limitada ao menor valor entre o limite pessoal e 50 Galeões; pedidos superiores aguardam o Diretor-Geral.
- Novo pedido bloqueado enquanto existir pedido pendente ou contrato ativo/em atraso.
- Crédito só é liberado se a Tesouraria possuir reserva. O principal é debitado da reserva; pagamentos retornam à Tesouraria.
- Comandos: /emprestimo, /meu_credito, /pagar_emprestimo, /limite_credito, /pedidos_credito, /decidir_credito, /tesouraria e /capitalizar_tesouraria.
- A aprovação é exclusiva do proprietário do servidor Discord; auxiliares não podem aprovar.
- A cobrança automática aplica multa e atualiza estado, mas não retira dinheiro da carteira sem autorização do cliente.
- O módulo antigo loans permanece preservado; novos contratos usam credit_contracts e credit_installments.
- Os testes de integração, concorrência e migração ainda precisam ser executados antes de produção.
\n\n## Padronização de comandos e economia de atividade\n- Todos os nomes de comandos e opções slash são em inglês; textos de atendimento permanecem em português com ambientação de Gringotes.\n- /dailyreward: prêmio aleatório entre 1 e 3 Galeões, com intervalo de 24 horas e reserva da Tesouraria.\n- /jobs: catálogo de profissões. /choosejob: primeiro registro profissional, sem troca automática. /work: expediente remunerado com intervalo de 20 horas.\n- Profissões: Wandmaker, St. Mungo's Healer, Auror, Herbologist, Magizoologist e Diagon Alley Shopkeeper.\n- Salários de 2 a 5 Galeões por expediente, debitados da Tesouraria e creditados à carteira.\n- Os limites de tempo são conferidos no banco de dados e protegidos por transações SQLite.\n\n\n## Cofres pessoais — primeira versão\n- /openvault cria um cofre padrão, reforçado ou encantado; cada usuário pode manter até três.\n- /vaults lista os cofres e saldos do próprio usuário.\n- /vaultdeposit movimenta saldo da conta bancária para cofre próprio; /vaultwithdraw faz o caminho inverso.\n- Os movimentos são transacionais, sem tarifa e registrados no extrato e no ledger. Não há rendimento ou cobrança por modalidade nesta versão.\n- Todos os comandos slash e nomes de opções são em inglês; mensagens do atendimento permanecem em português.\n
 
## Implementação recente — atendimento e operação
- Atendimento privado dos duendes com categorias, limite de solicitações abertas, respostas persistentes, encerramento pelo cliente e gestão exclusiva do Diretor-Geral.
- Painel operacional privado com indicadores agregados, tesouraria, integridade contábil e estado dos departamentos.
- Profeta Diário publica apenas métricas agregadas das últimas 24 horas.
- O departamento de suporte possui controle de manutenção independente.

## Eventos e torneios
- Calendário com data e fuso horário explícitos, inscrições limitadas, prevenção de inscrições duplicadas e encerramento pela Diretoria-Geral.
- A inscrição não movimenta dinheiro; premiações monetárias precisam de regra e aprovação próprias antes de serem adicionadas.

## Empacotamento e hospedagem
- Imagem Docker executada como usuário sem privilégios.
- Docker Compose com reinicialização automática, volumes persistentes separados para dados e backups, e healthcheck do SQLite.
- Caminho do banco configurável por `DATABASE_PATH`.
- O deploy permanece pendente de token Discord, escolha de provedor com armazenamento persistente e autorização do proprietário.

## Recuperação de dados
- Utilitário offline `restore_backup.py` valida a integridade do backup antes de restaurar.
- Preserva uma cópia do banco atual e substitui o destino de forma atômica.
- A restauração exige o bot parado e confirmação explícita no terminal.

## Sistemas adicionais entregues
- **Impostos mágicos:** configuração em pontos-base, auditoria e recolhimento nas vendas do Mercado Bruxo e leilões. As taxas iniciam em 0%, sem cobrança retroativa.
- **Cartão virtual interno:** vinculado à conta bancária, com bloqueio, desbloqueio, limite diário e compras na loja. Não representa cartão real nem processa pagamentos externos.
- **Seguro patrimonial:** condições configuráveis pela Diretoria, apólices para imóveis próprios e sinistros sujeitos a análise manual e disponibilidade da Tesouraria. O sistema inicia desativado.
- **Reputação comercial:** avaliações apenas entre participantes de negócios concluídos, com uma avaliação por pessoa em cada anúncio.
- **Eventos e torneios:** calendário, limite de vagas, inscrição/cancelamento e encerramento administrativo.
- **Recuperação:** ferramenta de restauração valida o arquivo, preserva uma cópia anterior e exige o bot parado.
- **Entrega:** imagem Docker não privilegiada, volumes persistentes, reinicialização automática e healthcheck; build Docker validado no CI.
