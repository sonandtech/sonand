"""Extração de fornecedor, valor, vencimento e linha digitável de boletos/faturas.

Entrada: texto do e-mail e/ou texto do PDF anexo. A linha digitável, quando válida,
manda no valor e no vencimento (são conferidos por dígito verificador); o resto vem do
texto. Tudo que não deu para confirmar vira aviso — a conta entra como "A conferir".
"""

import io
import logging
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from app.modules.contas import boleto

log = logging.getLogger("sonand.contas")

BANK_LINE = re.compile(r"\d{5}[.\s]?\d{5}\s*\d{5}[.\s]?\d{6}\s*\d{5}[.\s]?\d{6}\s*\d\s*\d{14}")
COLLECTION_LINE = re.compile(r"8\d{10}[-\s]?\d\s*(?:\d{11}[-\s]?\d\s*){3}")
DIGIT_RUN = re.compile(r"(?<!\d)(\d{44}|\d{47}|\d{48})(?!\d)")
DATE = r"(\d{2})[/.-](\d{2})[/.-](\d{4})"
DUE = re.compile(r"venc\w*\W{0,20}(?:em\W{0,5})?" + DATE, re.I)
MONEY = r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})"
AMOUNT = re.compile(
    r"(?:valor\s+(?:do\s+documento|cobrado|total|a\s+pagar|da\s+fatura)|total\s+a\s+pagar"
    r"|total\s+da\s+fatura)\W{0,20}" + MONEY,
    re.I,
)
ANY_MONEY = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})")
CNPJ = re.compile(r"\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}")
SUPPLIER = re.compile(
    r"(?:benefici[aá]rio|cedente|emitente|raz[aã]o\s+social)\s*:?\s*([^\n]+)", re.I
)


@dataclass
class Extracted:
    supplier_name: str | None = None
    supplier_document: str | None = None  # CNPJ só dígitos
    amount: Decimal | None = None
    due_date: date | None = None
    barcode: str | None = None  # linha digitável só dígitos
    warnings: list[str] = field(default_factory=list)


def pdf_text(data: bytes) -> str:
    """Texto do PDF (camada de texto; PDF escaneado sem OCR volta vazio)."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages[:5])
    except Exception:  # PDF corrompido/protegido: segue sem texto
        log.warning("Não foi possível ler o PDF", exc_info=True)
        return ""


def _money(s: str) -> Decimal | None:
    try:
        return Decimal(s.replace(".", "").replace(",", "."))
    except InvalidOperation:
        return None


def _date(m: re.Match) -> date | None:
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def valid_cnpj(digits: str) -> bool:
    if len(digits) != 14 or len(set(digits)) == 1:
        return False

    def dv(base: str) -> int:
        weights = list(range(len(base) - 7, 1, -1)) + list(range(9, 1, -1))
        r = sum(int(c) * w for c, w in zip(base, weights, strict=True)) % 11
        return 0 if r < 2 else 11 - r

    return dv(digits[:12]) == int(digits[12]) and dv(digits[:13]) == int(digits[13])


def _clean_supplier(s: str) -> str | None:
    s = CNPJ.sub("", s)
    s = re.split(r"\s{2,}|\s+(?:cnpj|cpf|ag[eê]ncia|c[oó]digo)\b", s, flags=re.I)[0]
    s = s.strip(" -:|,;")
    return s[:200] or None


def _find_boleto(text: str, reference: date) -> boleto.ParsedBoleto | None:
    found = None
    for rx in (BANK_LINE, COLLECTION_LINE, DIGIT_RUN):
        for m in rx.finditer(text):
            parsed = boleto.parse(m.group(0), reference)
            if parsed and parsed.valid:
                return parsed
            found = found or parsed
    return found


def extract(text: str, *, reference: date, sender_name: str | None = None) -> Extracted:
    out = Extracted()
    parsed = _find_boleto(text, reference)
    if parsed:
        out.barcode = parsed.line
        if not parsed.valid:
            out.warnings.append("Linha digitável com dígito verificador inválido — confira")

    m = DUE.search(text)
    text_due = _date(m) if m else None
    m = AMOUNT.search(text) or ANY_MONEY.search(text)
    text_amount = _money(m.group(1)) if m else None

    if parsed and parsed.valid:
        out.amount = parsed.amount or text_amount
        out.due_date = parsed.due_date or text_due
        if text_amount and parsed.amount and text_amount != parsed.amount:
            out.warnings.append(
                f"Valor no texto (R$ {text_amount}) difere do boleto (R$ {parsed.amount})"
            )
        if text_due and parsed.due_date and text_due != parsed.due_date:
            out.warnings.append("Vencimento no texto difere do boleto — vale o do boleto")
    else:
        out.amount, out.due_date = text_amount, text_due

    for m in CNPJ.finditer(text):
        digits = boleto.only_digits(m.group(0))
        if valid_cnpj(digits):
            out.supplier_document = digits
            break
    m = SUPPLIER.search(text)
    out.supplier_name = (_clean_supplier(m.group(1)) if m else None) or (sender_name or None)

    if out.amount is None:
        out.warnings.append("Valor não encontrado")
    if out.due_date is None:
        out.warnings.append("Vencimento não encontrado")
    if not out.supplier_name:
        out.warnings.append("Fornecedor não identificado")
    return out
