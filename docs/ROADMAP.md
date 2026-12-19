# Plano mestre de evolução — Banco de Gringotes

Este documento separa o que já existe no código, o que entrou nesta branch e o que ainda precisa ser desenvolvido e validado. Nenhum recurso listado como planejado deve ser considerado implementado antes de existir código, testes e validação.

## Princípios inegociáveis

1. Economia global única: os servidores Discord são apenas pontos de acesso; o saldo pertence ao usuário e é compartilhado entre servidores.
2. Contabilidade central em Nuques inteiros: 1 Galeão = 17 Sicles = 493 Nuques. Nunca usar ponto flutuante para dinheiro.
3. Cada mudança de saldo precisa de transação de banco de dados e lançamento de auditoria.
4. Ações administrativas financeiras são exclusivas do proprietário global configurado por `BOT_OWNER_ID`, não de qualquer administrador de servidor.
5. Toda operação repetível precisa de cooldown, chave de idempotência ou restrição única apropriada.
6. O bot não deve ser publicado/ligado em produção antes de testes, backup e aprovação do proprietário.
7. Os nomes de comandos de barra são em inglês, sem espaços e sem underscores. A interface e as mensagens permanecem em português com tema de Gringotes.

## Regras econômicas já definidas no projeto

- Saldo inicial: 100 Galeões no banco.
- Transferência: taxa de 5%.
- Empréstimo: juros de 10%, cobrados uma única vez.
- Empréstimos: aprovação híbrida implementada; padrão automático até 500 Galeões e aprovação manual acima desse limite, configurável por `AUTO_LOAN_LIMIT_GALLEONS`.
- Multa por atraso: prevista nas regras do produto, mas a taxa, o calendário e a política de cobrança precisam ser formalizados antes de automatizar.
- Valores de salários e recompensas são configuráveis/propostas; os padrões atuais de recompensas são 7 Galeões diários, 30 semanais e 80 mensais.

## Estado da branch

### Incluído nesta branch
- Três carreiras independentes: Departamento Bancário, Departamento de Manutenção e Departamento de Serviços.
- O mesmo usuário pode trabalhar nos três departamentos; cada carreira mantém nível, XP, expedientes, desempenho e situação separados.
- O expediente paga o salário do nível atual na conta bancária, registra transação e histórico na mesma base SQLite.
- Cooldown de quatro horas por departamento para limitar repetição.
- Promoções exigem XP e número acumulado de expedientes; desempenho mínimo é verificado.
- Comandos de carreira: `/careers`, `/career`, `/work`, `/promotion`, `/workhistory`, `/staffdiscipline`, `/justifyabsence` e `/staffrecords`.
- Ações de advertência, suspensão, reintegração e demissão por departamento, protegidas por `BOT_OWNER_ID`; advertências reduzem desempenho e expedientes válidos recuperam um ponto por vez.
- Disciplina automática de presença: advertência após sete dias sem expediente e suspensão após quatorze dias, com limiares configuráveis.
- Justificativa de ausência de 1 a 14 dias, limitada a uma a cada 30 dias e registrada no histórico; reintegração reinicia o período de acompanhamento.
- Comandos financeiros em inglês: `/balance`, `/deposit`, `/withdraw`, `/transfer`, `/loan`, `/repayloan`, `/loanstatus`, `/statement`, `/adjustbalance`, `/loanrequests`, `/approveloan`, `/rejectloan`, `/auditlog` e `/economyreport`.
- `/adjustbalance` restrito ao ID global do proprietário configurado; permissões de administrador de servidor não concedem acesso financeiro.
- Recompensas diária, semanal e mensal implementadas na extensão `commands/rewards.py`.
- Comandos `/rewards`, `/dailyreward`, `/weeklyreward` e `/monthlyreward`.
- Recompensas creditadas na mesma conta bancária e no mesmo extrato da economia.
- Aprovação híbrida de empréstimos com fila pendente, decisão exclusiva do proprietário e registro no extrato.
- Relatório de oferta monetária, dívida ativa e taxas; consulta do livro de auditoria.
- Backups SQLite automáticos a cada 24 horas, verificação de integridade, retenção de 14 dias, download restrito ao proprietário e utilitário de restauração offline.
- Caminho do banco configurável para manter staging isolado da base de produção.
- Inicialização fail-closed: exige token, proprietário global e servidor de staging; sincronização global exige duas variáveis de ambiente explícitas.
- Arquivos SQLite e backups com permissões restritas em sistemas POSIX; backup valida integridade, referências e esquema mínimo antes de ser aceito.
- Documentação operacional de segurança, resposta a incidentes, limites do SQLite e plano de migração para PostgreSQL.
- CodeQL e Dependabot configurados para análise estática e atualização de dependências.
- Validação de valores e variáveis de ambiente com limites; limites máximos de saldo aplicados a todos os créditos; cores de painéis configuráveis por comando.
- Chaves de idempotência derivadas do ID de interação do Discord em depósitos, saques, transferências, empréstimos, pagamentos e ajustes.
- Períodos UTC: dia UTC, semana ISO e mês UTC.
- Resgate único por usuário/tipo/período garantido por restrição UNIQUE e transação `BEGIN IMMEDIATE`.
- Sequência diária consecutiva com bônus incremental limitado por configuração.
- Recompensa semanal exige três resgates diários na semana atual; mensal exige dez resgates diários no mês atual.
- Valores e critérios configuráveis no `.env`.
- Extensão de recompensas registrada no carregamento do bot.
- Nova extensão `commands/portfolio.py` registrada no bot: `/profile`, `/networth`, `/richest`, `/workrank`, `/myloans` e `/careerboard`.
- Perfil privado com saldos, dívida ativa, patrimônio líquido e resumo agregado das três carreiras.
- Patrimônio líquido calculado sem ponto flutuante: banco + carteira − dívidas ativas; bens não implementados ficam explicitamente fora do cálculo.
- Rankings globais somente de leitura: dez maiores patrimônios líquidos e dez titulares com maior XP acumulado.
- Histórico dos dez empréstimos mais recentes por titular, incluindo solicitações pendentes, recusadas, ativas e quitadas.
- Extensão `commands/market.py` com `/shop`, `/sellitem`, `/marketplace`, `/buylisting`, `/cancellisting` e `/inventory`.
- Catálogo oficial em `commands/catalog.py`: `/catalogadd`, `/catalogstock`, `/catalogremove` e `/buyshopitem`; painel `/shop` consulta os produtos oficiais disponíveis.
- Extensão `commands/support.py` com `/openrequest`, `/myrequests`, `/pendingrequests`, `/answerrequest` e `/closerequest`.
- Painel global privado `/adminpanel` em `commands/admin.py`, com resumo de contas, oferta monetária, empréstimos, mercado, catálogo, atendimento e volume do ledger.
- Identidade visual global persistente: `/setbotcolor` e `/resetbotcolor` controlam a cor de todos os embeds; valor armazenado em `app_settings`, carregado na inicialização e auditado.
- Atendimento global com protocolo, histórico de resposta, limite de cinco solicitações ativas por titular e autorização do proprietário para consultar a fila e responder; o titular pode encerrar seus próprios pedidos.
- Limite de solicitações de atendimento protegido por `BEGIN IMMEDIATE`, evitando ultrapassar cinco solicitações em chamadas concorrentes.
- Painel administrativo agrega dados globais em uma leitura consistente e só pode ser consultado pelo proprietário global.
- Mercado global entre jogadores: anúncios com descrição e preço em Galeões; compra atômica que debita o comprador, credita o vendedor, adiciona o item ao inventário e registra os dois lados no extrato.
- Loja oficial global: catálogo com nome único, descrição, preço em Galeões, estoque e estado ativo/inativo; cadastro, reposição e desativação exclusivos do proprietário global.
- Compra oficial com quantidade limitada, verificação de estoque e saldo dentro de transação SQLite, débito, baixa de estoque, inventário e extrato na mesma transação; chave de idempotência impede cobrança repetida.
- Trilha administrativa para cadastro, reposição e desativação de produtos; histórico preservado quando produto sai de catálogo.
- Proteção contra auto-compra, anúncios encerrados e compra concorrente duplicada; cancelamento limitado ao vendedor original. Nenhuma taxa de mercado foi inventada.

### Validado por automação
- GitHub Actions executa `python -m compileall -q .` e a suíte de testes automatizados; CodeQL passou no HEAD validado e pip-audit não encontrou vulnerabilidades conhecidas nas dependências auditadas.
- A suíte foi ampliada para 51 testes passaram na matriz Python 3.10, 3.11, 3.12 e 3.13 no commit 297b6c9, cobrindo também configuração segura de inicialização, sincronização global explícita, permissões de arquivos, esquema de backup, datas legadas, promoção por mérito e expedientes concorrentes.
- Migração aditiva das tabelas antigas de empréstimos e transações testada.
- Backup SQLite com verificação de integridade, referências, esquema mínimo, permissões privadas e política de retenção testados; restauração offline e rejeição de backup corrompido ou incompatível cobertas por testes.
- CI ampliada para Python 3.10, 3.11, 3.12 e 3.13, incluindo pip check, compilação e testes; pip-audit foi adicionado para verificar vulnerabilidades conhecidas nas dependências.
- Limites máximos de saldo verificados em transferências, saques/depósitos, recompensas, salários, ajustes e aprovação de empréstimos.
- Nomes de parâmetros dos comandos slash verificados como inglês e sem underscores.

### Próximas implementações planejadas
- Cofres pessoais e contas de poupança, após definir regras de rendimento, resgate e risco; nenhum juro será inventado.
- Leilões com estoque e ledger transacional.
- Evolução do mercado mágico: avaliações, disputas e moderação; catálogo oficial, estoque, compras e marketplace básico já foram implementados.
- Propriedades, cartões e seguros somente após especificação de preços, taxas, limites e efeitos.
- Missões, eventos e solicitações com recompensas idempotentes, prazos e moderação.
- Painel administrativo de configurações, permissões granulares, manutenção seletiva e alertas.
- Avaliações, disputas comerciais e moderação do marketplace.
- Paginação e filtros em extratos, históricos e rankings; confirmação interativa de operações sensíveis.

### Ainda não validado em ambiente real
- Login com token real e inicialização do bot conectado ao Discord.
- Sincronização global dos comandos e teste das permissões em servidor de staging.
- Utilitário de restauração offline com verificação de integridade implementado e coberto por teste automatizado; ainda falta executar o procedimento manual em uma instalação Discord de staging.
- Carga, concorrência de múltiplas instâncias e migração para PostgreSQL antes de escala maior. O plano e as invariantes de migração estão documentados em docs/ARCHITECTURE.md.
- Monitoramento prolongado dos ciclos automáticos de presença e backup.

## Catálogo de comandos implementados

A branch contém 90 comandos slash no código: 14 de economia/administração financeira, 8 de carreiras, 4 de recompensas, 6 de perfil/patrimônio/rankings, 1 de manutenção, 10 de comércio mágico, 5 de atendimento e 3 de administração global. A sincronização/publicação no Discord ainda não foi realizada.

## Arquitetura desejada

### 1. Núcleo financeiro
- Um serviço único de ledger para créditos e débitos.
- Identificador único por operação e restrições contra repetição.
- Operações atômicas com validação de saldo dentro da transação.
- Razão, autor, origem, destino, timestamp e referência em cada lançamento.
- Relatórios de emissão e retirada de moeda para controlar inflação.
- Correções por lançamento compensatório; não apagar nem editar histórico financeiro.
- Limites por operação, por dia e por conta.

### 2. Contas e cofres
- Conta bancária e carteira separadas, com saldo inicial documentado.
- Cofres com titularidade, nível de proteção, permissões e trilha de acesso.
- Ações sensíveis com confirmação explícita e expiração.
- Extrato paginado, filtros por período e exportação administrativa controlada.

### 3. Transferências
- Confirmar destinatário, valor e taxa antes de executar.
- Impedir transferir para si mesmo, bots ou destinatários inválidos.
- Limites configuráveis e proteção contra spam.
- Débito, crédito, taxa e ledger na mesma transação.
- Mensagem de resultado somente depois do commit.

### 4. Empréstimos
- Simulador mostrando principal, juros únicos de 10%, total devido e vencimento.
- Aprovação automática abaixo de limite configurável e fila de aprovação acima dele.
- Uma dívida ativa por usuário como regra inicial, ajustável pelo proprietário.
- Pagamentos parciais e quitação, sem permitir pagar mais que o saldo devedor.
- Multa por atraso com taxa e período definidos pelo proprietário.
- Notificações antes e depois do vencimento; política de inadimplência explícita.
- Nenhum empréstimo grande pode ser aprovado apenas por permissão de administrador de servidor.

### 5. Carreiras e pessoal
- Três departamentos oficiais e somente estes três, com progressão independente.
- Cargos temáticos, salários por expediente, XP, requisitos e descrição das responsabilidades.
- Expedientes com tarefas identificáveis, cooldown e pagamento único.
- Progressão difícil: XP, expedientes, desempenho, frequência e requisitos de mérito.
- Promoção automática ou manual configurável por departamento.
- Avaliação, advertência, suspensão, demissão e reintegração com histórico.
- Ausência justificada e período de tolerância antes de sanções automáticas (implementados com padrões de 7/14 dias e justificativa de até 14 dias).
- Revisar como desempenho pode cair/subir: não penalizar usuário apenas por ficar offline sem regra clara.

### 6. Recompensas e participação
- Implementadas: diária, semanal e mensal com janelas UTC.
- Implementada: sequência diária e bônus progressivo limitado.
- Implementado: mínimo de três resgates diários na semana para liberar o semanal.
- Implementado: mínimo de dez resgates diários no mês para liberar o mensal.
- Valores padrão configuráveis por variáveis de ambiente.
- Próximo: testes concorrentes, painel administrativo de configuração e análise de inflação.
- Recompensas e salários devem permanecer separados por tipo no extrato, mas na mesma contabilidade.

### 7. Administração e segurança
- Proprietário global, administrador financeiro, administrador de pessoal, suporte, moderador e auditor com menor privilégio.
- Separar moderação de movimentação financeira.
- Dupla confirmação para ações de alto impacto.
- Log de toda alteração administrativa, incluindo antes/depois e justificativa.
- Modo de manutenção seletivo por módulo.
- Rate limits, proteção contra abuso, bloqueio preventivo e revisão de alertas.
- Segredos somente em variáveis de ambiente; nunca no repositório.

### 8. Experiência e interface
- Painéis temáticos consistentes, com saldo, estado, ações e ajuda contextual.
- Mensagens de sucesso, erro e aviso padronizadas.
- Botões para confirmar/cancelar operações sensíveis.
- Paginação para extratos, históricos e listas.
- Respostas privadas para dados pessoais e administrativas.
- Comandos em inglês; textos apresentados ao usuário em português.
- Personalização de cor, título, descrição e emoji por módulo, com padrão restaurável.

### 9. Operação e infraestrutura
- SQLite pode permanecer no protótipo; avaliar PostgreSQL antes de escala global/concorrrência maior.
- Backups automáticos diários com retenção configurável e verificação de integridade; utilitário de restauração atômica offline implementado, com teste automatizado. O ensaio operacional em staging ainda está pendente.
- Logs estruturados, monitoramento, alertas de falha e health check.
- Ambiente de staging separado da produção.
- Deploy gradual, rollback documentado e nenhum token no código.
- Política de privacidade, termos, retenção mínima e canal de suporte.

## Plano de execução e critérios de aceite

### Fase A — Segurança do núcleo
- Corrigir autorização de ações administrativas.
- Revisar todas as consultas SQL e transações.
- Criar testes para saldos negativos, operações simultâneas e duplicidade.
- Aceite: nenhum usuário sem autorização consegue alterar saldo; falhas não deixam saldo parcialmente alterado.

### Fase B — Economia
- Padronizar ledger, transferências, taxas, empréstimos e pagamentos.
- Aprovação híbrida e controles de idempotência implementados; multa por atraso e política de vencimento ainda dependem de definição.
- Aceite: cada unidade emitida ou removida possui origem e justificativa rastreáveis.

### Fase C — Carreiras
- Validar salários e requisitos com o proprietário.
- Completar avaliações e disciplina automatizada com tolerância e recurso.
- Aceite: um usuário evolui separadamente nas três carreiras; nenhuma tarefa paga duas vezes.

### Fase D — Recompensas
- Testes unitários e concorrentes dos três períodos implementados e aprovados na CI.
- Relatório de oferta monetária implementado; painel administrativo de configuração ainda pendente.
- Aceite: resgate duplicado é impossível mesmo em comandos simultâneos.

### Fase E — Administração e painéis
- Painel de configurações, permissões, manutenção seletiva e auditoria.
- Aceite: cada função administrativa só vê e executa o que lhe foi concedido.

### Fase F — Testes e lançamento
- Testes unitários, integração, concorrência, migração e restauração. A CI inclui análise CodeQL e Dependabot para dependências.
- Roteiro operacional completo em `docs/STAGING.md`; execução real em servidor de staging ainda pendente.
- Aprovação final do proprietário antes de qualquer deploy.

## Decisões ainda necessárias antes de automatizar regras irreversíveis

1. Limite monetário que separa aprovação automática e manual de empréstimos (padrão provisório: 500 Galeões, configurável).
2. Valor e período da multa por atraso.
3. Política de faltas, tolerância e justificativa nas carreiras.
4. Se promoções são automáticas ou aprovadas por responsável em cada departamento.
5. Valores finais de recompensas diárias, semanais e mensais.
6. Política de fuso para calendário de recompensas: semana ISO em UTC é o padrão adotado nesta implementação.

A disciplina automática usa parâmetros provisórios configuráveis: advertência após 7 dias e suspensão após 14 dias sem expediente. A justificativa permite até 14 dias de proteção e só pode ser usada uma vez em cada janela de 30 dias. Esses padrões devem ser revistos em staging antes da produção.

## Segurança da branch

As mudanças desta etapa ficam isoladas em `feat/gringotes-careers-security`. A branch `main` não é alterada e o bot não é iniciado nem publicado por estas alterações.


## Expansão institucional aprovada — estado de implementação

### Primeira etapa implementada nesta branch
- Nova extensão `commands/governance.py`, carregada no startup após as extensões-base.
- Banco Central de Gringotes: painel de indicadores financeiros em modo somente leitura; nenhuma emissão ou retirada de moeda foi habilitada.
- Conselho Econômico: relatório privado consolidando oferta monetária, titulares, dívida, casos recentes e temporada ativa.
- Reputação bancária: pontuação inicial neutra de 50/100, limitada a 0–100; alterações administrativas limitadas a dez pontos por operação, com justificativa e auditoria. Não é usada automaticamente para negar crédito.
- Denúncias: protocolo privado, limite de cinco casos abertos/em análise por denunciante e registro de auditoria.
- Departamento de Investigação: fila privada para proprietário, atualização de estado e decisão fundamentada; casos encerrados não podem ser alterados pelo fluxo normal.
- Profeta Diário: publicação administrativa e leitura das últimas cinco matérias.
- Temporadas: uma temporada ativa por vez, inscrição única por usuário e datas UTC; não existem prêmios automáticos nem pontuação competitiva sem regras aprovadas.
- Testes dedicados cobrem reputação, limites, auditoria, ciclo de casos, limite de denúncias, publicação e inscrições concorrentes/repetidas.
- O catálogo de comandos passa a 90 comandos slash no código, ainda não sincronizados no Discord.

### Etapas ainda necessárias para completar as prioridades
1. **Imobiliário:** catálogo de propriedades, compra/venda, aluguel, escritura, copropriedade, transferência e inventário patrimonial.
2. **Cartório:** contratos bilaterais com aceite das partes, prazos, escrow opcional, prova de cumprimento, inadimplência, disputa e recurso.
3. **Seguradora:** produtos de seguro configuráveis, elegibilidade, cobertura, franquia, prêmio e sinistros; nada será ativado sem regras e valores aprovados.
4. **Tribunal financeiro:** defesa do acusado, anexação de evidências, impedimento de conflito de interesse, decisão, recurso e trilha de revisão.
5. **Temporadas e torneios:** categorias, critérios objetivos, pontuação, encerramento, desempates, premiação configurável e prevenção de manipulação.
6. **Administração completa:** painel com filtros, paginação, permissões granulares, fila de aprovação, manutenção seletiva, relatórios exportáveis e visão de saúde.
7. **Segurança transversal:** controles por ação, rate limits, idempotência em mutações, proteção contra menções maliciosas, sanitização de texto, auditoria append-only, backup/restore e testes de concorrência.
8. **Conselho e Banco Central avançados:** séries históricas, orçamento, emissão/retirada controlada e simulações. Alterações monetárias exigem regras contábeis e autorização explícita.

A etapa implementada acima não equivale à conclusão de todas as prioridades. Cada módulo restante só será marcado como pronto depois de código, migração, testes e documentação.


### Registro imobiliário — primeira entrega implementada
- Extensão `commands/estate.py` com catálogo global de propriedades, escrituras por titular e cadastro/desativação administrativos.
- Compra de imóvel em uma transação `BEGIN IMMEDIATE`: valida disponibilidade, titularidade, saldo, debita a conta bancária, cria a escritura e registra a operação no extrato.
- Chave de idempotência derivada do ID da interação Discord; um imóvel não pode ter dois titulares.
- Desativar um imóvel retira-o do catálogo sem apagar a escritura histórica.
- Painel administrativo inclui quantidade de imóveis disponíveis e escrituras registradas.
- Testes cobrem compra atômica, insuficiência de saldo, compra repetida, titularidade única e preservação da escritura após desativação.
- Ainda faltam revenda, aluguel, copropriedade, contratos imobiliários, avaliação de preço e disputas; não há taxas ou rendimentos automáticos.


### Cartório de Contratos — primeira entrega implementada
- Propostas bilaterais com autor, contraparte, termos, prazo e estados pendente/ativo/em disputa/concluído/recusado/cancelado.
- Apenas o destinatário pode aceitar ou recusar uma proposta.
- Conclusão exige confirmação independente das duas partes.
- Qualquer parte de um contrato ativo pode abrir disputa fundamentada; somente o proprietário global pode decidir o resultado.
- Consultas são limitadas aos contratos em que o usuário é parte; fila de propostas recebidas é privada.
- Eventos relevantes são registrados na auditoria administrativa.
- Testes cobrem aceite/rejeição, confirmação bilateral, disputa, decisão administrativa e autorização por titular.
- Não há caução, escrow, multas, juros, alertas automáticos de vencimento nem movimentação de dinheiro; esses recursos aguardam regras de negócio aprovadas.


### Tribunal Financeiro — primeira camada de recursos implementada
- Denunciante pode recorrer uma vez de decisão encerrada, com justificativa de 30 a 1.000 caracteres.
- Recurso é registrado em tabela própria e não altera a decisão original até análise.
- Proprietário global pode aceitar e reabrir a investigação ou rejeitar e manter a decisão.
- Ação de recurso e decisão são auditadas; painel administrativo contabiliza recursos pendentes.
- Ainda faltam defesa formal do denunciado, anexos/evidências estruturadas, revisores independentes e política de impedimento/conflito de interesse.


### Temporadas e torneios — primeira camada implementada
- Temporada única ativa, inscrições únicas e encerramento automático quando o prazo termina.
- Pontuação administrativa entre 1 e 1.000 pontos por lançamento, limitada a participantes inscritos e acompanhada de justificativa.
- Classificação dos dez primeiros, com desempate estável por data de inscrição e ID.
- Lançamentos de pontos registrados na auditoria; não há premiação automática.
- Migração aditiva adiciona coluna de pontos a bases existentes sem apagar inscrições.
- Testes cobrem pontuação, classificação, participante não inscrito e expiração de temporada.


### Seguradora Mágica — primeira entrega implementada
- Catálogo de planos com prêmio, cobertura e duração definidos explicitamente pelo proprietário global.
- Compra de apólice com débito do prêmio e crédito à reserva de seguros na mesma transação atômica.
- Aporte administrativo à reserva debitado da conta bancária do próprio proprietário e registrado no ledger.
- Abertura de sinistro limitada à cobertura remanescente da apólice, com uma solicitação pendente por apólice.
- Aprovação de sinistro verifica a reserva, credita o titular, reduz a reserva e atualiza o valor indenizado em uma transação; sem reserva suficiente, o pedido permanece pendente.
- Decisão de sinistro é exclusiva do proprietário global e auditada; pagamento duplicado é bloqueado pelo estado do sinistro.
- Painel administrativo apresenta planos ativos, sinistros pendentes e saldo da reserva.
- Testes cobrem contratação, limite de cobertura, reserva insuficiente, aporte e indenização atômica.
- Não há valores padrão de prêmio/cobertura, nem renovação automática; o proprietário define as condições de cada plano.
