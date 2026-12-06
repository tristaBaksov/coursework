#!/usr/bin/env python3
"""
italicize_latin.py — делает все латинские буквы в .docx курсивными.

Использование:
    python italicize_latin.py input.docx output.docx

Если output.docx не указан, файл сохраняется как input_italic.docx
"""

import sys
import re
import copy
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
from lxml import etree

LATIN_RE = re.compile(r"[A-Za-z]")


def has_latin(text: str) -> bool:
    return bool(LATIN_RE.search(text))


def split_by_latin(text: str):
    """
    Разбивает строку на части: (текст, is_latin).
    Смежные символы одного типа объединяются.
    """
    if not text:
        return []
    parts = []
    current = text[0]
    current_is_latin = bool(LATIN_RE.match(text[0]))
    for ch in text[1:]:
        ch_is_latin = bool(LATIN_RE.match(ch))
        if ch_is_latin == current_is_latin:
            current += ch
        else:
            parts.append((current, current_is_latin))
            current = ch
            current_is_latin = ch_is_latin
    parts.append((current, current_is_latin))
    return parts


def make_run_xml(rpr_elem, text: str, italic: bool, ns: str) -> etree._Element:
    """
    Создаёт новый элемент <w:r> с заданным текстом и форматированием.
    rpr_elem — оригинальный <w:rPr> (может быть None), копируется и модифицируется.
    """
    W = f"{{{ns}}}"
    run = etree.Element(f"{W}r")

    # Копируем <w:rPr> из оригинального рана
    if rpr_elem is not None:
        new_rpr = copy.deepcopy(rpr_elem)
    else:
        new_rpr = etree.Element(f"{W}rPr")

    # Устанавливаем или убираем курсив
    i_tag = f"{W}i"
    i_cs_tag = f"{W}iCs"

    # Удаляем существующие теги курсива
    for tag in (i_tag, i_cs_tag):
        for el in new_rpr.findall(tag):
            new_rpr.remove(el)

    if italic:
        # Добавляем <w:i/> и <w:iCs/> (для совместимости с нелатинскими шрифтами)
        i_el = etree.SubElement(new_rpr, i_tag)
        ics_el = etree.SubElement(new_rpr, i_cs_tag)

    run.append(new_rpr)

    # Создаём <w:t>
    t_el = etree.SubElement(run, f"{W}t")
    t_el.text = text
    # Сохраняем пробелы
    if text != text.strip() or "  " in text:
        t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

    return run


def process_run(run_elem, ns: str):
    """
    Обрабатывает один <w:r>: если в тексте есть латиница — разбивает на подраны.
    Возвращает список новых элементов (или исходный, если изменений не нужно).
    """
    W = f"{{{ns}}}"
    t_el = run_elem.find(f"{W}t")
    if t_el is None or not t_el.text:
        return [run_elem]

    text = t_el.text
    if not has_latin(text):
        return [run_elem]

    parts = split_by_latin(text)
    if len(parts) == 1 and parts[0][1]:
        # Весь ран — латиница, просто добавим курсив на месте
        rpr = run_elem.find(f"{W}rPr")
        if rpr is None:
            rpr = etree.SubElement(run_elem, f"{W}rPr")
            run_elem.insert(0, rpr)
        for tag in (f"{W}i", f"{W}iCs"):
            if rpr.find(tag) is None:
                etree.SubElement(rpr, tag)
        return [run_elem]

    rpr_elem = run_elem.find(f"{W}rPr")
    new_runs = []
    for chunk, is_latin in parts:
        new_run = make_run_xml(rpr_elem, chunk, italic=is_latin, ns=ns)
        new_runs.append(new_run)
    return new_runs


def process_paragraph(para_elem, ns: str):
    """Обрабатывает все раны в параграфе."""
    W = f"{{{ns}}}"
    runs = para_elem.findall(f"{W}r")
    for run in runs:
        new_runs = process_run(run, ns)
        if len(new_runs) == 1 and new_runs[0] is run:
            continue  # без изменений
        # Вставляем новые раны на место старого
        idx = list(para_elem).index(run)
        para_elem.remove(run)
        for i, new_run in enumerate(new_runs):
            para_elem.insert(idx + i, new_run)


def process_document(doc: Document):
    NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    # Обрабатываем основное тело документа
    body = doc.element.body
    for para in body.iter(f"{{{NS}}}p"):
        process_paragraph(para, NS)

    # Обрабатываем колонтитулы (headers/footers)
    for section in doc.sections:
        for hf in (
            section.header,
            section.footer,
            section.even_page_header,
            section.even_page_footer,
            section.first_page_header,
            section.first_page_footer,
        ):
            if hf is not None:
                try:
                    for para in hf._element.iter(f"{{{NS}}}p"):
                        process_paragraph(para, NS)
                except Exception:
                    pass

    # Обрабатываем текстовые рамки (text boxes) и фигуры
    for txbx in body.iter(
        "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}txbxContent"
    ):
        for para in txbx.iter(f"{{{NS}}}p"):
            process_paragraph(para, NS)


def main():
    if len(sys.argv) < 2:
        print("Использование: python italicize_latin.py input.docx [output.docx]")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    if not input_path.exists():
        print(f"Ошибка: файл '{input_path}' не найден.")
        sys.exit(1)

    if len(sys.argv) >= 3:
        output_path = Path(sys.argv[2])
    else:
        output_path = input_path.with_stem(input_path.stem + "_italic")

    print(f"Читаю: {input_path}")
    doc = Document(str(input_path))

    print("Обрабатываю латинские символы...")
    process_document(doc)

    doc.save(str(output_path))
    print(f"Сохранено: {output_path}")


if __name__ == "__main__":
    main()