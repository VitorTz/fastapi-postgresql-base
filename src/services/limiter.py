from src.constants import Constants
from slowapi import Limiter
from src.util import get_real_ip
import os


def get_storage_uri():
    return os.getenv("REDIS_URL") if Constants.IS_PRODUCTION else "memory://"


limiter = Limiter(
    key_func=get_real_ip,
    default_limits=[Constants.LIMITER_DEFAULT],
    storage_uri=get_storage_uri()
)