"""Проверка, что в коде проекта нет импортов ORM: python scripts/check_no_orm.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN = ("sqlalchemy", "sqlmodel", "peewee", "tortoise", "django", "pony", "ormar", "piccolo", "prisma", "gino")
PATTERN = re.compile(rf"^\s*(from|import)\s+({'|'.join(FORBIDDEN)})\b", re.IGNORECASE | re.MULTILINE)


def main() -> int:
    found = []
    for folder in ("app", "tests", "scripts"):
        for path in (ROOT / folder).rglob("*.py"):
            for match in PATTERN.finditer(path.read_text(encoding="utf-8")):
                line = path.read_text(encoding="utf-8")[: match.start()].count("\n") + 1
                found.append(f"{path.relative_to(ROOT)}:{line}: {match.group(0).strip()}")
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    found += [f"requirements.txt: {name}" for name in FORBIDDEN if re.search(rf"^{name}\b", requirements, re.M)]
    if found:
        print("Найдены импорты ORM:\n" + "\n".join(found))
        return 1
    print("ORM не используется: импортов не найдено.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
