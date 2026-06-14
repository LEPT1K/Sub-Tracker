"""
generate_user_guide_docx.py — генерирует USER_GUIDE.docx из USER_GUIDE.md.

Оформление по ГОСТ: шрифт Times New Roman, размер 14 пт, межстрочный
интервал 1.5, поля страницы 30/15/20/20 мм (слева/справа/сверху/снизу),
выравнивание основного текста по ширине с абзацным отступом 1.25 см.

Требуется пакет python-docx (не входит в requirements.txt — нужен только
для генерации этого документа): pip install python-docx

Запуск: .venv/Scripts/python.exe docs/generate_user_guide_docx.py
"""

import re
from pathlib import Path

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn

BASE_DIR = Path(__file__).parent
MD_PATH = BASE_DIR / 'USER_GUIDE.md'
DOCX_PATH = BASE_DIR / 'USER_GUIDE.docx'

FONT_NAME = 'Times New Roman'
FONT_SIZE = Pt(14)


def set_run_font(run, size=FONT_SIZE, bold=False, italic=False):
    run.font.name = FONT_NAME
    run.font.size = size
    run.font.bold = bold
    run.font.italic = italic
    # Явно задаём шрифт для восточноазиатского и сложного письма —
    # иначе Word может подставить другой шрифт для кириллицы.
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = rpr.makeelement(qn('w:rFonts'), {})
        rpr.append(rfonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:cs'):
        rfonts.set(qn(attr), FONT_NAME)


def add_paragraph(doc, text='', bold=False, italic=False, size=FONT_SIZE,
                   align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True,
                   space_after=Pt(0)):
    """Добавляет абзац с поддержкой **полужирного** и `моноширинного` текста."""
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_after = space_after
    pf.space_before = Pt(0)
    if indent:
        pf.first_line_indent = Cm(1.25)

    if not text:
        return p

    # Разбиваем строку на сегменты **bold** / `code` / обычный текст
    tokens = re.split(r'(\*\*.*?\*\*|`.*?`)', text)
    for token in tokens:
        if not token:
            continue
        if token.startswith('**') and token.endswith('**'):
            run = p.add_run(token[2:-2])
            set_run_font(run, size=size, bold=True, italic=italic)
        elif token.startswith('`') and token.endswith('`'):
            run = p.add_run(token[1:-1])
            set_run_font(run, size=size, bold=bold, italic=italic)
            run.font.name = 'Courier New'
        else:
            run = p.add_run(token)
            set_run_font(run, size=size, bold=bold, italic=italic)
    return p


def add_table(doc, header, rows):
    table = doc.add_table(rows=1 + len(rows), cols=len(header))
    table.style = 'Table Grid'

    for col_idx, text in enumerate(header):
        cell = table.cell(0, col_idx)
        cell.text = ''
        p = cell.paragraphs[0]
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        run = p.add_run(text)
        set_run_font(run, bold=True)

    for row_idx, row in enumerate(rows, start=1):
        for col_idx, text in enumerate(row):
            cell = table.cell(row_idx, col_idx)
            cell.text = ''
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            run = p.add_run(text)
            set_run_font(run)


def parse_table_block(lines, start_idx):
    """Парсит markdown-таблицу, начиная со строки start_idx. Возвращает (header, rows, next_idx)."""
    def split_row(line):
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        return cells

    header = split_row(lines[start_idx])
    idx = start_idx + 1  # пропускаем строку-разделитель |---|---|
    idx += 1
    rows = []
    while idx < len(lines) and lines[idx].strip().startswith('|'):
        rows.append(split_row(lines[idx]))
        idx += 1
    return header, rows, idx


def main():
    md_text = MD_PATH.read_text(encoding='utf-8')
    lines = md_text.splitlines()

    doc = Document()

    # ── Параметры страницы (ГОСТ): A4, поля 30/15/20/20 мм ──────────────────
    section = doc.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(1.5)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)

    # ── Стиль Normal: Times New Roman 14, межстрочный 1.5 ───────────────────
    normal = doc.styles['Normal']
    normal.font.name = FONT_NAME
    normal.font.size = FONT_SIZE
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = rpr.makeelement(qn('w:rFonts'), {})
        rpr.append(rfonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:cs'):
        rfonts.set(qn(attr), FONT_NAME)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE

    first_title_done = False
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        if not line.strip():
            i += 1
            continue

        if line.startswith('# '):
            # Главный заголовок документа — титульный блок, крупнее и по центру
            text = line[2:].strip()
            size = Pt(16) if not first_title_done else FONT_SIZE
            add_paragraph(doc, text, bold=True, size=size,
                          align=WD_ALIGN_PARAGRAPH.CENTER, indent=False,
                          space_after=Pt(6))
            first_title_done = True
            i += 1
            continue

        if line.startswith('## '):
            text = line[3:].strip()
            p = add_paragraph(doc, text, bold=True,
                              align=WD_ALIGN_PARAGRAPH.LEFT, indent=False,
                              space_after=Pt(6))
            p.paragraph_format.space_before = Pt(12)
            i += 1
            continue

        if line.startswith('### '):
            text = line[4:].strip()
            add_paragraph(doc, text, bold=True,
                          align=WD_ALIGN_PARAGRAPH.LEFT, indent=False,
                          space_after=Pt(4))
            i += 1
            continue

        if line.strip() == '---':
            i += 1
            continue

        # Markdown-таблица
        if line.strip().startswith('|'):
            header, rows, next_i = parse_table_block(lines, i)
            add_table(doc, header, rows)
            i = next_i
            continue

        # Блок кода ```...```
        if line.strip().startswith('```'):
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            i += 1  # пропускаем закрывающую ```
            for idx, code_line in enumerate(code_lines):
                last = idx == len(code_lines) - 1
                add_paragraph(doc, code_line if code_line.strip() else '',
                              size=Pt(11), align=WD_ALIGN_PARAGRAPH.LEFT,
                              indent=False, space_after=Pt(6) if last else Pt(0))
                # Моноширинный шрифт для всей строки кода
                p = doc.paragraphs[-1]
                for run in p.runs:
                    run.font.name = 'Courier New'
            continue

        # Маркированный список
        if line.strip().startswith('- '):
            text = line.strip()[2:]
            p = add_paragraph(doc, text, indent=False,
                              align=WD_ALIGN_PARAGRAPH.JUSTIFY,
                              space_after=Pt(0))
            p.style = doc.styles['List Bullet']
            for run in p.runs:
                set_run_font(run)
            i += 1
            continue

        # Курсив *text* (например, последняя строка документа)
        if line.strip().startswith('*') and line.strip().endswith('*') and not line.strip().startswith('**'):
            text = line.strip().strip('*')
            add_paragraph(doc, text, italic=True, indent=False,
                          align=WD_ALIGN_PARAGRAPH.CENTER, space_after=Pt(0))
            i += 1
            continue

        # Обычный абзац
        add_paragraph(doc, line.strip(), space_after=Pt(6))
        i += 1

    doc.save(DOCX_PATH)
    print(f'Сохранено: {DOCX_PATH}')


if __name__ == '__main__':
    main()
