"""Global alerts shown whenever the application is opened.

Only due-date comparisons are derived here. No interest, discount or charge is
calculated: amounts come straight from the informed net values and installments.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from ..models.base import iso, utcnow
from .clients import exposure_map, overdue_client_ids


def build_alerts() -> dict:
    from ..models import Boleto, Cheque, DocumentStatus, Installment, Loan, LoanStatus

    # Use the application's local date, matching the established document and
    # installment overdue rules. Windows may not have the IANA tz database.
    today = date.today()
    due_today: list[dict] = []
    for model, kind, label, amount_field, path in (
        (Cheque, "CHEQUE", "Cheque", "net_amount", "cheques"),
        (Boleto, "BOLETO", "Boleto", "net_amount", "boletos"),
    ):
        records = (
            model.query.filter(
                model.is_deleted.is_(False),
                model.status.in_(DocumentStatus.PENDING),
                model.due_date == today,
            )
            .order_by(model.due_date, model.id)
            .all()
        )
        for record in records:
            due_today.append({
                "kind": kind,
                "label": label,
                "code": record.code,
                "client_name": record.client.name if record.client else "Cliente não informado",
                "phone": (record.client.phone or record.client.whatsapp) if record.client else None,
                "due_date": record.due_date.isoformat(),
                "amount": float(getattr(record, amount_field) or 0),
                "url": f"/{path}/{record.id}",
            })

    installments = (
        Installment.query.join(Loan)
        .filter(
            Installment.is_deleted.is_(False),
            Installment.status.in_(DocumentStatus.PENDING),
            Installment.due_date == today,
            Loan.is_deleted.is_(False),
            Loan.status == LoanStatus.OPEN,
        )
        .order_by(Installment.due_date, Installment.id)
        .all()
    )
    for installment in installments:
        loan = installment.loan
        due_today.append({
            "kind": "EMPRESTIMO",
            "label": f"Empréstimo · parcela {installment.number}",
            "code": loan.code,
            "client_name": loan.client.name if loan.client else "Cliente não informado",
            "phone": (loan.client.phone or loan.client.whatsapp) if loan.client else None,
            "due_date": installment.due_date.isoformat(),
            "amount": float(installment.amount or 0),
            "url": f"/emprestimos/{loan.id}",
        })
    due_today.sort(key=lambda item: (item["client_name"].casefold(), item["kind"], item["code"]))

    ids = overdue_client_ids()
    items: list[dict] = []
    total = Decimal("0.00")
    document_count = 0

    if ids:
        from ..models import Client

        clients = Client.query.filter(Client.id.in_(ids)).order_by(Client.name.asc()).all()
        exposure = exposure_map(ids)
        for client in clients:
            data = exposure.get(client.id) or {}
            amount = Decimal(data.get("overdue_amount") or 0)
            count = int(data.get("overdue_documents") or 0)
            count_label = "item vencido" if count == 1 else "itens vencidos"
            total += amount
            document_count += count
            reason = (
                f"Motivo do bloqueio: {client.blocked_reason}."
                if client.is_blocked and client.blocked_reason
                else ""
            )
            items.append(
                {
                    "client_id": client.id,
                    "code": client.code,
                    "name": client.name,
                    "document": client.document,
                    "phone": client.phone,
                    "whatsapp": client.whatsapp,
                    "overdue_amount": float(amount.quantize(Decimal("0.01"))),
                    "overdue_documents": count,
                    "overdue_count": count,
                    "is_blocked": bool(client.is_blocked),
                    "blocked_reason": client.blocked_reason,
                    "message": (
                        f"{client.name} ({client.code}) possui {count} {count_label} "
                        f"totalizando {amount.quantize(Decimal('0.01')):,.2f} em atraso. {reason}".strip()
                    ),
                }
            )

    if items:
        overdue_label = "item vencido" if document_count == 1 else "itens vencidos"
        headline = (
            f"{len(items)} cliente(s) com itens vencidos: {document_count} {overdue_label}."
        )
    else:
        headline = "Nenhum item vencido no momento."

    return {
        "due_today": due_today,
        "due_today_count": len(due_today),
        "items": items,
        "client_count": len(items),
        "document_count": document_count,
        "overdue_count": document_count,
        "total_amount": float(total.quantize(Decimal("0.01"))),
        "message": headline,
        "generated_at": iso(utcnow()),
    }
