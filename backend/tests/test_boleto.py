"""Boleto e extração: lógica pura, sem banco."""

from datetime import date
from decimal import Decimal

from app.modules.contas import boleto
from app.modules.contas.demo import boleto_pdf, minimal_pdf
from app.modules.contas.extraction import extract, pdf_text, valid_cnpj

REF = date(2026, 12, 3)


def _line(amount="1234.56", due=date(2026, 12, 15), bank="341"):
    return boleto.bank_line_from_barcode(boleto.bank_barcode(bank, Decimal(amount), due, "7" * 25))


def test_bank_line_roundtrip_and_check_digits():
    line = _line()
    p = boleto.parse(boleto.format_line(line), REF)
    assert (p.valid, p.amount, p.due_date, p.bank) == (
        True,
        Decimal("1234.56"),
        date(2026, 12, 15),
        "341",
    )
    # código de barras (44) também é aceito
    assert boleto.parse(boleto.bank_barcode_from_line(line), REF).line == line
    # qualquer dígito trocado invalida
    broken = line[:40] + str((int(line[40]) + 1) % 10) + line[41:]
    assert boleto.parse(broken, REF).valid is False


def test_due_factor_across_2025_reset():
    assert boleto.factor_for(date(2025, 2, 21)) == 9999
    assert boleto.factor_for(date(2025, 2, 22)) == 1000
    # fator 1000 hoje é 2025, não 2000
    assert boleto.date_for(1000, date(2025, 3, 1)) == date(2025, 2, 22)
    assert boleto.date_for(9999, date(2025, 2, 1)) == date(2025, 2, 21)
    assert boleto.date_for(0, REF) is None


def test_collection_slip_48_digits():
    # arrecadação, valor real (3º dígito 6, DV módulo 10), R$ 150,75
    barcode = "8" + "2" + "6" + "0" + f"{15075:011d}" + "0" * 29
    body = barcode[:3] + barcode[4:]
    general = boleto.mod10(body)
    barcode = barcode[:3] + str(general) + barcode[4:]
    line = "".join(
        b + str(boleto.mod10(b)) for b in (barcode[i : i + 11] for i in range(0, 44, 11))
    )
    p = boleto.parse(boleto.format_line(line), REF)
    assert (p.valid, p.amount, p.due_date) == (True, Decimal("150.75"), None)


def test_cnpj():
    assert valid_cnpj("12345678000195")
    assert not valid_cnpj("12345678000194")
    assert not valid_cnpj("11111111111111")


def test_extract_from_pdf():
    pdf, line = boleto_pdf(
        supplier="Conecta Fibra Telecom Ltda",
        cnpj="12.345.678/0001-95",
        amount=Decimal("899.90"),
        due=date(2026, 12, 9),
    )
    ex = extract(pdf_text(pdf), reference=REF)
    assert ex.supplier_name == "Conecta Fibra Telecom Ltda"
    assert ex.supplier_document == "12345678000195"
    assert (ex.amount, ex.due_date, ex.barcode, ex.warnings) == (
        Decimal("899.90"),
        date(2026, 12, 9),
        line,
        [],
    )


def test_extract_text_only_invoice_and_conflicts():
    text = "Fatura Nuvem SA\nTotal a pagar: R$ 1.050,00\nVencimento em 20/12/2026"
    ex = extract(text, reference=REF, sender_name="Nuvem SA")
    assert (ex.amount, ex.due_date, ex.barcode, ex.supplier_name) == (
        Decimal("1050.00"),
        date(2026, 12, 20),
        None,
        "Nuvem SA",
    )
    # boleto manda; divergência vira aviso
    text = f"Valor do documento: R$ 10,00\n{boleto.format_line(_line('12.00'))}"
    ex = extract(text, reference=REF)
    assert ex.amount == Decimal("12.00") and "difere" in ex.warnings[0]
    # nada encontrado
    assert set(extract("Olá!", reference=REF).warnings) == {
        "Valor não encontrado",
        "Vencimento não encontrado",
        "Fornecedor não identificado",
    }


def test_unreadable_pdf_is_empty_text():
    assert pdf_text(b"%PDF-1.4 lixo") == ""
    assert "Linha 1" in pdf_text(minimal_pdf(["Linha 1"]))
