# Healthcheck do backend.
# O backend abre uma conexão com o Postgres ao iniciar e não reconecta. Se o banco
# reiniciar, toda jogada passa a dar erro 500. Este script joga uma partida de teste:
# se o banco está no ar mas a aplicação responde 500, ele encerra o processo principal
# e o restart do Compose sobe o container de novo, já com conexão nova.
import base64
import json
import os
import signal
import sys
import urllib.error
import urllib.request

import psycopg2

GAME_ID = "__healthcheck__"
SENHA = "healthcheck"


def banco_ok():
    try:
        conn = psycopg2.connect(
            dbname=os.environ.get("FLASK_DB_NAME"),
            user=os.environ.get("FLASK_DB_USER"),
            password=os.environ.get("FLASK_DB_PASSWORD"),
            host=os.environ.get("FLASK_DB_HOST"),
            port=os.environ.get("FLASK_DB_PORT", "5432"),
            connect_timeout=2,
        )
        with conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO game (game_id, password, attempts) VALUES (%s, %s, 0) "
                "ON CONFLICT (game_id) DO NOTHING",
                (GAME_ID, base64.b64encode(SENHA.encode()).decode()),
            )
        conn.close()
        return True
    except Exception as exc:
        print(f"banco indisponivel: {exc}", file=sys.stderr)
        return False


def main():
    if not banco_ok():
        return 1

    req = urllib.request.Request(
        f"http://127.0.0.1:5000/guess/{GAME_ID}",
        data=json.dumps({"guess": SENHA}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            return 0 if resp.status == 200 else 1
    except urllib.error.HTTPError as exc:
        if exc.code >= 500:
            print("aplicacao sem conexao com o banco: reiniciando o container", file=sys.stderr)
            os.kill(1, signal.SIGTERM)
        return 1
    except Exception as exc:
        print(f"aplicacao indisponivel: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
