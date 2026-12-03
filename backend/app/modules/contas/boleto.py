"""Boleto: linha digitável ↔ código de barras, dígitos verificadores, valor e vencimento.

Lógica pura (sem banco), testada à parte.

- **Bancário** (47 dígitos na linha, 44 no código de barras): banco, moeda, DV geral,
  fator de vencimento (4), valor (10) e campo livre (25).
- **Arrecadação / concessionárias** (48 dígitos, começa com 8): valor nas posições 5–15;
  não carrega vencimento.

O fator de vencimento chegou a 9999 em 21/02/2025 e recomeçou em 1000 em 22/02/2025.
Quando os dois calendários são possíveis, vale o mais próximo da data de referência
(recebimento do e-mail).
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

OLD_BASE = date(1997, 10, 7)
NEW_BASE = date(2025, 2, 22)  # fator 1000


def only_digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def mod10(digits: str) -> int:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch) * (2 if i % 2 == 0 else 1)
        total += n // 10 + n % 10
    return (10 - total % 10) % 10


def mod11_bank(digits: str) -> int:
    total = sum(int(ch) * (2 + i % 8) for i, ch in enumerate(reversed(digits)))
    dv = 11 - total % 11
    return 1 if dv in (0, 10, 11) else dv


def mod11_collection(digits: str) -> int:
    total = sum(int(ch) * (2 + i % 8) for i, ch in enumerate(reversed(digits)))
    rest = total % 11
    return 0 if rest in (0, 1) else 11 - rest


def factor_for(d: date) -> int:
    if d >= NEW_BASE:
        return 1000 + (d - NEW_BASE).days
    return (d - OLD_BASE).days


def date_for(factor: int, reference: date) -> date | None:
    if factor == 0:
        return None
    candidates = [OLD_BASE + timedelta(days=factor)]
    if factor >= 1000:
        candidates.append(NEW_BASE + timedelta(days=factor - 1000))
    return min(candidates, key=lambda d: abs((d - reference).days))


# ----------------------------------------------------------------- bancário


def bank_barcode(bank: str, value: Decimal, due: date | None, free: str, currency="9") -> str:
    """Monta o código de barras (44) — usado para gerar exemplos e nos testes."""
    factor = factor_for(due) if due else 0
    cents = int((value * 100).to_integral_value())
    body = f"{bank}{currency}{factor:04d}{cents:010d}{free}"
    assert len(body) == 43 and body.isdigit()
    dv = mod11_bank(body)
    return body[:4] + str(dv) + body[4:]


def bank_line_from_barcode(barcode: str) -> str:
    f1 = barcode[0:4] + barcode[19:24]
    f2 = barcode[24:34]
    f3 = barcode[34:44]
    return f"{f1}{mod10(f1)}{f2}{mod10(f2)}{f3}{mod10(f3)}{barcode[4]}{barcode[5:19]}"


def bank_barcode_from_line(line: str) -> str:
    return line[0:4] + line[32] + line[33:47] + line[4:9] + line[10:20] + line[21:31]


def format_line(digits: str) -> str:
    if len(digits) == 47:
        d = digits
        return f"{d[0:5]}.{d[5:10]} {d[10:15]}.{d[15:21]} {d[21:26]}.{d[26:32]} {d[32]} {d[33:47]}"
    if len(digits) == 48:
        return " ".join(f"{digits[i : i + 11]}-{digits[i + 11]}" for i in range(0, 48, 12))
    return digits


@dataclass
class ParsedBoleto:
    line: str  # só dígitos (47 ou 48)
    amount: Decimal | None
    due_date: date | None
    bank: str | None  # código do banco (bancário)
    valid: bool


def parse(raw: str, reference: date) -> ParsedBoleto | None:
    """Interpreta linha digitável (47/48) ou código de barras (44). None se não for boleto."""
    d = only_digits(raw)
    if len(d) == 44 and d[0] != "8":
        d = bank_line_from_barcode(d)
    if len(d) == 47:
        fields_ok = all(mod10(d[a:b]) == int(d[b]) for a, b in ((0, 9), (10, 20), (21, 31)))
        barcode = bank_barcode_from_line(d)
        general_ok = mod11_bank(barcode[:4] + barcode[5:]) == int(barcode[4])
        cents = int(d[37:47])
        return ParsedBoleto(
            line=d,
            amount=Decimal(cents) / 100 if cents else None,
            due_date=date_for(int(d[33:37]), reference),
            bank=d[0:3],
            valid=fields_ok and general_ok,
        )
    if len(d) == 44 and d[0] == "8":
        d = "".join(
            block + str(_collection_dv(d, block))
            for block in (d[i : i + 11] for i in range(0, 44, 11))
        )
    if len(d) == 48 and d[0] == "8":
        blocks = [d[i : i + 12] for i in range(0, 48, 12)]
        barcode = "".join(b[:11] for b in blocks)
        valid = all(_collection_dv(barcode, b[:11]) == int(b[11]) for b in blocks)
        amount = Decimal(int(barcode[4:15])) / 100 if barcode[2] in "6789" else None
        return ParsedBoleto(line=d, amount=amount or None, due_date=None, bank=None, valid=valid)
    return None


def _collection_dv(barcode: str, block: str) -> int:
    # 3º dígito 6/7 → módulo 10; 8/9 → módulo 11
    return mod10(block) if barcode[2] in "67" else mod11_collection(block)
