# Plano de evolução funcional dos 79 comandos — Banco de Gringotes

> Documento de execução da branch `desenvolvimento-gringotes`. Este arquivo descreve o escopo pretendido; itens não confirmados por código e testes permanecem como pendentes. Não confundir proposta, implementação parcial e homologação.

## Regras obrigatórias

- Banco global: uma conta por Discord user ID, compartilhada entre todos os servidores.
- A Diretoria-Geral é identificada exclusivamente por `DIRECTOR_USER_ID`; permissões bancárias não derivam de cargo ou propriedade de servidor.
- Comandos slash em inglês, sem espaços e sem underscores. Respostas em português brasileiro, com identidade narrativa de Gringotes.
- Valores em Nuques inteiros: 1 Galeão = 493 Nuques; 1 Sicle = 29 Nuques.
- Saldo inicial: 100 Galeões; carteira inicial: zero.
- Transferências: tarifa de 5% debitada do remetente e creditada à Tesouraria.
- Poupança: rendimento mensal de 1%, somente quando a Tesouraria puder financiá-lo.
- Crédito: juros únicos de 10%; até três parcelas; multa única de 5% por parcela vencida; análise híbrida; sem confisco automático de carteira.
- Operações financeiras devem ser atômicas, registradas no livro-razão e protegidas contra duplicidade.
- Mensagens devem destacar informações importantes com **negrito** e valores/regras com citações em bloco (>).
- Todos os comandos devem compartilhar um único padrão visual e uma única cor institucional, aplicada centralmente a todos os embeds e componentes compatíveis.
- A cor institucional deve poder ser alterada por um único comando global `/setbankcolor`, acessível exclusivamente ao titular de `DIRECTOR_USER_ID` (Diretor-Geral); a alteração deve persistir no banco de dados e refletir em todos os servidores e comandos, inclusive os adicionados futuramente. Cargos administrativos e proprietários de servidores não podem alterar essa configuração.
- Nenhuma etapa deste plano autoriza ativação do bot, sincronização de comandos em produção, deploy ou alteração/merge da `main`.

## Padrão obrigatório para cada operação

1. Validar usuário, titularidade, permissões, módulo, parada de emergência e limites no serviço de domínio — não apenas no comando.
2. Exibir valores, tarifas, consequências e estado da operação antes de uma confirmação quando houver risco de débito ou compromisso.
3. Executar débito, crédito, reserva, estoque e mudança de estado numa única transação de banco de dados.
4. Usar chave de idempotência para que repetição, timeout ou clique duplo não duplique a operação.
5. Registrar protocolo, ator, titular, origem `guild_id` quando disponível, horário, valores, tarifa, motivo e resultado.
6. Gerar lançamentos compensados no livro-razão. Correções são estornos/ajustes, nunca exclusão de histórico.
7. Informar claramente se a operação foi concluída, recusada, pendente ou não executada.
8. Responder de forma privada quando houver dados financeiros pessoais; paginar listagens longas.

## Catálogo de melhorias por comando

### Contas e movimentações

1. **`/balance`** — Posição patrimonial consolidada: conta, carteira, poupança, cofres e propriedades; distinguir patrimônio bruto de dívida e dinheiro imediatamente disponível; mostrar variação no período sem revelar dados a terceiros. A consulta foi aprimorada nesta etapa para exibir o patrimônio bruto já calculado pelo módulo de rankings.
2. **`/deposit`** — Confirmar origem e destino, aceitar valores compostos em Galeões/Sicles/Nuques, emitir recibo e proteger contra envio repetido.
3. **`/withdraw`** — Mostrar saldo disponível, aplicar limites configuráveis, exigir confirmação para valores altos e registrar comprovante.
4. **`/transfer`** — Prévia com beneficiário, valor, tarifa de 5% e total debitado; confirmação explícita; impedir auto-transferência, contas-bot e duplicidade; recibos para as duas partes e fluxo de contestação auditável.

### Poupança

5. **`/savings`** — Saldo, juros efetivamente pagos, períodos adiados por falta de Tesouraria e simulação claramente identificada como estimativa.
6. **`/savingsdeposit`** — Prévia de aplicação, confirmação, comprovante e opção futura de aporte recorrente com cancelamento e idempotência.
7. **`/savingswithdraw`** — Resgate parcial/total, prévia do saldo restante, confirmação para valores altos e lançamento contábil balanceado.

### Crédito

8. **`/loan`** — Simulação completa antes do pedido; juros únicos de 10%, parcelas, vencimentos, limite individual, reserva disponível e decisão automática/manual sem liberar recursos enquanto pendente.
9. **`/mycredit`** — Contratos ativos, pendentes, quitados e atrasados; parcelas, multas, saldo devedor, histórico e opção de consultar cada contrato.
10. **`/payloan`** — Prévia de alocação do pagamento, priorização de parcelas vencidas, pagamento parcial, antecipação e recibo de quitação.
11. **`/creditlimit`** — Limite total, utilizado e disponível, fórmula explicada, fatores positivos/negativos e simulador sem movimentar dinheiro.
12. **`/pendingloans`** — Fila de análise com paginação, antiguidade, valor, prazo, limite, situação da Tesouraria e resumo de risco sem expor dados desnecessários.
13. **`/decideloan`** — Aprovar, recusar ou solicitar documentos; justificativa obrigatória; revalidar reserva e limite na decisão; trilha de auditoria; nunca liberar duas vezes.

### Tesouraria

14. **`/treasury`** — Separar saldo livre, reservas comprometidas, receitas, despesas e obrigações futuras; mostrar alertas de liquidez e conciliação.
15. **`/fundtreasury`** — Prévia do aporte, origem identificada, confirmação, recibo e autorização da Diretoria; impedir aporte duplicado.

### Recompensas e profissões

16. **`/dailyreward`** — Cooldown global por usuário, sequência de dias, recompensas financiadas pela Tesouraria, eventos limitados e prevenção de resgate em vários servidores.
17. **`/jobs`** — Catálogo com salário, requisitos, cooldown, riscos narrativos, vagas e benefícios; salários sempre financiados.
18. **`/choosejob`** — Candidatura, requisitos, contrato, período de experiência, troca controlada e histórico profissional.
19. **`/work`** — Expediente com cooldown global, pagamento com origem contábil, eventos aleatórios limitados, desempenho e prevenção de execução simultânea.

### Cofres

20. **`/openvault`** — Identificador único, nome validado, categorias e custo/condições transparentes; limite por titular; registro de abertura.
21. **`/vaults`** — Lista paginada com saldo, tipo, segurança, data e movimentações recentes; nunca mostrar cofres de terceiros sem autorização.
22. **`/vaultdeposit`** — Validar propriedade e saldo, prévia, confirmação para valor elevado, recibo e contabilidade de custódia.
23. **`/vaultwithdraw`** — Validar titularidade, saldo e segurança; prévia e confirmação; registrar acesso, retirada e recibo.

### Loja, inventário e mercado

24. **`/shop`** — Catálogo paginado, categorias, estoque, preços, disponibilidade, promoções com prazo e descrição consistente.
25. **`/buyitem`** — Confirmar produto, quantidade, preço total e carteira; reservar estoque e debitar atomicamente; impedir compra duplicada.
26. **`/inventory`** — Inventário paginado, categorias, quantidades, itens negociáveis/equipados, valor de referência e histórico de aquisição.
27. **`/marketplace`** — Busca, filtros, ordenação, anúncios ativos, reputação verificada e denúncia com protocolo.
28. **`/sellitem`** — Validar posse e quantidade, reservar item ao publicar, mostrar taxas e preço final; evitar venda concorrente do mesmo item.
29. **`/buylisting`** — Reservar anúncio, debitar comprador, creditar vendedor líquido e Tesouraria, entregar item e encerrar anúncio numa transação atômica.
30. **`/cancellisting`** — Somente vendedor ou autoridade autorizada; devolver item uma única vez; registrar motivo e estado final.

### Propriedades e patrimônio

31. **`/properties`** — Catálogo paginado com localização narrativa, preço, manutenção, requisitos e rendimento apenas quando houver regra econômica aprovada.
32. **`/buyproperty`** — Prévia, verificação de saldo, contrato/registro, taxas explícitas e transferência atômica de titularidade.
33. **`/myproperties`** — Escrituras, preço de aquisição, despesas, situação, histórico e valor estimado separado do preço efetivamente pago.

### Rankings e perfil

34. **`/richest`** — Ranking global por patrimônio, períodos e histórico; distinguir patrimônio bruto/líquido e não duplicar saldos entre contas.
35. **`/networth`** — Consolidar dinheiro, poupança, cofres e ativos; mostrar método de cálculo, dívidas separadamente e patrimônio líquido somente quando passivos forem integralmente contabilizados.
36. **`/profile`** — Perfil bancário privado com situação, profissão, reputação, conquistas e patrimônio; controles de privacidade para informações públicas.
37. **`/achievements`** — Conquistas baseadas em eventos verificáveis, recompensas orçadas, temporadas, raridade e proteção contra farming.

### Leilões

38. **`/auctionhouse`** — Leilões ativos e encerrados, tempo restante, lance mínimo, lance líder e paginação.
39. **`/createauction`** — Reservar item, validar duração/preço, taxa transparente, regras e cancelamento permitido.
40. **`/bidauction`** — Incremento mínimo, reserva de saldo, devolução idempotente do lance superado, notificação e extensão anti-sniping.
41. **`/settleauction`** — Liquidação idempotente e recuperável após reinício; transferir item e valor uma vez; devolver reservas e arquivar resultado.

### Missões e atendimento

42. **`/quests`** — Missões diárias/semanais/especiais, critérios verificáveis, progresso, prazo, orçamento e recompensa.
43. **`/claimquest`** — Validar conclusão no servidor, resgate único, pagamento financiado e histórico.
44. **`/openrequest`** — Protocolo, categoria, descrição, anexos seguros e vínculo opcional com transação/contrato.
45. **`/myrequests`** — Histórico privado com estado, responsável, atualizações e protocolo.
46. **`/pendingrequests`** — Fila administrativa paginada, prioridade, idade, responsável e alertas de SLA.
47. **`/answerrequest`** — Resposta privada, histórico append-only, responsável e notificação sem vazar informações.
48. **`/closerequest`** — Motivo, resumo da solução, avaliação e reabertura controlada; somente titular ou equipe autorizada.

### Administração, eventos e reputação

49. **`/adminpanel`** — Painel da Diretoria com indicadores agregados, fila de aprovações, incidentes, alertas e atalhos administrativos.
50. **`/healthcheck`** — Integridade SQLite, ledger, tabelas, tarefas, backups e latência; diagnóstico sem expor segredos.
51. **`/prophet`** — Boletim narrativo com tendências fictícias claramente identificadas; sem promessas de retorno ou alterações financeiras.
52. **`/createevent`** — Evento global com regras, agenda, capacidade, orçamento e autorização para prêmios.
53. **`/events`** — Calendário, eventos ativos/futuros, regras, vagas e resultados.
54. **`/joinevent`** — Requisitos, inscrição idempotente, capacidade e confirmação.
55. **`/leaveevent`** — Saída registrada, regras de reembolso e prevenção de manipulação de vagas.
56. **`/closeevent`** — Apuração verificável, distribuição de prêmios orçados, encerramento idempotente e relatório.
57. **`/reviewtrade`** — Avaliação vinculada a compra concluída, uma avaliação por negócio/parte, moderação e contestação.
58. **`/reputation`** — Média e quantidade de avaliações verificadas, contexto, sinalização de abuso e privacidade.
59. **`/taxconfig`** — Alteração de taxa com limites, justificativa, prévia do impacto, auditoria e vigência futura sem retroatividade.
60. **`/taxstatus`** — Taxas atuais, histórico, arrecadação por período e autor da última alteração.

### Cartões internos

61. **`/issuecard`** — Emissão de cartão exclusivamente fictício/interno, regras, limites, identificador mascarado e trilha.
62. **`/mycard`** — Status, limite, utilização, compras e histórico privado.
63. **`/lockcard`** — Bloqueio imediato, motivo, confirmação e registro.
64. **`/unlockcard`** — Verificação do titular, confirmação e registro; autoridade administrativa não deve contornar validações sem trilha.
65. **`/cardlimit`** — Limites diários/mensais, solicitação de aumento, análise e aprovação.
66. **`/cardbuy`** — Prévia, autorização, limite, débito atômico, recibo e idempotência; cartão não é pagamento real.

### Seguros

67. **`/insuranceconfig`** — Produtos, cobertura, prêmio, franquia, carência, exclusões e vigência; mudanças críticas auditadas.
68. **`/insuranceinfo`** — Comparação clara de planos, preço, cobertura, requisitos e exclusões.
69. **`/insureproperty`** — Validar propriedade, cotar prêmio, confirmar contratação, criar apólice e registrar pagamento.
70. **`/mypolicies`** — Apólices ativas/encerradas, vigência, cobertura, prêmio e sinistros.
71. **`/fileclaim`** — Protocolo, documentação, vínculo com apólice e prevenção de pedidos duplicados.
72. **`/pendingclaims`** — Fila de análise com evidências, cobertura, reserva necessária e prioridade.
73. **`/decideclaim`** — Aprovar/recusar com motivo, revalidar cobertura e reserva, pagar uma vez e registrar decisão.

### Extrato, controles e auditoria

74. **`/statement`** — Extrato paginado e filtrável por período/tipo, saldo inicial/final, tarifas, protocolo e exportação futura em PDF.
75. **`/adjustbalance`** — Somente Diretor-Geral; motivo obrigatório, prévia, confirmação reforçada, origem contábil explícita e auditoria imutável.
76. **`/modulecontrol`** — Ativação/manutenção seletiva, justificativa, dependências, estado atual e auditoria.
77. **`/emergencystop`** — Pausa persistente de operações de risco, consultas preservadas, ativação/desativação auditada e recuperação controlada.
78. **`/bankcontrols`** — Visão global de módulos, limites, autonomia, aprovações, tarefas e estado de emergência.
79. **`/ledgercheck`** — Conciliação por evento e conta, detecção de eventos ausentes/duplicados e divergências; relatório exportável; nunca corrigir silenciosamente.

## Sistemas transversais a todos os comandos

### Experiência e comunicação
- Cabeçalho institucional consistente, nomes de departamentos e linguagem dos duendes.
- Sistema visual centralizado: helper/factory compartilhada para embeds, cor institucional única, títulos, rodapés, ícones, espaçamento, mensagens de sucesso/erro/pendência e paginação consistentes; comandos não devem definir cores próprias.
- `/setbankcolor`: comando global e exclusivo do Diretor-Geral para alterar a cor institucional por código hexadecimal validado; persistência no banco, auditoria de valor anterior/novo e aplicação imediata a todos os comandos e servidores. Falha fechada se `DIRECTOR_USER_ID` não estiver configurado.
- Valores importantes em linhas `>` e negrito; explicações curtas, completas e sem ambiguidades.
- Mensagens de sucesso, pendência, recusa e falha distintas.
- Paginação e limites em listas; botões com proprietário, validade e confirmação.
- Respostas efêmeras para dados privados e comprovantes com protocolo.

### Segurança e governança
- Verificação de permissões no serviço de domínio.
- Confirmação de operações sensíveis, proteção contra replay e idempotência.
- Limites configuráveis, detecção de padrões anômalos e fluxo de contestação.
- Auditoria de ator, alvo, motivo, servidor de origem e resultado.
- Pausa de emergência e manutenção seletiva testadas em cada módulo.

### Contabilidade e automação
- Ledger balanceado e imutável; estornos compensatórios.
- Reservas explícitas para poupança, crédito, leilões, seguros e recompensas.
- Scheduler persistente, recuperável e idempotente após reinício.
- Notificações configuráveis de operações, vencimentos, aprovações e incidentes.
- Relatórios diários, semanais e mensais com dados agregados.

### Novos recursos que dependem da base
- Investigação financeira e alertas de fraude com revisão humana.
- Contratos digitais para crédito, vendas e acordos.
- Reputação baseada exclusivamente em operações concluídas.
- Central de documentos, recibos, escrituras e certificados.
- Cobranças agendadas, cofres conjuntos, folha empresarial e heranças — somente após regras contábeis, autorização e testes específicos.

## Ordem de execução e critérios de conclusão

**Fase 1 — Integridade e segurança:** ledger, idempotência, autorização, concorrência, contexto de origem e controles globais.

**Fase 2 — Fluxos financeiros:** transferências, poupança, crédito, Tesouraria, cofres, cartões e seguros.

**Fase 3 — Comércio e progressão:** loja, mercado, leilões, propriedades, empregos, recompensas, missões e reputação.

**Fase 4 — Atendimento e interface:** tickets, eventos, mensagens, paginação, confirmações, comprovantes e notificações.

**Fase 5 — Administração e relatórios:** painel, auditoria, saúde, extratos, backups e conciliação.

**Fase 6 — Homologação final:** testes de integração multi-servidor, concorrência, reinício, restauração, privacidade e CI. Esta fase é a última e não autoriza ativação.

Um item só pode ser marcado como concluído após inspeção do código, testes reproduzíveis de sucesso/erro/concorrência aplicáveis, autorização e privacidade verificadas, contabilidade conciliada e CI verde. Até lá, seu estado é **pendente**, **parcial** ou **em validação**.

## Estado desta revisão

- Inventário do código: 79 comandos slash identificados em `commands/banco.py`.
- Identidade visual uniforme e `/setbankcolor`: requisito formalizado nesta revisão no plano dos 79 comandos; implementação e testes ainda pendentes. A configuração será global, persistente e exclusiva do Diretor-Geral.
- Alterações de código nesta revisão: `/balance` apresenta o patrimônio bruto agregado, incluindo cofres e propriedades, com aviso explícito de que dívidas não são deduzidas; eventos de conclusão/erro dos comandos slash registram usuário, `guild_id`, nome do comando e classe do erro, sem armazenar argumentos nem valores financeiros; há testes para esses registros.
- Transferências: o comando `/transfer` usa o ID único da interação Discord como chave de idempotência; repetição da mesma interação retorna o resultado sem novo débito/crédito, e reutilização da chave com parâmetros diferentes é rejeitada. Os lançamentos contábeis da transferência também registram `guild_id` (com migração compatível para bancos existentes). Testes cobrem repetição e conflito de chave.
- A propagação de `guild_id` foi iniciada no fluxo de transferências, mas ainda não está aplicada a todos os módulos e lançamentos financeiros.
- Demais melhorias deste documento: escopo de execução; não são declarações de implementação concluída.
- Bot permanece offline; `ENABLE_BOT=false`; nenhuma sincronização, deploy ou alteração da `main`.
