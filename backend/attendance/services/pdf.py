"""Generateur PDF minimal (aucune dependance externe).

Suffisant pour les rapports de presence et la decision d'exclusion :
titre, texte, separateurs et QR code dessine en rectangles.
"""
from __future__ import annotations

from typing import Sequence

from ..qr import qr_matrix

PAGE_WIDTH = 595.0
PAGE_HEIGHT = 842.0
MARGIN_LEFT = 46.0
MARGIN_RIGHT = 46.0
MARGIN_TOP = 56.0
MARGIN_BOTTOM = 52.0


class Preformatted(str):
    """Ligne a chasse fixe (Courier) dont les espaces sont conserves.

    Sert aux grilles (emplois du temps) : une ligne ``str`` ordinaire est
    rendue en Helvetica et ses espaces multiples sont fusionnes.
    """


def _escape(text: str) -> str:
    return text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def _latin(text: str) -> str:
    return str(text).encode("latin-1", "replace").decode("latin-1")


def _wrap(text: str, width: int) -> list[str]:
    text = " ".join(str(text).split())
    if not text:
        return [""]
    lines: list[str] = []
    current = ""
    for word in text.split(" "):
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= width:
            current = candidate
            continue
        if current:
            lines.append(current)
        while len(word) > width:
            lines.append(word[:width])
            word = word[width:]
        current = word
    if current:
        lines.append(current)
    return lines


class PDFDocument:
    def __init__(self, title: str = ""):
        self.title = _latin(title)
        self._pages: list[list[str]] = []
        self._ops: list[str] = []
        self._y = PAGE_HEIGHT - MARGIN_TOP
        self._new_page()

    def _new_page(self) -> None:
        self._ops = []
        self._pages.append(self._ops)
        self._y = PAGE_HEIGHT - MARGIN_TOP

    def _ensure_space(self, height: float) -> None:
        if self._y - height < MARGIN_BOTTOM:
            self._new_page()

    @property
    def _text_width(self) -> float:
        return PAGE_WIDTH - MARGIN_LEFT - MARGIN_RIGHT

    def add_title(self, text: str) -> None:
        self.add_text(text, size=16, bold=True, gap=8)
        self.add_rule()

    def add_text(self, text: str, *, size: int = 10, bold: bool = False, gap: int = 4) -> None:
        chars = max(20, int(self._text_width / (size * 0.5)))
        for line in _wrap(_latin(text), chars):
            height = size + gap
            self._ensure_space(height)
            font = "F2" if bold else "F1"
            self._ops.append(
                f"BT /{font} {size} Tf 1 0 0 1 {MARGIN_LEFT:.2f} {self._y:.2f} Tm "
                f"({_escape(line)}) Tj ET"
            )
            self._y -= height

    def add_mono(self, text: str, *, size: int = 8, gap: int = 2) -> None:
        """Texte a chasse fixe, espaces conserves, coupe a la largeur utile."""
        chars = max(20, int(self._text_width / (size * 0.6)))
        text = _latin(text).rstrip()
        chunks = [text[index:index + chars] for index in range(0, len(text), chars)] or [""]
        for chunk in chunks:
            height = size + gap
            self._ensure_space(height)
            self._ops.append(
                f"BT /F3 {size} Tf 1 0 0 1 {MARGIN_LEFT:.2f} {self._y:.2f} Tm "
                f"({_escape(chunk)}) Tj ET"
            )
            self._y -= height

    def add_rule(self) -> None:
        self._ensure_space(12)
        self._ops.append(
            f"0.65 0.65 0.65 RG 0.7 w {MARGIN_LEFT:.2f} {self._y:.2f} m "
            f"{PAGE_WIDTH - MARGIN_RIGHT:.2f} {self._y:.2f} l S"
        )
        self._y -= 12

    def add_space(self, height: float = 10) -> None:
        self._ensure_space(height)
        self._y -= height

    def add_qr(self, data: str, *, size: float = 92) -> bool:
        matrix = qr_matrix(data)
        if not matrix:
            return False
        rows = len(matrix)
        cell = size / rows
        self._ensure_space(size + 12)
        top = self._y
        commands = ["0 0 0 rg"]
        for row_index, row in enumerate(matrix):
            for column_index, dark in enumerate(row):
                if not dark:
                    continue
                x = MARGIN_LEFT + column_index * cell
                y = top - (row_index + 1) * cell
                commands.append(f"{x:.3f} {y:.3f} {cell:.3f} {cell:.3f} re f")
        self._ops.append("\n".join(commands))
        self._y -= size + 12
        return True

    def render(self) -> bytes:
        pages = [ops for ops in self._pages if ops] or [[]]
        count = len(pages)
        font_id = 3 + 2 * count
        bold_id = font_id + 1
        mono_id = font_id + 2
        kids = " ".join(f"{3 + 2 * index} 0 R" for index in range(count))
        objects = [
            "<< /Type /Catalog /Pages 2 0 R >>",
            f"<< /Type /Pages /Kids [{kids}] /Count {count} >>",
        ]
        for index, ops in enumerate(pages):
            content = "\n".join(ops)
            payload = content.encode("latin-1")
            objects.append(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH:.0f} {PAGE_HEIGHT:.0f}] "
                f"/Resources << /Font << /F1 {font_id} 0 R /F2 {bold_id} 0 R /F3 {mono_id} 0 R >> >> "
                f"/Contents {4 + 2 * index} 0 R >>"
            )
            objects.append(
                f"<< /Length {len(payload)} >>\nstream\n{content}\nendstream"
            )
        objects.append(
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        )
        objects.append(
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
        )
        objects.append(
            "<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>"
        )
        return _assemble(objects)


def _assemble(objects: Sequence[str]) -> bytes:
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{index} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref_offset = len(output)
    output += f"xref\n0 {len(objects) + 1}\n".encode("latin-1")
    output += b"0000000000 65535 f \n"
    for offset in offsets:
        output += f"{offset:010d} 00000 n \n".encode("latin-1")
    output += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("latin-1")
    return bytes(output)


def build(title: str, lines: Sequence[str], *, qr_data: str | None = None) -> bytes:
    document = PDFDocument(title)
    document.add_title(title)
    for line in lines:
        if isinstance(line, Preformatted):
            document.add_mono(line)
        elif line == "-":
            document.add_rule()
        elif line == "":
            document.add_space(6)
        else:
            document.add_text(line)
    if qr_data:
        document.add_space(8)
        document.add_qr(qr_data)
    return document.render()
