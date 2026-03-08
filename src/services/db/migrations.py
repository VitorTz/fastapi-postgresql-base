from dotenv import load_dotenv
from pathlib import Path
import psycopg
import os


load_dotenv()


def execute_sql_file(path: Path | str, cur: psycopg.Cursor) -> None:
    if isinstance(path, str):
        path = Path(path)
        
    if not path.exists():
        print(f"[DB] [WARN] ARQUIVO NÃO ENCONTRADO: {path}")
        return
    
    print(f"[DB] [MIGRATION] EXECUTANDO: {path.name}")
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            sql_commands = f.read()
        
        cur.execute(sql_commands)
        
        print(f"[DB] [MIGRATION] {path.name} PREPARADO COM SUCESSO (Aguardando Commit)")
        
    except Exception as e:
        print(f"[DB] [ERROR] FALHA NO ARQUIVO {path.name}")
        raise e


def main():
    conn = psycopg.connect(os.getenv("DB_URL"))
    cur = conn.cursor()
    
    try:
        execute_sql_file("src/schemas/db/base.sql", cur)
        conn.commit()
        print(f"[DB] [COMMIT]")
    except Exception as e:
        print(f"[DB] [EXCEPTION0] [{e}]")
        conn.rollback()
    finally:
        cur.close()
        conn.close()
    

if __name__ == "__main__":
    main()