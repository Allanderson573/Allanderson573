# Banco de Gringotes

Bot global de Discord em Python, com economia mágica inspirada no universo de Harry Potter.

## Economia e regras atuais

- Saldo inicial: 100 Galeões no banco; carteira começa zerada.
- 1 Galeão = 17 Sicles = 493 Nuques.
- Depósitos e saques entre banco e carteira.
- Transferências com taxa padrão de 5%.
- Empréstimos com juros de 10% cobrados uma única vez.
- Banco e carteira armazenam valores inteiros em Nuques.

## Comandos de barra

### Economia
- `/balance` — consulta banco e carteira.
- `/deposit` — deposita da carteira no banco.
- `/withdraw` — saca do banco para a carteira.
- `/transfer` — transfere para outro usuário.
- `/loan` — solicita empréstimo.
- `/repayloan` — paga empréstimo.
- `/statement` — consulta as últimas movimentações.
- `/adjustbalance` — ajuste administrativo, restrito ao proprietário global configurado.

### Carreiras
- `/careers` — apresenta os três departamentos.
- `/career` — mostra cargo, XP, expedientes e situação em um departamento.
- `/work` — realiza expediente em um departamento.
- `/promotion` — verifica requisitos e solicita promoção.
- `/workhistory` — consulta histórico profissional.
- `/staffdiscipline` — suspende, reintegra ou demite em um departamento; somente o proprietário configurado.

## Três carreiras oficiais

1. Departamento Bancário.
2. Departamento de Manutenção.
3. Departamento de Serviços.

As carreiras são independentes: a mesma pessoa pode evoluir nas três. Os salários são pagos por expediente válido, há cooldown de quatro horas por departamento e as promoções exigem XP e quantidade mínima de expedientes.

## Segurança administrativa

A economia é global. Por isso, ser administrador de um servidor Discord não concede automaticamente poder para ajustar saldos. Configure `BOT_OWNER_ID` com o ID numérico do proprietário para habilitar `/adjustbalance` e `/staffdiscipline`. Sem esse valor, as ações permanecem bloqueadas.

## Instalação

1. Use Python 3.10 ou superior.
2. Instale as dependências: `pip install -r requirements.txt`.
3. Copie `.env.example` para `.env`.
4. Configure `DISCORD_TOKEN` e `BOT_OWNER_ID`; os demais valores têm padrões documentados.
5. Execute `python bot.py` em ambiente de teste.

Nunca publique o token do Discord. O arquivo `.env` e os bancos SQLite são ignorados pelo Git.

## Planejamento e estado

Consulte [docs/ROADMAP.md](docs/ROADMAP.md) para a arquitetura completa, fases, regras pendentes e critérios de aceite.

**Atenção:** esta branch contém uma primeira implementação das carreiras e da restrição de ações administrativas. Ela ainda precisa de testes automatizados, validação de migração e testes em servidor de staging. Não é uma declaração de prontidão para produção. A branch principal não é alterada por este trabalho.
