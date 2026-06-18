# 1단계: 라이트노벨 캐릭터별 대사 추출

## 목표

라이트노벨 텍스트에서 대화문을 추출하고, 각 대사의 화자를 캐릭터별로 분류한다. 이 단계는 캐릭터성 학습의 가장 안정적인 기반 데이터가 된다.

## 입력

```text
텍스트 파일
챕터별 분리 파일
전자책에서 추출한 본문
작품 정보
캐릭터 목록
권리 매트릭스
```

## 출력

```text
novel_chapters.jsonl
novel_dialogue_candidates.jsonl
novel_dialogues_verified.jsonl
speaker_aliases.json
review_queue.csv
```

## 권장 처리 흐름

```text
1. 원본 텍스트 정리
2. 챕터와 장면 단위로 분리
3. 대화문 후보 추출
4. 화자 후보 추정
5. 문맥 정보 연결
6. 사람이 검수할 큐 생성
7. 검수 완료 데이터셋 생성
```

## 데이터 정리 규칙

원본 텍스트는 직접 수정하지 않는다. 정리된 텍스트는 별도 파일로 저장한다.

```text
data_raw/light_novel/
data_processed/light_novel/normalized/
datasets/light_novel/dialogues/
```

정리 단계에서 처리할 항목은 다음이다.

```text
불필요한 페이지 번호 제거
목차 제거
광고 문구 제거
문단 단위 보존
장 제목 보존
원문 위치 정보 보존
```

## 대화문 후보 추출 규칙

한국어 번역본 또는 일본어 원문에서 따옴표 규칙이 다를 수 있다. 따라서 여러 패턴을 지원한다.

```text
"..."
'...'
「...」
『...』
“...”
‘...’
```

대화문 후보에는 반드시 주변 문맥을 함께 저장한다.

```json
{
  "dialogue_id": "novel_dlg_000001",
  "work_id": "work_001",
  "chapter_id": "ch_001",
  "paragraph_index": 42,
  "dialogue_text": "대사 원문",
  "before_context": "직전 문단 또는 문장",
  "after_context": "직후 문단 또는 문장",
  "speaker_predicted": null,
  "confidence": 0.0,
  "review_status": "needs_speaker"
}
```

## 화자 추정 규칙

화자 추정은 아래 단서를 함께 사용한다.

```text
대사 직전의 "A가 말했다"
대사 직후의 "라고 A가 중얼거렸다"
대사 안의 호칭
직전 대사의 화자
장면에 등장 중인 캐릭터 목록
말투 특징
```

화자 추정 결과는 확정값이 아니라 후보값으로 저장한다.

```json
{
  "dialogue_id": "novel_dlg_000001",
  "speaker_candidates": [
    {
      "character_id": "character_001",
      "score": 0.72,
      "evidence": ["after_context_speech_tag", "scene_presence"]
    },
    {
      "character_id": "character_002",
      "score": 0.21,
      "evidence": ["previous_turn"]
    }
  ]
}
```

## AI에게 줄 작업 지시

```text
너는 라이트노벨 대사 추출 보조자다.

목표:
입력된 라이트노벨 텍스트에서 대화문 후보를 추출하고 캐릭터별 화자를 추정한다.

입력:
- 정리된 본문 텍스트
- 작품 ID
- 챕터 ID
- 캐릭터 목록
- 캐릭터 별칭 목록

작업:
1. 본문을 문단 단위로 유지하면서 대화문 후보를 추출한다.
2. 각 대화문에 chapter_id, paragraph_index, before_context, after_context를 붙인다.
3. 화자 단서가 명확하면 speaker_predicted를 채운다.
4. 화자 단서가 불명확하면 speaker_predicted는 null로 둔다.
5. 화자 후보와 근거를 speaker_candidates에 기록한다.
6. 원작 문장을 새로 창작하거나 보정하지 않는다.
7. confidence가 낮은 항목은 review_status를 needs_review로 표시한다.

출력:
JSONL 형식의 대사 후보 목록.
```

## 검수 화면에 필요한 필드

검수자는 한 줄씩 보고 화자를 확정할 수 있어야 한다.

```text
dialogue_text
before_context
after_context
speaker_candidates
speaker_verified
confidence
review_status
reviewer_note
```

## 품질 기준

초기 목표는 아래와 같이 둔다.

```text
대화문 추출 재현율: 90% 이상
명확한 화자 분류 정확도: 80% 이상
검수 후 speaker_verified 채움률: 95% 이상
source_ref 누락률: 0%
```

## 주의사항

```text
원문 대사를 공개 데이터셋으로 배포하지 않는다.
AI가 대사를 임의로 요약하거나 바꾸지 않는다.
화자 불명확 대사는 억지로 확정하지 않는다.
캐릭터성 분석에는 원문 대사 전체보다 요약된 특징을 우선 사용한다.
```

## 완료 체크리스트

```text
[ ] 원본 텍스트와 정리 텍스트가 분리되어 있다.
[ ] 챕터 ID와 문단 위치가 보존되어 있다.
[ ] 대화문 후보가 JSONL로 저장되어 있다.
[ ] 화자 후보와 근거가 저장되어 있다.
[ ] 검수 큐가 생성되어 있다.
[ ] 검수 완료 데이터와 미검수 데이터가 분리되어 있다.
```

