# 2단계: 애니메이션 캐릭터별 대사 추출

## 목표

애니메이션 영상에서 자막, 음성, 시간코드, 화자 정보를 결합하여 캐릭터별 대사를 추출한다. 이 단계는 음성 구간, 대사 시간, 말투 분석에 중요하다.

## 입력

```text
애니메이션 영상 파일
자막 파일
오디오 트랙
작품 정보
에피소드 정보
캐릭터 목록
권리 매트릭스
```

## 출력

```text
anime_subtitles_normalized.jsonl
anime_audio_segments.jsonl
anime_asr_lines.jsonl
anime_speaker_segments.jsonl
anime_dialogue_candidates.jsonl
anime_dialogues_verified.jsonl
```

## 권장 처리 흐름

```text
1. 영상에서 자막과 오디오를 분리한다.
2. 자막을 시간코드 기준으로 정리한다.
3. 오디오를 음성 구간으로 나눈다.
4. 음성 인식 결과를 만든다.
5. 자막과 음성 인식 결과를 시간 기준으로 정렬한다.
6. 화자 분리 모델로 speaker_id를 부여한다.
7. speaker_id를 실제 캐릭터 후보와 연결한다.
8. 검수자가 캐릭터별 대사를 확정한다.
```

## 에피소드 스키마

```json
{
  "episode_id": "anime_ep_001",
  "work_id": "work_001",
  "season": 1,
  "episode_number": 1,
  "title": "에피소드 제목",
  "video_path": "data_raw/anime/work_001/ep_001.mkv",
  "subtitle_path": "data_raw/anime/work_001/ep_001.srt",
  "audio_path": "data_processed/anime/work_001/ep_001.wav",
  "rights_status": "personal_research_only"
}
```

## 자막 정규화 스키마

```json
{
  "subtitle_id": "sub_000001",
  "episode_id": "anime_ep_001",
  "start_ms": 12500,
  "end_ms": 15200,
  "text": "자막 텍스트",
  "line_index": 32,
  "language": "ko",
  "speaker_predicted": null,
  "review_status": "needs_speaker"
}
```

## 음성 구간 스키마

```json
{
  "segment_id": "audseg_000001",
  "episode_id": "anime_ep_001",
  "start_ms": 12480,
  "end_ms": 15340,
  "speaker_id": "speaker_03",
  "asr_text": "음성 인식 텍스트",
  "linked_subtitle_id": "sub_000001",
  "confidence": 0.78
}
```

## 화자 매칭 전략

처음부터 캐릭터를 자동 확정하지 않는다. 먼저 익명 speaker_id를 만들고, 나중에 캐릭터와 연결한다.

```text
speaker_01
speaker_02
speaker_03
```

그 다음 아래 단서로 캐릭터 후보를 연결한다.

```text
해당 장면에 등장한 캐릭터
직전과 직후 대화 흐름
캐릭터 이름 호칭
성별과 음역대
검수자가 지정한 샘플 음성
입 모양 또는 화면 등장 여부
```

## AI에게 줄 작업 지시

```text
너는 애니메이션 대사 추출 보조자다.

목표:
에피소드 자막, 음성 인식 결과, 화자 분리 결과를 결합해 캐릭터별 대사 후보를 만든다.

입력:
- episode_id
- 정규화된 자막 JSONL
- 음성 구간 JSONL
- 화자 분리 결과
- 캐릭터 목록
- 에피소드 줄거리 또는 장면 메모

작업:
1. 자막과 음성 구간을 시간코드 기준으로 매칭한다.
2. 각 대사 후보에 start_ms, end_ms, subtitle_text, asr_text를 붙인다.
3. speaker_id를 유지하고, 실제 캐릭터는 후보로만 제안한다.
4. 화자 추정 근거를 evidence에 기록한다.
5. confidence가 낮은 항목은 needs_review로 표시한다.
6. 자막이 없는 음성 구간은 no_subtitle 후보로 저장한다.
7. 음성은 성우 복제 학습에 사용하지 말고 대사 추출과 분석용 메타데이터로만 표시한다.

출력:
검수 가능한 anime_dialogue_candidates.jsonl.
```

## 검수 기준

검수자는 아래 항목을 확인한다.

```text
자막과 음성 시간이 맞는가
한 자막에 여러 화자가 섞여 있지 않은가
speaker_id가 일관적인가
캐릭터 후보가 타당한가
성우 음성 사용 권한이 표시되어 있는가
```

## 품질 기준

```text
자막 파싱 성공률: 98% 이상
자막-음성 매칭률: 90% 이상
speaker_id 일관성: 80% 이상
검수 후 캐릭터 확정률: 90% 이상
시간코드 누락률: 0%
```

## 주의사항

```text
영상 파일과 오디오 파일은 공개 저장소에 올리지 않는다.
음성 샘플을 성우 복제 학습에 사용하려면 별도 동의가 필요하다.
자막도 저작권이 있을 수 있으므로 공개 배포하지 않는다.
AI가 자막을 임의로 보완해서 원작 대사처럼 저장하지 않는다.
```

## 완료 체크리스트

```text
[ ] 에피소드별 자막이 정규화되어 있다.
[ ] 오디오 음성 구간이 추출되어 있다.
[ ] speaker_id가 부여되어 있다.
[ ] 자막과 음성 구간이 시간 기준으로 연결되어 있다.
[ ] 캐릭터 후보와 근거가 저장되어 있다.
[ ] 검수 완료 대사와 미검수 대사가 분리되어 있다.
```

