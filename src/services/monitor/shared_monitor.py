from src.services.monitor.monitor_client import SystemMonitor
from src.services.redis.redis_client import RedisService
from redis.asyncio.client import Redis
import asyncio
import json
import os


REDIS_KEY_PREFIX = "worker:metrics:"
METRICS_TTL = 60


async def publish_metrics():
    """Publica as métricas deste worker no Redis a cada 5s"""
    redis: Redis = RedisService().get_client()
    monitor = SystemMonitor()
    pid = os.getpid()
    key = f"{REDIS_KEY_PREFIX}{pid}"

    while True:
        try:
            metrics = monitor.get_all_metrics()
            metrics["pid"] = pid
            await redis.setex(key, METRICS_TTL, json.dumps(metrics))
        except Exception as e:
            print(f"[MONITOR] Falha ao publicar métricas: {e}")
        await asyncio.sleep(20)
        
        
async def get_all_workers_metrics() -> dict:
    """Lê e agrega métricas de todos os workers ativos"""
    redis: Redis = RedisService().get_client()
    keys = await redis.keys(f"{REDIS_KEY_PREFIX}*")
    
    if not keys:
        return {"workers": [], "aggregate": {}}

    raw = await redis.mget(*keys)
    workers = []

    for data in raw:
        if data:
            try:
                workers.append(json.loads(data))
            except json.JSONDecodeError:
                continue

    return {
        "worker_count": len(workers),
        "workers": workers,
        "aggregate": _aggregate(workers)
    }
    

def _aggregate(workers: list) -> dict:
    """Soma e média das métricas de todos os workers"""
    if not workers:
        return {}

    count = len(workers)

    def avg(path: list):
        vals = []
        for w in workers:
            val = w
            try:
                for key in path:
                    val = val[key]
                vals.append(float(val))
            except (KeyError, TypeError):
                pass
        return round(sum(vals) / len(vals), 2) if vals else 0

    def total(path: list):
        vals = []
        for w in workers:
            val = w
            try:
                for key in path:
                    val = val[key]
                vals.append(float(val))
            except (KeyError, TypeError):
                pass
        return round(sum(vals), 2)

    total_requests = total(["process", "requests", "total"])
    total_errors   = total(["process", "requests", "errors"])

    return {
        "workers_count": count,
        "requests": {
            "total":              total_requests,
            "errors":             total_errors,
            "error_rate_percent": round(total_errors / total_requests * 100, 2) if total_requests else 0,
        },
        "memory": {
            "rss_mb_total":   total(["memory", "process", "rss_mb"]),
            "rss_mb_avg":     avg(  ["memory", "process", "rss_mb"]),
            "percent_avg":    avg(  ["memory", "process", "percent"]),
            "system_percent": avg(  ["memory", "system",  "percent"]),  # igual em todos
        },
        "cpu": {
            "percent_total": total(["cpu", "process", "percent"]),
            "percent_avg":   avg(  ["cpu", "process", "percent"]),
            "load_avg_1min": avg(  ["cpu", "system", "load_average", "1min"]),
        },
        "response_time_ms": {
            "avg": avg(["process", "response_time_stats", "avg"]),
            "max": max(                                               # pior caso entre workers
                (w.get("process", {}).get("response_time_stats", {}).get("max", 0) for w in workers),
                default=0
            ),
        }
    }