from dotenv import load_dotenv
import os


load_dotenv()


_IS_PRODUCTION = os.getenv("ENV", "DEV").lower().upper() == "PROD"


class Constants:
    
    API_NAME = "BASE API"
    API_DESCR = "Modelo base de uma fastapi que permite auth e usa postgresql como banco de dados"
    API_VERSION = "v1.0.0"
    NUM_WORKERS = 1
    
    IS_PRODUCTION = _IS_PRODUCTION
    
    MAX_BODY_SIZE = 20 * 1024 * 1024 # 20 MB
    MAX_REQUESTS = 120 if os.getenv("ENV", "DEV") == "PROD" else 999_999_999
    
    LIMITER_DEFAULT = "100/minute"
    
    DOCS_PATHS = {
        "/docs", 
        "/redoc", 
        "/openapi.json"
    }
    
    FASTAPI_NUM_WORKERS = 4 if _IS_PRODUCTION else 1
    FASTAPI_PORT = 8000
    FASTAPI_HOST = "0.0.0.0"