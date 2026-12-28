"""번역 파일에 적은 조사(S5, D7).

`msgstr`에 조사를 적고, 번역 함수가 돌려준 문자열을 `format`에 넘긴다. 번역 객체는 건드리지 않는다.
"""

import ast
import gettext
import io
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

import eunneun
from eunneun import Eunneun

README = Path(__file__).resolve().parent.parent / "README.md"

HEADER = r"""
msgid ""
msgstr ""
"Language: ko\n"
"Content-Type: text/plain; charset=UTF-8\n"
"Plural-Forms: nplurals=1; plural=0;\n"
"""

CATALOG = r"""
msgid "{name} bought {item}."
msgstr "{name:은} {item:을} 샀습니다."

msgid "Total: {price:,}"
msgstr "합계는 {price:,:이}고 부가세는 따로입니다."

msgid "<b>{user.name}</b> joined."
msgstr "<b>{user.name}</b>{~:이} 들어왔습니다."

#, python-format
msgid "{0} file was deleted from {1}."
msgid_plural "{0} files were deleted from {1}."
msgstr[0] "{1}에서 파일 {0}개를 지웠습니다."

msgctxt "alarm"
msgid "{name} is full."
msgstr ""
"{name:이} "
"가득 찼습니다."
"""

ENTRY = """
#, {flags}
msgid "{{name}} bought {{item}}."
msgstr "{msgstr}"
"""


# ── 번역 파일을 컴파일해 표준 gettext로 읽는다 ──────────────────────────────


def compile_po(source: str) -> bytes:
    """`.po` 글을 `.mo` 바이트로 바꾼다. 테스트에 쓰는 문법만 안다. `msgfmt`가 없어도 돌게 한다."""
    messages: dict[bytes, bytes] = {}
    for entry in re.split(r"\n{2,}", source.strip()):
        fields: dict[str, str] = {}
        keyword = ""
        for line in entry.splitlines():
            if line.startswith("#"):
                continue
            if not line.startswith('"'):
                keyword, line = line.split(" ", 1)
            fields[keyword] = fields.get(keyword, "") + ast.literal_eval(line)
        key = fields["msgid"]
        if "msgctxt" in fields:
            key = fields["msgctxt"] + "\x04" + key
        if "msgid_plural" in fields:
            key += "\0" + fields["msgid_plural"]
        texts = [text for keyword, text in fields.items() if keyword.startswith("msgstr")]
        messages[key.encode()] = "\0".join(texts).encode()
    keys = sorted(messages)
    # 머리말(매직 넘버, 판, 항목 수, 원문 표와 번역 표의 자리, 쓰지 않는 해시 표) 뒤에 두 표가 온다
    tables = 28
    strings = tables + 16 * len(keys)
    table: list[int] = []
    data = b""
    for group in (keys, [messages[key] for key in keys]):
        for text in group:
            table += [len(text), strings + len(data)]
            data += text + b"\0"
    header = (0x950412DE, 0, len(keys), tables, tables + 8 * len(keys), 0, strings)
    return struct.pack(f"<{7 + len(table)}I", *header, *table) + data


def load(source: str) -> gettext.GNUTranslations:
    return gettext.GNUTranslations(io.BytesIO(compile_po(source)))


class User:
    name = "철수"


def test_josa_in_a_catalog() -> None:
    translations = load(HEADER + CATALOG)
    _ = translations.gettext
    ko = Eunneun(readings={"LaTeX": "레이텍"})
    for instance in (eunneun, ko):
        text = instance.format(_("{name} bought {item}."), name="철수", item="책")
        assert text == "철수는 책을 샀습니다."
    assert ko.format(_("{name} bought {item}."), name="LaTeX", item="사과") == (
        "LaTeX은 사과를 샀습니다."
    )
    assert ko.format(_("Total: {price:,}"), price=1234567) == (
        "합계는 1,234,567이고 부가세는 따로입니다."
    )
    assert ko.format(_("<b>{user.name}</b> joined."), user=User()) == (
        "<b>철수</b>가 들어왔습니다."
    )
    plural = translations.ngettext(
        "{0} file was deleted from {1}.", "{0} files were deleted from {1}.", 2
    )
    assert ko.format(plural, 2, "서울") == "서울에서 파일 2개를 지웠습니다."
    assert ko.format(translations.pgettext("alarm", "{name} is full."), name="디스크") == (
        "디스크가 가득 찼습니다."
    )
    # 번역이 없으면 원문이 그대로 온다. 조사가 없으므로 str.format과 같다
    assert ko.format(_("Hello, {name}!"), name="철수") == "Hello, 철수!"


def test_calling_code_works_for_other_languages() -> None:
    source = 'msgid "{name} bought {item}."\nmsgstr "{name} hat {item} gekauft."'
    _ = load(HEADER + "\n" + source).gettext
    assert eunneun.format(_("{name} bought {item}."), name="Kim", item="Brot") == (
        "Kim hat Brot gekauft."
    )


def test_example_in_the_readme() -> None:
    (example,) = re.findall(r"```po\n(.*?)```", README.read_text(encoding="utf-8"), re.DOTALL)
    _ = load(HEADER + "\n" + example).gettext
    text = eunneun.format(_("{name} bought {item}."), name="영희", item="사과")
    assert text == "영희는 사과를 샀습니다."
    assert "#, no-python-brace-format" in example


# ── msgfmt --check-format ───────────────────────────────────────────────────


def find_msgfmt() -> str:
    path = shutil.which("msgfmt")
    if path is None:
        # GitHub Actions의 Linux 작업은 gettext를 설치한다. 건너뛰면 검사가 빠진 것을 알 수 없다
        if os.environ.get("CI") and sys.platform == "linux":
            pytest.fail("CI의 Linux 작업에는 msgfmt가 있어야 한다")
        pytest.skip("msgfmt가 없다")
    return path


def check_format(source: str, directory: Path) -> "subprocess.CompletedProcess[str]":
    catalog = directory / "ko.po"
    catalog.write_text(source, encoding="utf-8", newline="\n")
    return subprocess.run(
        [find_msgfmt(), "--check-format", "--output-file", str(directory / "ko.mo"), str(catalog)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "LC_ALL": "C", "LANGUAGE": ""},
    )


@pytest.mark.parametrize(
    "msgstr", ["{name:은} {item:을} 샀습니다.", "<b>{name}</b>{~:은} {item} 구매"], ids=ascii
)
def test_msgfmt_rejects_josa_unless_the_check_is_off(msgstr: str, tmp_path: Path) -> None:
    # xgettext는 {name}이 든 원문에 python-brace-format 플래그를 붙인다
    checked = check_format(
        HEADER + ENTRY.format(flags="python-brace-format", msgstr=msgstr), tmp_path
    )
    assert checked.returncode != 0
    assert "Python brace format string" in checked.stderr
    # 소스에 `# xgettext: no-python-brace-format` 주석을 달면 이 플래그가 붙는다
    source = HEADER + ENTRY.format(flags="no-python-brace-format", msgstr=msgstr)
    passed = check_format(source, tmp_path)
    assert passed.returncode == 0, passed.stderr
    with open(tmp_path / "ko.mo", "rb") as file:
        translated = gettext.GNUTranslations(file).gettext("{name} bought {item}.")
    assert translated == msgstr == load(source).gettext("{name} bought {item}.")
    assert eunneun.format(translated, name="책", item="사과").startswith(("책은", "<b>책</b>은"))


def test_msgfmt_accepts_a_translation_without_josa(tmp_path: Path) -> None:
    source = HEADER + ENTRY.format(flags="python-brace-format", msgstr="{name}: {item} 구매")
    assert check_format(source, tmp_path).returncode == 0
