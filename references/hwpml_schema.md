# HWPML XML 스키마 참조

한컴오피스 한글 HWPML 2011/2016 스키마의 핵심 구조 요약. md2hwpx.py 내부 구현의 근거이며, 커스텀 XML 작성 시 참고한다.

## HWPX 파일 구조 (ZIP 아카이브)

```
<filename>.hwpx (ZIP)
├── mimetype                      ← 반드시 첫 항목, 압축 없이 저장 (ZIP_STORED)
├── version.xml                   ← 엔진 버전 메타
├── settings.xml                  ← 앱 설정 (캐럿 위치 등)
├── Contents/
│   ├── header.xml                ← 폰트/charPr/paraPr/borderFill/스타일 정의
│   ├── section0.xml              ← 본문 (단락, 테이블 등)
│   └── content.hpf               ← OPF 매니페스트 (title, language, manifest, spine)
├── META-INF/
│   ├── container.xml             ← OCF 루트파일 리스트
│   ├── manifest.xml              ← ODF 매니페스트 (빈 값 허용)
│   └── container.rdf             ← 파일 유형 RDF
└── Preview/
    └── PrvText.txt               ← 미리보기 텍스트
```

**치명 실수 방지**
- `mimetype`은 항상 첫 ZIP 엔트리이며 `ZIP_STORED`로 저장 (압축 금지)
- `mimetype` 내용은 정확히 `application/hwp+zip`
- UTF-8 BOM 금지

## 네임스페이스

```
hp  - paragraph
hs  - section
hh  - head
hc  - core
hpf - package
opf - OPF (ebook 패키지)
ocf - OCF container
```

모든 섹션 XML의 루트에는 아래 NS 선언을 포함한다. (md2hwpx.py의 `NS` 상수 참조)

## 단락 구조

```xml
<hp:p id="2147483649" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
    <hp:run charPrIDRef="16">
        <hp:t>본문 텍스트</hp:t>
    </hp:run>
</hp:p>
```

- `id`: 고유 ID (signed int32 범위)
- `paraPrIDRef`: header.xml의 paraPr ID 참조
- `charPrIDRef`: header.xml의 charPr ID 참조
- `<hp:run>`을 여러 개 두면 한 단락에서 부분별로 다른 스타일을 줄 수 있음 (bold/italic 등)

## linesegarray 금지 규칙

```xml
<hp:p ...>
    <hp:run ...>
        <hp:t>...</hp:t>
        <hp:linesegarray>   ← 이 부분은 절대 직접 생성하지 말 것
            <hp:lineseg textpos="0" vertpos="0" .../>
        </hp:linesegarray>
    </hp:run>
</hp:p>
```

linesegarray는 한컴이 텍스트를 렌더링할 때 계산하는 줄바꿈 캐시이다. 코드로 하드코딩하면 줄바꿈 좌표가 실제 폰트/페이지 너비와 어긋나 **텍스트가 겹쳐 표시되는 심각한 버그**가 발생한다. 한컴은 파일 열기 시 linesegarray가 없으면 자동 계산하므로, 항상 생략한다.

## 테이블 구조

```xml
<hp:p id="..." paraPrIDRef="0" ...>
    <hp:run charPrIDRef="16">
        <hp:tbl id="..." zOrder="0" numberingType="TABLE"
                textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES"
                rowCnt="3" colCnt="2" cellSpacing="0"
                borderFillIDRef="3" noAdjust="0">
            <hp:sz width="47971" widthRelTo="ABSOLUTE" height="2400" heightRelTo="ABSOLUTE" protect="0"/>
            <hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1"
                    allowOverlap="0" holdAnchorAndSO="0"
                    vertRelTo="PARA" horzRelTo="COLUMN"
                    vertAlign="TOP" horzAlign="LEFT"
                    vertOffset="0" horzOffset="0"/>
            <hp:outMargin left="0" right="0" top="0" bottom="0"/>
            <hp:inMargin left="0" right="0" top="0" bottom="0"/>
            <hp:tr>
                <hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="3">
                    <hp:subList ...>
                        <hp:p id="..." paraPrIDRef="20" styleIDRef="0">
                            <hp:run charPrIDRef="8"><hp:t>셀 내용</hp:t></hp:run>
                        </hp:p>
                    </hp:subList>
                    <hp:cellAddr colAddr="0" rowAddr="0"/>
                    <hp:cellSpan colSpan="1" rowSpan="1"/>
                    <hp:cellSz width="23985" height="800"/>
                    <hp:cellMargin left="0" right="0" top="0" bottom="0"/>
                </hp:tc>
            </hp:tr>
        </hp:tbl>
    </hp:run>
</hp:p>
```

**테이블 작성 규칙**
- 테이블은 `<hp:p>` > `<hp:run>` > `<hp:tbl>` 계층 안에 배치한다 (루트에 `<hp:tbl>` 직접 배치 금지)
- `borderFillIDRef`는 테이블 요소와 각 셀에 동일하게 설정
- `cellMargin`/`outMargin`/`inMargin`을 모두 0으로 두면 정부 양식 형태의 타이트한 테이블이 됨
- `horzRelTo="COLUMN"`이면 테이블이 본문 컬럼 기준으로 배치됨 (문서의 기본값)
- 셀의 `<hp:subList>` 내 단락에도 `paraPrIDRef`를 명시해야 정렬이 제대로 적용됨

## 단위 (HWPUNIT)

HWPX의 모든 길이 단위는 HWPUNIT이다.
- 1 HWPUNIT ≈ 7,200 / 72pt (즉 100 HWPUNIT ≈ 1pt)
- A4 세로 한 페이지 너비 ≈ 59528
- 일반 본문 컬럼 너비 (여백 제외) ≈ 47971
- 양식형 테이블 너비 ≈ 48254

## style/charPr/paraPr 탐색

header.xml의 정의를 먼저 파악한 뒤 참조해야 한다. 각 템플릿마다 ID가 다르므로 다음 명령으로 확인한다.

```bash
python scripts/inspect_hwpx.py template.hwpx --show-styles
```

출력 예:
```
charPr 정의 (총 20개):
  id=8, height=800 (8pt)
  id=9, height=800 (8pt)
  id=16, height=1200 (12pt)
  id=18, height=1400 (14pt)
  id=20, height=1300 (13pt)
  id=23, height=1200 (12pt)
paraPr 정의 (총 24개):
  id=0, align=JUSTIFY
  id=20, align=CENTER
  id=21, align=LEFT
```

정의되지 않은 ID를 참조하면 한컴이 파일을 열 때 에러 또는 기본값으로 대체되어 포맷이 깨진다.

## 중요 참조 링크

- 한컴 HWPML 공식 스펙: https://www.hancom.com (공식 문서 배포)
- pyhwpx 라이브러리 (.hwpx 파서): https://pypi.org/project/pyhwpx/
- pyhwp (.hwp 파서): https://pypi.org/project/pyhwp/
