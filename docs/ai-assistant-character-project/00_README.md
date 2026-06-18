# 애니메이션 캐릭터 기반 개인 AI 비서 프로젝트

이 문서 묶음은 다음 목표를 단계별로 실행하기 위한 작업 지시서입니다.

1. 만화책을 읽고 캐릭터별 대사를 추출한다.
2. 애니메이션을 보고 캐릭터별 대사를 추출한다.
3. 애니메이션 성우 목소리를 기반으로 TTS를 만든다.
4. 라이트노벨을 읽고 캐릭터별 대사 추출 및 캐릭터성을 학습한다.
5. 애니메이션 캐릭터 기반 개인 AI 비서를 만든다.

단, 공개 서비스나 배포를 전제로 할 경우에는 저작권자, 출판사, 제작위원회, 성우, 음원 권리자의 허가가 필요할 수 있다. 특히 실존 성우의 목소리를 복제하거나 특정 캐릭터와 혼동될 정도로 유사한 비서를 제공하는 것은 법적, 윤리적 위험이 크다.

## 문서 목록

| 단계 | 파일 | 목적 |
|---|---|---|
| 0 | `01_rights_and_scope.md` | 권리, 범위, 데이터 사용 가능 여부를 먼저 정리한다. |
| 1 | `02_light_novel_dialogue_extraction.md` | 라이트노벨에서 캐릭터별 대사를 추출한다. |
| 2 | `03_anime_dialogue_extraction.md` | 애니메이션 자막과 음성에서 캐릭터별 대사를 추출한다. |
| 3 | `04_manga_dialogue_extraction.md` | 만화책 이미지에서 말풍선과 대사를 추출한다. |
| 4 | `05_character_profile_and_personality_learning.md` | 대사와 장면을 바탕으로 캐릭터성 프로필을 만든다. |
| 5 | `06_voice_tts_strategy.md` | 권리 확보된 음성 또는 오리지널 음성으로 TTS를 설계한다. |
| 6 | `07_ai_assistant_design.md` | 캐릭터형 개인 AI 비서의 구조를 설계한다. |
| 7 | `08_evaluation_and_safety.md` | 품질 평가, 안전장치, 저작권 위험 점검 기준을 만든다. |
| 8 | `09_operations_and_maintenance.md` | 데이터, 모델, 프롬프트, 앱을 장기 유지보수한다. |
| 부록 | `10_ai_task_templates.md` | 각 단계에서 AI에게 바로 줄 수 있는 작업 지시 템플릿을 모은다. |

## 권장 진행 순서

초기에는 난도가 낮고 검수하기 쉬운 텍스트 기반 작업부터 시작한다.

```text
권리/범위 정리
라이트노벨 대사 추출
캐릭터 프로필 생성
텍스트 기반 개인 AI 비서
오리지널 TTS 연결
애니메이션 대사 추출
만화책 대사 추출
평가와 유지보수 자동화
```

## 프로젝트 원칙

### 1. 원본 데이터와 파생 데이터를 분리한다

원본 파일은 접근 권한을 제한하고, 실제 모델이나 앱에는 검수된 파생 데이터만 사용한다.

```text
data_raw/
data_processed/
datasets/
characters/
prompts/
models/
evals/
app/
docs/
```

### 2. AI 추정값과 사람 검수값을 분리한다

대사 추출, 화자 분류, 성격 분석은 처음에는 오류가 많을 수 있다. 따라서 아래 필드를 항상 분리한다.

```text
predicted_speaker
verified_speaker
confidence
review_status
reviewer
reviewed_at
```

### 3. 권리 상태를 데이터마다 추적한다

대사, 이미지, 음성, 캐릭터 프로필, TTS 모델은 각각 권리 상태가 다르다. 데이터 단위로 사용 가능 여부를 기록한다.

```text
rights_status: unknown | personal_research_only | licensed | original | blocked
allowed_use: private | internal | public_noncommercial | commercial
```

### 4. 원문 복제보다 구조화된 캐릭터 이해를 우선한다

개인 AI 비서가 원작 대사를 그대로 길게 재현하지 않도록 한다. 목표는 원문 암기가 아니라 말투, 가치관, 행동 경향, 응답 스타일을 구조화하는 것이다.

### 5. 목소리는 반드시 동의 기반으로 다룬다

실존 성우 목소리 복제는 성우 본인 또는 권리자의 명시적 동의가 있는 경우에만 진행한다. 허가가 없으면 특정 성우와 혼동되지 않는 오리지널 음성을 만든다.

## 공통 데이터 스키마

### 작품

```json
{
  "work_id": "work_001",
  "title": "작품명",
  "medium": "light_novel | anime | manga",
  "language": "ko | ja | en",
  "rights_status": "unknown",
  "allowed_use": "private",
  "source_location": "data_raw/...",
  "created_at": "2026-06-18"
}
```

### 캐릭터

```json
{
  "character_id": "character_001",
  "display_name": "캐릭터명",
  "work_id": "work_001",
  "aliases": ["별칭"],
  "rights_status": "unknown",
  "profile_status": "draft | reviewed | approved"
}
```

### 대사

```json
{
  "dialogue_id": "dlg_000001",
  "work_id": "work_001",
  "source_type": "light_novel | anime | manga",
  "source_ref": "chapter 1 paragraph 15",
  "scene_id": "scene_001",
  "speaker_predicted": "character_001",
  "speaker_verified": null,
  "dialogue_text": "대사 원문",
  "translation": null,
  "confidence": 0.82,
  "review_status": "needs_review",
  "rights_status": "personal_research_only"
}
```

## 단계별 완료 기준

| 단계 | 완료 기준 |
|---|---|
| 권리/범위 | 작품별 사용 가능 범위와 금지 범위가 표로 정리되어 있다. |
| 라이트노벨 | 캐릭터별 대사가 JSONL 또는 CSV로 추출되고 검수 큐가 있다. |
| 애니메이션 | 자막, 음성 구간, 화자 후보가 시간코드와 함께 저장된다. |
| 만화책 | 페이지, 컷, 말풍선, OCR 텍스트가 분리 저장된다. |
| 캐릭터성 | 캐릭터별 성격, 말투, 행동 규칙 문서가 만들어진다. |
| TTS | 권리 확보 여부에 따라 음성 전략이 결정되고 테스트 음성이 생성된다. |
| AI 비서 | 텍스트 대화와 음성 출력이 가능한 로컬 MVP가 동작한다. |
| 평가 | 품질, 안전, 권리 위험 평가표가 반복 실행 가능하다. |
| 유지보수 | 데이터 버전, 프롬프트 버전, 모델 버전, 변경 기록이 관리된다. |

