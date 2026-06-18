# 0단계: 권리와 프로젝트 범위 정리

## 목표

이 단계의 목표는 프로젝트에 사용할 데이터와 결과물이 어떤 조건에서 사용 가능한지 정리하는 것이다. 이후 모든 단계는 이 문서의 결과를 기준으로 진행한다.

캐릭터형 AI 비서는 다음 권리 요소가 겹친다.

```text
원작 텍스트 저작권
만화 이미지 저작권
애니메이션 영상 저작권
자막 저작권
음성 녹음물 권리
성우의 음성 및 퍼블리시티 권리
캐릭터 디자인 및 설정 권리
상표와 브랜드 권리
```

## 핵심 결정

프로젝트 모드를 먼저 하나로 정한다.

| 모드 | 설명 | 권장 여부 |
|---|---|---|
| 개인 연구용 | 로컬에서 비공개로 실험한다. | 초기 MVP에 적합 |
| 내부 도구 | 소수 인원이 접근한다. | 권리 검토 필요 |
| 비상업 공개 | 외부 사용자가 접근한다. | 권리 리스크 큼 |
| 상업 서비스 | 결제, 배포, 앱스토어 공개 등이 포함된다. | 라이선스 필수 |

초기에는 `개인 연구용`으로 시작하고, 공개 전환은 별도 검토 단계로 분리한다.

## 산출물

이 단계가 끝나면 아래 문서가 있어야 한다.

```text
rights_matrix.csv
project_scope.md
blocked_assets.md
allowed_outputs.md
consent_records/
```

## 권리 매트릭스 필드

`rights_matrix.csv` 또는 스프레드시트에 다음 필드를 둔다.

```text
asset_id
work_title
medium
asset_type
source_location
rights_owner
voice_actor
license_status
consent_status
allowed_use
blocked_use
retention_policy
reviewer
reviewed_at
notes
```

값 예시는 다음과 같다.

```csv
asset_id,work_title,medium,asset_type,license_status,consent_status,allowed_use,blocked_use
asset_001,작품A,anime,audio,unknown,not_requested,private_research,public_tts
asset_002,작품A,light_novel,text,unknown,not_needed_for_metadata,private_research,public_reproduction
asset_003,Original Voice Pack,audio,audio,owned,consented,commercial,none
```

## 허용 출력 기준

개인 연구용이라도 앱이 출력하는 내용은 아래 원칙을 따른다.

```text
짧은 인용 외 원작 대사 장문 재현 금지
사용자가 원작 장면 전체 재현을 요구하면 요약으로 대체
특정 성우의 실제 목소리라고 주장 금지
AI 생성 음성임을 명확히 표시
캐릭터 이름과 원작명을 공개 앱 마케팅에 사용하지 않기
권리 불명 데이터는 외부 배포 금지
```

## AI에게 줄 작업 지시

아래 지시문을 AI에게 전달하여 권리 매트릭스를 먼저 만들게 한다.

```text
너는 AI 캐릭터 비서 프로젝트의 권리 검토 보조자다.

목표:
프로젝트에 사용할 작품, 텍스트, 이미지, 영상, 자막, 음성, 캐릭터 설정의 권리 상태를 표로 정리한다.

입력:
- 작품 목록
- 사용할 원본 파일 목록
- 데이터 사용 목적
- 공개 또는 비공개 여부

작업:
1. 모든 원본과 파생 데이터를 asset 단위로 나눈다.
2. 각 asset의 권리자, 출처, 사용 목적, 허용 범위, 금지 범위를 추정한다.
3. 확실하지 않은 항목은 unknown으로 표시한다.
4. 공개 또는 상업 사용이 위험한 항목은 blocked_use에 명확히 적는다.
5. 성우 목소리 복제와 관련된 항목은 consent_status를 별도로 표시한다.

출력:
- rights_matrix 초안
- 공개 가능 산출물 목록
- 공개 금지 산출물 목록
- 추가 확인이 필요한 질문 목록
```

## 검수 체크리스트

```text
[ ] 모든 원본 파일이 asset_id를 가진다.
[ ] 음성 데이터는 성우 동의 상태가 표시되어 있다.
[ ] 원작 대사 원문은 공개 출력 가능 여부가 표시되어 있다.
[ ] 캐릭터명, 작품명, 이미지 사용 가능 여부가 표시되어 있다.
[ ] 권리 상태가 불명확한 항목은 외부 배포에서 제외되어 있다.
[ ] 프로젝트 모드가 명확히 정해져 있다.
```

## 다음 단계로 넘어가는 기준

다음 조건을 만족하면 1단계로 넘어간다.

```text
프로젝트 모드가 정해졌다.
원본 데이터 저장 위치가 정해졌다.
권리 매트릭스 초안이 있다.
공개 금지 항목이 명확하다.
성우 음성 복제는 동의 전까지 보류로 표시되어 있다.
```

