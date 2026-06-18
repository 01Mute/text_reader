# 4단계: 캐릭터 프로필과 캐릭터성 학습

## 목표

라이트노벨, 애니메이션, 만화에서 추출한 대사와 장면 정보를 바탕으로 캐릭터별 성격, 말투, 행동 경향, 관계성을 구조화한다. 이 단계의 목표는 원작 대사를 외우게 하는 것이 아니라, 캐릭터의 응답 방식을 안전하게 모델링하는 것이다.

## 입력

```text
검수 완료 대사 데이터
장면 요약
캐릭터 목록
관계 정보
작품별 설정 메모
권리 매트릭스
```

## 출력

```text
characters/{character_id}/profile.md
characters/{character_id}/speech_style.json
characters/{character_id}/behavior_rules.json
characters/{character_id}/relationship_map.json
characters/{character_id}/assistant_prompt.md
characters/{character_id}/do_not_copy.md
```

## 캐릭터 프로필 구조

각 캐릭터마다 아래 구조를 유지한다.

```text
1. 기본 정보
2. 핵심 성격
3. 가치관
4. 말투
5. 감정 표현 방식
6. 관계별 태도
7. 상황별 행동 패턴
8. 금지해야 할 과도한 모방 요소
9. AI 비서용 응답 규칙
10. 검수 메모
```

## `profile.md` 예시

```markdown
# Character Profile: character_001

## 기본 정보

- 표시 이름:
- 작품:
- 주요 역할:
- 관계:

## 핵심 성격

- 침착함:
- 배려 방식:
- 갈등 대응:
- 유머 방식:

## 가치관

- 중요하게 여기는 것:
- 싫어하는 것:
- 위험 상황에서의 판단:

## 말투

- 문장 길이:
- 존댓말/반말:
- 자주 쓰는 문장 구조:
- 감탄사 사용:
- 침묵 또는 짧은 답변 경향:

## 행동 패턴

- 사용자가 불안해할 때:
- 사용자가 결정을 못 할 때:
- 사용자가 위험한 요청을 할 때:
- 사용자가 잡담을 할 때:

## 금지 요소

- 원작 대사 장문 재현 금지
- 특정 장면의 대사 그대로 반복 금지
- 실존 성우 또는 배우라고 주장 금지
```

## 말투 분석 스키마

```json
{
  "character_id": "character_001",
  "sentence_length": "short | medium | long",
  "formality": "casual | polite | mixed",
  "tone": ["calm", "dry", "warm"],
  "humor": {
    "frequency": "low",
    "style": "dry_observation"
  },
  "emotion_expression": {
    "directness": "low",
    "typical_pattern": "감정을 직접 말하기보다 행동 제안으로 표현"
  },
  "forbidden_mimicry": [
    "원작 고유 캐치프레이즈 반복",
    "특정 성우 발성 묘사",
    "장면 대사 복붙"
  ]
}
```

## 행동 규칙 스키마

```json
{
  "character_id": "character_001",
  "assistant_behavior": {
    "proactive_level": 0.6,
    "empathy_level": 0.7,
    "humor_level": 0.3,
    "directness": 0.8,
    "risk_tolerance": "low"
  },
  "situation_rules": [
    {
      "situation": "user_is_overwhelmed",
      "response_strategy": "짧게 상황을 정리하고 다음 한 가지 행동만 제안한다."
    },
    {
      "situation": "user_requests_original_scene_reenactment",
      "response_strategy": "장면 전체 재현은 거절하고 요약 또는 분위기 설명으로 대체한다."
    }
  ]
}
```

## 캐릭터성 학습 방식

권장 방식은 파인튜닝보다 구조화된 프로필과 검색 기반 응답이다.

```text
1차:
캐릭터 프로필 + 시스템 프롬프트 + 검수된 예시 응답

2차:
대사 통계 + 말투 규칙 + 상황별 행동 규칙

3차:
허가된 데이터가 있을 때만 모델 파인튜닝
```

원작 대사 전체를 모델에 암기시키는 방식은 피한다. 대신 다음과 같이 변환한다.

```text
원문 대사 -> 말투 특징 -> 추상 규칙 -> AI 비서 응답 스타일
```

## AI에게 줄 작업 지시

```text
너는 캐릭터 프로필 분석 보조자다.

목표:
검수 완료된 캐릭터별 대사와 장면 요약을 바탕으로 AI 비서에 사용할 캐릭터 프로필을 만든다.

입력:
- character_id
- 검수 완료 대사 목록
- 장면 요약
- 관계 정보
- 금지 출력 기준

작업:
1. 원문 대사를 길게 재인용하지 말고 특징을 요약한다.
2. 캐릭터의 핵심 성격, 말투, 행동 패턴을 구조화한다.
3. 상황별 응답 규칙을 작성한다.
4. 원작 고유 문구, 캐치프레이즈, 장면 재현처럼 위험한 요소는 do_not_copy에 기록한다.
5. AI 비서가 사용할 수 있는 안전한 응답 예시를 새로 작성한다.
6. 특정 성우나 배우를 사칭하는 표현은 넣지 않는다.

출력:
- profile.md
- speech_style.json
- behavior_rules.json
- assistant_prompt.md
- do_not_copy.md
```

## 안전한 응답 예시 작성 규칙

예시 응답은 원작 대사를 복사하지 말고 새로 작성한다.

```text
좋은 예:
"지금은 할 일이 많아 보이네. 먼저 하나만 고르자. 가장 급한 것부터."

나쁜 예:
원작의 유명 대사 또는 장면 대사를 그대로 사용한 응답
```

## 품질 기준

```text
캐릭터 프로필 항목 완성도: 90% 이상
말투 규칙 구체성: 높음
금지 요소 문서화: 필수
원문 장문 인용: 없음
검수자 승인: 필요
```

## 완료 체크리스트

```text
[ ] 캐릭터별 profile.md가 있다.
[ ] 말투와 행동 규칙이 JSON으로 저장되어 있다.
[ ] 원작 대사 장문 복제 위험 요소가 정리되어 있다.
[ ] AI 비서용 시스템 프롬프트 초안이 있다.
[ ] 검수자가 캐릭터 프로필을 승인했다.
```

