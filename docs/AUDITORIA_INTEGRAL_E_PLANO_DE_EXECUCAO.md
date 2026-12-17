# Auditoria integral e plano de execução — Banco de Gringotes

> Documento vivo de engenharia da branch `desenvolvimento-gringotes`. Este documento organiza a renovação total. Uma funcionalidade só pode ser marcada como concluída após inspeção do código, testes reproduzíveis e validação dos seus efeitos integrados. Planejamento não significa implementação.

## Objetivo

Transformar Gringotes em uma única instituição bancária fictícia, global e multi-servidor, com experiência consistente, economia sustentável, segurança em profundidade, automações recuperáveis, administração centralizada e operação observável.

## Restrições permanentes

- Trabalhar exclusivamente na branch `desenvolvimento-gringotes`.
- Não alterar, mesclar ou publicar na branch `main`.
- Não iniciar o bot, fazer deploy, sincronizar comandos em ambiente real ou ativar integrações sem autorização expressa.
- Não solicitar, registrar ou inserir tokens, senhas ou IDs secretos em código/documentação.
- A identidade da Diretoria-Geral vem de `DIRECTOR_USER_ID`; proprietário ou administrador de servidor não ganha poderes bancários automaticamente.
- Uma identidade Discord corresponde a uma conta global; servidores são pontos de acesso, não economias independentes.
- Comandos slash em inglês, sem espaços e sem underscores; mensagens em português brasileiro.
- Valores monetários permanecem em Nuques inteiros: 1 Galeão = 493 Nuques; 1 Sicle = 29 Nuques.
- Mudanças econômicas devem preservar as regras aprovadas e nunca criar dinheiro sem origem contábil identificada.

## Estado inicial verificado nesta revisão

Branch examinada: `desenvolvimento-gringotes`  
Commit-base examinado: `506c4a4c25fe628c067b2cbc06dc67ed0323bbfc` (auditoria revisada novamente após as alterações de idempotência e origem)

A árvore contém módulos para banco, poupança, crédito, economia, cofres, loja, mercado, propriedades, leilões, missões, progressão, atendimento, eventos, reputação, impostos, cartões, seguros, Tesouraria, painel administrativo, monitoramento e backups, além de testes para grande parte desses módulos.

**Isso comprova a existência dos arquivos e de funcionalidades documentadas, não que todos os fluxos estejam livres de defeitos ou prontos para produção.**

### Correção documental necessária

O README descrevia o Diretor-Geral como proprietário do servidor. Isso está desatualizado: o código atual usa `DIRECTOR_USER_ID` e a autorização é global. A documentação deve refletir essa regra e explicar que a configuração é obrigatória para habilitar operações administrativas.

### Lacunas conhecidas que exigem implementação ou validação

- A arquitetura global ainda precisa de testes de integração reais entre servidores e de uma revisão sistemática dos cooldowns, tarefas e registros de origem.
- O ledger e os fluxos contábeis precisam ser auditados em conjunto; não presumir que toda mutação de saldo já tenha lançamento balanceado.
- O contexto `guild_id` de origem ainda precisa ser propagado para os registros de auditoria aplicáveis.
- A rotina de automações deve ser revista para garantir recuperação após reinício, execução única e idempotência.
- Backups locais precisam de teste periódico de restauração e estratégia externa antes de produção.
- O README e as mensagens dos comandos precisam ser confrontados com o comportamento real.
- A autorização global precisa ser verificada em cada comando administrativo e em cada função de serviço sensível, não apenas na camada visual.
- A sincronização de comandos e a configuração de produção não devem ser executadas durante esta fase.

### Atualização de implementação — 17/12/2026

- Transferências agora aceitam chave de idempotência, usam o ID da interação Discord no comando e rejeitam reutilização da chave com parâmetros diferentes.
- Depósitos/resgates de poupança, depósitos/retiradas de cofres e compras da loja também passaram a usar a chave compartilhada de idempotência, alimentada pelo ID da interação Discord. Repetições retornam o resultado anterior sem repetir movimentação; reutilização com parâmetros diferentes é recusada. Foram incluídos testes para repetição e conflito.
- A mesma proteção foi ampliada para movimentações entre conta e carteira, pagamentos de crédito, compras com cartão virtual, criação/compra de anúncios no mercado e criação/lances em leilões. Os comandos passam o ID da interação Discord, e os resultados anteriores são devolvidos sem repetir a movimentação.
- A atribuição de origem por guild_id foi implementada e coberta por testes nos fluxos de transferências, recompensas diárias, folha de pagamento, poupança, cofres, compras da loja, compras do mercado, lances/liquidações de leilão e operações de crédito iniciadas/decididas no servidor.
- A camada de serviço agora valida a identidade da Diretoria em configurações fiscais, configurações e decisões de sinistros, criação/encerramento de eventos e respostas/encerramentos administrativos de tickets. O controle de permissões não depende apenas da checagem no comando slash.
- O esquema do ledger recebe migração compatível para a coluna guild_id; operações automáticas globais (por exemplo, rendimento mensal e liquidação acionada pelo scheduler) permanecem sem guild de origem e são identificadas como tarefas do sistema.
- Foram adicionados testes para idempotência concorrente de transferências, conflito de chave, migração, tarifa zero e atribuição de servidor em diversos módulos.
- A CI do commit 80e92d1870d65370c024bad0ebb2140801d87143 foi aprovada em Python 3.10, 3.11 e 3.12, com 105 testes aprovados e build Docker concluído. Isso valida a propagação de guild_id e os testes de idempotência presentes nesse commit.
- **Não concluído:** idempotência geral de compras, lances, saques e pagamentos; auditoria de permissões em todos os serviços; teste real multi-servidor; recuperação e execução única dos schedulers; backup externo cifrado; homologação completa.

### Indicador de progresso

Estimativa atual de preparação integral para produção: **42%**. É um indicador de engenharia, não uma contagem de comandos existentes. A estimativa considera que os módulos e 79 comandos já existem, mas segurança operacional, idempotência ampla, autorização integral, tarefas recuperáveis, infraestrutura externa e homologação ainda não estão concluídas. O percentual só deve subir quando novos critérios desta matriz forem implementados e validados.

## Matriz de auditoria completa

### A. Identidade, contas e privacidade
- [ ] Uma conta global por Discord user ID.
- [ ] Nenhuma conta duplicada por servidor.
- [ ] Consulta privada de saldos, extratos, cofres, crédito, cartões e apólices.
- [ ] Saída de um servidor não apaga dados globais.
- [ ] Exclusão/retensão de dados documentada, respeitando o livro-razão.
- [ ] Nenhum ID informado pelo usuário permite consultar dados privados de terceiros sem autorização.

### B. Núcleo monetário e contabilidade
- [ ] Toda mutação de saldo passa por serviço financeiro central.
- [ ] Débitos e créditos são atômicos e balanceados.
- [ ] Nenhum saldo pode ficar negativo.
- [ ] Tarifas, juros, multas e impostos têm origem e destino explícitos.
- [ ] Cada operação tem protocolo e chave de idempotência.
- [ ] Estornos são lançamentos compensatórios; histórico nunca é apagado.
- [ ] Conciliação detecta divergências sem corrigi-las silenciosamente.
- [ ] Emissão inicial e ajustes administrativos são contabilizados.
- [ ] Testes de concorrência cobrem transferências, compras, lances e resgates.

### C. Transferências e pagamentos
- [ ] Validar destinatário, bots, auto-transferência e IDs inválidos.
- [ ] Exibir valor, tarifa de 5%, total debitado e destinatário antes da confirmação quando aplicável.
- [ ] Evitar cobrança duplicada por reenvio ou timeout.
- [ ] Registrar servidor de origem quando a operação vier de guild.
- [ ] Definir limites configuráveis e proteção contra abuso.
- [ ] Cobranças, pagamentos recorrentes e agendamentos futuros só entram após desenho de cancelamento, saldo insuficiente e execução idempotente.

### D. Poupança, Tesouraria e investimentos
- [ ] Rendimento de 1% mensal aplicado uma única vez por período.
- [ ] Reservar fundos antes de creditar rendimento.
- [ ] Não prometer rendimento quando a Tesouraria não tiver saldo.
- [ ] Registrar passivos e obrigações da poupança.
- [ ] Simuladores não movimentam dinheiro.
- [ ] Novos investimentos exigem política de risco, liquidez e fonte de pagamento aprovada.

### E. Crédito
- [ ] Juros únicos de 10% aplicados uma única vez.
- [ ] Limite individual e limite global da Tesouraria respeitados.
- [ ] Aprovação automática e manual seguem os limites aprovados.
- [ ] Máximo de três parcelas.
- [ ] Multa única de 5% por parcela em atraso, sem duplicidade.
- [ ] Quitação antecipada, renegociação e contestação possuem cálculo e trilha auditável.
- [ ] Nenhuma cobrança confisca carteira ou saldo sem regra aprovada.
- [ ] Rejeição ou pendência nunca libera recursos.

### F. Cofres, cartões, seguros e patrimônio
- [ ] Limites, permissões e propriedade de cofres validados no servidor.
- [ ] Operações de custódia são contabilizadas.
- [ ] Cartões são apenas internos à economia fictícia; não representam meio de pagamento real.
- [ ] Limites diários e bloqueios são atômicos.
- [ ] Apólices têm vigência, cobertura, prêmio e exclusões transparentes.
- [ ] Sinistros não pagam antes da aprovação e da reserva suficiente.
- [ ] Escrituras, heranças e ativos têm regras de transferência e auditoria antes de lançamento.

### G. Mercado, loja, leilões e empresas
- [ ] Estoque e valores são reservados na mesma transação.
- [ ] Compra concorrente não vende o mesmo item duas vezes.
- [ ] Lances são reservados e devolvidos de forma idempotente.
- [ ] Liquidação automática é recuperável após reinício.
- [ ] Taxas aparecem antes da confirmação.
- [ ] Reputação só decorre de transações reais concluídas.
- [ ] Empresas, folha salarial e participações só entram com contabilidade integrada e limites antifraude.

### H. Empregos, recompensas, missões e progressão
- [ ] Cooldowns são globais por usuário.
- [ ] Recompensas não podem ser resgatadas em dois servidores.
- [ ] Pagamentos têm orçamento e fonte financeira.
- [ ] XP e conquistas derivam de eventos verificáveis.
- [ ] Eventos sazonais não multiplicam recompensas por participação duplicada.
- [ ] Ranking público não expõe saldos ou dados sensíveis.

### I. Atendimento, eventos e comunicação
- [ ] Tickets têm protocolo, estado, autor, responsável e histórico.
- [ ] Limites e permissões são validados no serviço.
- [ ] Respostas e notificações não vazam dados financeiros.
- [ ] Eventos têm fuso horário, capacidade e prevenção de inscrição duplicada.
- [ ] Comunicados e boletins usam dados agregados e verificáveis.
- [ ] Painéis e botões expirados não executam operações antigas.

### J. Administração e governança
- [ ] `DIRECTOR_USER_ID` é obrigatório e falha fechado.
- [ ] Nenhum proprietário de guild recebe privilégio automaticamente.
- [ ] Cada comando administrativo é verificado individualmente.
- [ ] Motivo obrigatório para ajustes, decisões e mudanças críticas.
- [ ] Auxiliares, se introduzidos, recebem permissões granulares.
- [ ] Pausa global e manutenção seletiva são persistentes e testadas.
- [ ] Ações críticas exigem confirmação e, quando adequado, aprovação adicional.
- [ ] Auditoria registra autor, ação, alvo, motivo, horário, origem e resultado.

### K. Interface e qualidade de mensagens
- [ ] Todos os comandos têm nomes e opções sem underscores.
- [ ] Textos em português, claros e imersivos sem sacrificar precisão.
- [ ] Valores e informações importantes destacados com `**` e blocos `>`.
- [ ] Mensagens específicas por operação, sem respostas genéricas repetidas.
- [ ] Erros explicam se houve ou não movimentação.
- [ ] Estados pendentes nunca são descritos como concluídos.
- [ ] Listas têm paginação, limites e estados vazios.
- [ ] Interações longas fazem defer e respondem dentro dos prazos do Discord.
- [ ] Respostas privadas são usadas para dados pessoais e financeiros.
- [ ] Embeds e componentes respeitam limites da API do Discord.

### L. Dados, migrações e infraestrutura
- [ ] Esquema documentado e migrações versionadas.
- [ ] Índices e restrições únicas revisados.
- [ ] SQLite configurado para o padrão de concorrência suportado.
- [ ] Não executar várias instâncias independentes com arquivos SQLite separados.
- [ ] Plano de migração para PostgreSQL antes de escalar horizontalmente.
- [ ] Segredos fora do repositório e logs.
- [ ] Docker executa com usuário não privilegiado e volumes persistentes.
- [ ] Health checks verificam aplicação, banco, scheduler e backups.
- [ ] Backups cifrados, externos e com restauração ensaiada antes da produção.

### M. Automação e observabilidade
- [ ] Tarefas têm identificador único, estado persistente e tentativas.
- [ ] Reinício não repete pagamentos.
- [ ] Falhas são registradas e alertadas.
- [ ] Um único executor processa cada tarefa.
- [ ] Métricas de latência, erros, filas, saldo e ledger.
- [ ] Alertas privados para falhas críticas.
- [ ] Monitoramento não revela dados sensíveis.

### N. Testes e entrega
- [ ] Testes unitários por módulo.
- [ ] Testes de integração entre módulos.
- [ ] Testes de autorização.
- [ ] Testes de concorrência e idempotência.
- [ ] Testes de migração e restauração.
- [ ] Testes de contrato dos comandos slash.
- [ ] CI verde em todas as versões Python suportadas.
- [ ] Revisão de dependências e vulnerabilidades.
- [ ] Manual de instalação, operação, incidentes e recuperação.
- [ ] Homologação sem token de produção.
- [ ] Ativação somente após autorização expressa do Diretor-Geral.

## Novos sistemas — backlog, não implementação automática

Após estabilizar a base, avaliar nesta ordem:

1. Notificações configuráveis e central de mensagens.
2. Cobranças e pagamentos agendados.
3. Cofres conjuntos com quórum de retirada.
4. Renegociação de crédito e contestação formal.
5. Conta e folha de pagamento empresarial.
6. Certificados de depósito com reserva prévia.
7. Heranças e testamentos com regras de inatividade e contestação.
8. Catálogo de documentos e certificados verificáveis.
9. Conselho consultivo de clientes.
10. Gazeta econômica com dados agregados.
11. Temporadas, títulos e recompensas cosméticas.
12. Simulador econômico sem movimentação real.
13. Museu e arquivo histórico institucional.
14. Expedições e eventos narrativos.
15. Integração opcional com PostgreSQL e fila distribuída.

## Critérios de conclusão

Uma área só será considerada concluída quando:
1. o código foi inspecionado;
2. as regras foram documentadas;
3. os testes cobrem sucesso, erro, concorrência e reinício quando aplicável;
4. os registros contábeis foram reconciliados;
5. as permissões e a privacidade foram testadas;
6. CI executou com sucesso;
7. o comportamento documentado corresponde ao código.

**Estado geral desta auditoria: em andamento.** Nenhum deploy, ativação ou merge para `main` está autorizado por este documento.
