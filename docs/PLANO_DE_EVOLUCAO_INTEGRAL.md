# Plano de evolução integral — Banco de Gringotes

> Documento de planejamento da branch `desenvolvimento-gringotes`. Este plano não autoriza deploy, ativação do bot, integração com servidor real ou alterações na branch principal.

## Visão do produto

O Banco de Gringotes deve funcionar como uma instituição fictícia completa dentro do Discord: uma única sede, administração centralizada pelo Diretor-Geral, atendimento dos duendes, operações financeiras consistentes e uma economia sustentável. A ambientação bruxa deve enriquecer a experiência sem esconder regras, custos, riscos ou resultados.

## Princípios inegociáveis

1. **Integridade financeira:** cada movimentação deve ser atômica, rastreável e refletida no livro-razão.
2. **Nenhum saldo negativo:** carteira, conta, poupança, cofres, custódia e Tesouraria devem respeitar seus limites.
3. **Idempotência:** cliques repetidos, reenvios e tarefas reiniciadas não podem duplicar pagamentos, recompensas, juros ou entregas.
4. **Privacidade por padrão:** saldos, crédito, extratos, cofres, cartões e apólices são respostas privadas.
5. **Privilégio mínimo:** auxiliares recebem permissões específicas; somente o Diretor-Geral controla funções críticas.
6. **Transparência:** custos, tarifas, juros, multas, prazos, limites e critérios aparecem antes da confirmação.
7. **Operação segura:** nenhuma funcionalidade deve alegar sucesso antes do commit no banco de dados.
8. **Disponibilidade responsável:** tarefas agendadas precisam sobreviver a reinícios sem executar duas vezes.
9. **Identidade consistente:** títulos próprios, mensagens em português, comandos em inglês sem espaços ou underscores e valores importantes no padrão `> **valor**`.
10. **Sem ativação implícita:** o bot permanece offline até autorização expressa.

## Experiência e comunicação

### Estrutura recomendada para mensagens

- Identificação institucional: **BANCO DE GRINGOTES**.
- Título específico da operação, sem repetir um título genérico em todos os comandos.
- Departamento responsável, quando relevante.
- Saudação ou introdução curta explicando o que aconteceu.
- Seção de detalhes com um único bloco de citação contendo nomes, valores, datas, protocolos e estados importantes.
- Resultado real da operação e próximos passos.
- Rodapé institucional breve, sem repetir frases longas em toda resposta.

### Regras de redação

- Sucesso: dizer o que foi concluído e qual registro foi atualizado.
- Erro: explicar o motivo concreto, informar se algum valor foi movimentado e indicar como resolver.
- Pendente: deixar explícito que ainda não houve aprovação, débito ou liberação.
- Recusa: apresentar a razão permitida e o canal de contestação, quando houver.
- Manutenção: informar escopo, impacto e estado do serviço; nunca inventar previsão de retorno.
- Avisos críticos: usar destaque sem excesso de emojis ou dramatização.
- Não expor IDs internos, stack traces, SQL, tokens, caminhos de servidor ou dados de terceiros.

## Melhorias transversais prioritárias

### 1. Núcleo financeiro e livro-razão
- Padronizar todos os movimentos em uma camada única de serviço.
- Exigir chave de idempotência para recompensas, compras, liquidações, juros, multas e rotinas agendadas.
- Registrar protocolo, autor, origem, destino, valor bruto, tarifa, valor líquido, horário UTC e referência da operação.
- Fazer lançamentos balanceados na mesma transação que altera os saldos.
- Implementar reconciliação que detecte divergências sem corrigir silenciosamente.
- Criar testes de concorrência para duas compras, dois lances ou dois resgates simultâneos.
- Definir política de estorno por lançamento compensatório; nunca apagar o histórico financeiro.

### 2. Segurança e controle administrativo
- Criar matriz de permissões por departamento e ação.
- Exigir motivo para ajustes, alterações de taxa, decisões de crédito, sinistros e manutenção.
- Aplicar confirmação reforçada a operações críticas e de alto valor.
- Revalidar autorização dentro da operação, não apenas na interface.
- Impedir escalada de privilégios por administradores auxiliares.
- Criar trilha de auditoria imutável para ações administrativas.
- Ter pausa geral e manutenção seletiva com estado persistente.
- Adicionar limites de frequência e proteção contra abuso de comandos.

### 3. Automação confiável
- Criar um registro persistente de tarefas com chave única, vencimento, tentativas e estado.
- Recuperar tarefas pendentes ao reiniciar.
- Usar janelas de processamento e travas para impedir dois workers de executar a mesma tarefa.
- Registrar falhas e permitir repetição segura.
- Criar alertas privados para tarefas críticas falhadas.
- Não prometer automação 24/7 enquanto não houver hospedagem ativa e monitorada.

### 4. Experiência no Discord
- Migrar fluxos longos para menus, botões e modais com confirmações explícitas.
- Paginar listas e limitar resultados.
- Incluir estados vazios úteis e mensagens de orientação.
- Usar respostas ephemeral para dados privados.
- Criar central de notificações configurável por usuário.
- Garantir que botões expirados ou mensagens antigas não executem ações indevidas.
- Padronizar componentes visuais e acessibilidade textual.

### 5. Observabilidade e continuidade
- Painel de saúde com banco de dados, fila de tarefas, última cópia de segurança e última reconciliação.
- Backups consistentes, criptografia e cópia externa quando a infraestrutura for escolhida.
- Testes periódicos de restauração em ambiente isolado.
- Rotação e proteção de logs; nunca registrar tokens ou dados sensíveis desnecessários.
- Documentar procedimentos de emergência e recuperação.
- Alertar sobre espaço insuficiente, falha de backup e divergência contábil.

## Ideias de novos serviços

As ideias abaixo são propostas para avaliação. Nenhuma deve ser ativada sem regras econômicas, testes e fundos suficientes.

### A. Cofres e patrimônio
- Cofre conjunto com titulares, cotitulares, permissões de depósito e retirada e quórum opcional para saque.
- Histórico de acesso e alertas de movimentação.
- Cofre temporário para guardar valores de uma negociação.
- Cofres especiais com benefícios cosméticos ou limites claramente definidos.
- Escrituras digitais com histórico de aquisição, transferência e seguro.
- Não implementar bônus de rendimento em cofres sem fonte de financiamento definida.

### B. Pagamentos e serviços
- Pagamentos recorrentes com limite, data, destinatário e cancelamento.
- Transferência agendada com prévia e confirmação no momento de execução.
- Cobranças entre usuários com vencimento, estado e contestação.
- Pagamento de taxas de eventos e inscrições com recibo.
- Histórico de pagamentos favoritos, sem armazenar dados de autenticação externos.

### C. Poupança e investimentos fictícios
- Depósitos com prazo fixo e taxa contratada, apenas se a Tesouraria reservar previamente os recursos.
- Simulador de juros que não movimenta dinheiro.
- Extrato de rendimento realizado versus rendimento projetado.
- Limite de exposição da Tesouraria e suspensão automática de novas contratações quando a reserva for insuficiente.
- Não criar investimento de risco, promessa de lucro ou rendimento automático sem modelo econômico aprovado.

### D. Crédito responsável
- Simulador de empréstimo antes do pedido.
- Calendário de parcelas e lembretes.
- Histórico de pontualidade e explicação dos fatores do limite.
- Renegociação mediante decisão autorizada e registro do contrato anterior.
- Contestação de cobrança e quitação antecipada com cálculo transparente.
- Limite global de crédito baseado na liquidez real da Tesouraria, além do limite individual.

### E. Comércio e leilões
- Custódia temporária de valores e artigos durante negociações.
- Mediação de disputa com protocolo e evidências.
- Histórico comercial e reputação vinculada a negócios reais.
- Proteção contra lance automático abusivo, sniping injusto e manipulação por contas alternativas.
- Liquidação e devolução idempotentes.
- Comissão e imposto claramente exibidos antes do lance ou compra.

### F. Atendimento e comunidade
- Central de ajuda com artigos e perguntas frequentes.
- Classificação automática de solicitações por assunto, sem decisões financeiras automáticas.
- Avaliação do atendimento e reabertura com justificativa.
- Notificações de andamento e prazo estimado somente quando houver SLA configurado.
- Eventos, torneios e campanhas com regras, inscrições e premiações financiadas.

### G. Progressão e reconhecimento
- Patentes honoríficas, distintivos e títulos cosméticos.
- Conquistas verificadas por ações registradas.
- Temporadas com placares e recompensas previamente orçadas.
- Histórico de contribuições ao banco e participação em eventos.
- Evitar recompensas que criem dinheiro sem lançamento e fonte de financiamento.

## Melhorias específicas nos comandos existentes

Todos os comandos atuais devem ser revisados com uma checklist comum:

- Descrição clara em português, mesmo que o nome slash seja em inglês.
- Autorização validada no servidor.
- Estado do módulo e pausa de emergência verificados.
- Entradas normalizadas e limites validados.
- Operação atômica e idempotente quando movimentar recursos.
- Mensagem de prévia antes de ações irreversíveis ou de alto valor.
- Recibo com protocolo e valores relevantes após confirmação.
- Resposta privada para informações pessoais.
- Logs sem segredos e auditoria para ações administrativas.
- Teste de sucesso, erro, concorrência e repetição.

Áreas abrangidas: conta, transferências, extrato, poupança, crédito, Tesouraria, recompensas, profissões, cofres, loja, inventário, Mercado Bruxo, propriedades, patrimônio, perfil, conquistas, leilões, missões, atendimento, painel, monitoramento, Profeta Diário, eventos, reputação, impostos, cartões, seguros, ajustes, controles de módulos, pausa de emergência e auditoria contábil.

## Roadmap recomendado

### Fase 1 — Fundação e segurança
- Revisar permissões, transações, livro-razão, idempotência e validação de entradas.
- Cobrir concorrência e cenários de falha.
- Revisar todos os pontos de movimentação de Galeões.
- Confirmar limites e compromissos da Tesouraria.

**Critério de saída:** nenhum fluxo financeiro crítico sem teste e trilha contábil.

### Fase 2 — Comunicação e experiência
- Criar componentes/helpers de mensagem reutilizáveis.
- Aplicar títulos exclusivos por operação e departamento.
- Padronizar bloco único de citação para nomes e valores importantes.
- Revisar mensagens de sucesso, erro, pendência, recusa e manutenção.
- Melhorar paginação, menus, confirmações e notificações.

**Critério de saída:** todos os comandos existentes seguem o mesmo padrão e têm estados claros.

### Fase 3 — Automação e operação
- Persistência de tarefas, recuperação após reinício e prevenção de duplicidade.
- Alertas de falha e painel de observabilidade.
- Testes de backup e restauração.
- Revisão do Docker e das políticas de logs.

**Critério de saída:** tarefas críticas podem ser retomadas com segurança após reinício e restauração foi testada em ambiente isolado.

### Fase 4 — Novos serviços
Priorizar, nesta ordem:
1. Central de notificações configurável.
2. Cobranças e pagamentos agendados.
3. Cofre conjunto com permissões.
4. Mediação de disputas no Mercado Bruxo.
5. Simulador de crédito e calendário de parcelas.
6. Relatórios econômicos e certificados de depósito pré-financiados.
7. Progressão cosmética e temporadas.

**Critério de saída:** cada novo serviço tem regra, fonte de fundos, permissões, auditoria e testes definidos.

### Fase 5 — Etapas finais reservadas
Manter para o final, conforme decisão já tomada:
1. Proteção e backup externo.
2. Escolha e configuração da hospedagem 24 horas.
3. Integração real com o servidor Discord.
4. Testes finais completos e autorização expressa para ativação.

## Indicadores para a Diretoria-Geral

O painel administrativo deve acompanhar, no mínimo:
- Total de Galeões emitidos e em circulação.
- Saldos da Tesouraria, fundos livres e compromissos futuros.
- Total de crédito concedido, saldo a receber e parcelas em atraso.
- Juros, tarifas, multas e impostos arrecadados.
- Volume de transferências, compras, vendas e leilões.
- Falhas de tarefas automáticas, backups e reconciliações.
- Solicitações abertas, tempo de atendimento e pendências.
- Alterações administrativas por período.
- Estado dos departamentos e da pausa de emergência.

## Decisões econômicas que não devem ser presumidas

- Taxas de rendimento e sua fonte de financiamento.
- Novas tarifas e impostos.
- Recompensas monetárias e orçamento de eventos.
- Regras de cofre conjunto e responsabilidade por retiradas.
- Limites globais de empréstimo e reserva mínima da Tesouraria.
- Comissão de mercado e leilões.
- Penalidades, renegociação e regras de contestação.

Quando uma decisão afetar dinheiro, o padrão é propor simulações e apresentar impacto antes de qualquer alteração.

## Restrições de desenvolvimento

- Trabalhar somente na branch `desenvolvimento-gringotes`.
- Preservar `main`.
- Não fazer merge, deploy, publicar, conectar ao servidor real ou ligar o bot sem autorização expressa.
- Não afirmar que uma ideia está implementada até existir código, testes e confirmação do CI.
- Atualizar documentação e testes junto com cada funcionalidade.
