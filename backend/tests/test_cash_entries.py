"""Testes do módulo Receitas/Despesas (lançamentos, relatório e exportações)."""
from __future__ import annotations

from datetime import date, timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook


def entry_payload(**overrides) -> dict:
    payload = {
        "kind": "RECEITA",
        "description": "Receita de teste",
        "category": "Honorários",
        "amount": "1234,56",
        "entry_date": date.today().isoformat(),
        "due_date": (date.today() + timedelta(days=10)).isoformat(),
        "payment_method": "PIX",
        "status": "PAGO",
        "notes": "Valor informado pelo usuário",
    }
    payload.update(overrides)
    return payload


@pytest.fixture()
def make_entry(client, admin_headers):
    def _make(**overrides) -> dict:
        response = client.post("/api/cash-entries", json=entry_payload(**overrides), headers=admin_headers)
        assert response.status_code == 201, response.get_json()
        return response.get_json()

    return _make


def test_crud_filters_totals_status_and_soft_delete(
    client, admin_headers, make_client, make_entry
):
    owner = make_client(name="Cliente Receitas Despesas")
    income = make_entry(client_id=owner["id"], description="Receita Honorários", amount="2500.50")["item"]
    expense = make_entry(
        client_id=owner["id"], kind="DESPESA", description="Papelaria", category="Escritório",
        amount="300.25", status="PENDENTE",
    )["item"]
    old_income = make_entry(
        description="Receita anterior", amount="100.00",
        entry_date=(date.today() - timedelta(days=40)).isoformat(), status="PENDENTE",
    )["item"]

    assert income["code"].startswith("RD-")
    assert income["amount"] == pytest.approx(2500.50)
    assert expense["status"] == "PENDENTE"
    assert expense["client"]["name"] == owner["name"]
    assert old_income["client"] is None

    options = client.get("/api/cash-entries/options", headers=admin_headers).get_json()
    assert [item["value"] for item in options["items"]] == ["RECEITA", "DESPESA"]
    assert [item["value"] for item in options["statuses"]] == ["PENDENTE", "PAGO", "CANCELADO"]

    listing = client.get("/api/cash-entries", headers=admin_headers).get_json()
    assert listing["meta"]["total"] == 3
    assert listing["totals"]["income_amount"] == pytest.approx(2600.50)
    assert listing["totals"]["expense_amount"] == pytest.approx(300.25)
    assert listing["totals"]["balance_amount"] == pytest.approx(2300.25)
    assert listing["totals"]["pending_amount"] == pytest.approx(400.25)

    filtered = client.get(
        f"/api/cash-entries?client_id={owner['id']}&kind=DESPESA&category=Escrit",
        headers=admin_headers,
    ).get_json()
    assert [item["id"] for item in filtered["items"]] == [expense["id"]]
    assert filtered["totals"]["expense_amount"] == pytest.approx(300.25)

    search = client.get("/api/cash-entries?search=Receitas%20Despesas", headers=admin_headers).get_json()
    assert {item["id"] for item in search["items"]} == {income["id"], expense["id"]}

    detail = client.get(f"/api/cash-entries/{expense['id']}", headers=admin_headers).get_json()
    assert detail["item"]["due_date"] == expense["due_date"]
    assert any(log["action"] == "CREATE" for log in detail["history"])

    updated = client.put(
        f"/api/cash-entries/{expense['id']}",
        json=entry_payload(
            client_id=owner["id"], kind="DESPESA", description="Papelaria atualizada",
            category="Escritório", amount="301.75", status="PENDENTE",
        ),
        headers=admin_headers,
    )
    assert updated.status_code == 200, updated.get_json()
    assert updated.get_json()["item"]["amount"] == pytest.approx(301.75)

    paid = client.patch(
        f"/api/cash-entries/{expense['id']}/status", json={"status": "PAGO"}, headers=admin_headers
    )
    assert paid.status_code == 200, paid.get_json()
    assert paid.get_json()["item"]["status"] == "PAGO"
    logs = client.get(
        "/api/users/audit-logs?entity=cash_entry&action=STATUS_CHANGE", headers=admin_headers
    ).get_json()["items"]
    assert any(log["entity_id"] == expense["id"] for log in logs)

    removed = client.delete(f"/api/cash-entries/{expense['id']}", headers=admin_headers)
    assert removed.status_code == 200, removed.get_json()
    assert client.get(f"/api/cash-entries/{expense['id']}", headers=admin_headers).status_code == 404
    assert client.get("/api/cash-entries", headers=admin_headers).get_json()["meta"]["total"] == 2
    delete_logs = client.get(
        "/api/users/audit-logs?entity=cash_entry&action=DELETE", headers=admin_headers
    ).get_json()["items"]
    assert any(log["entity_id"] == expense["id"] for log in delete_logs)


def test_validation_and_permissions(
    client, admin_headers, operator_headers, viewer_headers, make_client, make_entry
):
    owner = make_client()
    item = make_entry(client_id=owner["id"])["item"]

    invalid_kind = client.post(
        "/api/cash-entries", json=entry_payload(kind="INVALIDO"), headers=admin_headers
    )
    assert invalid_kind.status_code == 422, invalid_kind.get_json()
    assert "kind" in invalid_kind.get_json()["errors"]

    invalid_amount = client.post(
        "/api/cash-entries", json=entry_payload(amount="0"), headers=admin_headers
    )
    assert invalid_amount.status_code == 422
    assert "amount" in invalid_amount.get_json()["errors"]

    invalid_client = client.post(
        "/api/cash-entries", json=entry_payload(client_id=999999), headers=admin_headers
    )
    assert invalid_client.status_code == 422
    assert "client_id" in invalid_client.get_json()["errors"]

    assert client.post("/api/cash-entries", json=entry_payload(), headers=viewer_headers).status_code == 403
    assert client.put(
        f"/api/cash-entries/{item['id']}", json=entry_payload(), headers=viewer_headers
    ).status_code == 403
    assert client.patch(
        f"/api/cash-entries/{item['id']}/status", json={"status": "PAGO"}, headers=viewer_headers
    ).status_code == 403
    assert client.delete(f"/api/cash-entries/{item['id']}", headers=operator_headers).status_code == 403
    assert client.delete(f"/api/cash-entries/{item['id']}", headers=viewer_headers).status_code == 403

    readable = client.get(f"/api/cash-entries/{item['id']}", headers=viewer_headers)
    assert readable.status_code == 200
    assert readable.get_json()["item"]["code"] == item["code"]


def test_report_summary_exports_whatsapp_and_email(client, admin_headers, make_client, make_entry):
    owner = make_client(name="Cliente Relatório Caixa")
    make_entry(
        client_id=owner["id"], description="Consultoria paga", category="Consultoria",
        amount="1200.75", status="PAGO",
    )
    make_entry(
        client_id=owner["id"], kind="DESPESA", description="Internet", category="Escritório",
        amount="200.25", status="PENDENTE",
    )

    summary = client.get("/api/cash-entries/report/summary", headers=admin_headers).get_json()
    cards = summary["cards"]
    assert cards["entries_count"] == 2
    assert cards["income_total"] == pytest.approx(1200.75)
    assert cards["expense_total"] == pytest.approx(200.25)
    assert cards["balance_total"] == pytest.approx(1000.50)
    assert cards["pending_total"] == pytest.approx(200.25)
    assert cards["paid_total"] == pytest.approx(1200.75)
    assert cards["categories_count"] == 2
    assert {row["kind"] for row in summary["by_kind"]} == {"RECEITA", "DESPESA"}
    assert {row["status"] for row in summary["by_status"]} == {"PAGO", "PENDENTE", "CANCELADO"}
    status_counts = {row["status"]: row["count"] for row in summary["by_status"]}
    assert status_counts["PAGO"] == 1
    assert status_counts["PENDENTE"] == 1
    assert status_counts["CANCELADO"] == 0
    assert summary["by_month"][0]["balance_amount"] == pytest.approx(1000.50)
    assert {row["category"] for row in summary["by_category"]} == {"Consultoria", "Escritório"}
    assert summary["entries"][0]["client"]["name"] == owner["name"]
    assert summary["filters"]["client_id"] is None

    filtered = client.get(
        f"/api/cash-entries/report/summary?kind=DESPESA&client_id={owner['id']}&status=PENDENTE",
        headers=admin_headers,
    ).get_json()
    assert filtered["cards"]["entries_count"] == 1
    assert filtered["cards"]["expense_total"] == pytest.approx(200.25)

    invalid_range = client.get(
        "/api/cash-entries/report/summary?date_from=2026-12-31&date_to=2026-12-01",
        headers=admin_headers,
    )
    assert invalid_range.status_code == 422
    assert "date_to" in invalid_range.get_json()["errors"]

    pdf = client.get("/api/cash-entries/report/export/pdf", headers=admin_headers)
    assert pdf.status_code == 200, pdf.get_json()
    assert pdf.mimetype == "application/pdf"
    assert pdf.data[:4] == b"%PDF"

    xlsx = client.get("/api/cash-entries/report/export/xlsx", headers=admin_headers)
    assert xlsx.status_code == 200, xlsx.get_json()
    workbook = load_workbook(BytesIO(xlsx.data))
    assert workbook.sheetnames == ["Resumo", "Receitas e despesas", "Categorias", "Movimento mensal"]
    entry_rows = list(workbook["Receitas e despesas"].iter_rows(min_row=4, values_only=True))
    assert {row[3] for row in entry_rows} == {"Consultoria paga", "Internet"}
    assert workbook["Resumo"]["B7"].value == pytest.approx(1200.75)
    assert workbook["Resumo"]["B9"].value == pytest.approx(1000.50)

    exports = client.get(
        "/api/users/audit-logs?entity=cash_entry_report&action=EXPORT", headers=admin_headers
    ).get_json()["items"]
    assert {log["changes"]["format"] for log in exports} == {"PDF", "XLSX"}

    whatsapp = client.get("/api/cash-entries/report/whatsapp", headers=admin_headers).get_json()["item"]
    assert "Resumo de receitas e despesas" in whatsapp["message"]
    assert "1.200,75" in whatsapp["message"]
    assert whatsapp["url"].startswith("https://wa.me/?text=")

    email = client.post(
        "/api/cash-entries/report/email?kind=DESPESA",
        json={"to": "destinatario@teste.com", "message": "Segue o resumo."},
        headers=admin_headers,
    )
    assert email.status_code == 200, email.get_json()
    body = email.get_json()
    assert body["email_sent"] is False
    assert body["preview"] == "Segue o resumo."
    assert "Receitas/Despesas" in body["subject"]

    list_export = client.get("/api/export/cash-entries/xlsx?kind=RECEITA", headers=admin_headers)
    assert list_export.status_code == 200, list_export.get_json()
    list_rows = list(load_workbook(BytesIO(list_export.data)).active.iter_rows(min_row=5, values_only=True))
    assert len(list_rows) == 1
    assert list_rows[0][2] == "Consultoria paga"
    assert list_rows[0][3] == "Consultoria"
    list_logs = client.get(
        "/api/users/audit-logs?entity=cash-entries_list&action=EXPORT", headers=admin_headers
    ).get_json()["items"]
    assert any(log["changes"]["rows"] == 1 for log in list_logs)
