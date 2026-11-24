-- Cria a tabela do jogo na primeira subida do banco, antes dos backends
-- (é a mesma tabela que o repository/postgres.py cria)
CREATE TABLE IF NOT EXISTS game (
    game_id  TEXT PRIMARY KEY,
    password TEXT,
    attempts INTEGER
);
