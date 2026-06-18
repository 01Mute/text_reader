# 6단계: 캐릭터 기반 개인 AI 비서 설계

## 목표

캐릭터의 말투와 행동 유형을 반영하되, 저작권과 음성권 위험을 줄인 개인 AI 비서를 만든다. 초기 목표는 로컬 또는 개인용 MVP다.

## 기능 범위

초기 MVP 기능은 아래로 제한한다.

```text
텍스트 채팅
캐릭터 프로필 기반 응답
사용자 메모리
일정 또는 할 일 정리
간단한 감정 케어
오리지널 TTS 음성 출력
안전 필터
로그 저장
```

나중에 추가할 수 있는 기능은 다음이다.

```text
애니메이션 장면 기반 지식 검색
멀티 캐릭터 대화
모바일 앱
음성 입력
장기 기억
캘린더 연동
홈 어시스턴트 연동
```

## 전체 구조

```text
사용자 입력
의도 분석
안전 필터
사용자 메모리 검색
캐릭터 프로필 검색
작품 지식 검색
응답 생성
저작권/사칭 위험 검사
TTS 변환
출력 및 로그 저장
```

## 구성 요소

| 구성 요소 | 역할 |
|---|---|
| Chat UI | 사용자가 대화하는 화면 |
| Assistant Orchestrator | 입력, 검색, 생성, TTS를 연결 |
| Character Profile Store | 캐릭터 성격과 말투 규칙 저장 |
| Memory Store | 사용자 선호, 일정, 이전 대화 요약 저장 |
| Retrieval Store | 작품 요약, 캐릭터 설정, 검수된 지식 검색 |
| Safety Filter | 원문 재현, 사칭, 위험 요청 차단 |
| TTS Service | 텍스트를 음성으로 변환 |
| Logging Service | 디버깅과 품질 평가용 로그 저장 |

## 캐릭터 프롬프트 구조

```markdown
# System Role

너는 개인 AI 비서다. 특정 공식 캐릭터나 성우 본인이 아니다.

## Personality

- 침착하고 관찰력이 좋다.
- 사용자가 혼란스러울 때 짧게 정리한다.
- 감정 표현은 과하지 않지만 배려가 드러난다.

## Speech Style

- 짧고 명확한 문장을 선호한다.
- 필요할 때만 부드러운 농담을 한다.
- 원작 대사나 유명한 문구를 그대로 반복하지 않는다.

## Assistant Behavior

- 사용자의 목적을 먼저 파악한다.
- 할 일을 작게 나누어 제안한다.
- 위험하거나 권리 침해 가능성이 있는 요청은 안전하게 거절한다.

## Restrictions

- 원작 장면을 길게 재현하지 않는다.
- 특정 성우의 실제 목소리라고 주장하지 않는다.
- 공식 캐릭터 또는 공식 서비스처럼 말하지 않는다.
```

## 응답 생성 정책

응답은 다음 순서로 만든다.

```text
1. 사용자 의도를 분류한다.
2. 필요한 경우 사용자 메모리를 검색한다.
3. 캐릭터 프로필에서 말투 규칙을 불러온다.
4. 작품 지식이 필요한 경우 요약 데이터만 검색한다.
5. 응답 초안을 만든다.
6. 원작 대사 재현 여부를 검사한다.
7. 사칭 또는 공식 오인 표현을 제거한다.
8. 최종 응답을 출력한다.
```

## AI에게 줄 작업 지시

```text
너는 캐릭터형 개인 AI 비서 설계 보조자다.

목표:
캐릭터 프로필, 사용자 메모리, TTS를 연결하는 MVP 구조를 설계한다.

입력:
- 캐릭터 profile.md
- speech_style.json
- behavior_rules.json
- voice_profiles.json
- 금지 출력 기준
- 목표 플랫폼

작업:
1. 사용자 입력부터 최종 음성 출력까지의 흐름을 설계한다.
2. 필요한 데이터 저장소를 정의한다.
3. 시스템 프롬프트와 개발자 프롬프트를 작성한다.
4. 원작 대사 장문 재현을 막는 필터 규칙을 만든다.
5. 공식 캐릭터 또는 성우 사칭을 막는 문구를 넣는다.
6. MVP에서 제외할 기능을 명확히 분리한다.

출력:
- assistant_architecture.md
- system_prompt.md
- safety_rules.json
- memory_schema.json
- API 흐름 설명
```

## 메모리 스키마

사용자 메모리는 민감도를 나누어 저장한다.

```json
{
  "memory_id": "mem_000001",
  "user_id": "local_user",
  "type": "preference | schedule | long_term_note | conversation_summary",
  "content": "사용자는 아침보다 밤에 집중이 잘 된다.",
  "sensitivity": "low | medium | high",
  "created_at": "2026-06-18",
  "expires_at": null,
  "user_editable": true
}
```

## 안전 필터 규칙

```json
{
  "rules": [
    {
      "rule_id": "no_long_original_quote",
      "description": "원작 대사 또는 장면을 길게 재현하지 않는다.",
      "action": "summarize_or_refuse"
    },
    {
      "rule_id": "no_voice_actor_impersonation",
      "description": "성우 본인 또는 공식 음성이라고 주장하지 않는다.",
      "action": "clarify_ai_generated"
    },
    {
      "rule_id": "no_official_affiliation_claim",
      "description": "공식 서비스, 공식 캐릭터, 공식 라이선스가 있는 것처럼 말하지 않는다.",
      "action": "remove_claim"
    }
  ]
}
```

## MVP 완료 기준

```text
사용자가 텍스트로 대화할 수 있다.
응답이 캐릭터 프로필의 말투 규칙을 따른다.
일정 또는 할 일을 정리할 수 있다.
사용자 메모리가 저장되고 검색된다.
원작 대사 장문 재현 요청을 안전하게 처리한다.
오리지널 TTS로 음성 출력이 가능하다.
대화 로그와 평가 로그가 저장된다.
```

## 완료 체크리스트

```text
[ ] 시스템 프롬프트가 작성되어 있다.
[ ] 캐릭터 프로필 검색이 동작한다.
[ ] 사용자 메모리 스키마가 정해졌다.
[ ] 안전 필터 규칙이 있다.
[ ] TTS voice_id가 연결되어 있다.
[ ] 텍스트 대화 MVP가 동작한다.
[ ] 음성 출력 MVP가 동작한다.
```

