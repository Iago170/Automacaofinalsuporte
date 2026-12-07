"""Jobs agendados: sincronização, relatório diário, gravação diária na planilha e retry de write-back."""

from __future__ import annotations

from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.config.constants import WRITEBACK_AUTO_RETRY_INTERVAL_MINUTES
from app.config.logging import get_logger
from app.config.settings import get_settings
from app.domain.enums import TriggerType
from app.integrations.factory import build_integrations
from app.repositories import settings_repository
from app.repositories.database import get_session_factory
from app.rules.registry import get_rule_engine
from app.services import report_service, spreadsheet_writeback_service, sync_service, writeback_service

_logger = get_logger(__name__)
_scheduler: BackgroundScheduler | None = None

SPREADSHEET_WRITEBACK_JOB_ID = "spreadsheet_writeback_job"
DEFAULT_WRITEBACK_TIME = (19, 0)


def _parse_hhmm(raw: str, default_hour: int, default_minute: int) -> tuple[int, int]:
    try:
        h_str, m_str = raw.strip().split(":", 1)
        return int(h_str), int(m_str)
    except Exception:
        return default_hour, default_minute


def _run_scheduled_sync_job() -> None:
    settings = get_settings()
    integrations = build_integrations(settings)
    rule_engine = get_rule_engine()
    with get_session_factory()() as session:
        try:
            sync_service.run_synchronization(
                session,
                settings=settings,
                spreadsheets=integrations.spreadsheets,
                crm_contacts=integrations.crm_contacts,
                rule_engine=rule_engine,
                trigger_type=TriggerType.SCHEDULED,
            )
        except Exception as exc:
            _logger.error("scheduled_sync_job_error", error=str(exc))


def _run_scheduled_daily_report_job() -> None:
    settings = get_settings()
    integrations = build_integrations(settings)
    with get_session_factory()() as session:
        try:
            report_service.generate_and_send_daily_report(
                session,
                daily_mail=integrations.daily_mail,
                trigger_type=TriggerType.SCHEDULED,
            )
        except Exception as exc:
            _logger.error("scheduled_daily_report_job_error", error=str(exc))


def _run_scheduled_writeback_retry_job() -> None:
    settings = get_settings()
    integrations = build_integrations(settings)
    with get_session_factory()() as session:
        try:
            writeback_service.run_scheduled_writeback_retries(
                session, spreadsheets=integrations.spreadsheets, app_timezone=settings.app_timezone
            )
        except Exception as exc:
            _logger.error("scheduled_writeback_retry_error", error=str(exc))


def _run_scheduled_spreadsheet_writeback_job() -> None:
    settings = get_settings()
    integrations = build_integrations(settings)
    with get_session_factory()() as session:
        try:
            summary = spreadsheet_writeback_service.run_pending_writebacks(
                session,
                spreadsheets=integrations.spreadsheets,
                trigger_type=TriggerType.SCHEDULED,
                app_timezone=settings.app_timezone,
            )
            _logger.info(
                "scheduled_spreadsheet_writeback_done",
                pending=summary.pending,
                written=summary.written,
                failed=summary.failed,
            )
        except Exception as exc:
            _logger.error("scheduled_spreadsheet_writeback_error", error=str(exc))


def start_scheduler() -> None:
    """Inicia o agendador lendo horários configurados no PostgreSQL."""
    global _scheduler
    settings = get_settings()
    if not settings.scheduler_enabled:
        return
    if _scheduler is not None and _scheduler.running:
        return

    tz = ZoneInfo(settings.app_timezone)
    _scheduler = BackgroundScheduler(timezone=tz)

    with get_session_factory()() as session:
        cfg = settings_repository.get_or_create_settings(session)
        session.commit()
        sync_h, sync_m = _parse_hhmm(cfg.sync_cron_time, 7, 15)
        rep_h, rep_m = _parse_hhmm(cfg.daily_report_cron_time, 18, 0)
        wb_h, wb_m = _parse_hhmm(cfg.writeback_cron_time, *DEFAULT_WRITEBACK_TIME)

    _scheduler.add_job(
        _run_scheduled_spreadsheet_writeback_job,
        CronTrigger(hour=wb_h, minute=wb_m, timezone=tz),
        id=SPREADSHEET_WRITEBACK_JOB_ID,
        replace_existing=True,
    )
    _scheduler.add_job(
        _run_scheduled_sync_job,
        CronTrigger(hour=sync_h, minute=sync_m, timezone=tz),
        id="daily_sync_job",
        replace_existing=True,
    )
    _scheduler.add_job(
        _run_scheduled_daily_report_job,
        CronTrigger(hour=rep_h, minute=rep_m, timezone=tz),
        id="daily_report_job",
        replace_existing=True,
    )
    _scheduler.add_job(
        _run_scheduled_writeback_retry_job,
        IntervalTrigger(minutes=WRITEBACK_AUTO_RETRY_INTERVAL_MINUTES),
        id="writeback_retry_job",
        replace_existing=True,
    )
    _scheduler.start()


def reschedule_cron_jobs(
    *, sync_cron_time: str, daily_report_cron_time: str, writeback_cron_time: str
) -> None:
    """Reagenda horários quando coordenador/admin atualiza configurações."""
    if _scheduler is None or not _scheduler.running:
        return
    tz = ZoneInfo(get_settings().app_timezone)
    sync_h, sync_m = _parse_hhmm(sync_cron_time, 7, 15)
    rep_h, rep_m = _parse_hhmm(daily_report_cron_time, 18, 0)
    wb_h, wb_m = _parse_hhmm(writeback_cron_time, *DEFAULT_WRITEBACK_TIME)
    _scheduler.reschedule_job("daily_sync_job", trigger=CronTrigger(hour=sync_h, minute=sync_m, timezone=tz))
    _scheduler.reschedule_job("daily_report_job", trigger=CronTrigger(hour=rep_h, minute=rep_m, timezone=tz))
    _scheduler.reschedule_job(
        SPREADSHEET_WRITEBACK_JOB_ID, trigger=CronTrigger(hour=wb_h, minute=wb_m, timezone=tz)
    )


def get_next_run_time(job_id: str) -> str | None:
    """Próxima execução (ISO) de uma rotina, ou None se o agendador estiver desligado."""
    if _scheduler is None or not _scheduler.running:
        return None
    job = _scheduler.get_job(job_id)
    return job.next_run_time.isoformat() if job and job.next_run_time else None


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
    _scheduler = None


def list_scheduler_jobs() -> list[dict[str, str]]:
    if _scheduler is None or not _scheduler.running:
        return []
    return [
        {
            "id": job.id,
            "next_run_time": job.next_run_time.isoformat() if job.next_run_time else "desativado",
        }
        for job in _scheduler.get_jobs()
    ]
