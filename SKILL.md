---
name: hwp
description: "Use this skill any time a Korean Hangul Word Processor file (.hwp or .hwpx) is involved — as input, output, or both. This includes creating HWPX documents from markdown, extracting text from HWP/HWPX files, generating Korean government R&D proposals (연구개발계획서, 사업계획서, 제안서), public sector reports, academic papers for Korean institutions, or any document that must be delivered in 한글(Hancom) format. Trigger whenever the user mentions '한글 파일', '한컴 문서', 'HWP', 'HWPX', '정부과제', '연구개발계획서', '사업계획서', '연구제안서', 'RFP 응답', or references a .hwp/.hwpx filename, even if the user doesn't explicitly say 'create HWP'. Use this skill proactively when the project context is a Korean government agency, public research institute, or Korean corporate deliverable. Do NOT use this skill for .docx (use docx skill), .pdf (use pdf skill), or English-language Word deliverables unless the user specifically requests HWP format."
license: Proprietary
---

# HWP/HWPX Creation and Editing Skill

## Overview

한글(Hancom Office 한글) files come in two formats:

- **`.hwp`** — legacy binary format (Compound Binary File Format)
- **`.hwpx`** — modern XML-based format (ZIP archive of HWPML XML files)

This skill focuses on creating and manipulating `.hwpx` files since they are programmatically accessible. For reading legacy `.hwp` files, the `pyhwp` library is used. Creating new HWP documents should always target `.hwpx` format, which modern Hancom Office fully supports.

## Quick Reference

| Task | Approach |
|------|----------|
| Convert markdown → HWPX | `python scripts/md2hwpx.py <input.md> <output.hwpx>` |
| Extract text from .hwp | `hwp5txt file.hwp` (requires `pip install pyhwp`) |
| Extract text from .hwpx | Unpack ZIP, read `Contents/section0.xml`, strip XML tags |
| Inspect HWPX structure | `python scripts/inspect_hwpx.py <file.hwpx>` |
| Use custom template | `md2hwpx.py --template <path/to/template.hwpx>` |

## Creating HWPX from Markdown

The primary workflow is markdown → HWPX. This works because HWPML has clean mappings for common markdown constructs (headings, bullets, tables, code blocks).

### Basic Usage

```bash
python scripts/md2hwpx.py input.md output.hwpx
```

By default this uses `assets/templates/career_base.hwpx` as the style base, which is a government-proposal-friendly format with:
- Page: A4, landscape (세로) with standard margins (left 5500, right 6028, top 5668, bottom 4252)
- Fonts: 돋움체 12pt (본문), 돋움체 14pt (제목), 돋움체 13pt (절 제목), 굴림 8pt (표)
- Bullet hierarchy: `□` (level 0) → `o` (level 1) → `-` (level 2)

### Template Selection

Two templates are bundled:

1. **`career_base.hwpx`** — full document template with rich body styles (제목/절제목/본문/불릿). Use this as the default base.
2. **`table_style.hwpx`** — table-focused template with emphasized table formatting (width 48254, row height 1902, borderFill 3). Use when the user wants specific table styling.

To use the table-focused template:
```bash
python scripts/md2hwpx.py input.md output.hwpx --table-style table
```

### Markdown Conventions Supported

```markdown
# Title (→ 돋움체 14pt bold)
## Section heading (→ 돋움체 13pt bold)
### Subsection (→ 돋움체 12pt bold)

Body paragraph (→ 돋움체 12pt)

- Bullet level 0 (→ "□ Bullet level 0")
  - Bullet level 1 (2-space indent → "  o Bullet level 1")
    - Bullet level 2 (4-space indent → "    - Bullet level 2")

1. Numbered item
2. Another numbered item

| Header A | Header B | Header C |
|----------|----------|----------|
| Cell 1   | Cell 2   | Cell 3   |

**bold** and `code` inline styles are stripped (HWPX inline runs are not yet auto-generated).
```

### Bullet Hierarchy — Critical for Korean Government Format

Korean proposal documents use a distinctive three-level bullet style:
- Level 0: `□ ` (empty square)
- Level 1: `  o ` (lowercase letter o, 2-space indent)
- Level 2: `    - ` (hyphen, 4-space indent)

The converter detects markdown bullet indentation (0/2/4 spaces) and applies this hierarchy automatically. Do not hand-insert the `□`/`o`/`-` characters in markdown — write plain `-` bullets with indentation and let the converter map them.

## Reading HWP/HWPX Files

### HWPX (modern format)

HWPX is a ZIP archive. To extract text without rendering:

```python
import zipfile, re
with zipfile.ZipFile('file.hwpx') as z:
    section = z.read('Contents/section0.xml').decode('utf-8')
text = re.sub(r'<[^>]+>', '', section)  # strip tags
```

For structured inspection, use the bundled helper:
```bash
python scripts/inspect_hwpx.py file.hwpx
```

This prints ZIP entries, table counts, paragraph counts, and style usage stats.

### HWP (legacy binary)

Install `pyhwp` once:
```bash
pip install pyhwp --break-system-packages
```

Then:
```bash
hwp5txt file.hwp           # plain text
hwp5html file.hwp --output out.html  # HTML with some formatting
```

Note: `pyhwp` scripts may be installed in `~/.local/bin`. Add this to PATH if needed.

## Critical Implementation Notes

Read `references/hwpml_schema.md` before writing custom HWPX XML. Key rules that prevent silent rendering bugs:

1. **NEVER emit `<hp:linesegarray>` elements when generating paragraphs programmatically.** This element is a rendering cache that Hancom Office recalculates on open. If you include it with hardcoded positions, text will overlap visually. Omit it entirely — the engine will populate it.

2. **`mimetype` must be the first entry in the ZIP and stored uncompressed** (`ZIP_STORED`). This is a ZIP archive invariant that Hancom Office enforces. Getting it wrong makes the file unopenable.

3. **Reuse a known-good `header.xml`**. The HWPML `header.xml` defines fonts, character properties (charPr), paragraph properties (paraPr), and border fills. Writing this from scratch is error-prone. Copy from a bundled template and only reference its existing IDs.

4. **Korean characters must be UTF-8 encoded in XML**. Use `html.escape()` carefully — it escapes `<`, `>`, `&` but leaves Korean intact. Never double-escape.

5. **Table cells must have `cellMargin` and `outMargin` all set to 0 and `horzRelTo="COLUMN"`** to match typical government format tables. Deviating causes unwanted cell padding.

## Style ID Reference (Career.hwpx base)

When calling `md2hwpx.py` with the default template, these style IDs are used:

| Style | charPr ID | paraPr ID | Use |
|-------|-----------|-----------|-----|
| Document title (#) | 18 | 0 | 돋움체 14pt bold |
| Section heading (##) | 20 | 0 | 돋움체 13pt bold |
| Subsection (###) | 16 | 0 | 돋움체 12pt bold |
| Body paragraph | 16 | 0 | 돋움체 12pt, JUSTIFY |
| □ bullet (level 0) | 23 | 0 | 돋움체 12pt |
| o bullet (level 1) | 16 | 0 | 돋움체 12pt with leading spaces |
| - bullet (level 2) | 16 | 0 | 돋움체 12pt with leading spaces |
| Table header cell | 8 | 20 | 굴림 8pt CENTER |
| Table data cell (number) | 9 | 20 | 굴림 8pt CENTER |
| Table data cell (text) | 9 | 21 | 굴림 8pt LEFT |

For deeper customization, see `references/style_guide.md`.

## Custom Templates

If the user provides their own .hwpx template (e.g., a government agency's official form), use it instead of the bundled base:

```bash
python scripts/md2hwpx.py input.md output.hwpx --template /path/to/user_template.hwpx
```

The script extracts `Contents/header.xml` from the template and reuses all its style definitions. Your markdown content must then map to style IDs that exist in that template.

To discover what IDs are defined in a template:
```bash
python scripts/inspect_hwpx.py template.hwpx --show-styles
```

## Workflow for Korean Government R&D Proposals

정부과제 연구개발계획서(R&D proposal) 작성은 본 skill의 대표 사용 사례입니다. 다음 순서를 따르세요.

1. **Gather requirements** — 공고문(RFP PDF), 양식 파일(.hwp/.hwpx), 수요기업 자료 등을 모두 확보한다.
2. **Write in markdown first** — 구조(## 1. 필요성 및 현황, ## 2. 과제 목표 등)를 마크다운으로 초안한다. 이 단계에서는 포맷 걱정 없이 내용에 집중한다.
3. **Use the user's template if provided** — 기관이 제공한 양식 파일이 있다면 `--template` 옵션으로 사용한다.
4. **Convert with md2hwpx.py** — 마크다운을 HWPX로 변환한다.
5. **Verify with inspect_hwpx.py** — 테이블 수, 단락 수, linesegarray 수(0이어야 함)를 확인한다.
6. **Open in Hancom Office** — 사용자가 실제 한컴에서 열어 렌더링을 확인한다. 깨지면 스타일 ID 매핑을 조정한다.

## Limitations

This skill focuses on generation from markdown and basic extraction. It does NOT currently handle:
- Inline bold/italic within paragraphs (emitted as plain text; manual `<hp:run>` split required)
- Images, footnotes, endnotes, page numbers, headers/footers
- Edit-in-place (round-trip) HWPX modification — always regenerate from markdown
- Tracked changes or comments

If these features are needed, document the gap and implement incrementally; do not overpromise to the user.

## Output Location

Save generated `.hwpx` files to the user's workspace folder (`/sessions/sleepy-intelligent-ritchie/mnt/Angel/` in Cowork, or the user's selected directory). Provide a `computer://` link to the output so the user can open it directly.
