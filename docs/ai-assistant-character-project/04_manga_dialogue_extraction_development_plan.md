# 3단계 개발 계획: 만화책 캐릭터별 대사 추출

## 1. 목표

EPUB, PDF, 이미지 폴더를 입력으로 받아 만화 페이지를 정리하고, 컷, 말풍선, OCR 텍스트, 화자 후보를 구조화한 뒤, 사람이 GUI에서 검수해 캐릭터별 대사를 순서대로 확정한다.

이 단계의 핵심 산출물은 자동 추출 결과가 아니라 `manga_dialogues_verified.jsonl`이다. 자동 모델은 검수 시간을 줄이기 위한 후보 생성기로 사용하고, 화자와 텍스트 타입의 최종 확정은 사람이 한다.

## 2. 완료 정의

3단계는 아래 조건을 만족하면 완료로 본다.

```text
[ ] EPUB, PDF, 이미지 폴더를 페이지 이미지로 정규화할 수 있다.
[ ] 페이지별 메타데이터가 manga_pages.jsonl에 저장된다.
[ ] 컷, 말풍선, OCR 텍스트 후보가 JSONL로 저장된다.
[ ] 말풍선별 reading_order가 계산된다.
[ ] 화자 후보와 근거가 manga_dialogue_candidates.jsonl에 저장된다.
[ ] GUI에서 텍스트, 타입, 화자를 검수하고 저장할 수 있다.
[ ] 검수 완료 결과가 manga_dialogues_verified.jsonl에 누적 저장된다.
[ ] 검수 완료 대사를 캐릭터별, 작품 순서별로 내보낼 수 있다.
[ ] 원본 이미지, PDF, EPUB, 처리 이미지가 Git에 포함되지 않는다.
[ ] 최소 샘플 데이터로 자동 테스트와 수동 검수 시나리오가 통과한다.
```

## 3. 전체 처리 흐름

```mermaid
flowchart TD
  A["입력 파일: EPUB / PDF / 이미지"] --> B["페이지 이미지 정규화"]
  B --> C["manga_pages.jsonl 생성"]
  C --> D["컷 감지"]
  D --> E["말풍선 / 텍스트 영역 감지"]
  E --> F["OCR 실행"]
  F --> G["읽기 순서 계산"]
  G --> H["캐릭터 / 얼굴 / 위치 후보 연결"]
  H --> I["화자 후보 생성"]
  I --> J["manga_dialogue_candidates.jsonl 생성"]
  J --> K["로컬 GUI 검수"]
  K --> L["manga_dialogues_verified.jsonl 저장"]
  L --> M["캐릭터별 대사 export"]
```

## 4. 저장소 구성

초기 개발은 아래 구조를 기준으로 한다.

```text
app/
  manga-reviewer/
    index.html
    app.js
    styles.css
manga_reviewer/
  server.py
  storage.py
  ingest.py
  page_extractors/
  detectors/
  ocr/
  ordering.py
  speaker.py
  export.py
docs/
  ai-assistant-character-project/
    04_manga_dialogue_extraction.md
    04_manga_dialogue_extraction_development_plan.md
examples/
  manga_review_demo/
tests/
data_raw/
data_processed/
characters/
evals/
```

현재 구현된 파일은 `server.py`, `storage.py`, `app/manga-reviewer/*`, 데모 데이터, 저장 테스트다. 다음 개발부터 `ingest.py`, `page_extractors`, `detectors`, `ocr`, `ordering.py`, `speaker.py`, `export.py`를 단계적으로 추가한다.

## 5. 데이터 원칙

원본과 파생 데이터를 반드시 분리한다.

```text
data_raw/       원본 EPUB, PDF, 이미지, 압축 파일
data_processed/ 페이지 이미지, 추출 JSONL, 검수 JSONL
characters/    작품별 캐릭터 목록
evals/         평가용 샘플과 품질 리포트
```

Git에는 코드, 문서, 직접 만든 샘플만 넣는다. `data_raw`, `data_processed`, 실제 검수 산출물은 Git에 넣지 않는다.

## 6. 공통 ID 규칙

ID는 재실행해도 가능하면 안정적으로 유지한다.

```text
work_id: work_001
volume_id: vol_001
chapter_id: ch_001
page_id: manga_page_000001
panel_id: panel_000001
bubble_id: bubble_000001
dialogue_id: dlg_000001
character_id: character_001
```

페이지 번호와 읽기 순서가 바뀌면 검수 결과가 꼬이므로, 후보 생성기는 기존 `dialogue_id`를 보존하는 병합 전략을 가져야 한다.

## 7. 핵심 출력 파일

### 7.1 `manga_pages.jsonl`

페이지 이미지와 기본 메타데이터를 저장한다.

```json
{
  "page_id": "manga_page_000001",
  "work_id": "work_001",
  "volume": 1,
  "chapter": 1,
  "page_number": 1,
  "image_path": "data_processed/manga/work_001/vol_001/page_001.png",
  "width": 1600,
  "height": 2400,
  "reading_direction": "right_to_left",
  "rights_status": "personal_research_only"
}
```

### 7.2 `manga_panels.jsonl`

컷 영역을 저장한다. 자동 감지가 실패하면 페이지 전체를 하나의 패널로 저장한다.

```json
{
  "panel_id": "panel_000001",
  "page_id": "manga_page_000001",
  "bbox": {"x": 80, "y": 120, "w": 680, "h": 420},
  "confidence": 0.91,
  "source": "magi",
  "review_status": "auto"
}
```

### 7.3 `manga_speech_bubbles.jsonl`

말풍선 또는 텍스트 영역을 저장한다.

```json
{
  "bubble_id": "bubble_000001",
  "page_id": "manga_page_000001",
  "panel_id": "panel_000001",
  "bbox": {"x": 820, "y": 340, "w": 300, "h": 180},
  "tail_tip": {"x": 940, "y": 520},
  "confidence": 0.87,
  "source": "magi"
}
```

### 7.4 `manga_ocr_results.jsonl`

OCR 결과를 원본 후보로 저장한다.

```json
{
  "ocr_id": "ocr_000001",
  "bubble_id": "bubble_000001",
  "page_id": "manga_page_000001",
  "raw_text": "OCR 결과",
  "normalized_text": "OCR 결과",
  "ocr_confidence": 0.84,
  "language": "ja",
  "engine": "manga-ocr",
  "uncertain_text": []
}
```

### 7.5 `manga_dialogue_candidates.jsonl`

GUI 검수 대상이 되는 최종 후보 파일이다.

```json
{
  "dialogue_id": "dlg_000001",
  "work_id": "work_001",
  "page_id": "manga_page_000001",
  "panel_id": "panel_000001",
  "bubble_id": "bubble_000001",
  "reading_order": 1,
  "bbox": {"x": 820, "y": 340, "w": 300, "h": 180},
  "ocr_text": "OCR 결과",
  "text_type": "dialogue",
  "speaker_predicted": "character_001",
  "speaker_candidates": [
    {
      "character_id": "character_001",
      "confidence": 0.72,
      "evidence": ["nearest_face", "tail_direction"]
    }
  ],
  "speaker_verified": null,
  "review_status": "needs_review"
}
```

### 7.6 `manga_dialogues_verified.jsonl`

검수자가 확정한 최종 파일이다.

```json
{
  "dialogue_id": "dlg_000001",
  "work_id": "work_001",
  "page_id": "manga_page_000001",
  "panel_id": "panel_000001",
  "bubble_id": "bubble_000001",
  "reading_order": 1,
  "dialogue_text": "검수 완료 대사",
  "text_type": "dialogue",
  "speaker_predicted": "character_001",
  "speaker_verified": "character_001",
  "review_status": "reviewed",
  "reviewer_note": "",
  "reviewed_at": "2026-06-18T00:00:00Z",
  "rights_status": "personal_research_only"
}
```

## 8. 개발 단계

## 8.1 0단계: 프로젝트 기준선 정리

목표는 개발 중 데이터와 코드가 섞이지 않게 기반을 만드는 것이다.

작업:

```text
1. Git 저장소 초기화와 기본 브랜치 main 설정
2. .gitignore에 data_raw, data_processed, PDF, EPUB, 압축 파일 제외
3. README에 실행 방법과 데이터 위치 작성
4. 샘플 데이터는 직접 만든 이미지와 짧은 가짜 대사만 사용
5. 테스트 실행 명령 정리
```

완료 기준:

```text
[ ] git status에서 원본 데이터가 추적되지 않는다.
[ ] 데모 GUI가 로컬에서 열린다.
[ ] python -m unittest discover가 통과한다.
```

현재 상태:

```text
기본 GUI, 서버, 저장 로직, 데모 데이터, 테스트는 구현됨.
```

## 8.2 1단계: 입력 파일 수집과 작품 메타데이터 작성

목표는 어떤 파일을 처리하는지 명확히 기록하는 것이다.

입력:

```text
EPUB
PDF
이미지 폴더
CBZ 또는 ZIP 이미지 묶음
작품 정보
권/화 정보
캐릭터 목록
권리 상태
```

작업:

```text
1. work manifest 파일 형식 정의
2. 입력 경로, 작품명, 언어, 읽기 방향, 권리 상태 입력
3. characters.jsonl 템플릿 생성
4. 입력 파일 존재 여부와 확장자 검사
5. 같은 work_id로 재실행할 때 기존 처리 결과 보존 정책 정의
```

예상 명령:

```powershell
python -m manga_reviewer.ingest init-work `
  --work-id work_001 `
  --title "작품명" `
  --language ja `
  --reading-direction right_to_left `
  --source data_raw/manga/work_001/source.pdf
```

완료 기준:

```text
[ ] works.jsonl 또는 work_manifest.json이 생성된다.
[ ] characters/work_001/characters.jsonl이 생성된다.
[ ] 권리 상태가 unknown 또는 personal_research_only로 명시된다.
```

## 8.3 2단계: EPUB, PDF, 이미지 페이지 정규화

목표는 입력 형식과 상관없이 페이지 이미지를 같은 구조로 저장하는 것이다.

작업:

```text
1. PDF는 페이지별 PNG 또는 JPEG로 렌더링
2. EPUB는 내부 이미지 리소스 추출
3. 이미지 폴더는 파일명 기준 정렬
4. CBZ/ZIP은 압축을 안전하게 풀어 이미지 정렬
5. 페이지 회전, 해상도, 빈 페이지 여부 검사
6. manga_pages.jsonl 생성
```

구현 위치:

```text
manga_reviewer/page_extractors/pdf.py
manga_reviewer/page_extractors/epub.py
manga_reviewer/page_extractors/images.py
manga_reviewer/page_extractors/archive.py
```

출력:

```text
data_processed/manga/{work_id}/pages/page_000001.png
data_processed/manga/{work_id}/manga_pages.jsonl
```

완료 기준:

```text
[ ] PDF 1개를 페이지 이미지와 manga_pages.jsonl로 변환한다.
[ ] 이미지 폴더 1개를 manga_pages.jsonl로 변환한다.
[ ] EPUB 내부 이미지가 순서대로 추출된다.
[ ] 페이지 이미지의 width, height가 정확히 기록된다.
```

주의:

```text
EPUB은 책마다 내부 구조가 다르므로, 실패 시 사용자에게 수동 이미지 폴더 입력을 안내한다.
PDF가 스캔본이 아닌 텍스트 PDF여도 3단계에서는 우선 이미지 렌더링으로 통일한다.
```

## 8.4 3단계: 컷 감지

목표는 페이지 안의 패널을 찾고 말풍선의 소속 영역을 정하는 것이다.

우선순위:

```text
1. Magi 사용 가능 시 Magi 패널 감지 결과 사용
2. 실패하면 OpenCV 기반 단순 패널 감지 사용
3. 그래도 실패하면 페이지 전체를 panel_000001로 저장
```

작업:

```text
1. detector adapter 인터페이스 정의
2. Magi 결과를 내부 bbox 스키마로 변환
3. OpenCV fallback 구현
4. 패널 bbox가 페이지 밖으로 나가지 않도록 보정
5. panel_id와 page_id 연결
```

구현 위치:

```text
manga_reviewer/detectors/base.py
manga_reviewer/detectors/magi.py
manga_reviewer/detectors/simple_panels.py
```

완료 기준:

```text
[ ] panel bbox가 manga_panels.jsonl에 저장된다.
[ ] 패널이 0개면 페이지 전체 패널이 생성된다.
[ ] GUI 또는 디버그 이미지에서 패널 bbox를 확인할 수 있다.
```

## 8.5 4단계: 말풍선과 텍스트 영역 감지

목표는 OCR 대상 영역을 안정적으로 찾는 것이다.

우선순위:

```text
1. Magi 텍스트 박스 또는 말풍선 결과
2. comic-text-detector 또는 mokuro 계열 결과
3. PaddleOCR의 text detection 결과
4. 수동 bbox 입력 또는 GUI 보정
```

작업:

```text
1. 텍스트 영역 bbox 추출
2. 말풍선 bbox와 일반 배경 텍스트 bbox를 구분
3. bbox 중복 제거
4. 작은 잡음 박스 제거
5. panel_id 연결
6. speech bubble crop 저장 여부 결정
```

구현 위치:

```text
manga_reviewer/detectors/speech_bubbles.py
manga_reviewer/detectors/text_regions.py
```

완료 기준:

```text
[ ] 말풍선 후보가 manga_speech_bubbles.jsonl에 저장된다.
[ ] bbox가 GUI에서 페이지 이미지 위에 표시된다.
[ ] 말풍선이 아닌 효과음/간판 텍스트도 text_type 후보로 남길 수 있다.
```

## 8.6 5단계: OCR 실행

목표는 말풍선별 텍스트를 추출하는 것이다.

언어별 기본 엔진:

```text
일본어 만화: manga-ocr 우선, PaddleOCR 보조
한국어 만화: PaddleOCR 우선
영어 만화: PaddleOCR 또는 EasyOCR
혼합 언어: 언어별 엔진 후보를 모두 저장하고 검수에서 선택
```

작업:

```text
1. 말풍선 crop 생성
2. OCR 엔진 adapter 작성
3. raw_text와 normalized_text 분리
4. OCR confidence 저장
5. 줄바꿈, 공백, 세로쓰기 정규화
6. 불확실한 글자는 uncertain_text에 표시
```

구현 위치:

```text
manga_reviewer/ocr/base.py
manga_reviewer/ocr/manga_ocr.py
manga_reviewer/ocr/paddle.py
manga_reviewer/ocr/easyocr.py
manga_reviewer/ocr/normalize.py
```

완료 기준:

```text
[ ] 각 bubble_id에 OCR 결과가 연결된다.
[ ] OCR 실패 시 빈 텍스트와 오류 사유가 저장된다.
[ ] GUI에서 OCR 텍스트를 사람이 수정할 수 있다.
```

## 8.7 6단계: 읽기 순서 계산

목표는 페이지, 컷, 말풍선 순서를 작품의 읽기 방향에 맞게 계산하는 것이다.

지원 방향:

```text
right_to_left
left_to_right
top_to_bottom
custom
```

작업:

```text
1. 페이지 순서는 page_number 기준
2. 패널 순서는 reading_direction 기준으로 정렬
3. 말풍선은 패널 내부에서 y 그룹과 x 위치로 정렬
4. 일본식 페이지는 위에서 아래, 같은 줄은 오른쪽에서 왼쪽
5. 서양식 페이지는 위에서 아래, 같은 줄은 왼쪽에서 오른쪽
6. 웹툰은 top_to_bottom 기준
7. 애매한 경우 reading_order_confidence 낮게 표시
```

구현 위치:

```text
manga_reviewer/ordering.py
```

완료 기준:

```text
[ ] 모든 dialogue candidate에 reading_order가 있다.
[ ] GUI 목록이 reading_order 순서로 표시된다.
[ ] 검수자가 순서 오류를 발견할 수 있도록 ID와 페이지 정보가 보인다.
```

## 8.8 7단계: 화자 후보 추정

목표는 화자를 확정하지 않고 후보와 근거를 제안하는 것이다.

단서:

```text
말풍선 꼬리 방향
말풍선 주변 캐릭터 얼굴
컷 안의 캐릭터 위치
직전/직후 말풍선 흐름
호칭
말투
장면 문맥
캐릭터 목록과 별칭
```

우선순위:

```text
1. Magi/Magiv2의 대사-캐릭터 연결 결과
2. 얼굴/캐릭터 bbox와 말풍선 거리
3. 꼬리 방향 추정
4. 직전 화자와 대화 turn 패턴
5. 텍스트 기반 호칭/말투 힌트
6. 판단 불가 시 speaker_predicted=null
```

작업:

```text
1. character bbox 또는 face bbox 스키마 정의
2. speaker_candidates 배열 생성
3. confidence와 evidence 저장
4. unknown 후보를 정상 상태로 인정
5. 화자를 억지로 하나로 확정하지 않음
```

구현 위치:

```text
manga_reviewer/speaker.py
```

완료 기준:

```text
[ ] speaker_predicted 또는 speaker_candidates가 저장된다.
[ ] 근거가 evidence에 기록된다.
[ ] 확신이 낮으면 null 또는 unknown으로 남는다.
```

## 8.9 8단계: 대사 후보 병합

목표는 패널, 말풍선, OCR, 화자 후보를 하나의 검수 파일로 합치는 것이다.

작업:

```text
1. manga_pages, manga_panels, manga_speech_bubbles, manga_ocr_results 병합
2. text_type 기본값 추정
3. dialogue_id 생성
4. 기존 검수 결과가 있으면 보존
5. 누락 필드 검사
6. manga_dialogue_candidates.jsonl 저장
```

구현 위치:

```text
manga_reviewer/pipeline.py
```

예상 명령:

```powershell
python -m manga_reviewer.pipeline build-candidates `
  --work-id work_001 `
  --processed-dir data_processed/manga/work_001 `
  --characters characters/work_001/characters.jsonl
```

완료 기준:

```text
[ ] GUI가 바로 읽을 수 있는 candidates 파일이 만들어진다.
[ ] 기존 verified 파일이 있으면 덮어쓰지 않는다.
[ ] 누락된 page_id, bbox, ocr_text가 리포트된다.
```

## 8.10 9단계: GUI 검수

목표는 사람이 빠르게 대사를 확인하고 확정할 수 있게 하는 것이다.

현재 구현된 기능:

```text
페이지 이미지 표시
말풍선 bbox 오버레이
대사 후보 목록
대사 텍스트 수정
텍스트 타입 선택
확정 화자 선택
화자 후보 표시
검수 상태 저장
manga_dialogues_verified.jsonl 저장
검수 완료 대사 JSON 다운로드
```

추가 개발할 기능:

```text
1. bbox 직접 수정
2. 말풍선 추가/삭제
3. reading_order 직접 수정
4. 키보드 단축키 강화
5. 검수 완료율 페이지별 표시
6. OCR 원문과 수정문 비교
7. 캐릭터별 대사 미리보기 개선
8. unknown 화자 처리 UX 개선
```

완료 기준:

```text
[ ] 검수자가 페이지를 보면서 모든 후보를 검토할 수 있다.
[ ] 저장 후 새로고침해도 검수 결과가 유지된다.
[ ] 잘못된 후보를 blocked 또는 unknown으로 남길 수 있다.
```

## 8.11 10단계: 캐릭터별 대사 내보내기

목표는 다음 단계인 캐릭터성 학습에 넘길 수 있는 정리된 파일을 만드는 것이다.

출력:

```text
exports/work_001/character_dialogues.jsonl
exports/work_001/character_dialogues.csv
exports/work_001/by_character/{character_id}.jsonl
```

필드:

```json
{
  "character_id": "character_001",
  "character_name": "캐릭터명",
  "dialogue_id": "dlg_000001",
  "source_type": "manga",
  "source_ref": "vol 1 ch 1 page 12 bubble 3",
  "reading_order": 42,
  "dialogue_text": "검수 완료 대사",
  "text_type": "dialogue",
  "rights_status": "personal_research_only"
}
```

작업:

```text
1. reviewed 상태만 기본 export
2. text_type=dialogue만 기본 export
3. speaker_verified가 없는 대사는 제외
4. 원본 이미지 경로는 export에 포함하지 않거나 내부 경로로만 제한
5. CSV는 검수 확인용, JSONL은 다음 파이프라인용
```

구현 위치:

```text
manga_reviewer/export.py
```

완료 기준:

```text
[ ] 캐릭터별 대사가 작품 순서대로 정렬된다.
[ ] 내레이션, 효과음, 배경 글자는 기본 대사 export에서 제외된다.
[ ] export 결과에 권리 상태가 포함된다.
```

## 8.12 11단계: 품질 평가

목표는 자동화가 실제로 검수 시간을 줄이는지 확인하는 것이다.

평가 지표:

```text
page_split_success_rate
panel_detection_recall
bubble_detection_recall
ocr_text_accuracy
reading_order_accuracy
speaker_top1_accuracy
speaker_top3_accuracy
review_completion_rate
average_review_time_per_bubble
```

작업:

```text
1. 소량의 정답 샘플 생성
2. 자동 추출 결과와 검수 완료 결과 비교
3. OCR 수정량 계산
4. 화자 후보 top1/top3 정확도 계산
5. 페이지별 실패 유형 기록
```

출력:

```text
evals/work_001/eval_manga_extraction.json
evals/work_001/eval_manga_extraction.md
```

완료 기준:

```text
[ ] 평가 스크립트가 반복 실행 가능하다.
[ ] 실패 유형이 OCR, bbox, reading_order, speaker로 분리된다.
[ ] 다음 개선 우선순위를 정할 수 있다.
```

## 8.13 12단계: 배치 실행과 재실행 안전성

목표는 여러 권 또는 여러 화를 반복 처리할 수 있게 만드는 것이다.

작업:

```text
1. work_id 단위 배치 실행
2. volume/chapter 단위 부분 재실행
3. 기존 verified 파일 백업
4. candidates 재생성 시 verified 병합
5. 처리 로그 저장
6. 실패 페이지 재시도 옵션 제공
```

예상 명령:

```powershell
python -m manga_reviewer.pipeline run `
  --work-id work_001 `
  --source data_raw/manga/work_001/source.pdf `
  --characters characters/work_001/characters.jsonl `
  --reading-direction right_to_left
```

완료 기준:

```text
[ ] 같은 명령을 두 번 실행해도 검수 완료 파일이 사라지지 않는다.
[ ] 실패한 단계만 다시 실행할 수 있다.
[ ] 로그에서 어떤 엔진과 설정을 썼는지 확인할 수 있다.
```

## 9. 오픈소스 도구 채택 전략

도구는 직접 종속하기 전에 adapter로 감싼다. 그래야 라이선스, 설치 난이도, 모델 성능 문제로 교체가 필요해도 내부 JSONL 스키마는 유지된다.

| 도구 | 사용 후보 | 장점 | 주의점 |
|---|---|---|---|
| Magi / The Manga Whisperer | 패널, 텍스트, 캐릭터, 화자 후보 | 목표와 가장 가까움 | 연구용 성격, 설치/모델 관리 필요 |
| Magiv2 | 챕터 단위 캐릭터 이름 매칭 | 캐릭터명 연결에 유리 | 실제 적용 전 재현성 검증 필요 |
| mokuro | 일본어 만화 OCR 파이프라인 | 일본어 만화에 빠르게 적용 가능 | 화자 추정 없음, 라이선스 확인 필요 |
| manga-ocr | 일본어 OCR | 말풍선 OCR에 강함 | 감지/화자 기능 없음 |
| PaddleOCR | 한국어/영어/다국어 OCR | 언어 지원 넓음 | 만화 세로쓰기와 말풍선 품질 확인 필요 |
| comic-text-detector | 텍스트 영역 감지 | 만화 텍스트 감지에 특화 | OCR/화자 없음 |
| OpenCV fallback | 패널/박스 기본 감지 | 설치와 제어가 쉬움 | 복잡한 페이지 정확도 낮음 |

채택 순서:

```text
1. GUI 검수와 JSONL 스키마를 먼저 안정화
2. 단순 감지/OCR fallback 구현
3. Magi adapter 실험
4. 언어별 OCR adapter 추가
5. 평가 결과로 기본 엔진 조합 결정
```

## 10. 권리와 안전 기준

```text
1. 원본 EPUB, PDF, 이미지 파일은 공개 저장소에 올리지 않는다.
2. OCR 결과도 원문 대사이므로 외부 배포에 주의한다.
3. 공개 가능한 export와 내부 검수 파일을 분리한다.
4. rights_status와 allowed_use를 작품, 페이지, 대사 단위로 추적한다.
5. 화자가 불확실한 대사는 억지로 확정하지 않는다.
6. 캐릭터성 학습 단계로 넘길 때 원문 장문 복제를 줄이는 후처리를 둔다.
```

## 11. 개발 마일스톤

## M1. 검수 GUI 기반 MVP

목표:

```text
자동 추출 결과가 없어도 JSONL 후보를 사람이 검수할 수 있다.
```

작업:

```text
[x] 로컬 서버
[x] JSONL 로드/저장
[x] 페이지 이미지 표시
[x] bbox 오버레이
[x] 화자 확정 저장
[x] 데모 데이터
[x] 기본 테스트
```

## M2. 입력 정규화 MVP

목표:

```text
PDF와 이미지 폴더를 manga_pages.jsonl로 변환한다.
```

작업:

```text
[ ] PDF 페이지 렌더링
[ ] 이미지 폴더 정렬
[ ] 페이지 메타데이터 생성
[ ] 실패 리포트
```

## M3. OCR 후보 생성 MVP

목표:

```text
수동 또는 자동 bbox에서 OCR 후보를 생성한다.
```

작업:

```text
[ ] 말풍선 bbox 입력 형식 확정
[ ] OCR adapter 1개 구현
[ ] manga_ocr_results.jsonl 생성
[ ] candidates 병합
```

## M4. 자동 감지 통합

목표:

```text
Magi 또는 대체 감지기로 패널/말풍선 후보를 자동 생성한다.
```

작업:

```text
[ ] detector adapter 인터페이스
[ ] Magi adapter 실험
[ ] fallback detector
[ ] bbox 디버그 출력
```

## M5. 화자 후보 생성

목표:

```text
화자 후보와 evidence를 생성해 GUI 검수 시간을 줄인다.
```

작업:

```text
[ ] 캐릭터 bbox 또는 얼굴 bbox 스키마
[ ] 거리 기반 후보
[ ] Magi speaker 결과 병합
[ ] unknown 처리
```

## M6. Export와 평가

목표:

```text
검수 완료 대사를 캐릭터별로 내보내고 품질을 측정한다.
```

작업:

```text
[ ] character_dialogues.jsonl export
[ ] CSV export
[ ] 평가 스크립트
[ ] 품질 리포트
```

## 12. 우선 개발 순서

가장 현실적인 순서는 아래와 같다.

```text
1. GUI 검수 기능 완성도 강화
2. PDF / 이미지 폴더 입력 정규화
3. characters.jsonl와 work manifest 생성 명령
4. 수동 bbox 또는 외부 도구 결과 import
5. OCR adapter 추가
6. candidates 생성 명령 추가
7. 캐릭터별 export 추가
8. Magi adapter 실험
9. 화자 후보 추정 개선
10. 평가 스크립트 추가
```

이 순서의 이유는 자동 감지 모델이 실패해도 검수와 데이터 형식은 계속 사용할 수 있기 때문이다. GUI와 JSONL을 먼저 안정화하면, 이후 Magi, mokuro, PaddleOCR 같은 도구는 교체 가능한 부품으로 붙일 수 있다.

## 13. 테스트 계획

단위 테스트:

```text
JSONL 읽기/쓰기
경로가 workspace 밖으로 나가지 않는지 검사
candidate와 verified 병합
reading_order 정렬
character export
OCR 정규화
```

통합 테스트:

```text
데모 이미지 1장으로 pages -> candidates -> verified 저장
PDF 샘플 1개로 pages 생성
이미지 폴더 샘플 1개로 pages 생성
OCR 실패 케이스 처리
검수 결과 보존 재실행
```

수동 테스트:

```text
브라우저에서 데모 GUI 열기
말풍선 선택
텍스트 수정
화자 확정
저장 후 새로고침
캐릭터별 대사 export 확인
```

## 14. 실패 처리 정책

```text
페이지 추출 실패: 해당 파일과 페이지 번호를 errors.jsonl에 기록
컷 감지 실패: 페이지 전체를 하나의 패널로 저장
말풍선 감지 실패: 수동 입력 대상으로 표시
OCR 실패: ocr_text를 빈 문자열로 두고 review_status=needs_review
화자 추정 실패: speaker_predicted=null
검수 저장 실패: 기존 verified 파일을 보존하고 오류 메시지 표시
```

## 15. 작업 완료 체크리스트

개발 완료 전에 아래를 확인한다.

```text
[ ] README의 실행 명령이 실제로 동작한다.
[ ] 데모 데이터로 GUI가 열린다.
[ ] PDF 입력이 페이지 이미지로 변환된다.
[ ] 이미지 폴더 입력이 페이지 이미지로 정리된다.
[ ] OCR 결과가 후보 파일에 들어간다.
[ ] 검수 결과가 별도 파일에 저장된다.
[ ] 캐릭터별 대사가 순서대로 export된다.
[ ] 테스트가 통과한다.
[ ] 원본 파일과 처리 이미지는 Git에 포함되지 않는다.
[ ] 권리 상태 필드가 누락되지 않는다.
```

