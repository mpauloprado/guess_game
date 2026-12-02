# Jogo de adivinhação com Docker Compose

Trabalho prático da Unidade 1 (Docker). Estrutura em Docker Compose para o
[jogo de adivinhação](https://github.com/fams/guess_game): o NGINX serve o frontend React e
balanceia a carga entre várias instâncias do backend Flask, e o PostgreSQL guarda os jogos
num volume.

O código do jogo (`guess/`, `repository/`, `run.py` e `frontend/src/`) não foi alterado. O
README original do jogo está em [`docs/README_JOGO.md`](docs/README_JOGO.md).

## Como rodar

Precisa do Docker com Docker Compose.

```bash
git clone https://github.com/mpauloprado/guess_game.git
cd guess_game
docker compose up -d --build
```

Depois acesse **http://localhost**

A primeira vez demora alguns minutos (build do React e instalação das dependências do
Python). Com `docker compose ps` dá para acompanhar: quando os 5 containers estiverem
`healthy`, o jogo está pronto.

Se a porta 80 estiver ocupada, suba em outra porta e acesse http://localhost:8080:

```bash
# Linux / macOS
HTTP_PORT=8080 docker compose up -d --build
```

```powershell
# Windows (PowerShell); a variável vale até fechar o terminal
$env:HTTP_PORT = 8080; docker compose up -d --build
```

Outra opção, que vale nos dois sistemas: copiar o `.env.example` para `.env` e trocar o
`HTTP_PORT` nele.

Para jogar: em **Maker** (http://localhost/maker) você cria um jogo com uma palavra e recebe
o `game_id`; em **Breaker** (http://localhost/breaker) você informa o `game_id` e tenta
adivinhar a palavra.

Outros comandos:

```bash
docker compose ps                        # estado dos containers
docker compose logs -f backend           # logs dos backends
docker compose down                      # para e mantém os dados
docker compose down -v                   # para e apaga os dados
```

Para mudar o número de backends:

```bash
# Linux / macOS
BACKEND_REPLICAS=5 docker compose up -d
```

```powershell
# Windows (PowerShell)
$env:BACKEND_REPLICAS = 5; docker compose up -d
```

## Como ficou a estrutura

```
navegador -> nginx (porta 80)
               /       -> arquivos do React
               /api/*  -> backend x3 (round-robin) -> db (PostgreSQL, volume db-data)
```

| Serviço | Imagem | O que faz |
|---|---|---|
| `nginx` | `guess-game-frontend` (build de `frontend/Dockerfile`) | Serve o React e faz o proxy reverso e o balanceamento |
| `backend` | `guess-game-backend` (build do `Dockerfile`) | API Flask do jogo, 3 réplicas |
| `db` | `postgres` | Banco do jogo |

Arquivos que eu criei: `docker-compose.yml`, `Dockerfile` (backend), `frontend/Dockerfile`,
`nginx/nginx.conf`, `postgres/init.sql`, `docker/backend-healthcheck.py`, `.env.example` e
`.dockerignore`. No `.gitignore` só acrescentei a linha `.env`, para o arquivo de
configuração local não ir para o Git. A versão atual do `.gitignore` original já não impede
versionar o `Dockerfile` e o `docker-compose.yml`.

## Decisões

**Backend.** Imagem `python:3.12-slim`, a versão do projeto. Usei o gunicorn em vez do
`flask run`, que é só para desenvolvimento. Cada container roda 1 processo com 4 threads; para
aguentar mais carga a ideia é subir mais réplicas. O processo roda com um usuário sem
privilégio.

**Frontend.** Dockerfile em duas etapas: o `node:18` (versão do projeto) faz o
`npm run build`, e a imagem final é só o NGINX com os arquivos gerados. No build o
`REACT_APP_BACKEND_URL` fica como `/api`, então o navegador chama o próprio NGINX e não
precisa saber onde estão os backends.

**Balanceamento.** O serviço `backend` tem 3 réplicas (`deploy.replicas`). O DNS do Docker
responde ao nome `backend` com o IP de todas elas, e o `upstream` do NGINX usa
`server backend:5000 resolve`, distribuindo em round-robin. O NGINX consulta o DNS a cada 5 s,
então acompanha quando uma réplica reinicia e troca de IP ou quando o número de réplicas muda.
Se uma réplica falhar, o `proxy_next_upstream` manda a requisição para outra. Cada resposta da
API vem com o cabeçalho `X-Upstream`, que mostra qual réplica atendeu:

```bash
# Linux / macOS
for i in $(seq 9); do curl -s -D - -o /dev/null http://localhost/api/health | grep -i x-upstream; done
```

```powershell
# Windows (PowerShell)
1..9 | % { (Invoke-WebRequest http://localhost/api/health -UseBasicParsing).Headers['X-Upstream'] }
```

Cada linha mostra o IP da réplica que atendeu; os IPs se repetem em rodízio. Se subiu em
outra porta (`HTTP_PORT`), troque `http://localhost` por `http://localhost:8080` no comando.

**Volume.** O banco usa o volume nomeado `db-data`, então os jogos continuam lá depois de um
`docker compose down`, de recriar containers ou de trocar versões. O `postgres/init.sql` cria
a tabela `game` na primeira subida, para as 3 réplicas não tentarem criar a tabela ao mesmo
tempo.

**Redes.** `web` é a rede do NGINX com a porta publicada. `app` é interna
(`internal: true`) e liga NGINX, backends e banco; backend e banco não ficam acessíveis de
fora.

**Resiliência.** Todos os serviços têm `restart: unless-stopped`. Cada um tem healthcheck e o
`depends_on` com `service_healthy` faz subir na ordem banco, backends e NGINX.

Um problema que apareceu nos testes: o backend abre uma conexão com o banco quando inicia e
não reconecta. Se o banco reinicia, o backend continua no ar mas toda jogada dá erro 500. Como
não é para mexer no código do jogo, resolvi no healthcheck (`docker/backend-healthcheck.py`):
ele joga uma partida de teste e, se o banco estiver no ar mas a aplicação responder 500,
encerra o processo, e o Docker sobe o container de novo já conectado.

Obs.: o Docker não reinicia container parado com `docker stop` ou `docker kill`, porque
considera parada manual. Para simular uma falha é preciso encerrar o processo de dentro:

```bash
# igual no Linux e no Windows
docker exec guess-game-backend-2 python -c "import os,signal; os.kill(1, signal.SIGTERM)"
```

O jogo continua funcionando, porque o NGINX manda as requisições para as outras réplicas. Para
confirmar que o container reiniciou, o contador de reinícios passa a 1 e, no `docker compose ps`,
a coluna STATUS mostra esse backend com menos tempo em "Up" que os outros. A coluna CREATED não
muda, porque o container é o mesmo; só o processo dentro dele foi reiniciado:

```bash
docker inspect -f "{{.RestartCount}}" guess-game-backend-2
docker compose ps
```

## Como atualizar cada componente

As versões das imagens são variáveis no `docker-compose.yml`, com valor padrão. Para atualizar
é só trocar a versão (no `.env`, copiando do `.env.example`) e rodar o `up` de novo. O Compose
recria só o serviço que mudou e os dados ficam no volume.

| Variável | Padrão | Componente |
|---|---|---|
| `BACKEND_VERSION` | `1.0.0` | backend |
| `FRONTEND_VERSION` | `1.0.0` | NGINX + frontend |
| `POSTGRES_VERSION` | `16.6-alpine` | banco |
| `REGISTRY` | vazio | prefixo de registry, ex.: `ghcr.io/usuario/` |
| `BACKEND_REPLICAS` | `3` | número de backends |
| `HTTP_PORT` | `80` | porta no host |

Backend:

```bash
# no .env: BACKEND_VERSION=1.0.1
docker compose up -d --build backend
```

Frontend / NGINX:

```bash
# no .env: FRONTEND_VERSION=1.0.1
docker compose up -d --build nginx
```

Banco (nova versão dentro da mesma versão principal):

```bash
# no .env: POSTGRES_VERSION=16.8-alpine
docker compose up -d db
```

Trocar a versão principal do Postgres (16 para 17, por exemplo) exige migrar os dados com
`pg_dump`/`pg_restore`.

Para voltar à versão anterior, é só voltar a variável e rodar `docker compose up -d <serviço>`.
Com `REGISTRY` definido, `docker compose push` publica as imagens e em outro servidor basta
`docker compose pull` e `docker compose up -d`.

## Testes que fiz

Docker 28.5.2 e Compose 2.40.3 no Linux:

- jogo pelo navegador e pela API (`/api/create` e `/api/guess`), com palpite errado e certo;
- balanceamento: 12 requisições divididas 4/4/4 entre as réplicas;
- derrubei um backend (comando acima): ele reiniciou sozinho e as jogadas feitas enquanto isso
  funcionaram;
- `docker compose down` e `up`: o jogo criado antes continuou lá;
- reiniciei o banco: os backends se recuperaram pelo healthcheck em poucos segundos;
- troquei o backend para 1.0.1: só os 3 backends foram recriados; depois voltei para 1.0.0.

Versões: Python 3.12, Node 18.20.8 (só no build), NGINX 1.28, PostgreSQL 16.6, gunicorn 23.0.0.
