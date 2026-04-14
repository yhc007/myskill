#!/usr/bin/env python3
"""HWPX 구조/스타일 검사 도구.

Usage:
    python inspect_hwpx.py file.hwpx [--show-styles]
"""
import argparse, re, sys, zipfile
from collections import Counter


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--show-styles", action="store_true", help="charPr/paraPr ID 상세 출력")
    args = ap.parse_args()

    try:
        with zipfile.ZipFile(args.file, 'r') as z:
            print(f"📦 {args.file}")
            print(f"{'파일':<35} {'크기 (bytes)':>15}")
            print("-" * 52)
            for n in z.namelist():
                info = z.getinfo(n)
                print(f"{n:<35} {info.file_size:>15,}")

            # section analysis
            print()
            for name in z.namelist():
                if name.startswith('Contents/section') and name.endswith('.xml'):
                    sec = z.read(name).decode('utf-8')
                    tbl_cnt = sec.count('<hp:tbl ')
                    p_cnt = sec.count('<hp:p ')
                    linesegs = sec.count('linesegarray')
                    bullets = sec.count('□')
                    print(f"📄 {name}")
                    print(f"   단락: {p_cnt}")
                    print(f"   테이블: {tbl_cnt}")
                    print(f"   □ 불릿: {bullets}")
                    print(f"   linesegarray: {linesegs} {'⚠️ 제거 권장' if linesegs > 0 else '✓ 없음'}")

                    # charPr/paraPr 사용 통계
                    cprs = Counter(re.findall(r'charPrIDRef="(\d+)"', sec))
                    pprs = Counter(re.findall(r'paraPrIDRef="(\d+)"', sec))
                    print(f"\n   charPr 사용 빈도 (상위 10):")
                    for cid, cnt in cprs.most_common(10):
                        print(f"     id={cid}: {cnt}")
                    print(f"\n   paraPr 사용 빈도 (상위 10):")
                    for pid, cnt in pprs.most_common(10):
                        print(f"     id={pid}: {cnt}")

            # header analysis
            if args.show_styles and 'Contents/header.xml' in z.namelist():
                hdr = z.read('Contents/header.xml').decode('utf-8')
                print(f"\n📚 header.xml ({len(hdr):,} chars)")

                charprs = re.findall(r'<hh:charPr id="(\d+)"[^>]*height="(\d+)"', hdr)
                print(f"\n   charPr 정의 (총 {len(charprs)}개):")
                for cid, h in charprs[:20]:
                    pt = int(h) / 100
                    print(f"     id={cid}, height={h} ({pt:.0f}pt)")

                paraprs = re.findall(
                    r'<hh:paraPr id="(\d+)"[^>]*>\s*<hh:align horizontal="(\w+)"', hdr)
                print(f"\n   paraPr 정의 (총 {len(paraprs)}개):")
                for pid, align in paraprs[:20]:
                    print(f"     id={pid}, align={align}")

                fonts = re.findall(r'<hh:font id="(\d+)" face="([^"]+)"', hdr)
                seen = set()
                print(f"\n   폰트 정의:")
                for fid, face in fonts:
                    key = (fid, face)
                    if key not in seen:
                        print(f"     id={fid}: {face}")
                        seen.add(key)

    except zipfile.BadZipFile:
        sys.exit(f"유효한 HWPX(ZIP) 파일이 아닙니다: {args.file}")
    except FileNotFoundError:
        sys.exit(f"파일을 찾을 수 없습니다: {args.file}")


if __name__ == "__main__":
    main()
