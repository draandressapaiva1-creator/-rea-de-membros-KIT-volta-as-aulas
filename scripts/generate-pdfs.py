"""Build the Kit Primeiros Dias catalog and classroom editions from their source files."""

import json
import tempfile
from contextlib import contextmanager
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import fitz
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
MATERIALS = ROOT / "materials"
OUT = ROOT / "dist" / "pdfs"
OUT.mkdir(exist_ok=True)
ART = ROOT / "dist" / "arte"

WIDTH, HEIGHT = A4
MARGIN = 43
BODY = WIDTH - 2 * MARGIN
GREEN = colors.HexColor("#183f35")
GRAY = colors.HexColor("#475550")
ACCENT = colors.HexColor("#ac401f")
LINE = colors.HexColor("#798a81")
PALE = colors.HexColor("#f1f5eb")
WHITE = colors.white
CARD_COLORS = [colors.HexColor(value) for value in ("#ffe7a1", "#d9ebfd", "#e8dcfa", "#dcf2ca", "#fbe2d9")]
CARD_INK = [colors.HexColor(value) for value in ("#77500e", "#1b4a74", "#4e387b", "#2f5926", "#8f412c")]
VISUAL_BY_SYMBOL = dict(zip(
    ("draw", "book", "ball", "blocks", "dance", "music", "leaf", "pet", "puzzle", "paint", "fold", "run"),
    (f"i-{index}" for index in range(1, 13)), strict=True
))
VISUAL_BY_SYMBOL.update(speak="c-10", listen="c-1", ask="c-6", pair="c-10", share="c-3",
                        turn="c-2", repair="c-8", clean="c-5", help="c-6", stop="c-7", show="c-9", pass_="c-11")


def load(name):
    return json.loads((MATERIALS / (name + ".json")).read_text())


ROUTES = load("roteiros")
SUPPORT = load("apoios")
BONUS = load("bonus")
RESOURCE_TITLES = {row[0]: row[1] for row in SUPPORT + BONUS}


class Page:
    def __init__(self, canvas):
        self.canvas = canvas
        self.number = 0

    def text(self, text, x, top, width=BODY, size=12, font="Helvetica",
             color=GREEN, align=None):
        options = {} if align is None else {"alignment": align}
        style = ParagraphStyle("text", fontName=font, fontSize=size, leading=size * 1.27,
                               textColor=color, **options)
        para = Paragraph(escape(text).replace("\n", "<br/>"), style)
        _, height = para.wrap(width, HEIGHT)
        if top + height > HEIGHT - 30:
            raise ValueError(f"Texto fora da área útil: {text[:80]}")
        para.drawOn(self.canvas, x, HEIGHT - top - height)
        return top + height

    def line(self, x, top, right, color=LINE):
        self.canvas.setStrokeColor(color)
        self.canvas.setLineWidth(.55)
        self.canvas.line(x, HEIGHT - top, right, HEIGHT - top)

    def box(self, x, top, w, h, *, fill=None, dashed=False):
        if top + h > HEIGHT - 39:
            raise ValueError(f"Quadro fora da área útil: {top + h:.1f}")
        c = self.canvas
        c.saveState()
        c.setLineWidth(.8)
        c.setStrokeColor(LINE)
        if fill:
            c.setFillColor(fill)
        if dashed:
            c.setDash(3, 3)
        c.roundRect(x, HEIGHT - top - h, w, h, 7, stroke=1, fill=bool(fill))
        c.restoreState()

    def header(self, label, title, summary):
        self.number += 1
        self.line(MARGIN, 40, WIDTH - MARGIN, GREEN)
        self.text("KIT PRIMEIROS DIAS   •   VOLTA ÀS AULAS 2027", MARGIN, 47, size=9, font="Helvetica-Bold")
        self.text(label, MARGIN, 65, size=9, font="Helvetica-Bold", color=ACCENT)
        y = self.text(title, MARGIN, 82, size=28, font="Times-Bold")
        y = self.text(summary, MARGIN, y + 6, size=11, color=GRAY)
        return y + 17

    def section(self, label, text, top, size=11):
        y = self.text(label, MARGIN, top, size=12, font="Helvetica-Bold")
        return self.text(text, MARGIN, y + 4, size=size, color=GRAY) + 12

    def form_box(self, label, hint, x, top, w, h, *, lines=0):
        self.box(x, top, w, h)
        y = self.text(label, x + 11, top + 11, w - 22, 13, "Helvetica-Bold")
        if hint:
            self.text(hint, x + 11, y + 3, w - 22, 10, color=GRAY)
        for i in range(lines):
            self.line(x + 11, top + h - 12 - i * 22, x + w - 11)

    def grid(self, entries, top, cols, cell_height, *, dashed=True):
        gap = 10
        width = (BODY - (cols - 1) * gap) / cols
        for index, (symbol, label, description) in enumerate(entries):
            x = MARGIN + (index % cols) * (width + gap)
            y = top + (index // cols) * (cell_height + gap)
            if y + cell_height > HEIGHT - 47:
                raise ValueError(f"Cartão excede página: {label}")
            self.box(x, y, width, cell_height, dashed=dashed)
            text_y = y + 14
            if symbol:
                art = VISUAL_BY_SYMBOL.get("pass_" if symbol == "pass" else symbol)
                if art:
                    self.box(x + 12, y + 8, width - 24, 75, fill=CARD_COLORS[index % 5])
                    self.box(x + 17, y + 12, width - 34, 66, fill=WHITE)
                    art_image(self.canvas, art, x + 22, y + 14, width - 44, 62, symbol)
                    text_y = y + 92
                else:
                    draw_symbol(self.canvas, symbol, x + width / 2, HEIGHT - y - 36, 21)
                    text_y = y + 65
            end = self.text(label, x + 8, text_y, width - 16, 12, "Helvetica-Bold", align=TA_CENTER)
            if description:
                end = self.text(description, x + 10, end + 3, width - 20, 10, color=GRAY, align=TA_CENTER)
            if end > y + cell_height - 4:
                raise ValueError(f"Texto excede cartão: {label}")

    def finish(self, audience="Professor"):
        self.line(MARGIN, HEIGHT - 33, WIDTH - MARGIN)
        self.canvas.setFillColor(GRAY)
        self.canvas.setFont("Helvetica", 8)
        self.canvas.drawString(MARGIN, 18, f"{audience}   •   Kit Primeiros Dias")
        self.canvas.drawRightString(WIDTH - MARGIN, 18, str(self.number))
        self.canvas.showPage()


@lru_cache(maxsize=None)
def printable_image(asset):
    buffer = BytesIO()
    with Image.open(asset) as source:
        source.convert("RGB").save(buffer, format="JPEG", quality=91, subsampling=0)
    buffer.seek(0)
    return ImageReader(buffer)


def art_image(canvas, identifier, x, top, width, height, fallback):
    asset = ART / (identifier + ".webp")
    if asset.is_file():
        canvas.drawImage(printable_image(asset), x, HEIGHT - top - height, width, height,
                         preserveAspectRatio=True, anchor="c", mask="auto")
    else:
        draw_symbol(canvas, fallback, x + width / 2, HEIGHT - top - height / 2, min(height, width) * .31)


def illustrated_card(page, x, top, width, height, identifier, fallback, label, color, *, dashed=True, group=""):
    page.box(x, top, width, height, dashed=dashed, fill=CARD_COLORS[color])
    inner_h = height - 34
    page.box(x + 5, top + 5, width - 10, inner_h, fill=WHITE)
    offset = 10 if group else 0
    if group:
        page.text(group.upper(), x + 9, top + 7, width - 18, 7, "Helvetica-Bold", CARD_INK[color])
    art_image(page.canvas, identifier, x + 10, top + 8 + offset, width - 20, inner_h - 6 - offset, fallback)
    page.text(label, x + 6, top + height - 24, width - 12, 10.2, "Helvetica-Bold",
              CARD_INK[color], TA_CENTER)


def illustrated_grid(page, entries, top, columns, height, *, dashed=True):
    gap = 10
    width = (BODY - (columns - 1) * gap) / columns
    for index, (identifier, fallback, label) in enumerate(entries):
        illustrated_card(page, MARGIN + index % columns * (width + gap),
                         top + index // columns * (height + gap), width, height,
                         identifier, fallback, label, index % len(CARD_COLORS), dashed=dashed)


def draw_symbol(c, key, x, y, size=20):
    c.saveState()
    c.translate(x, y)
    c.scale(size / 24, size / 24)
    c.setStrokeColor(GREEN)
    c.setFillColor(GREEN)
    c.setLineWidth(1.9)
    c.setLineCap(1)
    c.setLineJoin(1)

    def lines(points, close=False):
        path = c.beginPath()
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)
        if close:
            path.close()
        c.drawPath(path)

    if key == "book":
        c.roundRect(-22, -13, 22, 28, 4)
        c.roundRect(0, -13, 22, 28, 4)
        for a in (-17, 5):
            c.line(a, 2, a + 12, 2)
            c.line(a, 8, a + 12, 8)
    elif key == "draw":
        lines([(-19, -17), (-15, -4), (13, 19), (21, 9), (-6, -13)], True)
        c.line(-15, -4, -6, -13)
        c.line(7, 14, 15, 4)
    elif key == "blocks":
        for a, b in ((-19, -18), (2, -18), (-8, 2)):
            c.roundRect(a, b, 17, 17, 3)
    elif key == "music":
        c.ellipse(-20, -18, -6, -7, fill=1)
        c.ellipse(5, -12, 19, -1, fill=1)
        lines([(-6, -10), (-6, 17), (19, 21), (19, -6)])
        c.line(-6, 11, 19, 15)
    elif key == "ball":
        c.circle(0, 0, 20)
        c.arc(-17, -20, 12, 20, 90, 180)
        c.arc(-20, -10, 20, 16, 0, 180)
        c.arc(-9, -20, 21, 20, -90, 180)
    elif key == "leaf":
        lines([(-15, -14), (-10, 5), (5, 16), (22, 21), (18, 4), (12, -9), (0, -15), (-15, -14)], True)
        c.line(-19, -20, 13, 12)
        c.line(-7, -8, -7, 3)
        c.line(1, 0, 11, 0)
    elif key == "dance":
        c.circle(-1, 15, 5)
        lines([(-18, 11), (-6, 2), (5, 2), (19, 12)])
        lines([(-1, 9), (-1, -5), (-12, -17)])
        lines([(-1, -5), (9, -12), (16, -10)])
    elif key == "pet":
        for a, b in ((-15, 3), (-6, 12), (6, 12), (15, 3)):
            c.ellipse(a - 4, b - 4, a + 4, b + 4)
        c.roundRect(-13, -17, 26, 17, 7)
    elif key == "puzzle":
        lines([(-18, -17), (-18, 14), (-5, 14), (-5, 20), (4, 20), (4, 14), (17, 14),
               (17, 3), (22, 3), (22, -5), (17, -5), (17, -17)], True)
    elif key == "paint":
        c.ellipse(-21, -16, 19, 20)
        for a, b in ((-12, 5), (-2, 12), (8, 8), (10, -4)):
            c.circle(a, b, 2.5, fill=1)
        c.line(-3, -17, 22, 10)
        c.line(4, -13, 25, 5)
    elif key == "fold":
        lines([(-20, 15), (20, 15), (20, -15), (-20, -15)], True)
        lines([(-20, -15), (5, 6), (20, 15)])
        lines([(5, 6), (11, -6), (20, -15)])
    elif key == "run":
        c.circle(8, 16, 5)
        lines([(-16, 4), (-5, 10), (5, 1), (18, 4)])
        lines([(2, 6), (-4, -4), (11, -8), (17, -15)])
        lines([(-4, -4), (-11, -14), (-19, -14)])
    elif key in ("speak", "ask", "listen"):
        c.roundRect(-21, -9, 42, 28, 7)
        lines([(-8, -9), (-12, -17), (0, -9)])
        if key == "ask":
            c.setFont("Helvetica-Bold", 20)
            c.drawCentredString(0, -2, "?")
        else:
            for k in (-9, 0, 9):
                c.circle(k, 5, 1.5, fill=1)
    elif key in ("pair", "share"):
        for offset in (-11, 11):
            c.circle(offset, 10, 6)
            c.roundRect(offset - 9, -17, 18, 15, 6)
    elif key in ("stop", "pass"):
        c.circle(0, 0, 19)
        c.line(-8, 0, 8, 0)
        if key == "pass":
            lines([(3, 5), (9, 0), (3, -5)])
    elif key in ("check", "repair"):
        c.circle(0, 0, 19)
        lines([(-9, -1), (-3, -8), (11, 9)])
    elif key in ("move", "return", "turn"):
        lines([(-21, 7), (17, 7), (11, 14)])
        lines([(20, -7), (-18, -7), (-12, -14)])
    elif key in ("box", "clean"):
        lines([(-21, 10), (21, 10), (16, -16), (-16, -16)], True)
        lines([(-12, 10), (-8, 17), (8, 17), (12, 10)])
        c.line(-6, 0, 6, 0)
        c.line(-6, -5, 6, -5)
    elif key == "help":
        c.circle(0, 0, 19)
        c.line(0, -10, 0, 10)
        c.line(-10, 0, 10, 0)
    elif key == "clock":
        c.circle(0, 0, 19)
        lines([(0, 11), (0, 0), (8, -6)])
    elif key == "door":
        lines([(-18, -18), (-18, 19), (13, 19), (13, -18)])
        lines([(-18, 19), (5, 13), (5, -18), (-18, -18)])
        c.circle(-1, -1, 1.4)
    else:
        c.roundRect(-18, -15, 36, 30, 5)
        c.circle(0, 0, 3)
    c.restoreState()


@contextmanager
def document(identifier, title, *, folder=OUT):
    path = folder / (identifier + ".pdf")
    canvas = Canvas(str(path), pagesize=A4, invariant=True, pageCompression=1)
    canvas.setTitle(title + " | Kit Primeiros Dias")
    canvas.setAuthor("Kit Primeiros Dias")
    page = Page(canvas)
    yield page
    canvas.save()


def make_route(item, number):
    with document(item["id"], item["title"]) as page:
        y = page.header(f"GUIA DO PROFESSOR  /  DIA {number:02}",
                        item["title"], f'{item["category"]}  •  1º e 2º ano  •  {item["time"]} min')
        for label, value in (
            ("Objetivo", item["objective"]), ("Organização", item["requirements"]),
            ("Materiais", item["materials"]), ("Antes da aula", item["preparation"]),
        ):
            y = page.section(label, value, y)
        y = page.section("Demonstração em 1 minuto", item["demonstration"], y, size=10.5)
        page.line(MARGIN, y + 1, WIDTH - MARGIN, GREEN)
        y = page.text("Passo a passo", MARGIN, y + 9, size=15, font="Times-Bold") + 8
        for time, title, instruction in item["steps"]:
            page.text(time, MARGIN, y, 43, 9, "Helvetica-Bold", ACCENT)
            y = page.text(title, MARGIN + 51, y, BODY - 51, 11, "Helvetica-Bold")
            y = page.text(instruction, MARGIN + 51, y + 2, BODY - 51, 10.5, color=GRAY) + 8
        page.finish()
        y = page.header(f"GUIA DO PROFESSOR  /  DIA {number:02}",
                        "Adapte, observe e retome", item["title"])
        for label, key in (
            ("Falas que convidam", "prompts"), ("Para o 1º ano", "year1"), ("Para o 2º ano", "year2"),
            ("Outras maneiras de participar", "participation"), ("O que observar", "observation"),
            ("Encerramento", "closing"), ("Decisão para o próximo encontro", "next"),
        ):
            y = page.section(label, item[key], y)
        page.form_box("Meu registro", "Uma evidência e um apoio para manter ou ajustar.",
                      MARGIN, y + 3, BODY, 108, lines=2)
        page.finish()


def merge(identifier, title, identifiers):
    writer = PdfWriter()
    for pdf in identifiers:
        source = pdf if isinstance(pdf, Path) else OUT / (pdf + ".pdf")
        reader = PdfReader(source)
        label = reader.metadata.title.split(" | ")[0] if reader.metadata and reader.metadata.title else source.stem
        writer.append(reader, outline_item=label, import_outline=False)
    writer.add_metadata({"/Title": title + " | Kit Primeiros Dias", "/Author": "Kit Primeiros Dias"})
    with (OUT / (identifier + ".pdf")).open("wb") as file:
        writer.write(file)

INTERESTS = [
    ("draw", "Desenhar"), ("book", "Ouvir histórias"), ("ball", "Jogar bola"), ("blocks", "Construir"),
    ("dance", "Dançar"), ("music", "Cantar"), ("leaf", "Cuidar de plantas"), ("pet", "Brincar com animais"),
    ("puzzle", "Montar quebra-cabeça"), ("paint", "Pintar"), ("fold", "Dobrar papel"), ("run", "Brincar de correr"),
]
PARTICIPATION = [
    ("speak", "Falar", "Conto com minhas palavras."), ("show", "Mostrar", "Aponto uma figura ou mostro meu desenho."),
    ("pair", "Em dupla", "Posso conversar primeiro com alguém."), ("pass", "Passar a vez", "Posso participar mais tarde."),
]
AGREEMENTS = [
    ("listen", "Escutar a vez do colega", "Espero a pessoa terminar."), ("turn", "Revezar o material", "Uma pessoa usa de cada vez."),
    ("share", "Dividir os materiais", "Deixo uma parte para o colega."), ("return", "Devolver ao lugar", "Guardo o que usei na caixa certa."),
    ("clean", "Cuidar da mesa", "Recolho papéis e materiais ao terminar."), ("help", "Pedir ajuda", "Aviso alguém quando preciso de apoio."),
    ("stop", "Pedir uma pausa", "Posso parar um pouco e voltar."), ("repair", "Ajudar a reparar", "Ajudo a arrumar o que aconteceu."),
]


def sequence(page):
    y = page.header("PLANEJAMENTO DO PROFESSOR", "Dez dias para conhecer a turma",
                    "Uma sequência de referência para 1º e 2º ano. Ajuste a ordem e repita a proposta que a turma precisar.")
    focuses = [
        "Aprender nomes e combinar formas de participar.", "Escutar uma preferência e identificar algo em comum.",
        "Confirmar a resposta ouvida.", "Dar instruções e pedir esclarecimento.",
        "Relacionar as imagens e decidir o encaixe em dupla.", "Ensaiar ações de cuidado, partilha e escuta.",
        "Praticar uma solução para um conflito fictício.", "Registrar evidências e apoios de participação.",
        "Usar e devolver materiais com autonomia.", "Escolher uma ação para a próxima semana.",
    ]
    for number, (route, focus) in enumerate(zip(ROUTES, focuses), 1):
        page.box(MARGIN, y, BODY, 51, fill=PALE if number % 2 else WHITE)
        page.text(f"{number:02}", MARGIN + 10, y + 10, 32, 13, "Helvetica-Bold", ACCENT)
        end = page.text(route["title"], MARGIN + 52, y + 7, BODY - 121, 11, "Helvetica-Bold")
        page.text(f'{route["time"]} min', WIDTH - MARGIN - 64, y + 9, 58, 9)
        page.text(focus, MARGIN + 52, end + 4, BODY - 63, 10, color=GRAY)
        y += 55
    page.finish()

    y = page.header("PLANEJAMENTO DO PROFESSOR", "Ajuste à realidade da turma",
                    "Abra o roteiro de cada dia e imprima somente o apoio que a proposta pede.")
    for label, content in (
        ("Se a turma fala pouco na roda",
         "Comece com os dias 1 e 2. Use quatro figuras de interesse, dê tempo para apontar e ofereça conversa em dupla. Retome a roda depois de ouvir algumas duplas."),
        ("Se a turma precisa combinar o uso dos materiais",
         "Depois do acolhimento, antecipe os dias 6 e 9. Ensaie pegar e devolver um objeto. Volte aos desafios em grupo com essa rotina já disponível."),
        ("Se você tem apenas 15 minutos",
         "Modele em 3 minutos, faça uma rodada de 8 minutos e reserve 4 minutos para retomar uma evidência. Continue na aula seguinte."),
        ("O que preparar antes de imprimir",
         "Conte as duplas e trios. Use uma matriz de cartões por grupo e fichas por dupla. Separe cartazes para impressão única. Reserve mais fichas para o dia 8."),
        ("Como usar a observação",
         "Observe poucos estudantes por rodada. Anote a ação, a situação e o apoio que ajudou. Se não houve oportunidade, marque ‘não observado’ e planeje outra situação."),
    ):
        y = page.section(label, content, y)
    page.form_box("Minha sequência adaptada", "O que vou antecipar, repetir e preparar.",
                  MARGIN, y + 4, BODY, 142, lines=4)
    page.finish()


def badges(page):
    y = page.header("FOLHA PARA A TURMA  /  DIA 01", "Meu crachá",
                    "Escreva o nome como a criança prefere ser chamada. Ela pode escolher o que desenhar. Recorte no contorno pontilhado.")
    w = (BODY - 11) / 2
    for i in range(8):
        x = MARGIN + i % 2 * (w + 11)
        top = y + i // 2 * 139
        page.box(x, top, w, 127, dashed=True)
        page.text("MEU NOME É", x + 13, top + 11, w - 24, 10, "Helvetica-Bold")
        page.line(x + 13, top + 65, x + w - 13)
        page.text("Quero desenhar aqui", x + 13, top + 79, w - 24, 10, color=GRAY)
    page.finish("Imprima uma folha a cada oito crianças")
    y = page.header("CARTÕES DE RODA  /  DIA 01", "Como quero participar?",
                    "Recorte. Mostre os quatro cartões e leia as opções em voz alta antes das apresentações.")
    page.grid(PARTICIPATION, y, 2, 172)
    page.finish("Imprima um conjunto por roda")


def interests(page):
    y = page.header("CARTÕES DE ESCOLHA  /  DIA 02", "O que você gosta de fazer?",
                    "Imprima dois conjuntos por dupla. Recorte por fora de cada cartão. Mostre as ilustrações e leia as palavras em voz alta.")
    illustrated_grid(page, [(f"i-{i+1}", symbol, name) for i, (symbol, name) in enumerate(INTERESTS)], y, 3, 130)
    page.finish("Dois conjuntos de cartão por dupla")

    y = page.header("TABULEIRO DE ENCAIXE  /  DIA 02", "Mapa de interesses",
                    "Uma criança escolhe na primeira coluna, a outra escolhe na segunda. Comparem as cartas e usem a terceira para uma descoberta em dupla.")
    page.text("Nome: _______________________    Nome do colega: _______________________", MARGIN, y, size=12)
    y += 33
    w = (BODY - 16) / 3
    for column, (label, hint) in enumerate([
        ("EU GOSTO", "Eu mostro as minhas escolhas."),
        ("MEU COLEGA GOSTA", "Confirmo o que o colega escolheu."),
        ("NÓS DOIS", "Uma afinidade ou ideia para experimentar."),
    ]):
        left = MARGIN + column * (w + 8)
        page.box(left, y, w, 57, fill=CARD_COLORS[column])
        page.text(label, left + 4, y + 8, w - 8, 11.5, "Helvetica-Bold", CARD_INK[column], TA_CENTER)
        page.text(hint, left + 6, y + 30, w - 12, 8.5, color=GRAY, align=TA_CENTER)
        for row in range(2):
            top = y + 68 + row * 151
            page.box(left, top, w, 141, dashed=True)
            draw_symbol(page.canvas, "pair" if column == 2 else "check", left + w / 2, HEIGHT - top - 58, 17)
            page.text("COLOQUE A FIGURA AQUI", left + 7, top + 89, w - 14, 8.5, "Helvetica-Bold",
                      GRAY, TA_CENTER)
    page.form_box("Descoberta da dupla", "Desenhem, ditem ou escrevam uma coisa de que os dois gostam ou que querem experimentar.",
                  MARGIN, y + 381, BODY, 157, lines=2)
    page.finish("Um tabuleiro por dupla")

    y = page.header("REGISTRO COLETIVO  /  DIA 02", "Interesses da nossa turma",
                    "A turma pode votar, desenhar ou escrever. O professor registra as escolhas para ajudar a planejar a próxima proposta.")
    labels = [("Figura ou atividade", .43), ("Marcas do grupo", .42), ("Total", .15)]
    table(page, y, labels, 6, 53)
    width = (BODY - 20) / 3
    for index in range(3):
        left = MARGIN + index * (width + 10)
        page.box(left, y + 364, width, 95, dashed=True)
        page.text("OUTRO INTERESSE", left + 8, y + 373, width - 16, 9, "Helvetica-Bold", align=TA_CENTER)
    page.form_box("Uma ideia para outra aula", "O que a turma gostaria de experimentar?", MARGIN, y + 470, BODY, 105)
    page.finish("Uma folha para a turma")


def table(page, top, columns, rows, row_height):
    left = MARGIN
    for index, (label, share) in enumerate(columns):
        width = BODY * share
        page.box(left, top, width, 32, fill=CARD_COLORS[index % len(CARD_COLORS)])
        page.text(label, left + 8, top + 7, width - 16, 9, "Helvetica-Bold", CARD_INK[index % len(CARD_INK)])
        for index in range(rows):
            page.box(left, top + 32 + index * row_height, width, row_height)
        left += width


def interview(page):
    y = page.header("CARTÕES DE DUPLA  /  DIA 03", "Perguntar, ouvir e responder",
                    "Recorte. Cada dupla usa os dois papéis e escolhe uma pergunta por rodada.")
    page.grid([
        ("ask", "Eu pergunto", "Escolho um cartão e espero a resposta."),
        ("speak", "Eu respondo", "Posso contar, apontar, mostrar ou desenhar."),
        ("ball", "Brincadeira", "Qual brincadeira você gostaria de ensinar?"),
        ("book", "História", "Que história você gosta de ouvir?"),
        ("draw", "Desenho", "O que você desenharia agora?"),
        ("blocks", "Construção", "O que você gostaria de montar com um colega?"),
    ], y, 2, 164)
    page.finish("Imprima um conjunto por dupla")
    y = page.header("FOLHA PARA A DUPLA  /  DIA 03", "Uma descoberta da entrevista",
                    "Desenhem, escrevam ou ditem as respostas. Cada pessoa escolhe se quer mostrar o registro à turma.")
    for index in range(2):
        top = y + index * 248
        page.form_box(f"Rodada {index + 1}   /   Quem respondeu: __________________",
                      "Pergunta que escolhemos: ___________________________________________", MARGIN, top, BODY, 228)
        page.text("Eu entendi que…", MARGIN + 11, top + 65, size=11)
        page.line(MARGIN + 11, top + 209, WIDTH - MARGIN - 11)
    page.finish("Imprima uma folha por dupla")


SHAPE_MODELS = [
    [("circle", -.52, 0), ("square", .52, 0)],
    [("triangle", 0, .56), ("circle", 0, -.56)],
    [("square", -.50, .40), ("triangle", .50, -.40)],
    [("circle", -.57, .43), ("triangle", .57, .43), ("square", 0, -.53)],
    [("triangle", 0, .55), ("square", -.56, -.45), ("circle", .56, -.45)],
    [("square", -.57, 0), ("circle", 0, 0), ("triangle", .57, 0)],
]


def guided_drawing(page):
    y = page.header("CARTÕES DE MODELO  /  DIA 04", "Desenho guiado em dupla",
                    "Recorte os modelos. Mostre as formas antes do jogo. Comece pelos modelos A, B e C, com duas formas.")
    w = (BODY - 10) / 2
    c = page.canvas
    sizes = 17
    for index, model in enumerate(SHAPE_MODELS):
        x = MARGIN + index % 2 * (w + 10)
        top = y + index // 2 * 191
        page.box(x, top, w, 179, dashed=True)
        page.text(f'MODELO {chr(65 + index)}  /  {len(model)} FORMAS', x + 11, top + 11, w - 22, 10, "Helvetica-Bold")
        c.setStrokeColor(GREEN)
        c.setLineWidth(2)
        for shape, dx, dy in model:
            sx = x + w / 2 + dx * 89
            sy = HEIGHT - top - 105 + dy * 75
            if shape == "circle":
                c.circle(sx, sy, sizes)
            elif shape == "square":
                c.rect(sx - sizes, sy - sizes, sizes * 2, sizes * 2)
            else:
                path = c.beginPath()
                path.moveTo(sx, sy + sizes)
                path.lineTo(sx - sizes, sy - sizes)
                path.lineTo(sx + sizes, sy - sizes)
                path.close()
                c.drawPath(path)
    page.finish("Imprima um conjunto por dupla")
    y = page.header("FOLHA DE DESENHO  /  DIA 04", "O desenho que eu entendi",
                    "Escute, pergunte e desenhe. Na segunda rodada, troquem os papéis.")
    for index in range(2):
        page.form_box(f"Rodada {index + 1}   /   Quem desenhou: __________________",
                      "Modelo: ______   Uma dica que ajudou: _____________________________", MARGIN, y + index * 278, BODY, 263)
    page.finish("Imprima uma folha por dupla")

    y = page.header("PEÇAS PARA RECORTAR  /  DIA 04", "Formas grandes para montar",
                    "Recorte os cartões ou as formas. Use para montar um modelo sem desenhar, e guarde para as estações do dia 8.")
    gap = 10
    w = (BODY - 2 * gap) / 3
    for index in range(9):
        x = MARGIN + index % 3 * (w + gap)
        top = y + index // 3 * 184
        page.box(x, top, w, 174, dashed=True)
        c = page.canvas
        c.setStrokeColor(GREEN)
        c.setLineWidth(2.4)
        sx = x + w / 2
        sy = HEIGHT - top - 74
        shape = index % 3
        if shape == 0:
            c.circle(sx, sy, 38)
        elif shape == 1:
            c.rect(sx - 36, sy - 36, 72, 72)
        else:
            path = c.beginPath()
            path.moveTo(sx, sy + 39)
            path.lineTo(sx - 43, sy - 33)
            path.lineTo(sx + 43, sy - 33)
            path.close()
            c.drawPath(path)
        page.text(("Círculo", "Quadrado", "Triângulo")[shape],
                  x + 8, top + 134, w - 16, 12, "Helvetica-Bold", align=TA_CENTER)
    page.finish("Imprima uma folha de formas por dupla ou estação")


GARDEN = [
    ("g-1", "return", "Regador", "g-2", "leaf", "Gotas", "O regador leva água às plantas."),
    ("g-3", "leaf", "Flor", "g-4", "pet", "Abelha", "A abelha visita a flor."),
    ("g-5", "box", "Carrinho", "g-6", "leaf", "Terra", "O carrinho transporta terra."),
    ("g-7", "pet", "Lagarta", "g-8", "leaf", "Folha mordida", "Algumas lagartas se alimentam de folhas."),
    ("g-9", "fold", "Sementes", "g-10", "leaf", "Muda", "Com condições adequadas, uma semente pode virar uma muda."),
    ("g-11", "door", "Casinha", "g-12", "pet", "Pássaro", "A casinha pode servir de abrigo ao pássaro."),
]


def garden(page):
    y = page.header("PEÇAS PARA RECORTAR  /  DIA 05", "Jardim em pares",
                    "Recorte as peças. Mostre e nomeie o que aparece em cada desenho. Deixe as pistas amarelas e as respostas verdes em montinhos diferentes.")
    width = 104
    gap = (BODY - width * 4) / 3
    cards = [(row[:3], "Pista", 0) for row in GARDEN] + [
        (GARDEN[index][3:6], "Resposta", 3) for index in (3, 0, 5, 2, 1, 4)
    ]
    for index, ((identifier, fallback, label), group, color) in enumerate(cards):
        left = MARGIN + (index % 4) * (width + gap)
        top = y + (index // 4) * 128
        illustrated_card(page, left, top, width, 104, identifier, fallback, label, color, group=group)
    y += 410
    page.section("Antes de jogar", "Separe os seis cartões amarelos dos seis verdes. Coloque uma pista amarela e uma resposta verde em cada moldura do tabuleiro. Troque de vez após cada associação.",
                 y)
    page.finish("Um conjunto de 12 peças por dupla")

    y = page.header("TABULEIRO COOPERATIVO  /  DIA 05", "Junte as figuras do jardim",
                    "Coloquem uma pista e uma resposta lado a lado. Cada criança aponta uma pista sobre por que as duas combinam.")
    w = (BODY - 18) / 2
    for pair in range(6):
        left = MARGIN + pair % 2 * (w + 18)
        top = y + (pair // 2) * 197
        page.box(left, top, w, 184, fill=PALE)
        page.text(f"PAR {pair + 1}", left + 8, top + 9, w - 16, 10, "Helvetica-Bold", align=TA_CENTER)
        slot_width = (w - 24) / 2
        for index, label in enumerate(("PISTA", "RESPOSTA")):
            slot = left + 8 + index * (slot_width + 8)
            page.box(slot, top + 35, slot_width, 110, fill=WHITE, dashed=True)
            page.text(label, slot + 3, top + 154, slot_width - 6, 9, "Helvetica-Bold", GRAY, TA_CENTER)
    page.finish("Um tabuleiro por dupla ou trio")

    y = page.header("CONFERÊNCIA DO PROFESSOR  /  DIA 05", "Conversem sobre as ligações",
                    "Mostre depois de jogar. Aceite outras ligações sustentadas por uma explicação ou um gesto.")
    for index, row in enumerate(GARDEN):
        y = page.section(f"{index + 1:02}   {row[2]} e {row[5]}", row[-1], y)
    page.form_box("Outra ligação que descobrimos", "O que a dupla indicou para explicar a relação?",
                  MARGIN, y + 5, BODY, 112, lines=2)
    page.finish("Uma folha de conferência para o professor")


def agreements(page):
    y = page.header("CENAS PARA CONVERSAR  /  DIA 06", "O que podemos fazer juntos?",
                    "Recorte. Mostre as cenas sem ler as palavras primeiro. Convide as crianças a indicar o gesto que dá a pista.")
    illustrated_grid(page, [(f"c-{i+1}", x[0], x[1]) for i, x in enumerate(AGREEMENTS[:4])], y, 2, 260)
    page.finish("Cenas 01 a 04")
    y = page.header("CENAS PARA CONVERSAR  /  DIA 06", "Uma ação para cada situação",
                    "Façam a cena virar um gesto, desenho ou representação com objetos. Depois, escolham as imagens para o cartaz.")
    illustrated_grid(page, [(f"c-{i+5}", x[0], x[1]) for i, x in enumerate(AGREEMENTS[4:])], y, 2, 260)
    page.finish("Cenas 05 a 08")

    y = page.header("MINICENAS PARA RECORTAR  /  DIA 06", "Escolham nossos combinados",
                    "Recorte as versões menores. Escolha com a turma uma para cada situação e cole na página do cartaz.")
    illustrated_grid(page, [(f"c-{i+1}", x[0], x[1]) for i, x in enumerate(AGREEMENTS)], y, 3, 137)
    page.finish("Minicenas para colar no cartaz")

    y = page.header("CARTAZ PARA A SALA  /  DIA 06", "Nossa turma combina",
                    "Cole uma minicena em cada espaço e escreva a frase combinada pela turma.")
    for index, label in enumerate(("Para escutar", "Para cuidar da sala", "Para dividir materiais")):
        top = y + index * 184
        page.box(MARGIN, top, BODY, 169, fill=CARD_COLORS[index])
        page.text(label, MARGIN + 13, top + 13, 225, 15, "Helvetica-Bold", CARD_INK[index])
        page.text("Quando ___________________,", MARGIN + 13, top + 54, 264, 12)
        page.text("a gente pode ______________________.", MARGIN + 13, top + 97, 264, 12)
        page.box(WIDTH - MARGIN - 187, top + 9, 176, 150, fill=WHITE, dashed=True)
        page.text("COLE A IMAGEM", WIDTH - MARGIN - 180, top + 77, 162, 10, "Helvetica-Bold", GRAY, TA_CENTER)
    page.text("Vamos rever em ____ / ____ / ______.", MARGIN, y + 560, size=12)
    page.finish("Um cartaz para a sala")


def situations(page):
    y = page.header("CARTÕES DE SITUAÇÕES  /  DIA 07", "O que podemos fazer juntos?",
                    "Leia os casos fictícios em voz alta. Recorte um conjunto por grupo ou use em roda.")
    scenes = [
        ("draw", "O mesmo lápis", "Duas crianças querem usar o mesmo lápis agora."),
        ("listen", "Antes de terminar", "Uma pessoa começou a falar enquanto outra explicava sua ideia."),
        ("box", "Materiais no chão", "Uma caixa foi esbarrada e os papéis caíram."),
        ("share", "Uma pilha para dois", "Dois colegas precisam de folhas da mesma pilha."),
        ("door", "Quero entrar no jogo", "Uma criança chegou depois e quer participar da brincadeira."),
        ("stop", "Preciso de um minuto", "Uma criança ficou chateada e pediu um tempo antes de conversar."),
    ]
    page.grid(scenes, y, 2, 178)
    page.finish("Imprima um conjunto por grupo")
    y = page.header("CARTÕES DE RESPOSTAS  /  DIA 07", "Uma ação que dá para ensaiar",
                    "Escolham uma ou duas soluções e mostrem com um gesto ou uma frase. Mais de uma solução pode funcionar.")
    page.grid([
        ("turn", "Vamos revezar?", "Quem começa? Quando é a vez da outra pessoa?"),
        ("listen", "Pode terminar de falar", "Eu escuto primeiro. Depois conto minha ideia."),
        ("repair", "Posso ajudar a arrumar", "Vamos recolher o que caiu e devolver à caixa."),
        ("share", "Podemos dividir", "Separemos folhas para as duas pessoas."),
        ("help", "Quer ajuda para entrar?", "Podemos explicar a brincadeira ou mostrar um papel disponível."),
        ("stop", "Preciso de uma pausa", "Posso respirar e conversar depois, com ajuda se eu quiser."),
    ], y, 2, 178)
    page.finish("Imprima um conjunto por grupo")


def stations(page):
    y = page.header("PLACAS PARA A MESA  /  DIA 08", "Três estações de participação",
                    "Recorte as placas. Deixe uma por mesa. Leia a proposta antes de começar cada rodada.")
    page.grid([
        ("speak", "Falar ou mostrar", "Escolham uma figura. Cada pessoa mostra ou conta algo sobre ela."),
        ("blocks", "Montar em dupla", "Observem um modelo e posicionem as formas juntas."),
        ("box", "Organizar juntos", "Separem quatro folhas por tamanho. Cada pessoa pode mostrar onde pôr uma.")
    ], y, 1, 154)
    page.finish("Imprima uma folha para as três mesas")

    y = page.header("FICHA DO PROFESSOR  /  DIA 08", "Registro de observação do grupo",
                    "Registre uma ação que você viu ou ouviu. Use iniciais e guarde a ficha no local definido pela escola.")
    y = page.section("Exemplo preenchido",
                     "A.M. • Estação de montagem • Entregou o triângulo ao colega quando ele apontou • O modelo visível ajudou.", y)
    page.text("Turma: _____________________________   Data: ____ / ____ / ______", MARGIN, y, size=11)
    y += 29
    table(page, y, [("Iniciais", .13), ("Situação", .21), ("Ação que observei", .34), ("Apoio ou próximo passo", .32)], 6, 55)
    page.form_box("Minha decisão para a próxima aula", "Que apoio vou oferecer ou que situação vou observar de novo?",
                  MARGIN, y + 376, BODY, 105, lines=2)
    page.finish("Arquivo de acompanhamento do professor")

    y = page.header("FICHA DO PROFESSOR  /  DIA 08", "Acompanhamento individual",
                    "Anote em situações diferentes. ‘Não observado’ significa que ainda não houve uma oportunidade de ver a ação.")
    page.text("Iniciais: __________   Turma: __________   Período: ___________________", MARGIN, y, size=11)
    y += 33
    prompts = [
        ("Participação", "Como se expressou? Falou, mostrou, indicou, desenhou ou observou primeiro?"),
        ("Escuta", "Como reagiu quando alguém falou ou mostrou uma ideia?"),
        ("Cooperação", "Como compartilhou materiais, combinou papéis ou pediu apoio?"),
        ("Planejamento", "Qual apoio vale manter? Qual nova oportunidade será oferecida e quando?"),
    ]
    for index, (label, hint) in enumerate(prompts):
        page.form_box(label, hint, MARGIN, y + index * 132, BODY, 118, lines=3)
    page.finish("Arquivo de acompanhamento do professor")


def classroom_map(page):
    y = page.header("ETIQUETAS PARA A SALA  /  DIA 09", "Onde pegamos e devolvemos?",
                    "Escolham as etiquetas necessárias. Recorte e acrescente um desenho ou objeto de referência, se necessário.")
    page.grid([
        ("door", "Entrada", "Por aqui chegamos à sala."),
        ("box", "Materiais", "Aqui encontramos o que vamos usar."),
        ("return", "Devolução", "Aqui guardamos o que usamos."),
        ("book", "Livros", "Aqui escolhemos e devolvemos as histórias."),
        ("help", "Ajuda", "Aqui podemos pedir apoio."),
        ("stop", "Pausa", "Aqui podemos fazer uma pausa, com o combinado da turma."),
    ], y, 2, 174)
    page.finish("Imprima uma folha por turma")
    y = page.header("FOLHA PARA O GRUPO  /  DIA 09", "Nosso mapa da sala",
                    "Marquem a entrada, o lugar de pegar materiais e o lugar de devolver. Mostrem o percurso com setas.")
    page.form_box("Desenho ou colagem", "Deixe caminho suficiente para todos passarem.", MARGIN, y, BODY, 395)
    page.form_box("Legenda", "Quais símbolos usamos e o que eles querem dizer?", MARGIN, y + 410, BODY, 151, lines=3)
    page.finish("Imprima uma folha por grupo")


def assembly(page):
    y = page.header("TÍQUETES DA TURMA  /  DIA 10", "O que levamos destes dias?",
                    "Recorte. Cada criança desenha ou escreve uma ideia e pode deixar o tíquete sem nome.")
    w = (BODY - 10) / 2
    for index in range(4):
        x, top = MARGIN + index % 2 * (w + 10), y + index // 2 * 265
        page.box(x, top, w, 253, dashed=True)
        label = "Vamos manter" if index % 2 == 0 else "Vamos experimentar"
        draw_symbol(page.canvas, "check" if index % 2 == 0 else "help", x + w / 2, HEIGHT - top - 36, 19)
        page.text(label, x + 10, top + 62, w - 20, 13, "Helvetica-Bold", align=TA_CENTER)
        page.text("Desenhe ou escreva uma ideia.", x + 10, top + 83, w - 20, 10, align=TA_CENTER)
        page.line(x + 12, top + 224, x + w - 12)
    page.finish("Imprima uma folha para quatro tíquetes")
    y = page.header("ATA DA TURMA  /  DIA 10", "Nossa próxima decisão",
                    "Registre em roda uma ação possível, uma forma de lembrá-la e um dia para revisar.")
    for index, (label, hint) in enumerate([
        ("Vamos manter", "Uma ação que ajudou a turma agora."),
        ("Vamos experimentar", "Uma ação concreta para praticar na próxima semana."),
        ("Como vamos lembrar", "Uma figura, uma frase ou um gesto que vamos usar."),
        ("Como vamos saber se ajudou", "Que ação poderemos observar? Em que dia vamos revisar?"),
    ]):
        page.form_box(label, hint, MARGIN, y + index * 132, BODY, 118, lines=2)
    page.finish("Imprima uma ata para a turma")

BINGO_BOARDS = [
    [0, 4, 7, 2, 8, 10, 1, 6, 3], [6, 1, 8, 7, 3, 11, 5, 0, 9],
    [2, 9, 1, 6, 4, 0, 8, 11, 5], [3, 5, 2, 10, 0, 6, 4, 9, 7],
    [4, 10, 0, 1, 9, 7, 11, 5, 2], [7, 2, 5, 3, 11, 9, 6, 8, 0],
    [5, 8, 3, 11, 7, 4, 1, 10, 6], [10, 6, 4, 9, 2, 5, 8, 3, 11],
]


def bingo(page):
    y = page.header("BÔNUS 01  /  GUIA DO PROFESSOR", "Bingo da Turma",
                    "Para descobrir interesses em comum por meio de figuras, perguntas simples e conversa em dupla.")
    for label, content in (
        ("Prepare • 5 minutos",
         "Imprima uma cartela por dupla e um conjunto de cartões de sorteio. Repita as oito versões conforme a quantidade de pares. Use lápis ou tampinhas grandes para marcar."),
        ("Mostre como perguntar • 4 minutos",
         "Sorteie uma figura, mostre e nomeie. Demonstre a pergunta ‘Você gosta de desenhar?’. A resposta pode ser fala, gesto ou desenho. Mostre como trocar a vez."),
        ("Joguem e conversem • 12 minutos",
         "A cada cartão, as duplas perguntam se gostam daquela atividade. Marcam a figura quando pelo menos uma criança gosta dela. Convide quem quiser a contar um interesse em comum."),
        ("Fechem com uma descoberta • 4 minutos",
         "Uma linha, coluna ou diagonal com três marcas é um convite para contar ao parceiro algo que descobriram. Continue até todas as duplas terem participado ou até terminar o tempo."),
        ("Adapte",
         "No 1º ano, leia as figuras em voz alta e aponte junto com as crianças. No 2º ano, ofereça registrar uma afinidade. É válido passar uma pergunta ou marcar com a ajuda do colega."),
        ("Observe",
         "Alguém repetiu a escolha do colega, esperou a resposta ou descobriu um gosto diferente? Registre uma evidência para escolher pares nas próximas aulas."),
    ):
        y = page.section(label, content, y)
    page.form_box("O que descobrimos", "Uma descoberta da turma para retomar em outra proposta de acolhimento.",
                  MARGIN, y + 3, BODY, 101, lines=2)
    page.finish("Bingo da Turma")
    y = page.header("BÔNUS 01  /  SORTEIO", "Cartões de sorteio",
                    "Recorte as doze figuras e misture. Leia e mostre um cartão por rodada.")
    illustrated_grid(page, [(f"i-{i+1}", symbol, title) for i, (symbol, title) in enumerate(INTERESTS)], y, 3, 130)
    page.finish("Imprima um conjunto para conduzir o bingo")

    for offset in range(0, len(BINGO_BOARDS), 2):
        y = page.header("BÔNUS 01  /  CARTELAS", "Bingo da Turma",
                        "Conversem sobre a figura sorteada. Marquem se alguém da dupla gosta de fazer essa atividade.")
        for index, board in enumerate(BINGO_BOARDS[offset:offset + 2], offset + 1):
            start = y + (index - offset - 1) * 292
            page.box(MARGIN, start, BODY, 280, dashed=True)
            page.text(f"CARTELA {index:02}    Nomes: _________________________________________________",
                      MARGIN + 10, start + 9, BODY - 20, 10, "Helvetica-Bold")
            w = (BODY - 20) / 3
            for position, interest_index in enumerate(board):
                symbol, label = INTERESTS[interest_index]
                left = MARGIN + 10 + (position % 3) * w
                top = start + 34 + position // 3 * 79
                page.box(left, top, w, 79, fill=CARD_COLORS[(position + index) % 5])
                page.box(left + 4, top + 4, w - 8, 53, fill=WHITE)
                art_image(page.canvas, f"i-{interest_index+1}", left + 7, top + 6, w - 14, 47, symbol)
                page.text(label, left + 6, top + 58, w - 12, 9, "Helvetica-Bold", align=TA_CENTER)
        page.finish("Recorte uma cartela para cada dupla")


ICEBREAKERS = [
    ("ball", "Uma brincadeira", "Qual brincadeira você gostaria de ensinar a um colega?"),
    ("draw", "Seu desenho", "O que você desenharia se pudesse escolher qualquer tema?"),
    ("book", "Uma história", "Que tipo de história você gostaria de ouvir?"),
    ("music", "Uma canção", "De que música, ritmo ou cantiga você gosta?"),
    ("blocks", "Uma invenção", "O que você gostaria de montar com blocos ou papel?"),
    ("pet", "Um animal", "Que animal você gosta de observar ou desenhar?"),
    ("pair", "Convidar alguém", "Como você pode chamar um colega para brincar?"),
    ("listen", "Escutar com atenção", "Como você percebe que alguém escutou sua resposta?"),
    ("turn", "Usar juntos", "Como duas pessoas podem usar o mesmo material?"),
    ("help", "Pedir ajuda", "O que você pode dizer ou mostrar quando precisa de ajuda?"),
    ("share", "Dividir tarefas", "Que parte de uma atividade você gosta de fazer com alguém?"),
    ("stop", "Pausa", "Que gesto você pode usar para pedir um minuto?"),
    ("paint", "Experimentar", "Que atividade com cores você gostaria de experimentar?"),
    ("fold", "Fazer com papel", "O que você gostaria de dobrar ou montar com papel?"),
    ("door", "Nossa sala", "Que lugar da sala você gostaria de conhecer melhor?"),
    ("leaf", "Lá fora", "O que você gosta de observar no pátio ou na natureza?"),
    ("dance", "Um movimento", "Você quer mostrar, desenhar ou contar um movimento de que gosta?"),
    ("check", "Tentar novamente", "O que costuma ajudar quando uma atividade parece difícil?"),
]


def icebreakers(page):
    y = page.header("BÔNUS 02  /  GUIA DO PROFESSOR", "Cartões quebra-gelo",
                    "Dezoito perguntas com imagens para pequenas conversas em dupla. Escolha de dois a quatro cartões por encontro.")
    for label, content in (
        ("Como aplicar • 15 minutos",
         "Mostre uma imagem, leia a pergunta e modele uma resposta curta. Em dupla, uma criança escolhe um cartão e a outra responde. Depois troquem. Reserve alguns minutos para quem quiser contar uma descoberta."),
        ("Quando usar",
         "Use Gostos e brincadeiras no acolhimento, Conversar e cooperar antes de uma atividade em grupo e Descobrir e experimentar para planejar o próximo encontro."),
        ("Para o 1º ano",
         "Leia todas as opções. A criança pode responder apontando cartões, desenhando, fazendo um gesto ou ditando ao professor."),
        ("Para o 2º ano",
         "Ofereça as perguntas ‘O que você quis dizer?’ e ‘Como você faria?’. A dupla pode anotar a resposta com autorização do colega."),
        ("Participação com escolha",
         "Permita passar a vez ou conversar primeiro com um adulto. Assuntos pessoais podem ficar de fora. Antes de compartilhar uma resposta na roda, confirme que ambos concordam."),
    ):
        y = page.section(label, content, y)
    page.form_box("Uma pergunta que funcionou", "Quando posso usar a mesma pergunta com a turma de novo?",
                  MARGIN, y + 4, BODY, 113, lines=2)
    page.finish("Cartões quebra-gelo")
    for index, title in enumerate(("Gostos e brincadeiras", "Conversar e cooperar", "Descobrir e experimentar")):
        y = page.header("BÔNUS 02  /  CARTÕES PARA RECORTAR", title,
                        "Escolha um cartão, leia a pergunta e espere. A criança pode responder do jeito que preferir.")
        page.grid(ICEBREAKERS[index * 6:(index + 1) * 6], y, 2, 178)
        page.finish("Imprima uma cópia por rodada ou reutilize os cartões")


def planner(page):
    y = page.header("BÔNUS 03  /  VISÃO SEMANAL", "Planner da primeira semana",
                    "Registre as cinco primeiras propostas. As sugestões seguem os dias 1 a 5, com liberdade para trocar a ordem.")
    page.text("Turma: __________________  Professor(a): __________________  Semana: ____ / ____ a ____ / ____", MARGIN, y, size=10)
    y += 29
    columns = (BODY - 24) / 5
    for index, day in enumerate(("SEG", "TER", "QUA", "QUI", "SEX")):
        route = ROUTES[index]
        left = MARGIN + index * (columns + 6)
        page.box(left, y, columns, 409)
        page.box(left, y, columns, 33, fill=CARD_COLORS[index])
        page.text(day, left + 4, y + 8, columns - 8, 12, "Helvetica-Bold", CARD_INK[index], TA_CENTER)
        page.text(f'{route["time"]} min', left + 6, y + 47, columns - 12, 9, color=GRAY)
        page.text(route["title"], left + 6, y + 66, columns - 12, 11, "Helvetica-Bold")
        for pos, label in [(137, "Horário"), (213, "Apoio"), (296, "Combinado")]:
            page.text(label, left + 6, y + pos, columns - 12, 9, "Helvetica-Bold")
            page.line(left + 6, y + pos + 36, left + columns - 6)
            page.line(left + 6, y + pos + 55, left + columns - 6)
    page.form_box("Combinado da semana", "Que ação vamos modelar ou retomar diariamente?", MARGIN, y + 427, BODY, 121, lines=2)
    page.finish("Planner da primeira semana")

    for index, day in enumerate(("Segunda", "Terça", "Quarta", "Quinta", "Sexta")):
        route = ROUTES[index]
        y = page.header(f"BÔNUS 03  /  {day.upper()}", route["title"],
                        f'{route["time"]} min sugeridos. Use esta ficha com o roteiro e o apoio para imprimir do dia.')
        y = page.section("Objetivo do encontro", route["objective"], y)
        y = page.section("Arquivo a imprimir", RESOURCE_TITLES[route["support"]], y)
        fields = [
            ("Antes da aula", "O que separar? Quantas cópias? Quem precisa receber um apoio antes?"),
            ("Proposta do dia", "O que manter ou adaptar no tempo, no espaço e na organização das duplas?"),
            ("Participação e combinado", "Como crianças que preferem observar, apontar ou desenhar poderão participar?"),
            ("Depois da aula", "Que ação eu vi ou ouvi? Qual decisão fica para o próximo encontro?"),
        ]
        for row, (label, hint) in enumerate(fields):
            page.form_box(label, hint, MARGIN, y + row * 117, BODY, 105, lines=2)
        page.finish("Uma ficha de planejamento por dia")

    y = page.header("BÔNUS 03  /  IMPRESSÃO E REVISÃO", "Prepare a semana seguinte",
                    "Conclua o planejamento com uma conferência das cópias, dos apoios e das evidências da turma.")
    for i, label in enumerate([
        "Separei os crachás e os cartões de participação.", "Imprimi figuras de interesses e fichas das duplas.",
        "Separei os papéis e as perguntas da entrevista.", "Imprimi os modelos de desenho e as folhas de prática.",
        "Preparei os papéis de equipe e a ficha de testes da ponte.", "Escolhi quem observar e como registrar sem expor ninguém.",
    ]):
        top = y + i * 34
        page.box(MARGIN, top, 16, 16)
        page.text(label, MARGIN + 26, top + 1, BODY - 26, 11)
    for index, (label, hint) in enumerate([
        ("Mantenho", "Uma rotina ou apoio que funcionou."),
        ("Ajusto", "Uma barreira possível de remover."),
        ("Observo novamente", "Uma ação que ainda teve pouca oportunidade de aparecer."),
    ]):
        page.form_box(label, hint, MARGIN, y + 220 + index * 113, BODY, 99, lines=2)
    page.finish("Revisão da primeira semana")


def emotion_guide(page):
    y = page.header("BÔNUS 04  /  ORIENTAÇÃO DE USO", "Cartões das Emoções",
                    "Seis expressões para nomear sentimentos, escolher um apoio e participar da roda com segurança.")
    for label, content in (
        ("Antes da roda",
         "Imprima os cartões da página seguinte em A4. Recorte e espalhe com as imagens voltadas para cima. Mantenha um espaço tranquilo disponível."),
        ("Como aplicar • 10 a 15 minutos",
         "Mostre os seis cartões, leia os nomes sem interpretar a criança pela expressão e modele uma escolha. Convide cada criança a apontar, falar em dupla ou passar."),
        ("Perguntas que acolhem",
         "‘Quer mostrar ou prefere guardar a sua escolha?’ ‘O que pode ajudar agora?’ ‘Você quer que eu fique perto ou prefere um tempo?’"),
        ("Adaptação por ano",
         "No 1º ano, ofereça inicialmente duas ou três figuras. No 2º ano, proponha completar ‘Eu posso pedir…’ em dupla, se a criança quiser."),
        ("Observe sem expor",
         "Registre o apoio pedido, como passar a vez ou conversar com um adulto. A atividade não é uma avaliação de sentimentos e não pede relato pessoal em público."),
    ):
        y = page.section(label, content, y)
    page.form_box("Apoios que posso oferecer", "Registre duas ações concretas para quando uma criança pedir ajuda.",
                  MARGIN, y + 4, BODY, 127, lines=3)
    page.finish("Cartões das Emoções")


def traffic_guide(page):
    y = page.header("BÔNUS 05  /  ORIENTAÇÃO DE USO", "Semáforo da Convivência",
                    "Use o cartaz para ensaiar três ações: Pare, Escute e Combine.")
    for label, content in (
        ("Ensaie em um momento tranquilo",
         "Mostre as palavras, as cores e a ordem dos passos. Use uma situação fictícia, como duas crianças que querem o mesmo lápis. As palavras e os gestos também funcionam em preto e branco."),
        ("1. Pare",
         "Interrompa com calma, ofereça espaço e indique uma pausa breve. Uma criança pode dizer ‘Posso ter um minuto?’ ou apontar para o cartão."),
        ("2. Escute",
         "Convide uma pessoa a falar, apontar ou desenhar o que aconteceu. Depois dê a vez à outra. Retome com uma frase neutra."),
        ("3. Combine",
         "Oriente a escolha de uma ação possível, como revezar o lápis. Pergunte quando e como a turma vai conferir se o acordo ajudou."),
        ("Se houver risco ou intimidação",
         "O adulto protege e intervém seguindo o procedimento da escola. O semáforo serve para praticar estratégias em situações adequadas à turma."),
    ):
        y = page.section(label, content, y)
    page.form_box("Combinado de revisão", "Que ação será praticada e quando voltaremos ao assunto?",
                  MARGIN, y + 4, BODY, 119, lines=2)
    page.finish("Semáforo da Convivência")
    y = page.header("BÔNUS 05  /  CARTÕES DE BOLSO", "Pare, escute e combine",
                    "Recorte um cartão de cada passo. Use as figuras e os gestos ao consultar o cartaz.")
    page.grid([
        ("stop", "1. PARE", "Respire. Aponte ou diga: ‘Posso ter um minuto?’"),
        ("listen", "2. ESCUTE", "Espere a vez. Mostre ou conte como se sentiu."),
        ("check", "3. COMBINE", "Escolham uma ação que funcione para as duas pessoas."),
    ], y, 1, 155)
    page.finish("Semáforo da Convivência")


SUPPORT_MAKERS = [sequence, badges, interests, interview, guided_drawing, garden, agreements,
                  situations, stations, classroom_map, assembly]
BUNDLES = [
    ("guia-do-professor", "Guia do professor · 10 dias", "Todos os roteiros de aplicação e a sequência para planejar os primeiros dias.", "book-open", "menta"),
    ("caderno-para-imprimir", "Caderno de fichas e cartões", "Os imprimíveis vinculados aos 10 dias, prontos para selecionar e aplicar.", "printer", "amarelo"),
    ("caderno-de-bonus", "Caderno dos 5 bônus", "Os cinco materiais da oferta em um único PDF.", "gift", "lilas"),
]


def bonus_with_original(key, title, maker, folder, *, original_after_guide=False):
    supplement = folder / (key + ".pdf")
    with document(key, title, folder=folder) as page:
        maker(page)
    original = MATERIALS / (key + ".pdf")
    if not original_after_guide:
        merge(key, title, [supplement, original])
        return
    writer = PdfWriter()
    pages = PdfReader(supplement).pages
    writer.add_page(pages[0])
    writer.append(original)
    for page in pages[1:]:
        writer.add_page(page)
    writer.add_metadata({"/Title": title + " | Kit Primeiros Dias"})
    with (OUT / (key + ".pdf")).open("wb") as file:
        writer.write(file)


def build():
    for number, item in enumerate(ROUTES, 1):
        assert sum(int(step[0].split()[0]) for step in item["steps"]) == item["time"], item["id"]
        make_route(item, number)

    for (key, title, *_), maker in zip(SUPPORT, SUPPORT_MAKERS, strict=True):
        with document(key, title) as page:
            maker(page)
    for (key, title, *_), maker in zip(BONUS[:3], (bingo, icebreakers, planner), strict=True):
        with document(key, title) as page:
            maker(page)
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        bonus_with_original(*BONUS[3][:2], emotion_guide, folder)
        bonus_with_original(*BONUS[4][:2], traffic_guide, folder, original_after_guide=True)

    for (identifier, title, *_), parts in zip(BUNDLES, (
        [SUPPORT[0][0], *[route["id"] for route in ROUTES]],
        [row[0] for row in SUPPORT[1:]],
        [row[0] for row in BONUS],
    ), strict=True):
        merge(identifier, title, parts)


def build_previews():
    folder = ROOT / "dist" / "paginas"
    folder.mkdir(exist_ok=True)
    bonus_pages = [2, 1, 0, 1, 1]
    for row, index in zip(SUPPORT + BONUS, [0] * len(SUPPORT) + bonus_pages, strict=True):
        identifier = row[0]
        with fitz.open(OUT / (identifier + ".pdf")) as pdf:
            page = pdf[index]
            scale = 680 / page.rect.width
            pixels = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            image = Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)
            image.save(folder / (identifier + ".webp"), quality=85)


def publish_catalog():
    def page_count(identifier):
        return len(PdfReader(OUT / (identifier + ".pdf")).pages)

    def resource(row, kind):
        key, title, summary, icon, color, activity = row
        return dict(id=key, kind=kind, title=title, summary=summary, icon=icon, color=color,
                    activityId=activity, pages=page_count(key))

    activities = []
    for index, item in enumerate(ROUTES, 1):
        activity = {**item, "kind": "activity", "day": index, "years": "1,2",
                    "time": f'{item["time"]} min', "pages": page_count(item["id"])}
        activities.append(activity)

    items = activities + [resource(row, "material") for row in SUPPORT] + [resource(row, "bonus") for row in BONUS]
    collections = [
        dict(id=identifier, title=title, summary=summary, icon=icon, color=color, pages=page_count(identifier))
        for identifier, title, summary, icon, color in BUNDLES
    ]
    (ROOT / "dist" / "conteudo.js").write_text(
        "const kitItems = " + json.dumps(items, ensure_ascii=False, indent=2) + ";\n"
        "const kitCollections = " + json.dumps(collections, ensure_ascii=False, indent=2) + ";\n"
        "const kitCategories = " + json.dumps(list(dict.fromkeys(item["category"] for item in ROUTES)), ensure_ascii=False) + ";\n"
        "const kitProjection = " + json.dumps({
            "interest": [{"id": f"i-{i+1}", "label": row[1]} for i, row in enumerate(INTERESTS)],
            "garden": [{"clue": {"id": row[0], "label": row[2]}, "answer": {"id": row[3], "label": row[5]}, "reason": row[6]} for row in GARDEN],
            "agreement": [
                {"id": f"c-{i+1}", "label": row[1], "action": row[2], "description": description}
                for i, (row, description) in enumerate(zip(AGREEMENTS, [
                    "Duas crianças frente a frente. Uma fala e faz um gesto com a mão; a outra olha para ela.",
                    "Duas crianças seguram o mesmo lápis pelas pontas.",
                    "Duas crianças com folhas, reunidas diante de duas pilhas de material.",
                    "Uma criança leva um livro até a prateleira da sala.",
                    "Uma criança pega pedaços de papel perto de uma bandeja.",
                    "Uma criança está na mesa com uma mão levantada.",
                    "Uma criança está com os olhos fechados e as mãos próximas ao peito.",
                    "Duas crianças recolhem papéis coloridos no chão.",
                ], strict=True))
            ],
        }, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    build()
    build_previews()
    publish_catalog()
