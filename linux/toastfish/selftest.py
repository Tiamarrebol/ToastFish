"""Headless checks: import, open DB, list banks, run recitation/quiz."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from toastfish.excel import import_excel, output_excel
from toastfish.models import CustomizeWord, Word
from toastfish.paths import BUNDLED_DB, CUSTOM_TEMPLATE
from toastfish.session import Session, run_scripted
from toastfish.store import Store


def run(db_path: str | None = None) -> int:
    errors = []
    tmp = Path(tempfile.mkdtemp(prefix="toastfish-selftest-"))
    try:
        print("import toastfish: ok")
        src = Path(db_path) if db_path else BUNDLED_DB
        work_db = tmp / "inami.db"
        shutil.copy2(src, work_db)
        store = Store(work_db)
        tables = store.list_tables()
        print("tables:", ", ".join(tables))
        banks = store.list_word_banks()
        print("word banks:")
        for table, label, current, total in banks:
            print(f"  {table:14} {label}  {current}/{total}")
        if "CET4_1" not in tables:
            errors.append("CET4_1 missing")
        words = store.get_random_word_list(3, "CET4_1")
        print(f"sample CET4_1 words: {[w.head_word for w in words]}")

        session = Session(store, logs=tmp / "Log")
        store.config.word_number = 2
        store.config.auto_log = 1
        store.update_book_name("CET4_1")
        screen = run_scripted(session, session.start_begin)
        print("english SM2 session:", screen.kind, screen.body)
        if screen.kind != "done":
            errors.append(f"SM2 did not finish: {screen.kind} {screen.body}")

        imported = words[:2] if len(words) >= 2 else words
        session = Session(store, logs=tmp / "Log")
        screen = run_scripted(session, lambda: session.start_import(imported))
        print("english import recitation+quiz:", screen.kind, screen.body)
        if screen.kind != "done":
            errors.append(f"import recitation did not finish: {screen.kind}")

        store.update_book_name("StdJp_Mid")
        session = Session(store, logs=tmp / "Log")
        store.config.word_number = 2
        screen = run_scripted(session, session.start_begin)
        print("japanese session:", screen.kind, screen.body)
        if screen.kind != "done":
            errors.append(f"japanese did not finish: {screen.kind}")

        store.update_book_name("Goin")
        session = Session(store, logs=tmp / "Log")
        store.config.word_number = 2
        screen = run_scripted(session, session.start_begin)
        print("goin session:", screen.kind, screen.body)
        if screen.kind != "done":
            errors.append(f"goin did not finish: {screen.kind}")

        custom = [
            CustomizeWord("alpha", "first", "x", "y"),
            CustomizeWord("beta", "second", "x", "y"),
        ]
        session = Session(store, logs=tmp / "Log")
        screen = run_scripted(session, lambda: session.start_import(custom))
        print("custom session:", screen.kind, screen.body)
        if screen.kind != "done":
            errors.append(f"custom did not finish: {screen.kind}")

        if CUSTOM_TEMPLATE.exists():
            loaded = import_excel(CUSTOM_TEMPLATE)
            print(f"custom template import: {len(loaded)} rows")
            if not loaded:
                errors.append("custom template imported 0 rows")

        roundtrip = tmp / "round.xlsx"
        output_excel(roundtrip, imported or [Word(head_word="test", tran_cn="测")], "英语")
        back = import_excel(roundtrip)
        print(f"excel roundtrip: wrote {roundtrip.name}, read {len(back)} english words")

        logs = list((tmp / "Log").glob("*.xlsx"))
        print(f"session logs: {len(logs)}")
        store.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if errors:
        print("SELF-TEST FAILED:")
        for err in errors:
            print(" -", err)
        return 1
    print("SELF-TEST OK")
    return 0
