# Manga Dialogue Reviewer

로컬에서 만화 대사 후보를 검수하는 작은 웹 GUI입니다.

목표는 자동 추출기가 만든 `manga_dialogue_candidates.jsonl`을 사람이 빠르게 확인하고,
캐릭터별 화자와 텍스트 타입을 확정해 `manga_dialogues_verified.jsonl`로 저장하는 것입니다.

## 빠른 실행

작품 메타데이터부터 만들기:

```powershell
python -m manga_reviewer.ingest init-work `
  --work-id work_001 `
  --title "작품명" `
  --source data_raw/manga/work_001/source.pdf `
  --language ja `
  --reading-direction right_to_left `
  --rights-status personal_research_only `
  --allowed-use private `
  --character "캐릭터 A" `
  --character "캐릭터 B"
```

이 명령은 아직 페이지 추출을 하지 않고, 아래 파일과 폴더를 준비합니다.

```text
data_processed/manga/work_001/work_manifest.json
data_processed/manga/works.jsonl
characters/work_001/characters.jsonl
```

페이지 이미지 정규화:

```powershell
python -m manga_reviewer.ingest extract-pages --work-id work_001
```

이 명령은 입력 파일을 페이지 단위 이미지로 정리하고 `manga_pages.jsonl`을 만듭니다.

```text
data_processed/manga/work_001/pages/page_000001.png
data_processed/manga/work_001/manga_pages.jsonl
```

PDF 입력은 Poppler의 `pdftoppm`이 필요합니다. PATH에 없다면 경로를 직접 넘깁니다.

```powershell
python -m manga_reviewer.ingest extract-pages `
  --work-id work_001 `
  --pdftoppm "C:\path\to\pdftoppm.exe"
```

데모 데이터로 실행:

```powershell
python -m manga_reviewer.server --demo
```

내 작업물로 실행:

```powershell
python -m manga_reviewer.server --work-id work_001
```

브라우저에서 다음 주소를 엽니다.

```text
http://127.0.0.1:8787
```

실제 데이터로 실행:

```powershell
python -m manga_reviewer.server `
  --pages data_processed/manga/work_001/manga_pages.jsonl `
  --candidates data_processed/manga/work_001/manga_dialogue_candidates.jsonl `
  --characters characters/work_001/characters.jsonl `
  --verified data_processed/manga/work_001/manga_dialogues_verified.jsonl
```

## 입력 파일

`pages`는 페이지 이미지와 읽기 방향을 담습니다.

```json
{"page_id":"manga_page_000001","image_path":"data_processed/manga/work_001/page_001.png","width":1600,"height":2400,"reading_direction":"right_to_left"}
```

`candidates`는 말풍선별 OCR 및 화자 후보를 담습니다.

```json
{"dialogue_id":"dlg_000001","page_id":"manga_page_000001","bubble_id":"bubble_000001","bbox":{"x":820,"y":340,"w":300,"h":180},"ocr_text":"OCR 결과","text_type":"dialogue","speaker_predicted":"character_001","review_status":"needs_review"}
```

`characters`는 JSONL 또는 JSON 배열을 둘 다 지원합니다.

```json
{"character_id":"character_001","display_name":"캐릭터명","aliases":["별칭"]}
```

## Git 관리 원칙

원본 만화, PDF, EPUB, 처리 이미지, 검수 산출물은 기본 `.gitignore`에 포함되어 있습니다.
저장소에는 코드, 문서, 직접 만든 데모 데이터만 관리하는 것을 권장합니다.

## 확인

```powershell
python -m unittest discover -s tests
```
