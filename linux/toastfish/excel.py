"""xlsx session logs and imports, matching Model/Log/CreateLog.cs."""

from __future__ import annotations

from pathlib import Path
from typing import List, Sequence, Union

from openpyxl import Workbook, load_workbook

from toastfish.models import CustomizeWord, GoinWord, JpWord, Word

ImportResult = Union[List[Word], List[JpWord], List[CustomizeWord]]


def _cell_str(value) -> str:
    if value is None:
        return ""
    return str(value)


def output_excel(path: Path, items: Sequence, kind: str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Word"

    if kind == "英语":
        header = [
            "英语",
            "单词",
            "翻译",
            "英音",
            "美音",
            "词性",
            "短语",
            "短语翻译",
            "例句",
            "例句翻译",
            "问题",
            "问题翻译",
            "选项A",
            "选项B",
            "选项C",
            "选项D",
            "正确答案",
        ]
        sheet.append(header)
        for word in items:
            assert isinstance(word, Word)
            sheet.append(
                [
                    None,
                    word.head_word,
                    word.tran_cn,
                    word.uk_phone,
                    word.us_phone,
                    word.pos,
                    word.phrase,
                    word.phrase_cn,
                    word.sentence,
                    word.sentence_cn,
                    word.question,
                    word.explain,
                    word.choice_one,
                    word.choice_two,
                    word.choice_three,
                    word.choice_four,
                    word.right_index,
                ]
            )
    elif kind == "日语":
        header = ["日语", "单词", "翻译", "读音", "假名", "词性"]
        sheet.append(header)
        for word in items:
            assert isinstance(word, JpWord)
            sheet.append(
                [
                    None,
                    word.head_word,
                    word.tran_cn,
                    str(word.phone),
                    word.hiragana,
                    word.pos,
                ]
            )
    elif kind == "五十音":
        header = ["五十音", "罗马音", "平假名", "片假名"]
        sheet.append(header)
        for word in items:
            assert isinstance(word, GoinWord)
            sheet.append([None, word.romaji, word.hiragana, word.katakana])
    else:
        header = ["自定义", "第一行", "第二行", "第三行", "第四行"]
        sheet.append(header)
        for word in items:
            assert isinstance(word, CustomizeWord)
            sheet.append(
                [
                    None,
                    word.first_line,
                    word.second_line,
                    word.third_line,
                    word.fourth_line,
                ]
            )

    wb.save(path)
    return path


def import_excel(path: Path) -> ImportResult:
    path = Path(path)
    wb = load_workbook(path, read_only=True, data_only=True)
    sheet = wb[wb.sheetnames[0]]
    rows = sheet.iter_rows(values_only=True)
    try:
        first = next(rows)
    except StopIteration as exc:
        raise ValueError("Excel 文件为空") from exc

    kind = _cell_str(first[0] if first else "")
    if kind == "英语":
        words: List[Word] = []
        for row in rows:
            if not row or all(c is None or str(c).strip() == "" for c in row):
                continue
            # CreateLog reads columns 1..16 (0-based), header occupies col 0.
            cells = list(row) + [""] * 17
            words.append(
                Word(
                    head_word=_cell_str(cells[1]),
                    tran_cn=_cell_str(cells[2]),
                    uk_phone=_cell_str(cells[3]),
                    us_phone=_cell_str(cells[4]),
                    pos=_cell_str(cells[5]),
                    phrase=_cell_str(cells[6]),
                    phrase_cn=_cell_str(cells[7]),
                    sentence=_cell_str(cells[8]),
                    sentence_cn=_cell_str(cells[9]),
                    question=_cell_str(cells[10]),
                    explain=_cell_str(cells[11]),
                    choice_one=_cell_str(cells[12]),
                    choice_two=_cell_str(cells[13]),
                    choice_three=_cell_str(cells[14]),
                    choice_four=_cell_str(cells[15]),
                    right_index=_cell_str(cells[16]),
                )
            )
        wb.close()
        return words
    if kind == "日语":
        words_jp: List[JpWord] = []
        for row in rows:
            if not row or all(c is None or str(c).strip() == "" for c in row):
                continue
            cells = list(row) + [""] * 6
            phone_raw = _cell_str(cells[3])
            try:
                phone = int(float(phone_raw)) if phone_raw else -1
            except ValueError:
                phone = -1
            words_jp.append(
                JpWord(
                    head_word=_cell_str(cells[1]),
                    tran_cn=_cell_str(cells[2]),
                    phone=phone,
                    hiragana=_cell_str(cells[4]),
                    pos=_cell_str(cells[5]),
                )
            )
        wb.close()
        return words_jp
    if kind == "自定义":
        custom: List[CustomizeWord] = []
        for row in rows:
            if not row or all(c is None or str(c).strip() == "" for c in row):
                continue
            cells = list(row) + [""] * 5
            custom.append(
                CustomizeWord(
                    first_line=_cell_str(cells[1]),
                    second_line=_cell_str(cells[2]),
                    third_line=_cell_str(cells[3]),
                    fourth_line=_cell_str(cells[4]),
                )
            )
        wb.close()
        return custom
    wb.close()
    raise ValueError("导入失败，Excel格式不正确或Excel文件损坏")
