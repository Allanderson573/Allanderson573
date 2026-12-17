# Guia de experiência, comandos e comunicação — Banco de Gringotes

> Documento de trabalho da branch `desenvolvimento-gringotes`. A integração real com Discord, hospedagem, proteção externa de dados e validação final continuam reservadas para as últimas etapas.

## 1. Identidade e tom institucional

Gringotes deve falar como um banco antigo, rigoroso, confiável e organizado. A linguagem será em português brasileiro, com vocabulário bruxo discreto e consistente: cliente, Diretoria-Geral, duendes, Departamento de Operações, Tesouraria, livro-razão, contrato, escritura, apólice, Salão de Leilões e Mercado Bruxo.

O humor pode aparecer em pequenas frases, mas nunca deve prejudicar a clareza de valores, regras, prazos, taxas, riscos ou decisões. Não usar textos excessivamente infantis, ameaçadores ou confusos.

### Formatação obrigatória das mensagens

- **Negrito** para valores, nomes, estados, prazos, decisões e informações que exigem atenção.
- Blocos `>` para avisos importantes, condições, observações legais/econômicas e comunicados da Diretoria.
- Títulos curtos para separar resumo, detalhes e próximos passos.
- Listas para parcelas, itens, etapas e resultados múltiplos.
- Emojis com moderação e sempre com função visual.
- Mensagens privadas para saldos, extratos, crédito, cartões, cofres, seguros e dados pessoais.
- Mensagens públicas apenas para informações públicas, rankings e comunicados que não revelem dados privados.

### Modelo de confirmação

**🏦 Gringotes — [nome da operação]**

> **Operação concluída.** Os registros do banco foram atualizados.

**Cliente:** @cliente  
**Valor:** 00 Galeões  
**Tarifa:** 00 Galeões  
**Saldo após a operação:** 00 Galeões

*Departamento de Operações — Gringotes*

### Modelo de erro

**⚠️ Não foi possível concluir a operação**

O pedido não foi executado porque [motivo específico].

> **Como resolver:** [ação concreta que o cliente pode realizar].

**Nenhum valor foi movimentado.** Quando aplicável, confirmar explicitamente que itens e fundos continuam protegidos.

### Modelo de aprovação pendente

**📜 Solicitação recebida — análise da Diretoria**

O pedido **não foi aprovado nem executado ainda**. Nenhum Galeão foi liberado ou debitado.

**Protocolo:** #0000  
**Valor solicitado:** 00 Galeões  
**Estado:** Aguardando decisão

> A Diretoria-Geral comunicará a decisão assim que a análise for concluída.

## 2. Regras de qualidade para todos os comandos

1. Toda operação financeira deve apresentar o valor, a conta de origem, a conta de destino, tarifas e resultado.
2. Sempre que tecnicamente disponível, mostrar saldo anterior e saldo posterior sem expor dados de terceiros.
3. Erros devem ser específicos: saldo insuficiente, limite excedido, módulo em manutenção, contrato pendente, item indisponível ou prazo encerrado.
4. Não afirmar que algo foi pago, aprovado, reservado ou entregue antes de a transação no banco de dados ser confirmada.
5. Operações repetidas devem ser idempotentes ou recusadas com explicação; nunca cobrar duas vezes por uma única ação.
6. Listagens devem ter paginação, ordenação estável, limites de exibição e estado vazio bem escrito.
7. Datas e prazos devem usar um formato uniforme e fuso horário documentado.
8. Descrever as regras antes de confirmar operações com taxas, juros, multas, custódia ou risco.
9. Ações administrativas devem mostrar protocolo, motivo e resultado e permanecer auditáveis.
10. Mensagens não devem revelar stack traces, caminhos internos, SQL, tokens ou dados privados.
11. Comandos em inglês, sem espaços e sem underscores; textos e explicações em português.
12. Toda descrição curta de comando deve ser compreensível sem exigir que o cliente conheça a implementação.

## 3. Catálogo de comandos e melhorias propostas

As sugestões abaixo são o padrão de evolução funcional e textual. Não significam que recursos novos já estejam implementados.

### Conta bancária e movimentações

| Comando | Experiência e melhorias propostas |
|---|---|
| `/balance` | Painel financeiro privado com conta bancária, carteira e poupança separados; total consolidado claramente identificado; aviso de que cofres e propriedades podem aparecer em patrimônio, mas não são saldo disponível. |
| `/deposit` | Recibo com origem na carteira, destino na conta, valor e saldo atualizado; explicar que depósito é gratuito. |
| `/withdraw` | Recibo com origem bancária e destino na carteira; avisar que saque é gratuito e validar saldo disponível. |
| `/transfer` | Prévia clara do valor enviado, tarifa de 5%, total debitado e destinatário; bloquear auto-transferência e confirmar que a tarifa vai para a Tesouraria. Considerar confirmação adicional para valores altos. |
| `/statement` | Extrato paginado, mais recente primeiro, com data, tipo, valor, tarifa, origem/destino e protocolo; filtros por período e categoria como evolução futura. |

### Poupança

| Comando | Experiência e melhorias propostas |
|---|---|
| `/savings` | Mostrar saldo reservado, taxa vigente, data do próximo processamento e histórico de juros; explicar que o rendimento depende de fundos suficientes na Tesouraria e não é garantido quando a reserva não comporta o pagamento. |
| `/savingsdeposit` | Recibo com origem bancária, destino poupança e saldo novo; operação gratuita. |
| `/savingswithdraw` | Recibo de resgate para a conta bancária; mostrar saldo restante e informar que não há tarifa. |

### Crédito e empréstimos

| Comando | Experiência e melhorias propostas |
|---|---|
| `/loan` | Antes de solicitar, apresentar principal, juros únicos de 10%, total, parcelas estimadas, vencimentos e consequência do atraso; separar pedido pendente de contrato aprovado. |
| `/mycredit` | Painel de contratos com estado, saldo devedor, parcelas pagas/abertas, vencimentos, multas e total para quitação; nunca misturar contratos diferentes. |
| `/payloan` | Mostrar distribuição do pagamento entre parcelas, multas e saldo; confirmar quitação total quando ocorrer; impedir pagamento acima do saldo devedor. |
| `/creditlimit` | Explicar os fatores que compõem o limite e diferenciar limite estimado de aprovação garantida. Mostrar teto e limite automático em linguagem clara. |
| `/pendingloans` | Fila privada da Diretoria com protocolo, solicitante, principal, custo total, parcelas, data e motivo/indicadores de risco disponíveis. |
| `/decideloan` | Exigir decisão explícita e motivo; apresentar resumo completo antes da decisão; revalidar elegibilidade e fundos da Tesouraria no momento de aprovar; registrar responsável e resultado. |
| `/treasury` | Painel privado com reserva disponível, compromissos previstos e fundos livres; distinguir saldo contábil de valor comprometido. |
| `/fundtreasury` | Recibo de aporte com origem na conta do Diretor-Geral e destino Tesouraria; deixar explícito que é transferência, não emissão de moeda. |

### Recompensas e profissões

| Comando | Experiência e melhorias propostas |
|---|---|
| `/dailyreward` | Mostrar recompensa recebida, horário da próxima elegibilidade e protocolo; informar o tempo restante exato quando ainda não estiver disponível. |
| `/jobs` | Catálogo de profissões com descrição temática, salário por expediente, intervalo, requisitos e vagas/estado, sem prometer vaga inexistente. |
| `/choosejob` | Apresentar deveres, salário e intervalo antes de registrar; confirmar profissão escolhida e impedir troca abusiva, se houver regra de cooldown. |
| `/work` | Recibo de expediente com profissão, remuneração, conta de destino e próximo horário elegível; impedir reivindicação duplicada. |

### Cofres

| Comando | Experiência e melhorias propostas |
|---|---|
| `/openvault` | Comparar cofre padrão, reforçado e encantado: custo, capacidade, regras e benefícios reais; mostrar limite de até três cofres e confirmar antes de criar se houver custo. |
| `/vaults` | Lista privada de cofres com identificador, tipo, saldo e estado; indicar capacidade se o sistema passar a impor capacidade. |
| `/vaultdeposit` | Recibo com cofre selecionado, origem bancária, valor e saldo do cofre. |
| `/vaultwithdraw` | Recibo com cofre, destino bancário, valor e saldo restante; validar propriedade do cofre no servidor. |

### Loja e inventário

| Comando | Experiência e melhorias propostas |
|---|---|
| `/shop` | Catálogo paginado com nome, descrição, preço, categoria, disponibilidade e limitações; mostrar claramente itens cosméticos, consumíveis e itens funcionais. |
| `/buyitem` | Prévia do item, preço e saldo necessário; após a compra, emitir recibo e atualizar inventário apenas depois da confirmação da transação. |
| `/inventory` | Inventário paginado com quantidades, itens reservados e disponíveis; impedir que itens reservados para venda/leilão sejam apresentados como livres. |

### Mercado Bruxo

| Comando | Experiência e melhorias propostas |
|---|---|
| `/marketplace` | Anúncios paginados com vendedor, artigo, preço, data e estado; reputação pode ser mostrada sem expor dados privados. |
| `/sellitem` | Prévia do anúncio, quantidade e preço; reservar itens atomicamente e explicar que ficam indisponíveis no inventário até venda ou cancelamento. |
| `/buylisting` | Mostrar vendedor, item, preço, imposto aplicável e total; impedir compra própria, anúncio expirado e dupla compra; emitir recibo para comprador e vendedor. |
| `/cancellisting` | Confirmar anúncio e quantidade a devolver; liberar os itens apenas após cancelamento confirmado. |

### Propriedades e patrimônio

| Comando | Experiência e melhorias propostas |
|---|---|
| `/properties` | Catálogo com descrição, preço, características e regras de propriedade; diferenciar preço de compra de valor de revenda, caso exista no futuro. |
| `/buyproperty` | Mostrar escritura, preço e saldo após compra; validar limite de aquisição e registrar a propriedade junto ao débito na mesma transação. |
| `/myproperties` | Registro privado de escrituras, data de aquisição, tipo e estado de seguro; não prometer renda ou valorização sem sistema real. |
| `/richest` | Ranking público com critério e data de cálculo; respeitar privacidade configurada e evitar revelar saldos detalhados. |
| `/networth` | Demonstrativo individual com banco, carteira, poupança, cofres e propriedades; identificar valores de aquisição como estimativa patrimonial, não dinheiro disponível. |

### Progressão, conquistas e missões

| Comando | Experiência e melhorias propostas |
|---|---|
| `/profile` | Perfil com nível, XP, progresso até próximo nível, profissão, marcos e resumo público; XP deve vir de eventos válidos e não de comandos manipuláveis. |
| `/achievements` | Conquistas separadas em desbloqueadas e secretas/pendentes; mostrar requisitos sem revelar surpresas quando forem secretas. |
| `/quests` | Missões diárias com objetivo, progresso atual, recompensa e prazo de renovação; progresso precisa ser derivado de ações verificadas. |
| `/claimquest` | Confirmar missão concluída, XP/recompensa e impedir resgate duplicado; indicar claramente quando ainda faltam requisitos. |

### Leilões

| Comando | Experiência e melhorias propostas |
|---|---|
| `/auctionhouse` | Lista paginada com artigo, vendedor, lance atual, incremento mínimo, prazo e estado; destacar leilões próximos do encerramento sem falsa urgência. |
| `/createauction` | Prévia com artigo, lance inicial, duração, regras e eventual taxa; reservar o item após validação e explicar como recuperar se não houver lance. |
| `/bidauction` | Mostrar lance atual, próximo lance mínimo e valor que ficará em custódia; devolver lances superados de forma rastreável e impedir lance após encerramento. |
| `/settleauction` | Resumo de vencedor, valor, item e liquidação; executar uma única vez, creditar vendedor e transferir artigo atomicamente; se não houver lance, devolver o artigo. |

### Atendimento dos duendes

| Comando | Experiência e melhorias propostas |
|---|---|
| `/openrequest` | Formulário curto com categoria, assunto e descrição; gerar protocolo e informar prazo/estado sem prometer tempo de resposta não configurado. |
| `/myrequests` | Histórico privado com protocolo, categoria, estado, última atualização e resposta; permitir reabrir apenas quando a regra permitir. |
| `/pendingrequests` | Fila da equipe autorizada com prioridade, idade, categoria e responsável; acesso deve depender de permissão granular, não apenas de ser administrador Discord. |
| `/answerrequest` | Resposta vinculada ao protocolo, com identificação do atendente e histórico preservado; não permitir que resposta sobrescreva mensagens anteriores. |
| `/closerequest` | Encerramento com motivo, resumo e possibilidade de avaliação; impedir encerramento de protocolo alheio por cliente não autorizado. |

### Administração, boletim e monitoramento

| Comando | Experiência e melhorias propostas |
|---|---|
| `/adminpanel` | Painel dividido por áreas: visão geral, economia, módulos, aprovações, permissões, auditoria e relatórios; mostrar ações disponíveis conforme permissão real do usuário. |
| `/healthcheck` | Relatório técnico resumido com estado SQLite, integridade, espaço e última rotina de backup; detalhes sensíveis apenas ao Diretor-Geral. |
| `/prophet` | Boletim do Profeta Diário com notícias econômicas do próprio banco: movimentações agregadas, eventos, recordes e avisos oficiais; nunca publicar dados pessoais. |

### Eventos e reputação

| Comando | Experiência e melhorias propostas |
|---|---|
| `/createevent` | Criar evento com título, descrição, vagas, data, regras e responsável; validar datas e impedir inscrições inconsistentes. |
| `/events` | Agenda com próximos eventos, vagas, estado e horários; paginação e ordenação cronológica. |
| `/joinevent` | Confirmação com evento, vagas e regras; impedir inscrição duplicada e fechar automaticamente quando lotar, se essa regra estiver ativa. |
| `/leaveevent` | Confirmar saída, liberar vaga e explicar eventual política de cancelamento. |
| `/closeevent` | Encerrar inscrições ou evento com motivo; distinguir encerramento de cancelamento e preservar participantes/histórico. |
| `/reviewtrade` | Avaliação após negociação concluída, uma por participante; escala e comentário com limites, proteção contra abuso e direito de resposta como evolução. |
| `/reputation` | Perfil comercial com nota, número de avaliações e histórico agregado; não permitir manipulação por contas alternativas ou avaliações sem transação. |

### Impostos mágicos

| Comando | Experiência e melhorias propostas |
|---|---|
| `/taxconfig` | Mostrar taxa atual, nova taxa, operações afetadas e exemplo de cálculo; exigir motivo e registrar a alteração; confirmar unidade em pontos-base para evitar erro de porcentagem. |
| `/taxstatus` | Relatório de taxas por operação, vigência e responsável pela última mudança; deixar claro que taxa zero significa ausência de cobrança. |

### Cartão virtual

| Comando | Experiência e melhorias propostas |
|---|---|
| `/issuecard` | Emissão de cartão virtual interno vinculado à conta Gringotes; explicar que não é cartão real e não funciona em estabelecimentos externos. |
| `/mycard` | Mostrar estado, limite diário, utilização e data de renovação; ocultar identificadores sensíveis. |
| `/lockcard` | Bloqueio imediato com confirmação e registro de horário; informar que novas compras serão recusadas. |
| `/unlockcard` | Desbloqueio somente pelo titular, com validação de segurança e confirmação do novo estado. |
| `/cardlimit` | Mostrar limite atual e novo limite solicitado; validar saldo/regras e explicar quando o limite entra em vigor. |
| `/cardbuy` | Prévia da compra, preço, limite restante e saldo; impedir cobrança duplicada e gerar recibo. |

### Seguro patrimonial

| Comando | Experiência e melhorias propostas |
|---|---|
| `/insuranceconfig` | Painel de prêmio, cobertura, duração, elegibilidade e disponibilidade da Tesouraria; alterações com motivo e auditoria. |
| `/insuranceinfo` | Condições completas, exclusões, prêmio, cobertura máxima, duração e estado de contratação; destacar que seguro desativado não aceita novas apólices. |
| `/insureproperty` | Prévia da propriedade, prêmio, cobertura e validade; confirmar antes de debitar e emitir número da apólice. |
| `/mypolicies` | Lista privada com apólice, propriedade coberta, vigência, prêmio, cobertura e estado. |
| `/fileclaim` | Pedido com apólice, descrição, valor e evidências permitidas; gerar protocolo e deixar claro que pedido não significa indenização aprovada. |
| `/pendingclaims` | Fila restrita à Diretoria com apólice, titular, valor, descrição e idade do pedido; evitar expor dados a auxiliares sem permissão. |
| `/decideclaim` | Aprovação ou recusa com justificativa obrigatória, verificação de cobertura e fundos; indenização só após confirmação transacional e auditoria. |

### Controles e auditoria da Diretoria-Geral

| Comando | Experiência e melhorias propostas |
|---|---|
| `/adjustbalance` | Exigir motivo, conta, usuário e operação; mostrar prévia do saldo anterior e posterior; ajustes extraordinários devem exigir aprovação reforçada e gerar trilha contábil. |
| `/modulecontrol` | Mostrar estado atual e efeito da alteração; exigir justificativa; informar quais serviços ficam indisponíveis e registrar responsável. |
| `/emergencystop` | Confirmação explícita com motivo e escopo; ao ativar, explicar que novas operações protegidas serão bloqueadas; ao desativar, exigir verificação antes da retomada. |
| `/bankcontrols` | Painel organizado por departamento com estado, motivo, responsável e horário; destacar pausa geral separadamente. |
| `/ledgercheck` | Resultado em linguagem clara: eventos examinados, inconsistências, débitos e créditos; se houver divergência, recomendar suspensão seletiva e auditoria, sem tentar corrigir silenciosamente. |

## 4. Melhorias transversais prioritárias

### Segurança e permissões
- Matriz de permissões granulares para atendimento, eventos, relatórios e operações autorizadas.
- Diretor-Geral como autoridade máxima; auxiliares nunca podem promover a si mesmos, alterar o proprietário ou conceder permissões superiores às próprias.
- Verificação de autorização dentro da camada de serviço/negócio, não apenas no comando Discord.
- Limites por usuário, cooldowns, prevenção de spam e proteção contra chamadas simultâneas.
- Registro de tentativas negadas em operações administrativas sensíveis.

### Integridade financeira
- Livro-razão imutável, eventos únicos e transações atômicas.
- Reconciliação entre saldos operacionais e lançamentos contábeis.
- Chaves de idempotência para pagamentos, recompensas, juros, leilões e indenizações.
- Nunca permitir saldo negativo nem liberar crédito sem reserva disponível.
- Relatórios de compromissos futuros da Tesouraria.

### Usabilidade
- Respostas privadas por padrão em operações pessoais.
- Paginação para listas extensas.
- Botões de confirmação apenas quando houver risco ou consequência relevante.
- Mensagens consistentes em sucesso, erro, pendência, manutenção e recusa.
- Ajuda contextual e exemplos de formato de valores.

### Observabilidade e manutenção
- Logs estruturados sem tokens ou dados financeiros desnecessários.
- Métricas de falhas, tempo de resposta e rotinas agendadas.
- Alertas administrativos para falhas em pagamentos, juros, backups e liquidações.
- Migrações de banco versionadas e testadas sem apagar dados.

## 5. Ideias de evolução do universo bancário

Estas ideias ficam como propostas, não como funcionalidades já disponíveis:

1. **Livro de Registros do Cliente:** histórico de contratos, escrituras, apólices e movimentações num único painel privado.
2. **Cofres com histórico de acesso:** registro de depósitos, retiradas e alterações de segurança.
3. **Ordens agendadas:** transferências recorrentes ou pagamentos programados, sempre com saldo e autorização revalidados no momento da execução.
4. **Certificados de crédito:** comprovantes de quitação e contratos concluídos.
5. **Central de notificações:** avisos de vencimento, aprovação, movimentação e evento, com preferências configuráveis.
6. **Relatórios econômicos da Diretoria:** circulação de moeda, receitas de tarifas, empréstimos ativos, compromissos e reservas.
7. **Sistema de disputas comerciais:** abertura de contestação vinculada a uma transação real, com histórico e decisão auditada.
8. **Programa de fidelidade:** benefícios não monetários ou recompensas financiadas e limitadas pela Tesouraria.
9. **Histórico de reputação:** avaliações vinculadas a negociações verificadas, com moderação e contestação.
10. **Central de documentos:** recibos e comprovantes numerados para operações relevantes.

## 6. Ordem de execução

A prioridade imediata é revisar e melhorar a experiência, a segurança e a consistência de todos os módulos e comandos na branch de desenvolvimento. O escopo de etapas finais permanece reservado:

- **Etapa 2 — Proteção externa dos dados e backups:** deixar para o final.
- **Etapa 3 — Hospedagem 24 horas:** deixar para o final.
- **Etapa 4 — Integração real com o Discord:** deixar para o final.
- **Etapa 5 — Testes finais e validação completa:** executar por último.

A documentação e o desenvolvimento não autorizam ativação, publicação ou deploy. A branch `main` permanece intocada e o bot permanece offline até autorização expressa do Diretor-Geral.
