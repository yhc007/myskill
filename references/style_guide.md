# HWPX 스타일 가이드

이 문서는 번들된 두 템플릿(`career_base.hwpx`, `table_style.hwpx`)의 스타일 ID 매핑과 활용법을 정리한다.

## career_base.hwpx - 정부과제 문서 기본형

정부과제 제안서, 연구개발계획서, 공공 보고서 등에 적합한 포맷이다. 돋움체 본문 + 굴림 테이블 조합.

### 페이지 설정

| 속성 | 값 |
|------|-----|
| 용지 | A4 세로 |
| landscape | WIDELY (세로형이나 너비가 넓게 설정) |
| header 여백 | 4252 |
| footer 여백 | 4252 |
| left 여백 | 5500 |
| right 여백 | 6028 |
| top 여백 | 5668 |
| bottom 여백 | 4252 |

### 폰트 정의

| id | 폰트 | 용도 |
|----|------|------|
| 0 | 굴림 | |
| 1 | 돋움체 | |
| 2 | 함초롬돋움 | |
| 3 | 함초롬바탕 | |
| 4 | 돋움 | |

### charPr (문자 속성)

| id | 폰트 | 크기 | 본 스킬 사용 용도 |
|----|------|------|-------------------|
| 8 | 굴림 | 8pt | 테이블 헤더 셀 |
| 9 | 굴림 | 8pt | 테이블 데이터 셀 |
| 16 | 돋움체 | 12pt | 본문, 소제목, 불릿(하위) |
| 17 | 돋움체 | 12pt | 본문 alt |
| 18 | 돋움체 | 14pt | 문서 제목 |
| 20 | 돋움체 | 13pt | 절 제목 |
| 23 | 돋움체 | 12pt | □ 불릿 (상위) |

### paraPr (단락 속성)

| id | 정렬 | 행간 | 본 스킬 사용 용도 |
|----|------|------|-------------------|
| 0 | JUSTIFY | 160% | 본문 기본 |
| 20 | CENTER | 160% | 테이블 셀 CENTER |
| 21 | LEFT | 160% | 테이블 셀 LEFT (긴 텍스트) |

### borderFill (테두리/채움)

| id | 용도 |
|----|------|
| 1 | 페이지 테두리 |
| 2 | (특수) |
| 3 | 테이블 (실선 검정 0.12mm 사방) |

## table_style.hwpx - 테이블 강조형

키-값 형태의 2열 정보 박스 테이블이 필요할 때 쓴다. 페이지 여백이 더 좁고 테이블이 크다.

### 페이지 설정 (career_base와 차이)

| 속성 | career_base | table_style |
|------|-------------|-------------|
| header | 4252 | 2834 |
| footer | 4252 | 4252 |
| left/right | 5500/6028 | 5669/5669 (대칭) |
| top/bottom | 5668/4252 | 2834/2834 |

### 테이블 크기

| 속성 | career_base | table_style |
|------|-------------|-------------|
| 기본 너비 | 47971 | 48254 |
| 기본 행 높이 | 800 | 1902 |

## 스타일 선택 의사결정

| 문서 성격 | 권장 템플릿 | 옵션 |
|-----------|-------------|------|
| 정부과제 연구개발계획서 | career_base | `--table-style career` |
| 간단한 기술 보고서 | career_base | `--table-style career` |
| 정보 박스 중심 (카드형) | career_base | `--table-style table` |
| 사용자가 직접 양식 제공 | 사용자 템플릿 | `--template <path>` |

## 사용자 지정 템플릿 사용 가이드

기관이 공식 양식을 제공한 경우 그 양식을 직접 사용한다. 다음 절차를 따른다.

1. **템플릿 분석**
   ```bash
   python scripts/inspect_hwpx.py user_template.hwpx --show-styles
   ```
   charPr/paraPr ID를 확인한다.

2. **스타일 매핑 조정**
   md2hwpx.py의 STYLE_CAREER dict를 참고하여, 사용자 템플릿의 ID에 맞게 새 프리셋을 정의한다. 예:
   ```python
   STYLE_USER = {
       "cpr_body": "17",        # 사용자 템플릿의 본문 charPr
       "cpr_title": "20",       # 사용자 템플릿의 제목 charPr
       "cpr_section": "18",
       ...
   }
   ```

3. **변환 실행**
   ```bash
   python scripts/md2hwpx.py input.md output.hwpx --template user_template.hwpx
   ```

## 특수 상황별 스타일 팁

### 인라인 볼드/이탤릭 표현

md2hwpx.py는 현재 인라인 `**bold**`를 평문으로 스트립한다. 엄격히 볼드가 필요하다면 하나의 단락을 여러 `<hp:run>`으로 나눈다:

```xml
<hp:p ...>
    <hp:run charPrIDRef="16"><hp:t>일반 텍스트 </hp:t></hp:run>
    <hp:run charPrIDRef="16" bold="1"><hp:t>강조 부분</hp:t></hp:run>
    <hp:run charPrIDRef="16"><hp:t> 이어지는 텍스트</hp:t></hp:run>
</hp:p>
```

### 긴 테이블 셀 텍스트

셀 텍스트가 길면 LEFT 정렬 (paraPr 21)이 가독성에 유리하다. md2hwpx.py는 20자 미만/숫자 패턴을 CENTER로, 나머지를 LEFT로 자동 분기한다.

### 2열 키-값 테이블

`| 항목 | 내용 |` 형태의 2열 테이블은 좌측 폭 11392 + 우측 폭 36862로 고정 배치된다 (table_style.hwpx 관례). 이 구조는 정보 카드에 적합하다.
