"""Serviço de consolidação, envio via Microsoft Graph Mail e exportação CSV do Relatório Diário."""

from __future__ import annotations

import csv
import html
from datetime import date, datetime, time, timezone
from io import StringIO
from typing import Any

from sqlalchemy.orm import Session

from app.domain.enums import (
    EmailDispatchStatus,
    TriggerType,
    WritebackFailureState,
)
from app.domain.spreadsheet_safety import neutralize_formula
from app.integrations.protocols import DailyReportMailProvider
from app.parsers.cnpj import format_cnpj
from app.repositories import (
    audit_repository,
    dispatch_repository,
    onboarding_repository,
    settings_repository,
    user_repository,
    writeback_repository,
)
from app.repositories.orm_models import DailyReportModel, UserModel
from app.services.email_security import sanitize_and_validate_email


def _render_daily_report_html(
    *,
    report_date: date,
    summary: dict[str, Any],
    dispatched_rows: list[dict[str, Any]],
    error_rows: list[dict[str, Any]],
) -> str:
    esc = html.escape
    dispatched_trs = "".join(
        f"<tr><td>{esc(format_cnpj(r['cnpj_normalized']))}</td>"
        f"<td>{esc(r['order_number'])}</td>"
        f"<td>{esc(r['product'])}</td>"
        f"<td>{esc(r['client_name'])}</td>"
        f"<td>{esc(r['authorization_type'])}</td>"
        f"<td>{esc(r['triggered_by'])}</td>"
        f"<td>{esc(r['recipient_email'])}</td>"
        f"<td>{esc(r['salesforce_message_id'] or '-')}</td>"
        f"<td>{esc(r['writeback_status'])}</td></tr>"
        for r in dispatched_rows
    ) or "<tr><td colspan='9'>Nenhum tombamento executado na data.</td></tr>"

    error_trs = "".join(
        f"<tr><td>{esc(format_cnpj(e['cnpj_normalized']))}</td>"
        f"<td>{esc(e['order_number'])}</td>"
        f"<td>{esc(e['product'])}</td>"
        f"<td>{esc(e['type'])}</td>"
        f"<td>{esc(e['error'])}</td></tr>"
        for e in error_rows
    ) or "<tr><td colspan='5'>Sem erros ou falhas parciais no período.</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<body style="font-family:Arial,sans-serif;color:#111827;background:#f8f9fb;padding:24px;">
  <div style="max-width:960px;margin:0 auto;background:#ffffff;border:1px solid #d1d5db;padding:24px;">
    <h2 style="margin-top:0;color:#2438c9;">Relatório Diário de Tombamento — {report_date.strftime('%d/%m/%Y')}</h2>
    <p><strong>Resumo Operacional:</strong>
      Tombados no dia: <strong>{summary['dispatched_sent_today']}</strong> |
      Lotes executados: <strong>{summary['batches_today']}</strong> |
      Pendentes de tombamento: <strong>{summary['pending_ready']}</strong> |
      Stand-by: <strong>{summary['standby']}</strong> |
      Erros / Falhas parciais: <strong style="color:#b91c1c;">{summary['errors_and_partial']}</strong>
    </p>
    <h3>Clientes Tombados no Dia</h3>
    <table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse;width:100%;font-size:12px;">
      <thead style="background:#f3f4f6;">
        <tr>
          <th>CNPJ</th><th>Pedido</th><th>Produto</th><th>Cliente</th>
          <th>Autorização</th><th>Responsável</th><th>Destinatário</th><th>ID Salesforce</th><th>Write-back</th>
        </tr>
      </thead>
      <tbody>{dispatched_trs}</tbody>
    </table>
    <h3 style="color:#b91c1c;margin-top:24px;">Erros e Falhas Parciais (Write-back / Salesforce / E-mail)</h3>
    <table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse;width:100%;font-size:12px;">
      <thead style="background:#fef2f2;">
        <tr><th>CNPJ</th><th>Pedido</th><th>Produto</th><th>Tipo</th><th>Detalhe</th></tr>
      </thead>
      <tbody>{error_trs}</tbody>
    </table>
  </div>
</body>
</html>"""


def generate_and_send_daily_report(
    session: Session,
    *,
    daily_mail: DailyReportMailProvider,
    trigger_type: TriggerType,
    report_date: date | None = None,
    actor: UserModel | None = None,
    ip_address: str | None = None,
) -> DailyReportModel:
    """Consolida métricas do dia e envia Relatório Diário ao coordenador via Microsoft Graph Mail."""
    target_date = report_date or datetime.now(timezone.utc).date()
    start_dt = datetime.combine(target_date, time.min, tzinfo=timezone.utc)
    end_dt = datetime.combine(target_date, time.max, tzinfo=timezone.utc)

    settings_row = settings_repository.get_or_create_settings(session)
    coordinator_email = sanitize_and_validate_email(settings_row.coordinator_email)
    cc_emails = [
        sanitize_and_validate_email(addr)
        for addr in (settings_row.coordinator_cc_emails or [])
        if str(addr).strip()
    ]

    dispatches_today = dispatch_repository.list_dispatches(
        session, start_at=start_dt, end_at=end_dt, limit=500
    )
    batches_today = [
        b for b in dispatch_repository.list_batches(session, limit=200)
        if b.started_at.date() == target_date
    ]
    counts = onboarding_repository.get_summary_counts(session, today=target_date)
    open_wb = writeback_repository.list_failures(session, status=WritebackFailureState.OPEN.value)

    users_by_id = {u.id: u for u in user_repository.list_users(session)}

    dispatched_rows: list[dict[str, Any]] = []
    error_rows: list[dict[str, Any]] = []

    for d in dispatches_today:
        actor_obj = users_by_id.get(d.triggered_by_user_id)
        actor_label = actor_obj.name if actor_obj else str(d.triggered_by_user_id)
        if d.email_status == EmailDispatchStatus.SENT.value:
            dispatched_rows.append(
                {
                    "cnpj_normalized": d.cnpj_normalized,
                    "order_number": d.order_number,
                    "product": d.product,
                    "client_name": d.client_name,
                    "authorization_type": d.authorization_type,
                    "triggered_by": actor_label,
                    "recipient_email": d.recipient_email,
                    "salesforce_message_id": d.salesforce_message_id,
                    "writeback_status": d.writeback_status,
                }
            )
        elif d.email_status == EmailDispatchStatus.FAILED.value:
            error_rows.append(
                {
                    "cnpj_normalized": d.cnpj_normalized,
                    "order_number": d.order_number,
                    "product": d.product,
                    "type": "Falha Envio E-mail",
                    "error": d.last_error or "Erro desconhecido",
                }
            )

    for wb in open_wb:
        error_rows.append(
            {
                "cnpj_normalized": wb.cnpj_normalized,
                "order_number": wb.order_number,
                "product": wb.product,
                "type": f"Falha Parcial Write-back (tentativas: {wb.attempts})",
                "error": wb.last_error,
            }
        )

    summary = {
        "report_date": str(target_date),
        "environment_mode": settings_row.environment_mode,
        "dispatched_sent_today": len(dispatched_rows),
        "batches_today": len(batches_today),
        "pending_ready": counts.ready_for_handoff,
        "standby": counts.standby,
        "manual_required": counts.manual_required,
        "blocked": counts.blocked,
        "errors_and_partial": len(error_rows),
        "status_updated_in_sheet": sum(
            1 for r in dispatched_rows if r["writeback_status"] == "SUCCESS"
        ),
    }

    html_content = _render_daily_report_html(
        report_date=target_date,
        summary=summary,
        dispatched_rows=dispatched_rows,
        error_rows=error_rows,
    )
    subject = (
        f"[Tombamento Suporte] Relatório Diário {target_date.strftime('%d/%m/%Y')} "
        f"({summary['dispatched_sent_today']} tombados, {summary['errors_and_partial']} alertas)"
    )

    delivery_status = EmailDispatchStatus.SENT.value
    graph_msg_id: str | None = None
    error_message: str | None = None
    sent_at: datetime | None = None
    try:
        graph_msg_id = daily_mail.send_html_mail(
            to_email=coordinator_email,
            cc_emails=cc_emails,
            subject=subject,
            html_body=html_content,
        )
        sent_at = datetime.now(timezone.utc)
    except Exception as exc:
        delivery_status = EmailDispatchStatus.FAILED.value
        error_message = str(exc)

    report = DailyReportModel(
        report_date=target_date,
        trigger_type=trigger_type.value,
        triggered_by_user_id=actor.id if actor else None,
        recipient_email=coordinator_email,
        cc_emails=cc_emails,
        summary_metrics=summary,
        report_payload={"dispatched": dispatched_rows, "errors": error_rows},
        html_content=html_content,
        delivery_status=delivery_status,
        graph_message_id=graph_msg_id,
        error_message=error_message,
        sent_at=sent_at,
    )
    session.add(report)
    audit_repository.append_audit_log(
        session,
        event_type="DAILY_REPORT_GENERATED",
        actor_user_id=actor.id if actor else None,
        actor_name=actor.name if actor else "Agendador",
        actor_email=actor.email if actor else None,
        ip_address=ip_address,
        entity_type="daily_report",
        entity_id=str(report.id),
        payload={"delivery_status": delivery_status, "recipient": coordinator_email, "summary": summary},
    )
    session.commit()
    session.refresh(report)
    return report


def export_dispatches_csv(session: Session) -> str:
    """Exporta histórico de envios em CSV UTF-8 com BOM para abertura no Excel."""
    dispatches = dispatch_repository.list_dispatches(session, limit=1000)
    buffer = StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow([
        "Data/Hora",
        "CNPJ",
        "Pedido",
        "Produto",
        "Cliente",
        "Ambiente",
        "Autorizacao",
        "Motivo",
        "Destinatario",
        "Status Email",
        "ID Salesforce",
        "Status Write-back",
        "Erro",
    ])
    for d in dispatches:
        row = [
            d.created_at.isoformat(),
            format_cnpj(d.cnpj_normalized),
            d.order_number,
            d.product,
            d.client_name,
            d.environment_mode,
            d.authorization_type,
            d.authorization_reason or "",
            d.recipient_email,
            d.email_status,
            d.salesforce_message_id or "",
            d.writeback_status,
            d.last_error or "",
        ]
        writer.writerow([neutralize_formula(str(value)) for value in row])
    return "\ufeff" + buffer.getvalue()
