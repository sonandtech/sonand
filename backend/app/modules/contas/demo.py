"""PDFs mínimos e boletos de exemplo para o modo simulado (teste local) e para os testes."""

from datetime import date, timedelta
from decimal import Decimal

from app.modules.contas import boleto


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def minimal_pdf(lines: list[str]) -> bytes:
    """PDF de uma página com texto (Helvetica, WinAnsi) — legível pelo pypdf."""
    ops = ["BT", "/F1 11 Tf", "14 TL", "50 790 Td"]
    for line in lines:
        ops.append(f"({_escape(line)}) Tj T*")
    ops.append("ET")
    stream = "\n".join(ops).encode("cp1252", errors="replace")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return bytes(out)


def boleto_pdf(
    *, supplier: str, cnpj: str, amount: Decimal, due: date, bank: str = "341", seq: int = 1
) -> tuple[bytes, str]:
    free = f"{seq:025d}"
    line = boleto.bank_line_from_barcode(boleto.bank_barcode(bank, amount, due, free))
    brl = f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    pdf = minimal_pdf(
        [
            f"Beneficiario: {supplier}  CNPJ: {cnpj}",
            f"Vencimento: {due:%d/%m/%Y}",
            f"Valor do documento: R$ {brl}",
            "Linha digitavel:",
            boleto.format_line(line),
        ]
    )
    return pdf, line


# Fornecedores fictícios (CNPJs com dígito válido) usados no modo simulado
DEMO_SUPPLIERS = [
    (
        "Conecta Fibra Telecom Ltda",
        "12.345.678/0001-95",
        Decimal("899.90"),
        6,
        "Fatura internet link dedicado",
    ),
    (
        "Nuvem Segura Software SA",
        "98.765.432/0001-98",
        Decimal("2450.00"),
        12,
        "Licenças antivírus - renovação anual",
    ),
    (
        "Imprime Mais Locação de Impressoras",
        "11.122.233/0001-83",
        Decimal("312.45"),
        -2,
        "Locação de impressoras - novembro",
    ),
]


def demo_messages(today: date) -> list[dict]:
    msgs = []
    for i, (name, cnpj, amount, days, subject) in enumerate(DEMO_SUPPLIERS, 1):
        due = today + timedelta(days=days)
        pdf, _ = boleto_pdf(supplier=name, cnpj=cnpj, amount=amount, due=due, seq=i)
        msgs.append(
            {
                "id": f"demo-{today:%Y%m}-{i}",
                "from_name": name,
                "from_email": f"cobranca@fornecedor{i}.example.com",
                "subject": subject,
                "body": f"Prezado cliente, segue em anexo o boleto referente a {subject.lower()}.",
                "attachments": [(f"boleto-{i}.pdf", "application/pdf", pdf)],
            }
        )
    return msgs
