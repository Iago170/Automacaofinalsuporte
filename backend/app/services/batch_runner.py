"""Execução em segundo plano dos lotes de disparo.

Um lote com 100+ itens leva minutos (uma chamada ao Salesforce por item). A rota só
registra o lote e devolve o id; o envio roda aqui, numa thread, com sessão de banco própria.
Um único worker basta: o banco já só aceita um lote RUNNING por vez.

Pressupõe um único processo da API (como no Dockerfile). Ao subir, a API marca como
INTERRUPTED os lotes que ficaram RUNNING; com vários processos, um reinício marcaria
lotes que outro processo ainda está enviando.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from app.config.logging import get_logger
from app.integrations.protocols import ClientEmailProvider
from app.repositories import dispatch_repository
from app.repositories.database import get_session_factory
from app.services import dispatch_service
from app.services.dispatch_service import BatchJob

_logger = get_logger(__name__)
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="batch-dispatch")

INTERRUPTED_MESSAGE = (
    "O servidor reiniciou com o lote em andamento. Os itens já processados estão registrados; "
    "os demais não foram enviados e continuam na fila."
)

BatchRunner = Callable[[BatchJob, ClientEmailProvider], None]


def submit_batch_job(job: BatchJob, client_email_provider: ClientEmailProvider) -> None:
    _executor.submit(_run_with_own_session, job, client_email_provider)


def _run_with_own_session(job: BatchJob, client_email_provider: ClientEmailProvider) -> None:
    try:
        with get_session_factory()() as session:
            dispatch_service.run_batch_dispatch(session, job, client_email_provider=client_email_provider)
    except Exception as exc:  # A thread não tem para quem propagar: só o log registra.
        _logger.error("batch_runner_crashed", batch_id=str(job.batch_id), error=str(exc))


def recover_interrupted_batches() -> None:
    """Na subida da API: encerra lotes que ficaram RUNNING quando o processo anterior parou."""
    with get_session_factory()() as session:
        count = dispatch_repository.mark_running_batches_interrupted(session, message=INTERRUPTED_MESSAGE)
        session.commit()
    if count:
        _logger.warning("batches_marked_interrupted", count=count)
