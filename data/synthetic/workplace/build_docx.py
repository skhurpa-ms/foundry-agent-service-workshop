"""Build Word documents from the workplace memos for upload to SharePoint.

Microsoft 365 Copilot and Work IQ index Word documents reliably, so the facilitator
uploads .docx files rather than the Markdown sources. This script uses only the
standard library and writes one .docx per memo.

    python3 data/synthetic/workplace/build_docx.py <output-folder>
"""

import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

MEMOS = Path(__file__).resolve().parent / "memos"

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
</Relationships>"""

CORE = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:title>{title}</dc:title>
<dc:creator>Street Archive (synthetic workshop data)</dc:creator>
</cp:coreProperties>"""

DOCUMENT = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body>{body}<w:sectPr/></w:body>
</w:document>"""

_BOLD = re.compile(r"\*\*(.+?)\*\*")


def runs(text: str, size: int | None = None) -> str:
    size_xml = f'<w:sz w:val="{size}"/>' if size else ""
    out = []
    for index, part in enumerate(_BOLD.split(text)):
        if not part:
            continue
        bold = "<w:b/>" if index % 2 or size else ""
        props = f"<w:rPr>{bold}{size_xml}</w:rPr>" if bold or size_xml else ""
        out.append(f'<w:r>{props}<w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return "".join(out)


def paragraphs(markdown: str) -> tuple[str, str]:
    title = ""
    body = []
    block: list[str] = []

    def flush() -> None:
        if block:
            body.append(f"<w:p>{runs(' '.join(block))}</w:p>")
            block.clear()

    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            flush()
            title = stripped[2:]
            body.append(f"<w:p>{runs(title, size=32)}</w:p>")
        elif stripped.startswith(("- ", "> ")):
            flush()
            prefix = "\u2022 " if stripped.startswith("- ") else ""
            body.append(f"<w:p>{runs(prefix + stripped[2:])}</w:p>")
        elif not stripped:
            flush()
        elif line.startswith("  ") and body and not block:
            body[-1] = body[-1].replace("</w:p>", runs(" " + stripped) + "</w:p>")
        else:
            if stripped.startswith("**") and block:
                flush()
            block.append(stripped)
    flush()
    return title, "".join(body)


def build(source: Path, target: Path) -> None:
    title, body = paragraphs(source.read_text(encoding="utf-8"))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as docx:
        docx.writestr("[Content_Types].xml", CONTENT_TYPES)
        docx.writestr("_rels/.rels", RELS)
        docx.writestr("docProps/core.xml", CORE.format(title=escape(title)))
        docx.writestr("word/document.xml", DOCUMENT.format(body=body))


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("Usage: build_docx.py <output-folder>")
        return 2
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    for source in sorted(MEMOS.glob("*.md")):
        target = out / f"{source.stem}.docx"
        build(source, target)
        print(f"Wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
