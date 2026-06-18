# 3단계: 만화책 캐릭터별 대사 추출

## 목표

만화책 이미지 또는 PDF에서 페이지, 컷, 말풍선, 텍스트를 분리하고, 캐릭터별 대사 후보를 만든다. 만화는 자동화 난도가 높으므로 MVP에서는 반자동 검수를 전제로 한다.

## 입력

```text
스캔 이미지
PDF
페이지 이미지
작품 정보
권/화 정보
캐릭터 목록
권리 매트릭스
```

## 출력

```text
manga_pages.jsonl
manga_panels.jsonl
manga_speech_bubbles.jsonl
manga_ocr_results.jsonl
manga_dialogue_candidates.jsonl
manga_dialogues_verified.jsonl
```

## 권장 처리 흐름

```text
1. PDF 또는 이미지 파일을 페이지 단위로 정리한다.
2. 페이지에서 컷 영역을 감지한다.
3. 컷 안에서 말풍선 영역을 감지한다.
4. 말풍선 안의 텍스트를 OCR로 추출한다.
5. 말풍선 위치, 꼬리 방향, 주변 캐릭터를 기록한다.
6. 화자 후보를 추정한다.
7. 검수자가 텍스트와 화자를 확정한다.
```

## MVP 범위

처음부터 완전 자동화를 목표로 하지 않는다.

```text
필수:
- 페이지 분리
- 말풍선 텍스트 OCR
- 페이지/컷/말풍선 위치 저장
- 수동 화자 지정

선택:
- 컷 자동 감지
- 말풍선 자동 감지
- 캐릭터 얼굴 감지
- 말풍선 꼬리 방향 분석
```

## 페이지 스키마

```json
{
  "page_id": "manga_page_000001",
  "work_id": "work_001",
  "volume": 1,
  "chapter": 1,
  "page_number": 12,
  "image_path": "data_processed/manga/work_001/vol_001/page_012.png",
  "width": 1600,
  "height": 2400,
  "reading_direction": "right_to_left",
  "rights_status": "personal_research_only"
}
```

## 말풍선 스키마

```json
{
  "bubble_id": "bubble_000001",
  "page_id": "manga_page_000001",
  "panel_id": "panel_000003",
  "bbox": {
    "x": 820,
    "y": 340,
    "w": 300,
    "h": 180
  },
  "ocr_text": "OCR 결과",
  "ocr_confidence": 0.84,
  "speaker_predicted": null,
  "speaker_verified": null,
  "review_status": "needs_review"
}
```

## 읽기 순서 규칙

읽기 순서는 작품 언어와 판본에 따라 다르다.

```text
일본 만화 원본: 오른쪽에서 왼쪽, 위에서 아래
한국어 웹툰: 위에서 아래
서양식 만화: 왼쪽에서 오른쪽, 위에서 아래
```

각 작품에 `reading_direction`을 명시한다.

```text
right_to_left
left_to_right
top_to_bottom
custom
```

## 화자 추정 단서

```text
말풍선 꼬리 방향
말풍선 주변 캐릭터 얼굴
컷 내 캐릭터 위치
직전/직후 말풍선 흐름
호칭
말투
장면 문맥
```

## AI에게 줄 작업 지시

```text
너는 만화책 대사 추출 보조자다.

목표:
페이지 이미지에서 말풍선 텍스트를 추출하고 캐릭터별 대사 후보를 만든다.

입력:
- page_id
- 페이지 이미지 또는 OCR 결과
- 컷 정보
- 말풍선 영역 정보
- 캐릭터 목록
- 읽기 방향

작업:
1. 말풍선별 OCR 텍스트를 정리한다.
2. OCR 오류 가능성이 있는 글자는 uncertain_text에 표시한다.
3. 페이지, 컷, 말풍선 순서를 reading_order로 저장한다.
4. 화자 후보를 제안하되 확정하지 않는다.
5. 화자 추정 근거를 evidence에 기록한다.
6. 효과음, 배경 글자, 내레이션, 대사를 구분한다.
7. 원본 이미지나 전체 페이지를 외부 배포용 결과에 포함하지 않는다.

출력:
manga_dialogue_candidates.jsonl 형식의 검수 후보 목록.
```

## 텍스트 타입 분류

OCR 결과는 모두 대사가 아닐 수 있다.

```text
dialogue: 캐릭터 대사
narration: 내레이션
sfx: 효과음
sign_text: 간판 또는 배경 글자
editorial: 주석, 예고, 광고
unknown: 판별 불가
```

## 품질 기준

```text
페이지 분리 성공률: 100%
말풍선 후보 검출률: 85% 이상
OCR 정확도: 80% 이상
검수 후 대사 타입 확정률: 95% 이상
검수 후 화자 확정률: 85% 이상
```

## 주의사항

```text
스캔 이미지와 페이지 이미지는 공개 저장소에 올리지 않는다.
OCR 결과도 원문 대사이므로 공개 배포에 주의한다.
AI가 말풍선 밖 텍스트를 대사로 오분류할 수 있다.
효과음은 캐릭터 대사와 분리한다.
화자가 보이지 않는 컷은 억지로 확정하지 않는다.
```

## 완료 체크리스트

```text
[ ] 페이지 이미지가 정리되어 있다.
[ ] 페이지별 읽기 방향이 설정되어 있다.
[ ] 말풍선별 OCR 결과가 저장되어 있다.
[ ] 텍스트 타입이 분류되어 있다.
[ ] 화자 후보와 근거가 저장되어 있다.
[ ] 검수 완료 데이터가 별도 저장되어 있다.
```

