#!/usr/bin/env python3
"""Markdown → HWPX 변환기.

Usage:
    python md2hwpx.py <input.md> <output.hwpx> [--template path.hwpx] [--table-style career|table]

- 기본 템플릿: assets/templates/career_base.hwpx
- --table-style table 옵션: table_style.hwpx의 테이블 포맷(너비 48254, 행 높이 1902) 적용
- --template: 사용자 제공 HWPX 템플릿의 header.xml을 재사용

주요 원칙:
- linesegarray를 절대 생성하지 않는다 (한컴이 재계산)
- 템플릿의 charPr/paraPr/borderFill ID를 그대로 사용
- 불릿 계층: 0-space indent → □, 2-space → o, 4-space → -
- Korean 인코딩 UTF-8 유지
"""
import argparse, html, os, re, sys, zipfile
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
DEFAULT_TEMPLATE = SKILL_DIR / "assets" / "templates" / "career_base.hwpx"

NS = (
    'xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" '
    'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph" '
    'xmlns:hp10="http://www.hancom.co.kr/hwpml/2016/paragraph" '
    'xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
    'xmlns:hc="http://www.hancom.co.kr/hwpml/2011/core" '
    'xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head" '
    'xmlns:hhs="http://www.hancom.co.kr/hwpml/2011/history" '
    'xmlns:hm="http://www.hancom.co.kr/hwpml/2011/master-page" '
    'xmlns:hpf="http://www.hancom.co.kr/schema/2011/hpf" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:opf="http://www.idpf.org/2007/opf/" '
    'xmlns:ooxmlchart="http://www.hancom.co.kr/hwpml/2016/ooxmlchart" '
    'xmlns:hwpunitchar="http://www.hancom.co.kr/hwpml/2016/HwpUnitChar" '
    'xmlns:epub="http://www.idpf.org/2007/ops" '
    'xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"'
)

# 스타일 프리셋 (Career.hwpx 본문 + 테이블양식 기준 표)
#
# 본문은 Career.hwpx ID를 사용하고,
# 테이블은 테이블양식.hwpx 기준 치수(너비 48254, 행 높이 1902, 2열 11392+36862)를
# 기본값으로 적용한다. 이것이 앞으로의 기본 포맷이다.
STYLE_CAREER = {
    "cpr_body": "16", "cpr_title": "18", "cpr_section": "20", "cpr_bullet": "23",
    "cpr_tbl_hdr": "8", "cpr_tbl_data": "9",
    "ppr_body": "0",
    "ppr_tbl_center": "20",   # Career의 CENTER
    "ppr_tbl_left": "21",     # Career의 LEFT
    "tbl_width": 48254,       # 테이블양식 기준
    "tbl_row_height": 1902,   # 테이블양식 기준
    "tbl_2col_left_width": 11392,   # 2열 테이블의 좌측 컬럼 폭
    "border_fill": "3",
}
# 호환성 유지: STYLE_TABLE은 기본과 동일 (deprecated)
STYLE_TABLE = dict(STYLE_CAREER)

_pid_counter = [0]
def new_pid():
    _pid_counter[0] += 1
    return str(2147483648 + _pid_counter[0])

def esc(t):
    return html.escape(t, quote=False)

SEC_PR = (
    '<hp:secPr id="" textDirection="HORIZONTAL" spaceColumns="1134" tabStop="8000" '
    'tabStopVal="4000" tabStopUnit="HWPUNIT" outlineShapeIDRef="1" memoShapeIDRef="0" '
    'textVerticalWidthHead="0" masterPageCnt="0">'
    '<hp:grid lineGrid="0" charGrid="0" wonggojiFormat="0"/>'
    '<hp:startNum pageStartsOn="BOTH" page="0" pic="0" tbl="0" equation="0"/>'
    '<hp:visibility hideFirstHeader="0" hideFirstFooter="0" hideFirstMasterPage="0" '
    'border="SHOW_ALL" fill="SHOW_ALL" hideFirstPageNum="0" hideFirstEmptyLine="0" showLineNumber="0"/>'
    '<hp:lineNumberShape restartType="0" countBy="0" distance="0" startNumber="0"/>'
    '<hp:pagePr landscape="WIDELY" width="59528" height="84186" gutterType="LEFT_ONLY">'
    '<hp:margin header="4252" footer="4252" gutter="0" left="5500" right="6028" top="5668" bottom="4252"/>'
    '</hp:pagePr>'
    '<hp:footNotePr><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/>'
    '<hp:noteLine length="-1" type="SOLID" width="0.12 mm" color="#000000"/>'
    '<hp:noteSpacing betweenNotes="283" belowLine="567" aboveLine="850"/>'
    '<hp:numbering type="CONTINUOUS" newNum="1"/><hp:placement place="EACH_COLUMN" beneathText="0"/>'
    '</hp:footNotePr>'
    '<hp:endNotePr><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/>'
    '<hp:noteLine length="14692344" type="SOLID" width="0.12 mm" color="#000000"/>'
    '<hp:noteSpacing betweenNotes="0" belowLine="567" aboveLine="850"/>'
    '<hp:numbering type="CONTINUOUS" newNum="1"/><hp:placement place="END_OF_DOCUMENT" beneathText="0"/>'
    '</hp:endNotePr>'
    '<hp:pageBorderFill type="BOTH" borderFillIDRef="1" textBorder="PAPER" headerInside="0" footerInside="0" fillArea="PAPER">'
    '<hp:offset left="1417" right="1417" top="1417" bottom="1417"/></hp:pageBorderFill>'
    '<hp:pageBorderFill type="EVEN" borderFillIDRef="1" textBorder="PAPER" headerInside="0" footerInside="0" fillArea="PAPER">'
    '<hp:offset left="1417" right="1417" top="1417" bottom="1417"/></hp:pageBorderFill>'
    '<hp:pageBorderFill type="ODD" borderFillIDRef="1" textBorder="PAPER" headerInside="0" footerInside="0" fillArea="PAPER">'
    '<hp:offset left="1417" right="1417" top="1417" bottom="1417"/></hp:pageBorderFill>'
    '</hp:secPr>'
    '<hp:ctrl><hp:colPr id="" type="NEWSPAPER" layout="LEFT" colCount="1" sameSz="1" sameGap="0"/></hp:ctrl>'
)


def make_paragraph(text, cpr, ppr="0", bold=False, first=False):
    pid = new_pid()
    b = ' bold="1"' if bold else ''
    sp = SEC_PR if first else ''
    return (f'<hp:p id="{pid}" paraPrIDRef="{ppr}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
            f'<hp:run charPrIDRef="{cpr}"{b}>{sp}<hp:t>{esc(text)}</hp:t></hp:run></hp:p>')


def make_empty(ppr="0", cpr="16"):
    pid = new_pid()
    return (f'<hp:p id="{pid}" paraPrIDRef="{ppr}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
            f'<hp:run charPrIDRef="{cpr}"/></hp:p>')


def make_table(headers, rows, style):
    nc = len(headers)
    tw = style["tbl_width"]
    rh = style["tbl_row_height"]
    border_fill = style["border_fill"]
    cpr_hdr, cpr_data = style["cpr_tbl_hdr"], style["cpr_tbl_data"]
    ppr_center, ppr_left = style["ppr_tbl_center"], style["ppr_tbl_left"]

    left2 = style.get("tbl_2col_left_width", 11392)
    if nc == 2:
        cws = [left2, tw - left2]
    else:
        cw = tw // nc
        cws = [cw] * nc
        cws[-1] += tw - cw * nc

    nr = 1 + len(rows)
    pid = new_pid()
    tid = new_pid()

    t = (f'<hp:p id="{pid}" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
         f'<hp:run charPrIDRef="{style["cpr_body"]}">'
         f'<hp:tbl id="{tid}" zOrder="0" numberingType="TABLE" textWrap="TOP_AND_BOTTOM" '
         f'textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" pageBreak="CELL" repeatHeader="0" '
         f'rowCnt="{nr}" colCnt="{nc}" cellSpacing="0" borderFillIDRef="{border_fill}" noAdjust="0">'
         f'<hp:sz width="{tw}" widthRelTo="ABSOLUTE" height="{rh*nr}" heightRelTo="ABSOLUTE" protect="0"/>'
         f'<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" '
         f'vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
         f'<hp:outMargin left="0" right="0" top="0" bottom="0"/>'
         f'<hp:inMargin left="0" right="0" top="0" bottom="0"/>')

    # 헤더 행: CENTER
    t += '<hp:tr>'
    for i, h in enumerate(headers):
        cp = new_pid()
        t += (f'<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="{border_fill}">'
              f'<hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="CENTER" '
              f'linkListIDRef="0" linkListNextIDRef="0" textWidth="0" textHeight="0" hasTextRef="0" hasNumRef="0">'
              f'<hp:p id="{cp}" paraPrIDRef="{ppr_center}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
              f'<hp:run charPrIDRef="{cpr_hdr}"><hp:t>{esc(h)}</hp:t></hp:run></hp:p>'
              f'</hp:subList>'
              f'<hp:cellAddr colAddr="{i}" rowAddr="0"/>'
              f'<hp:cellSpan colSpan="1" rowSpan="1"/>'
              f'<hp:cellSz width="{cws[i]}" height="{rh}"/>'
              f'<hp:cellMargin left="0" right="0" top="0" bottom="0"/>'
              f'</hp:tc>')
    t += '</hp:tr>'

    # 데이터 행
    for ri, row in enumerate(rows):
        t += '<hp:tr>'
        for ci in range(nc):
            cell = str(row[ci] if ci < len(row) else '').strip()
            cp = new_pid()
            if ci == 0:
                cpr, ppr = cpr_hdr, ppr_center
            else:
                is_num = bool(re.match(r'^[\d,\.\-%xX\s/\(\)~]+$', cell))
                is_short = len(cell) < 20
                if nc == 2:
                    cpr, ppr = cpr_data, ppr_left
                elif is_num or is_short:
                    cpr, ppr = cpr_data, ppr_center
                else:
                    cpr, ppr = cpr_data, ppr_left
            t += (f'<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="{border_fill}">'
                  f'<hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="CENTER" '
                  f'linkListIDRef="0" linkListNextIDRef="0" textWidth="0" textHeight="0" hasTextRef="0" hasNumRef="0">'
                  f'<hp:p id="{cp}" paraPrIDRef="{ppr}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
                  f'<hp:run charPrIDRef="{cpr}"><hp:t>{esc(cell)}</hp:t></hp:run></hp:p>'
                  f'</hp:subList>'
                  f'<hp:cellAddr colAddr="{ci}" rowAddr="{ri+1}"/>'
                  f'<hp:cellSpan colSpan="1" rowSpan="1"/>'
                  f'<hp:cellSz width="{cws[ci]}" height="{rh}"/>'
                  f'<hp:cellMargin left="0" right="0" top="0" bottom="0"/>'
                  f'</hp:tc>')
        t += '</hp:tr>'

    t += '</hp:tbl></hp:run></hp:p>'
    return t


def clean_inline(t):
    """Strip markdown inline markers. Bold/italic splitting not yet supported."""
    t = re.sub(r'\*\*([^*]+)\*\*', r'\1', t)
    t = re.sub(r'\*([^*]+)\*', r'\1', t)
    t = re.sub(r'`([^`]+)`', r'\1', t)
    return t


def parse_markdown(md):
    """Return list of (type, content) tuples."""
    lines = md.split('\n')
    paras = []
    in_code = False
    code_buf = []
    in_tbl = False
    tbl_h, tbl_r = [], []

    for line in lines:
        s = line.strip()

        # Code blocks
        if s.startswith('```'):
            if in_code:
                for cl in code_buf:
                    paras.append(('code', cl))
                if code_buf:
                    paras.append(('empty', ''))
                code_buf = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_buf.append(line)
            continue

        # Tables
        if '|' in s and s.startswith('|'):
            cells = [clean_inline(c.strip()) for c in s.split('|')[1:-1]]
            if not in_tbl:
                tbl_h = cells
                in_tbl = True
            elif all(set(c) <= set('-: ') for c in cells):
                pass  # separator
            else:
                tbl_r.append(cells)
            continue
        elif in_tbl:
            if tbl_h:
                paras.append(('table', (tbl_h, tbl_r)))
            tbl_h, tbl_r = [], []
            in_tbl = False

        # Empty
        if not s:
            if paras and paras[-1][0] != 'empty':
                paras.append(('empty', ''))
            continue

        # Headings
        if s.startswith('# ') and not s.startswith('## '):
            paras.append(('title', clean_inline(s[2:]))); continue
        if s.startswith('## ') and not s.startswith('### '):
            paras.append(('h1', clean_inline(s[3:]))); continue
        if s.startswith('### ') and not s.startswith('#### '):
            paras.append(('h2', clean_inline(s[4:]))); continue
        if s.startswith('#### '):
            paras.append(('h3', clean_inline(s[5:]))); continue

        # Bullets with indent detection
        indent = len(line) - len(line.lstrip())
        if s.startswith('- ') or s.startswith('* '):
            txt = clean_inline(s[2:])
            if indent >= 4:
                paras.append(('bullet2', txt))
            elif indent >= 2:
                paras.append(('bullet1', txt))
            else:
                paras.append(('bullet0', txt))
            continue

        # Numbered lists
        m = re.match(r'^(\d+)\.\s+(.*)', s)
        if m:
            paras.append(('numbered', f'{m.group(1)}. {clean_inline(m.group(2))}'))
            continue

        # Pre-formatted bullet chars
        if s.startswith('□ '):
            paras.append(('bullet0', clean_inline(s[2:]))); continue
        if s.startswith('o ') and indent >= 2:
            paras.append(('bullet1', clean_inline(s[2:]))); continue

        paras.append(('body', clean_inline(s)))

    if in_tbl and tbl_h:
        paras.append(('table', (tbl_h, tbl_r)))
    return paras


def generate_section(paras, style):
    x = [f'<?xml version="1.0" encoding="UTF-8" standalone="yes" ?><hs:sec {NS}>']
    first = True
    for pt, ct in paras:
        if pt == 'empty':
            x.append(make_empty(style["ppr_body"], style["cpr_body"]))
        elif pt == 'title':
            x.append(make_paragraph(ct, style["cpr_title"], style["ppr_body"], bold=True, first=first)); first = False
        elif pt == 'h1':
            x.append(make_paragraph(ct, style["cpr_section"], style["ppr_body"], bold=True, first=first)); first = False
        elif pt in ('h2', 'h3'):
            x.append(make_paragraph(ct, style["cpr_body"], style["ppr_body"], bold=True, first=first)); first = False
        elif pt == 'bullet0':
            x.append(make_paragraph('□ ' + ct, style["cpr_bullet"], style["ppr_body"], first=first)); first = False
        elif pt == 'bullet1':
            x.append(make_paragraph('  o ' + ct, style["cpr_body"], style["ppr_body"], first=first)); first = False
        elif pt == 'bullet2':
            x.append(make_paragraph('    - ' + ct, style["cpr_body"], style["ppr_body"], first=first)); first = False
        elif pt == 'numbered':
            x.append(make_paragraph(ct, style["cpr_body"], style["ppr_body"], first=first)); first = False
        elif pt == 'code':
            x.append(make_paragraph(ct, style["cpr_tbl_data"], style["ppr_body"], first=first)); first = False
        elif pt == 'table':
            h, r = ct
            x.append(make_table(h, r, style))
        else:
            x.append(make_paragraph(ct, style["cpr_body"], style["ppr_body"], first=first)); first = False
    x.append(make_empty(style["ppr_body"], style["cpr_body"]))
    x.append('</hs:sec>')
    return ''.join(x)


def build_hwpx(md_path, out_path, template_path, style):
    with open(md_path, 'r', encoding='utf-8') as f:
        md = f.read()
    paras = parse_markdown(md)
    section = generate_section(paras, style)

    with zipfile.ZipFile(template_path, 'r') as z:
        hdr = z.read('Contents/header.xml').decode('utf-8')
    hdr = re.sub(r'secCnt="\d+"', 'secCnt="1"', hdr)

    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
    title = Path(md_path).stem

    content_hpf = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
        f'<opf:package {NS} version="" unique-identifier="" id="">'
        f'<opf:metadata><opf:title>{esc(title)}</opf:title>'
        f'<opf:language>ko</opf:language>'
        f'<opf:meta name="creator" content="text">hwp-skill</opf:meta>'
        f'<opf:meta name="CreatedDate" content="text">{now}</opf:meta>'
        f'<opf:meta name="ModifiedDate" content="text">{now}</opf:meta>'
        f'</opf:metadata>'
        f'<opf:manifest>'
        f'<opf:item id="header" href="Contents/header.xml" media-type="application/xml"/>'
        f'<opf:item id="section0" href="Contents/section0.xml" media-type="application/xml"/>'
        f'<opf:item id="settings" href="settings.xml" media-type="application/xml"/>'
        f'</opf:manifest>'
        f'<opf:spine><opf:itemref idref="header"/><opf:itemref idref="section0" linear="yes"/></opf:spine>'
        f'</opf:package>'
    )
    version_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
        '<hv:HCFVersion xmlns:hv="http://www.hancom.co.kr/hwpml/2011/version" '
        'tagetApplication="WORDPROCESSOR" major="5" minor="1" micro="0" buildNumber="1" '
        'os="1" xmlVersion="1.4" application="Hancom Office Hangul" appVersion="11, 0, 0, 8523 WIN32LEWindows_10"/>'
    )
    settings_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
        '<ha:HWPApplicationSetting xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" '
        'xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0">'
        '<ha:CaretPosition listIDRef="0" paraIDRef="0" pos="0"/>'
        '</ha:HWPApplicationSetting>'
    )
    container_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
        '<ocf:container xmlns:ocf="urn:oasis:names:tc:opendocument:xmlns:container" '
        'xmlns:hpf="http://www.hancom.co.kr/schema/2011/hpf"><ocf:rootfiles>'
        '<ocf:rootfile full-path="Contents/content.hpf" media-type="application/hwpml-package+xml"/>'
        '<ocf:rootfile full-path="Preview/PrvText.txt" media-type="text/plain"/>'
        '<ocf:rootfile full-path="META-INF/container.rdf" media-type="application/rdf+xml"/>'
        '</ocf:rootfiles></ocf:container>'
    )
    manifest_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
        '<odf:manifest xmlns:odf="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>'
    )
    container_rdf = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about=""><ns0:hasPart xmlns:ns0="http://www.hancom.co.kr/hwpml/2016/meta/pkg#" '
        'rdf:resource="Contents/header.xml"/></rdf:Description>'
        '<rdf:Description rdf:about="Contents/header.xml">'
        '<rdf:type rdf:resource="http://www.hancom.co.kr/hwpml/2016/meta/pkg#HeaderFile"/></rdf:Description>'
        '<rdf:Description rdf:about=""><ns0:hasPart xmlns:ns0="http://www.hancom.co.kr/hwpml/2016/meta/pkg#" '
        'rdf:resource="Contents/section0.xml"/></rdf:Description>'
        '<rdf:Description rdf:about="Contents/section0.xml">'
        '<rdf:type rdf:resource="http://www.hancom.co.kr/hwpml/2016/meta/pkg#SectionFile"/></rdf:Description>'
        '</rdf:RDF>'
    )

    # Preview text
    pvt_lines = [title]
    for pt, ct in paras[:80]:
        if pt not in ('empty', 'table'):
            if isinstance(ct, str):
                pvt_lines.append(ct)
    pvt = '\n'.join(pvt_lines)[:2000]

    with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        # mimetype MUST be first and uncompressed
        zf.writestr('mimetype', 'application/hwp+zip', compress_type=zipfile.ZIP_STORED)
        zf.writestr('version.xml', version_xml)
        zf.writestr('settings.xml', settings_xml)
        zf.writestr('Contents/header.xml', hdr)
        zf.writestr('Contents/section0.xml', section)
        zf.writestr('Contents/content.hpf', content_hpf)
        zf.writestr('META-INF/container.xml', container_xml)
        zf.writestr('META-INF/manifest.xml', manifest_xml)
        zf.writestr('META-INF/container.rdf', container_rdf)
        zf.writestr('Preview/PrvText.txt', pvt)

    return paras, section


def main():
    ap = argparse.ArgumentParser(description="Markdown → HWPX 변환기")
    ap.add_argument("input", help="입력 마크다운 파일")
    ap.add_argument("output", help="출력 HWPX 파일 경로")
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE),
                    help=f"사용할 HWPX 템플릿 (기본값: career_base.hwpx)")
    ap.add_argument("--table-style", choices=["career", "table"], default="career",
                    help="테이블 스타일 프리셋 (career=기본, table=확장 테이블)")
    args = ap.parse_args()

    if not os.path.exists(args.input):
        sys.exit(f"입력 파일이 존재하지 않습니다: {args.input}")
    if not os.path.exists(args.template):
        sys.exit(f"템플릿이 존재하지 않습니다: {args.template}")

    style = STYLE_TABLE if args.table_style == "table" else STYLE_CAREER

    os.makedirs(os.path.dirname(os.path.abspath(args.output)) or ".", exist_ok=True)
    paras, section = build_hwpx(args.input, args.output, args.template, style)

    sz = os.path.getsize(args.output)
    from collections import Counter
    stats = Counter(pt for pt, _ in paras)
    linesegs = section.count('linesegarray')

    print(f"✅ 생성 완료: {args.output} ({sz:,} bytes)")
    print(f"   템플릿: {args.template}")
    print(f"   테이블 스타일: {args.table_style} (너비 {style['tbl_width']}, 행 높이 {style['tbl_row_height']})")
    print(f"   단락 수: {len(paras)}")
    print(f"   linesegarray: {linesegs} (반드시 0이어야 함)")
    for t, c in stats.most_common():
        print(f"   - {t}: {c}")


if __name__ == "__main__":
    main()
