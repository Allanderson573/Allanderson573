# Arquitetura global e multi-servidor — Banco de Gringotes

> Especificação técnica para a branch `desenvolvimento-gringotes`. Este documento define o comportamento global desejado; itens ainda não implementados não devem ser anunciados como disponíveis.

## 1. Modelo institucional

Gringotes é **um único banco global**, não uma coleção de bancos independentes por servidor. Os servidores Discord são pontos de acesso à mesma instituição.

- Uma identidade bancária por ID global do usuário Discord.
- Uma conta, carteira, poupança, conjunto de cofres, contratos, inventário, patrimônio e reputação por cliente.
- Uma Tesouraria central e um livro-razão global.
- Operações iniciadas em qualquer servidor atualizam o mesmo patrimônio.
- Sair de um servidor não encerra a conta nem apaga dados.
- Canais, cargos, painéis e preferências de comunidade podem ser configurados por servidor, sem particionar o dinheiro.

## 2. Separação de dados

### Dados globais
- Contas e saldos.
- Transações e livro-razão.
- Crédito, parcelas, pagamentos e histórico.
- Poupança, cofres e patrimônio.
- Inventário, anúncios, leilões e reputação.
- Recompensas, profissões e limites temporais globais.
- Tesouraria, políticas econômicas e auditoria da Diretoria.

### Dados por servidor
- Configuração de canais e mensagens.
- Cargos locais e permissões de atendimento comunitário.
- Preferências de idioma e apresentação.
- Eventos e atividades restritas à comunidade, quando assim configuradas.
- Logs operacionais locais que não contenham dados financeiros privados.

Toda tabela ou registro que seja realmente específico de uma comunidade deve carregar `guild_id`. Tabelas financeiras globais não devem usar `guild_id` como parte da chave da conta ou do saldo.

## 3. Identidade e autorização da Diretoria

A autoridade máxima é a identidade Discord configurada em `DIRECTOR_USER_ID`, independente de quem seja proprietário de cada servidor onde o bot estiver instalado.

- O valor deve ser um ID numérico Discord configurado fora do código.
- Se estiver ausente ou inválido, operações exclusivas da Diretoria devem falhar fechadas (negar acesso).
- Ser administrador ou proprietário de um servidor não concede automaticamente poderes bancários.
- Auxiliares podem receber permissões granulares no futuro, mas nunca podem se promover nem alterar a identidade da Diretoria.
- Toda ação administrativa registra autor, escopo, motivo, horário e resultado.

## 4. Regras de economia global

- Recompensa diária, expediente e cooldowns semelhantes são globais por usuário, não por servidor.
- Limites de crédito consideram o histórico global, contratos ativos e capacidade da Tesouraria.
- Transferências entre clientes funcionam independentemente do servidor em que cada um está; o comando aceita ID Discord ou menção e valida o destinatário globalmente.
- Eventos locais não devem duplicar recompensas globais ao permitir participação em vários servidores.
- A mesma operação deve ter uma chave de idempotência global, impedindo resgates ou pagamentos repetidos por chamadas concorrentes.
- O contexto do servidor de origem deve ser guardado como metadado de auditoria, não como proprietário dos fundos.

## 5. Infraestrutura e escala

### Etapa atual
O projeto utiliza SQLite. Uma única instância do bot com um único arquivo de banco compartilhado pode oferecer uma economia global multi-servidor. SQLite em disco local não deve ser compartilhado diretamente por várias máquinas ou réplicas independentes.

### Escala futura
Antes de executar múltiplas instâncias ou hospedar em várias máquinas:
1. Migrar para PostgreSQL gerenciado.
2. Adotar migrações de esquema versionadas.
3. Usar transações e restrições únicas no banco central.
4. Implementar locks ou filas de trabalho distribuídas para tarefas programadas.
5. Garantir eleição de um único executor por tarefa e idempotência.
6. Configurar pool de conexões, limites, backups externos e restauração testada.
7. Implementar monitoramento de latência, conexões, filas, erros e divergências contábeis.

Não executar múltiplas cópias independentes de SQLite esperando que compartilhem saldos.

## 6. Privacidade e segurança multi-servidor

- Respostas financeiras devem ser privadas (ephemeral ou canal privado apropriado).
- Nenhum comando pode aceitar um ID de usuário e revelar saldo ou extrato sem autorização explícita.
- Cargos de moderação de um servidor não concedem acesso ao patrimônio de um cliente.
- Dados financeiros não devem aparecer em rankings públicos detalhados.
- Logs públicos mostram somente estatísticas agregadas.
- Limites de frequência devem considerar usuário global e, quando necessário, servidor.
- Ao remover o bot de um servidor, manter dados bancários globais e remover apenas configurações locais conforme política de retenção.

## 7. Testes obrigatórios

- Mesmo usuário em dois servidores consulta exatamente a mesma conta.
- Transferência iniciada em um servidor aparece no extrato global.
- Recompensa diária resgatada em um servidor não pode ser resgatada novamente em outro.
- Usuário que sai de um servidor mantém saldo, contratos e cofres.
- Proprietário de outro servidor não ganha privilégios de Diretor-Geral.
- O `DIRECTOR_USER_ID` autorizado mantém poderes em qualquer servidor onde o bot esteja instalado.
- Configuração ausente ou inválida nega operações administrativas.
- Operações simultâneas em servidores diferentes não duplicam débito, crédito, recompensa ou liquidação.
- Dados locais de canais e cargos não alteram o saldo global.
- Migração futura para PostgreSQL preserva IDs, saldos, protocolos e integridade do livro-razão.

## 8. Estado de implementação

- A estrutura atual de contas usa o ID do usuário como chave, sem particionar saldo por servidor.
- A autorização da Diretoria foi ajustada para usar `DIRECTOR_USER_ID`, em vez de depender do proprietário do servidor atual.
- O comando `/transfer` foi ajustado para receber um ID Discord/menção, validar o usuário globalmente e permitir transferências entre servidores.
- O exemplo de configuração inclui `DIRECTOR_USER_ID`.
- A migração completa para arquitetura distribuída, PostgreSQL, tarefas distribuídas e testes de integração multi-servidor permanece pendente.
- O bot continua offline. Não houve deploy nem autorização para ativação.
