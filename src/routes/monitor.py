from fastapi import APIRouter, Query
from typing import Optional
from src.services.monitor.monitor_client import SystemMonitor
from src.services.monitor.shared_monitor import get_all_workers_metrics


router = APIRouter(prefix="/monitor", tags=["monitor"])
monitor = SystemMonitor()


@router.get("/")
async def all_metrics():
    """Todas as métricas do sistema em um único endpoint"""
    return await get_all_workers_metrics()


@router.get("/aggregate")
async def aggregate():
    """Apenas os totais/médias consolidados"""
    data = await get_all_workers_metrics()
    return data["aggregate"]


@router.get("/workers")
async def workers():
    """Lista cada worker com suas métricas individuais"""
    data = await get_all_workers_metrics()
    return {"count": data["worker_count"], "workers": data["workers"]}


@router.get("/self")
async def self_metrics():
    """Métricas apenas deste worker (sem Redis)"""
    return monitor.get_all_metrics()


@router.get("/process")
async def process_info():
    """Informações do processo: uptime, requests, error rate, threads"""
    return monitor.get_process_info()


@router.get("/memory")
async def memory_info():
    """Uso de memória do processo e do sistema"""
    return monitor.get_memory_info()


@router.get("/cpu")
async def cpu_info():
    """Uso de CPU, cores, frequência e load average"""
    return monitor.get_cpu_info()


@router.get("/disk")
async def disk_info():
    """Uso de disco e I/O"""
    return monitor.get_disk_info()


@router.get("/network")
async def network_info():
    """Tráfego de rede e conexões ativas"""
    return monitor.get_network_info()


@router.get("/history")
async def history(
    metric: str = Query(default="all", enum=["all", "memory", "cpu", "response_time"]),
    seconds: Optional[int] = Query(default=None, ge=1, description="Filtrar últimos N segundos")
):
    """Histórico de métricas com rolling window"""
    return monitor.get_history(metric=metric, seconds=seconds)


@router.post("/reset")
async def reset_counters():
    """Reseta contadores de requests, erros e picos"""
    monitor.reset_counters()
    return {"message": "Contadores resetados com sucesso"}


@router.post("/history/clear")
async def clear_history():
    """Limpa todo o histórico de métricas"""
    monitor.clear_history()
    return {"message": "Histórico limpo com sucesso"}


@router.get("/health")
async def health():
    data = await get_all_workers_metrics()
    agg  = data["aggregate"]
    return {
        "status": "ok",
        "workers": data["worker_count"],
        "requests_total":     agg.get("requests", {}).get("total"),
        "error_rate_percent": agg.get("requests", {}).get("error_rate_percent"),
        "memory_rss_mb_total": agg.get("memory",  {}).get("rss_mb_total"),
        "cpu_percent_total":   agg.get("cpu",      {}).get("percent_total"),
    }