# Arquitetura e limites operacionais

## Visão atual

O bot é um único processo Python com extensões Discord separadas por domínio: banco, carreiras, recompensas, manutenção, patrimônio, mercado, catálogo, administração, governança, imóveis, contratos, seguros e atendimento. Os servidores Discord são apenas interfaces; os registros financeiros são indexados pelo ID global do usuário, sem separar saldos por servidor.

O armazenamento atual é SQLite em modo WAL, com transações BEGIN IMMEDIATE, chaves de idempotência e restrições únicas. Isso é adequado para desenvolvimento, staging e uma implantação pequena com **um único processo gravador** e armazenamento local persistente.

## Limite importante do SQLite

- Não execute várias instâncias do bot apontando para o mesmo arquivo SQLite.
- Não coloque o banco ativo em pasta de rede, sincronizada ou em volume com semântica de bloqueio incerta.
- WAL melhora concorrência de leitura, mas SQLite continua tendo um único gravador por vez.
- O backup automático é local; uma cópia local não protege contra perda do host ou do disco.
- A economia continua global entre todos os servidores atendidos pela mesma instância e pelo mesmo arquivo.

## Caminho recomendado para escala

Antes de operar várias instâncias, shards independentes ou volume alto, migrar para PostgreSQL gerenciado. Não basta trocar a string de conexão: a camada de persistência deve ser adaptada e testada.

### Requisitos obrigatórios da migração

1. Preservar saldos como inteiros em Nuques; não usar FLOAT ou REAL.
2. Preservar uma chave única para cada interação financeira e cada resgate por usuário/tipo/período.
3. Executar débito, crédito, taxa, dívida, ledger e auditoria na mesma transação.
4. Usar bloqueios de linha ou isolamento transacional equivalente para impedir saldo negativo e dupla aprovação.
5. Criar migrações versionadas e reversíveis quando possível.
6. Garantir índices para usuário, histórico, empréstimos ativos/pendentes, recompensas e chaves de idempotência.
7. Fazer backups externos, criptografados e com restauração testada; considerar recuperação point-in-time.
8. Testar concorrência real com múltiplas conexões e processos.

### Sequência segura de cutover

1. Provisionar PostgreSQL e credenciais com privilégio mínimo.
2. Criar esquema e executar migrações em ambiente vazio.
3. Importar uma cópia de staging; reconciliar quantidade de contas, saldos, dívidas, recompensas e lançamentos.
4. Executar testes de invariantes e comparar totais antes/depois.
5. Congelar gravações no SQLite durante a janela final.
6. Fazer snapshot final, importar, reconciliar e apontar uma única instância para PostgreSQL.
7. Manter SQLite original em modo somente leitura até a validação e preservar plano de rollback.
8. Só então habilitar mais instâncias, uma por vez.

Não implementar dual-write entre SQLite e PostgreSQL como atalho: sem protocolo de consistência, isso cria divergência financeira.

## Invariantes contábeis

- 1 Galeão = 493 Nuques; 1 Sicle = 29 Nuques.
- Todo valor persistido é inteiro e positivo, exceto ajustes compensatórios explicitamente auditados.
- Um saldo nunca pode ficar negativo ou ultrapassar o limite técnico configurado.
- Uma operação repetida não pode gerar novo crédito ou débito.
- Uma falha no meio de uma operação deve reverter todas as alterações daquela operação.
- Correções devem ser lançamentos compensatórios, nunca apagar o histórico.
- Empréstimos pendentes não creditam carteira antes da aprovação.
- Multas e vencimentos não devem ser ativados sem regra aprovada pelo proprietário.

## Estado

A implementação atual usa SQLite. A migração PostgreSQL está documentada como requisito de escala, mas não foi executada nem simulada contra um servidor real.


## Domínios institucionais adicionados

- `commands/governance.py`: indicadores do Banco Central, Conselho Econômico, reputação, denúncias, investigação, recursos, Profeta Diário e temporadas/torneios.
- `commands/estate.py`: catálogo global de imóveis, escrituras e compras atômicas.
- `commands/contracts.py`: propostas bilaterais, aceite, confirmação de cumprimento e disputas.
- `commands/insurance.py`: planos configuráveis, reserva segregada, apólices e sinistros com pagamento condicionado à reserva.
- `commands/admin.py`: painel de leitura consolidada que depende das tabelas criadas pelas extensões institucionais; por isso, é consultado após a inicialização de todas as extensões.

Os módulos compartilham o mesmo SQLite global e registram operações administrativas na trilha de governança. As mutações financeiras permanecem em transações SQLite; não existe execução de comandos ou conexão Discord nesta etapa de desenvolvimento.
