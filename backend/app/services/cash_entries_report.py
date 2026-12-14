"""Relatório de Receitas/Despesas: filtros, cards, gráficos, PDF e planilha.

Somente leitura: nenhum valor é recalculado; totais são agregações dos valores
informados nos lançamentos. Exportações registram auditoria.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from urllib.parse import quote
from xml.sax.saxutils import escape

from sqlalchemy import or_

from ..extensions import db
from ..models import AuditAction, CashEntry, CashEntryKind, CashEntryStatus, Client
from ..utils.validators import ValidationError, clean_text, format_brl, parse_date, parse_int
from .audit import log_action
from .branding import app_display_name, brand_logo_path, company_display_name, export_slug

PDF_ROW_LIMIT = 400
MAX_EXPORT_ROWS = 5000
MONTHLY_LIMIT = 24


def parse_filters(args) -> dict:
    errors: dict[str, str] = {}
    try:
        date_from = parse_date(args.get("date_from"), "date_from", required=False)
        date_to = parse_date(args.get("date_to"), "date_to", required=False)
        client_id = parse_int(args.get("client_id"), "client_id", required=False, minimum=1)
    except ValidationError as exc:
        errors.update(exc.errors)
        date_from = date_to = client_id = None

    if date_from and date_to and date_from > date_to:
        errors["date_to"] = "A data inicial não pode ser maior que a data final."

    kind = (args.get("kind") or "").strip().upper() or None
    if kind and kind not in CashEntryKind.ALL:
        errors["kind"] = "Tipo inválido."

    status = (args.get("status") or "").strip().upper() or None
    if status and status not in CashEntryStatus.ALL:
        errors["status"] = "Situação inválida."

    if errors:
        raise ValidationError(errors)

    return {
        "date_from": date_from,
        "date_to": date_to,
        "client_id": client_id,
        "kind": kind,
        "status": status,
        "payment_method": clean_text(args.get("payment_method"), 40),
        "category": clean_text(args.get("category"), 80),
        "search": clean_text(args.get("search"), 120),
    }


def filters_as_dict(filters: dict) -> dict:
    return {
        "date_from": filters["date_from"].isoformat() if filters["date_from"] else None,
        "date_to": filters["date_to"].isoformat() if filters["date_to"] else None,
        "client_id": filters["client_id"],
        "kind": filters["kind"],
        "status": filters["status"],
        "payment_method": filters["payment_method"],
        "category": filters["category"],
        "search": filters["search"],
    }


def _period_label(filters: dict) -> str:
    start = filters["date_from"].strftime("%d/%m/%Y") if filters["date_from"] else "início"
    end = filters["date_to"].strftime("%d/%m/%Y") if filters["date_to"] else "hoje"
    return f"{start} a {end}"


def collect(filters: dict) -> list[CashEntry]:
    query = CashEntry.query.filter(CashEntry.is_deleted.is_(False))
    if filters["kind"] in CashEntryKind.ALL:
        query = query.filter(CashEntry.kind == filters["kind"])
    if filters["status"] in CashEntryStatus.ALL:
        query = query.filter(CashEntry.status == filters["status"])
    if filters["client_id"]:
        query = query.filter(CashEntry.client_id == filters["client_id"])
    if filters["date_from"]:
        query = query.filter(CashEntry.entry_date >= filters["date_from"])
    if filters["date_to"]:
        query = query.filter(CashEntry.entry_date <= filters["date_to"])
    if filters["category"]:
        query = query.filter(CashEntry.category.ilike(f"%{filters['category']}%"))
    if filters["payment_method"]:
        query = query.filter(CashEntry.payment_method.ilike(f"%{filters['payment_method']}%"))
    if filters["search"]:
        like = f"%{filters['search']}%"
        query = query.outerjoin(Client, CashEntry.client_id == Client.id).filter(
            or_(
                CashEntry.code.ilike(like),
                CashEntry.description.ilike(like),
                CashEntry.category.ilike(like),
                CashEntry.notes.ilike(like),
                Client.name.ilike(like),
                Client.code.ilike(like),
            )
        )
    return query.order_by(CashEntry.entry_date.desc(), CashEntry.id.desc()).limit(MAX_EXPORT_ROWS).all()


def build_report(filters: dict) -> dict:
    items = collect(filters)
    serialized = [item.to_dict() for item in items]

    income = sum((Decimal(i.amount or 0) for i in items if i.kind == CashEntryKind.INCOME), Decimal("0.00"))
    expense = sum((Decimal(i.amount or 0) for i in items if i.kind == CashEntryKind.EXPENSE), Decimal("0.00"))
    pending = sum((Decimal(i.amount or 0) for i in items if i.status == CashEntryStatus.PENDING), Decimal("0.00"))
    paid = sum((Decimal(i.amount or 0) for i in items if i.status == CashEntryStatus.PAID), Decimal("0.00"))

    by_kind = []
    for kind in CashEntryKind.ALL:
        subset = [item for item in items if item.kind == kind]
        total = sum((Decimal(item.amount or 0) for item in subset), Decimal("0.00"))
        by_kind.append({
            "kind": kind,
            "label": CashEntryKind.LABELS[kind],
            "count": len(subset),
            "amount": round(float(total), 2),
        })

    by_status = []
    for status in CashEntryStatus.ALL:
        subset = [item for item in items if item.status == status]
        total = sum((Decimal(item.amount or 0) for item in subset), Decimal("0.00"))
        by_status.append({
            "status": status,
            "label": CashEntryStatus.LABELS[status],
            "count": len(subset),
            "amount": round(float(total), 2),
        })

    by_month_map: dict[str, dict] = {}
    for item in items:
        if not item.entry_date:
            continue
        key = item.entry_date.strftime("%Y-%m")
        bucket = by_month_map.setdefault(key, {
            "month": key,
            "label": item.entry_date.strftime("%b/%Y"),
            "count": 0,
            "income_amount": 0.0,
            "expense_amount": 0.0,
            "balance_amount": 0.0,
        })
        amount = float(item.amount or 0)
        bucket["count"] += 1
        if item.kind == CashEntryKind.INCOME:
            bucket["income_amount"] += amount
        elif item.kind == CashEntryKind.EXPENSE:
            bucket["expense_amount"] += amount
    for bucket in by_month_map.values():
        bucket["balance_amount"] = round(bucket["income_amount"] - bucket["expense_amount"], 2)
        bucket["income_amount"] = round(bucket["income_amount"], 2)
        bucket["expense_amount"] = round(bucket["expense_amount"], 2)

    by_category_map: dict[str, dict] = defaultdict(lambda: {
        "category": "Sem categoria",
        "count": 0,
        "income_amount": 0.0,
        "expense_amount": 0.0,
        "balance_amount": 0.0,
    })
    for item in items:
        key = item.category or "Sem categoria"
        bucket = by_category_map[key]
        bucket["category"] = key
        bucket["count"] += 1
        if item.kind == CashEntryKind.INCOME:
            bucket["income_amount"] += float(item.amount or 0)
        elif item.kind == CashEntryKind.EXPENSE:
            bucket["expense_amount"] += float(item.amount or 0)
    by_category = sorted(by_category_map.values(), key=lambda row: -(row["income_amount"] + row["expense_amount"]))
    for bucket in by_category:
        bucket["income_amount"] = round(bucket["income_amount"], 2)
        bucket["expense_amount"] = round(bucket["expense_amount"], 2)
        bucket["balance_amount"] = round(bucket["income_amount"] - bucket["expense_amount"], 2)

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "filters": filters_as_dict(filters),
        "period_label": _period_label(filters),
        "cards": {
            "entries_count": len(items),
            "income_total": round(float(income), 2),
            "expense_total": round(float(expense), 2),
            "balance_total": round(float(income - expense), 2),
            "pending_total": round(float(pending), 2),
            "paid_total": round(float(paid), 2),
            "categories_count": len(by_category),
        },
        "by_kind": by_kind,
        "by_status": by_status,
        "by_month": sorted(by_month_map.values(), key=lambda row: row["month"])[-MONTHLY_LIMIT:],
        "by_category": by_category,
        "entries": serialized,
        "counts": {"entries": len(items), "categories": len(by_category)},
    }


def build_whatsapp(filters: dict) -> dict:
    """Resumo por natureza para compartilhamento manual (nada é enviado)."""
    report = build_report(filters)
    from ..api.settings import get_company_settings

    company = get_company_settings()
    name = company_display_name(company)
    signature = (company.get("company_signature") or "").strip()
    lines = [
        f"Resumo de receitas e despesas — {report['period_label']}",
        "",
        f"Receitas: {format_brl(report['cards']['income_total'])}",
        f"Despesas: {format_brl(report['cards']['expense_total'])}",
        f"Saldo: {format_brl(report['cards']['balance_total'])}",
        f"Lançamentos: {report['cards']['entries_count']}",
        "",
        "Valores informados no sistema, sujeitos à conferência.",
        signature or name,
    ]
    message = "\n".join(lines)
    return {
        "message": message,
        "url": f"https://wa.me/?text={quote(message)}",
        "total": report["cards"]["balance_total"],
        "entries_count": report["cards"]["entries_count"],
    }


def build_email(filters: dict) -> dict:
    from ..api.settings import get_company_settings

    report = build_report(filters)
    display_name = app_display_name(get_company_settings())
    lines = [
        f"Relatório de Receitas/Despesas — {report['period_label']}",
        "",
        f"Receitas: {format_brl(report['cards']['income_total'])}",
        f"Despesas: {format_brl(report['cards']['expense_total'])}",
        f"Saldo: {format_brl(report['cards']['balance_total'])}",
        f"Pendente: {format_brl(report['cards']['pending_total'])}",
        f"Lançamentos: {report['cards']['entries_count']}",
        "",
        "Por categoria:",
    ]
    for row in report["by_category"][:30]:
        lines.append(
            f"• {row['category']} — receitas {format_brl(row['income_amount'])} — "
            f"despesas {format_brl(row['expense_amount'])}"
        )
    lines += ["", f"Resumo gerado por {display_name} a partir dos valores informados no sistema."]
    return {
        "subject": f"{display_name} — Relatório de Receitas/Despesas ({report['period_label']})",
        "body": "\n".join(lines),
        "preview": "\n".join(lines),
    }


def export_filename(extension: str, company: dict | None = None) -> str:
    return f"receitas-despesas-{export_slug(company)}-{datetime.now():%Y%m%d-%H%M}.{extension}"


def audit_export(user, file_format: str, filters: dict) -> None:
    log_action(
        AuditAction.EXPORT,
        "cash_entry_report",
        None,
        f"Relatório de receitas/despesas exportado em {file_format.upper()}",
        changes={"format": file_format.upper(), "filters": filters_as_dict(filters)},
        user=user,
        commit=True,
    )


def render_pdf(report: dict, company: dict, user) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    company_name = company_display_name(company)
    display_name = app_display_name(company)
    logo_path = brand_logo_path(company)
    logo_size = None
    if logo_path:
        try:
            logo_size = ImageReader(logo_path).getSize()
        except Exception:  # pragma: no cover
            logo_path = None
    page_size = landscape(A4)
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title=f"Relatório de Receitas/Despesas — {company_name}",
        author=company_name,
    )
    styles = getSampleStyleSheet()
    normal = ParagraphStyle("FpNormal", parent=styles["Normal"], fontName="Helvetica", fontSize=8, leading=10)
    small = ParagraphStyle("FpSmall", parent=normal, fontSize=7, leading=9)
    heading = ParagraphStyle(
        "FpHeading", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12,
        leading=15, spaceBefore=6, spaceAfter=5, textColor=colors.HexColor("#123D32")
    )
    brand = ParagraphStyle(
        "FpBrand", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=18,
        leading=21, textColor=colors.HexColor("#123D32")
    )
    muted = ParagraphStyle("FpMuted", parent=normal, fontSize=8, textColor=colors.HexColor("#5A6B64"))
    green = colors.HexColor("#123D32")
    green_light = colors.HexColor("#DDF4E8")
    petroleum = colors.HexColor("#173B57")
    grid = colors.HexColor("#D7E2DD")

    def footer(canvas, document):
        canvas.saveState()
        text_x = 12 * mm
        if logo_path and logo_size:
            try:
                logo_height = 8 * mm
                logo_width = min(logo_height * logo_size[0] / logo_size[1], 40 * mm)
                canvas.drawImage(
                    logo_path, 12 * mm, 11 * mm, width=logo_width, height=logo_height,
                    preserveAspectRatio=True, anchor="sw", mask="auto",
                )
                text_x += logo_width + 4 * mm
            except Exception:  # pragma: no cover
                pass
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#5A6B64"))
        canvas.drawString(text_x, 9 * mm, f"{display_name} — Relatório de Receitas/Despesas")
        canvas.drawRightString(page_size[0] - 12 * mm, 9 * mm, f"Página {document.page}")
        canvas.setStrokeColor(grid)
        canvas.line(12 * mm, 21 * mm, page_size[0] - 12 * mm, 21 * mm)
        canvas.restoreState()

    def table(data, widths, align_right=()):
        result = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), green),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("LEADING", (0, 0), (-1, -1), 9),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.4, grid),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7F6")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]
        for column in align_right:
            style.append(("ALIGN", (column, 1), (column, -1), "RIGHT"))
        result.setStyle(TableStyle(style))
        return result

    story = []
    if logo_path and logo_size:
        try:
            logo_height = 20 * mm
            logo_width = logo_height * logo_size[0] / logo_size[1]
            story.append(Image(logo_path, width=logo_width, height=logo_height))
            story.append(Spacer(1, 4))
        except Exception:  # pragma: no cover
            pass
    story.append(Paragraph(escape(company_name), brand))
    contact = " · ".join(
        p for p in (company.get("company_document"), company.get("company_phone"), company.get("company_email")) if p
    )
    if contact:
        story.append(Paragraph(escape(contact), muted))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Relatório de Receitas e Despesas", heading))
    story.append(Paragraph(f"Período: {escape(report['period_label'])}", normal))
    story.append(Paragraph(f"Gerado em: {escape(report['generated_at'])} por {escape(user.name if user else '—')}", muted))
    if report["filters"]["search"]:
        story.append(Paragraph(f"Busca: {escape(report['filters']['search'])}", muted))
    story.append(Spacer(1, 8))

    cards = report["cards"]
    card_data = [
        ["Receitas", "Despesas", "Saldo", "Lançamentos"],
        [
            format_brl(cards["income_total"]), format_brl(cards["expense_total"]),
            format_brl(cards["balance_total"]), str(cards["entries_count"]),
        ],
        ["Pago", "Pendente", "Categorias", "Gerado em"],
        [
            format_brl(cards["paid_total"]), format_brl(cards["pending_total"]),
            str(cards["categories_count"]), report["generated_at"][:10],
        ],
    ]
    card_table = Table(card_data, colWidths=[68 * mm] * 4)
    card_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), green_light),
            ("BACKGROUND", (0, 2), (-1, 2), green_light),
            ("TEXTCOLOR", (0, 0), (-1, 0), petroleum),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
            ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
            ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.4, grid),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(card_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Receitas e despesas por tipo", heading))
    kind_data = [["Tipo", "Lançamentos", "Valor"]]
    for row in report["by_kind"]:
        kind_data.append([row["label"], str(row["count"]), format_brl(row["amount"])])
    story.append(table(kind_data, [70 * mm, 50 * mm, 70 * mm], align_right=(1, 2)))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Por categoria", heading))
    category_data = [["Categoria", "Lançamentos", "Receitas", "Despesas", "Saldo"]]
    for row in report["by_category"]:
        category_data.append([
            Paragraph(escape(row["category"]), small), str(row["count"]),
            format_brl(row["income_amount"]), format_brl(row["expense_amount"]), format_brl(row["balance_amount"]),
        ])
    story.append(table(category_data, [75 * mm, 32 * mm, 55 * mm, 55 * mm, 55 * mm], align_right=(1, 2, 3, 4)))

    if report["by_month"]:
        story.append(Paragraph("Movimento mensal", heading))
        month_data = [["Mês", "Lançamentos", "Receitas", "Despesas", "Saldo"]]
        for row in report["by_month"]:
            month_data.append([
                row["label"], str(row["count"]), format_brl(row["income_amount"]),
                format_brl(row["expense_amount"]), format_brl(row["balance_amount"]),
            ])
        story.append(table(month_data, [45 * mm, 35 * mm, 60 * mm, 60 * mm, 60 * mm], align_right=(1, 2, 3, 4)))

    if report["entries"]:
        story.append(PageBreak())
        story.append(Paragraph("Lançamentos", heading))
        entry_data = [["Código", "Data", "Tipo", "Nome", "Categoria", "Valor", "Situação", "Cliente"]]
        for item in report["entries"][:PDF_ROW_LIMIT]:
            entry_data.append([
                item["code"], item["entry_date"], item["kind_label"],
                Paragraph(escape(item["description"]), small),
                Paragraph(escape(item["category"] or ""), small),
                format_brl(item["amount"]), item["status_label"],
                (item["client"] or {}).get("name") or "",
            ])
        story.append(table(
            entry_data,
            [23 * mm, 20 * mm, 20 * mm, 55 * mm, 38 * mm, 30 * mm, 25 * mm, 48 * mm],
            align_right=(5,),
        ))
        if len(report["entries"]) > PDF_ROW_LIMIT:
            story.append(Paragraph(f"Exibidos os primeiros {PDF_ROW_LIMIT} registros.", small))
        story.append(Spacer(1, 6))
        story.append(Paragraph(
            "Os valores apresentados são os informados no sistema. "
            f"{display_name} não calcula juros, descontos ou encargos automaticamente.", muted,
        ))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


def render_xlsx(report: dict, company: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    logo_path = brand_logo_path(company)

    def add_logo(ws, anchor: str) -> None:
        if not logo_path:
            return
        try:
            image = XLImage(logo_path)
            image.width = min(image.width, 220)
            image.height = min(image.height, 64)
            ws.add_image(image, anchor)
        except Exception:  # pragma: no cover
            pass

    workbook = Workbook()
    header_fill = PatternFill("solid", fgColor="123D32")
    header_font = Font(bold=True, color="FFFFFF")
    title_font = Font(bold=True, size=14, color="123D32")
    money_format = 'R$ #,##0.00'
    thin = Side(style="thin", color="D7E2DD")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    def setup(ws, title, headers, widths, freeze="A3"):
        ws["A1"] = title
        ws["A1"].font = title_font
        ws.append([])
        ws.append(headers)
        for cell in ws[3]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = border
        for index, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(index)].width = width
        add_logo(ws, f"{get_column_letter(len(headers) + 2)}1")
        ws.freeze_panes = freeze

    def write_rows(ws, rows, money_columns=()):
        for row in rows:
            ws.append(row)
            index = ws.max_row
            for column in money_columns:
                cell = ws.cell(row=index, column=column)
                cell.number_format = money_format
            for cell in ws[index]:
                cell.border = border

    cards = report["cards"]
    ws = workbook.active
    ws.title = "Resumo"
    setup(ws, "Relatório de Receitas/Despesas", ["Indicador", "Valor"], [42, 28], freeze="A4")
    write_rows(
        ws,
        [
            ["Período", report["period_label"]],
            ["Gerado em", report["generated_at"]],
            ["Empresa", company_display_name(company)],
            ["Receitas", cards["income_total"]],
            ["Despesas", cards["expense_total"]],
            ["Saldo", cards["balance_total"]],
            ["Pago", cards["paid_total"]],
            ["Pendente", cards["pending_total"]],
            ["Lançamentos", cards["entries_count"]],
            ["Categorias", cards["categories_count"]],
        ],
        money_columns=(2,),
    )

    ws = workbook.create_sheet("Receitas e despesas")
    setup(
        ws, "Lançamentos",
        ["Código", "Data", "Tipo", "Nome", "Categoria", "Valor", "Vencimento", "Forma de pagamento", "Situação", "Cliente", "Observações"],
        [15, 13, 12, 36, 26, 18, 13, 22, 14, 30, 45],
    )
    write_rows(
        ws,
        [
            [
                item["code"], item["entry_date"], item["kind_label"], item["description"],
                item["category"], item["amount"], item["due_date"], item["payment_method"],
                item["status_label"], (item["client"] or {}).get("name"), item["notes"],
            ]
            for item in report["entries"]
        ],
        money_columns=(6,),
    )
    ws.auto_filter.ref = f"A3:K{max(3, ws.max_row)}"

    ws = workbook.create_sheet("Categorias")
    setup(
        ws, "Por categoria",
        ["Categoria", "Lançamentos", "Receitas", "Despesas", "Saldo"],
        [36, 18, 20, 20, 20],
    )
    write_rows(
        ws,
        [
            [row["category"], row["count"], row["income_amount"], row["expense_amount"], row["balance_amount"]]
            for row in report["by_category"]
        ],
        money_columns=(3, 4, 5),
    )
    ws.auto_filter.ref = f"A3:E{max(3, ws.max_row)}"

    ws = workbook.create_sheet("Movimento mensal")
    setup(
        ws, "Movimento mensal",
        ["Mês", "Lançamentos", "Receitas", "Despesas", "Saldo"],
        [16, 18, 20, 20, 20],
    )
    write_rows(
        ws,
        [
            [row["label"], row["count"], row["income_amount"], row["expense_amount"], row["balance_amount"]]
            for row in report["by_month"]
        ],
        money_columns=(3, 4, 5),
    )
    ws.auto_filter.ref = f"A3:E{max(3, ws.max_row)}"

    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()
