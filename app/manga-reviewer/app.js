const state = {
  pages: [],
  pageById: new Map(),
  characters: [],
  characterById: new Map(),
  characterPositions: [],
  dialogues: [],
  selectedId: null,
  currentPageId: "all",
  addMode: false,
  markerMode: false,
  draftStart: null,
  draftBox: null,
};

const els = {
  projectPaths: document.querySelector("#projectPaths"),
  statTotal: document.querySelector("#statTotal"),
  statReviewed: document.querySelector("#statReviewed"),
  statNeeds: document.querySelector("#statNeeds"),
  pageFilter: document.querySelector("#pageFilter"),
  statusFilter: document.querySelector("#statusFilter"),
  searchBox: document.querySelector("#searchBox"),
  autoDetectButton: document.querySelector("#autoDetectButton"),
  characterMarkerSelect: document.querySelector("#characterMarkerSelect"),
  addCharacterButton: document.querySelector("#addCharacterButton"),
  addCharacterPositionButton: document.querySelector("#addCharacterPositionButton"),
  inferSpeakersButton: document.querySelector("#inferSpeakersButton"),
  addCandidateButton: document.querySelector("#addCandidateButton"),
  dialogueList: document.querySelector("#dialogueList"),
  imageStage: document.querySelector("#imageStage"),
  pageImage: document.querySelector("#pageImage"),
  bubbleOverlay: document.querySelector("#bubbleOverlay"),
  emptyPage: document.querySelector("#emptyPage"),
  selectedMeta: document.querySelector("#selectedMeta"),
  dialogueText: document.querySelector("#dialogueText"),
  textType: document.querySelector("#textType"),
  reviewStatus: document.querySelector("#reviewStatus"),
  speakerVerified: document.querySelector("#speakerVerified"),
  speakerCandidates: document.querySelector("#speakerCandidates"),
  reviewerNote: document.querySelector("#reviewerNote"),
  saveButton: document.querySelector("#saveButton"),
  saveNextButton: document.querySelector("#saveNextButton"),
  prevButton: document.querySelector("#prevButton"),
  nextButton: document.querySelector("#nextButton"),
  saveStatus: document.querySelector("#saveStatus"),
  characterRenameSelect: document.querySelector("#characterRenameSelect"),
  characterNameInput: document.querySelector("#characterNameInput"),
  renameCharacterButton: document.querySelector("#renameCharacterButton"),
  characterFilter: document.querySelector("#characterFilter"),
  characterLines: document.querySelector("#characterLines"),
  downloadCharacterJson: document.querySelector("#downloadCharacterJson"),
};

async function loadProject() {
  const response = await fetch("/api/project");
  if (!response.ok) {
    throw new Error("프로젝트를 불러오지 못했습니다.");
  }
  const project = await response.json();
  state.pages = project.pages || [];
  state.pageById = new Map(state.pages.map((page) => [String(page.page_id), page]));
  state.characters = project.characters || [];
  state.characterById = new Map(state.characters.map((character) => [String(character.character_id), character]));
  state.characterPositions = project.character_positions || [];
  state.dialogues = project.dialogues || [];

  const pathText = [
    `후보: ${project.paths?.candidates || "-"}`,
    `저장: ${project.paths?.verified || "-"}`,
  ].join(" · ");
  els.projectPaths.textContent = pathText;

  setupFilters();
  selectInitialDialogue();
  renderAll();
}

function setupFilters() {
  const selectedSpeaker = els.speakerVerified.value;
  const selectedMarker = els.characterMarkerSelect.value;
  const selectedRename = els.characterRenameSelect.value;
  const selectedFilter = els.characterFilter.value;

  els.pageFilter.innerHTML = `<option value="all">전체 페이지</option>`;
  for (const page of state.pages) {
    const label = page.page_number ? `페이지 ${page.page_number}` : page.page_id;
    els.pageFilter.append(new Option(label, page.page_id));
  }

  els.speakerVerified.innerHTML = `<option value="">화자 미확정</option>`;
  els.characterMarkerSelect.innerHTML = `<option value="">캐릭터 선택</option>`;
  els.characterRenameSelect.innerHTML = `<option value="">캐릭터 선택</option>`;
  for (const character of state.characters) {
    els.speakerVerified.append(new Option(character.display_name || character.character_id, character.character_id));
    els.characterMarkerSelect.append(new Option(character.display_name || character.character_id, character.character_id));
    els.characterRenameSelect.append(new Option(character.display_name || character.character_id, character.character_id));
  }

  els.characterFilter.innerHTML = `<option value="all">전체 캐릭터</option>`;
  for (const character of state.characters) {
    els.characterFilter.append(new Option(character.display_name || character.character_id, character.character_id));
  }

  restoreSelectValue(els.speakerVerified, selectedSpeaker);
  restoreSelectValue(els.characterMarkerSelect, selectedMarker);
  restoreSelectValue(els.characterRenameSelect, selectedRename);
  restoreSelectValue(els.characterFilter, selectedFilter || "all");
  syncCharacterNameInput();
}

function restoreSelectValue(select, value) {
  if ([...select.options].some((option) => option.value === value)) {
    select.value = value;
  }
}

function refreshCharacterMaps() {
  state.characterById = new Map(state.characters.map((character) => [String(character.character_id), character]));
}

function syncCharacterNameInput() {
  const character = state.characterById.get(String(els.characterRenameSelect.value));
  els.characterNameInput.value = character?.display_name || "";
}

function selectInitialDialogue() {
  if (state.dialogues.length > 0) {
    state.selectedId = String(state.dialogues[0].dialogue_id);
    state.currentPageId = state.dialogues[0].page_id || "all";
    els.pageFilter.value = state.currentPageId;
  } else if (state.pages.length > 0) {
    state.selectedId = null;
    state.currentPageId = String(state.pages[0].page_id);
    els.pageFilter.value = state.currentPageId;
  }
}

function renderAll() {
  renderStats();
  renderDialogueList();
  renderPage();
  renderInspector();
  renderCharacterLines();
}

function renderStats() {
  const total = state.dialogues.length;
  const reviewed = state.dialogues.filter((row) => row.review_status === "reviewed").length;
  const needs = state.dialogues.filter((row) => row.review_status !== "reviewed").length;
  els.statTotal.textContent = `전체 ${total}`;
  els.statReviewed.textContent = `검수 ${reviewed}`;
  els.statNeeds.textContent = `대기 ${needs}`;
}

function filteredDialogues() {
  const status = els.statusFilter.value;
  const search = els.searchBox.value.trim().toLowerCase();
  return state.dialogues.filter((row) => {
    if (state.currentPageId !== "all" && row.page_id !== state.currentPageId) {
      return false;
    }
    if (status !== "all" && row.review_status !== status) {
      return false;
    }
    if (!search) {
      return true;
    }
    const haystack = [
      row.dialogue_id,
      row.page_id,
      row.panel_id,
      row.bubble_id,
      row.ocr_text,
      row.dialogue_text,
      row.speaker_predicted,
      row.speaker_verified,
      characterName(row.speaker_predicted),
      characterName(row.speaker_verified),
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    return haystack.includes(search);
  });
}

function renderDialogueList() {
  const rows = filteredDialogues();
  els.dialogueList.innerHTML = "";
  if (rows.length === 0) {
    els.dialogueList.innerHTML = `<p class="muted">아직 대사 후보가 없습니다. 페이지 추출이 끝난 상태라면 다음 단계에서 컷/말풍선 후보를 만들면 여기에 표시됩니다.</p>`;
    return;
  }

  rows.forEach((row, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `dialogueItem ${String(row.dialogue_id) === state.selectedId ? "active" : ""}`;
    const text = escapeHtml(row.dialogue_text || row.ocr_text || "(텍스트 없음)");
    const speaker = characterName(row.speaker_verified) || characterName(row.speaker_predicted) || "화자 미정";
    button.innerHTML = `
      <span class="line">${text}</span>
      <span class="meta">
        <span class="badge">${index + 1}</span>
        <span class="badge ${row.review_status || "needs_review"}">${statusLabel(row.review_status)}</span>
        <span class="badge">${typeLabel(row.text_type)}</span>
        <span class="badge">${escapeHtml(speaker)}</span>
      </span>
    `;
    button.addEventListener("click", () => selectDialogue(row.dialogue_id));
    els.dialogueList.append(button);
  });
}

function renderPage() {
  const selected = selectedDialogue();
  const pageId = state.currentPageId === "all" && selected ? selected.page_id : state.currentPageId;
  const page = state.pageById.get(String(pageId));
  els.bubbleOverlay.innerHTML = "";
  els.imageStage.classList.toggle("addMode", state.addMode);
  els.imageStage.classList.toggle("markerMode", state.markerMode);

  if (!page || !page.image_path) {
    els.pageImage.removeAttribute("src");
    els.emptyPage.classList.remove("hidden");
    return;
  }

  els.emptyPage.classList.add("hidden");
  const src = `/media?path=${encodeURIComponent(page.image_path)}`;
  if (!els.pageImage.src.endsWith(src)) {
    els.pageImage.src = src;
  }

  const draw = () => renderOverlays(page);
  if (els.pageImage.complete) {
    draw();
  } else {
    els.pageImage.addEventListener("load", draw, { once: true });
  }
}

function renderOverlays(page) {
  els.bubbleOverlay.innerHTML = "";
  const pageRows = state.dialogues.filter((row) => row.page_id === page.page_id && row.bbox);
  const pageWidth = Number(page.width || els.pageImage.naturalWidth || 1);
  const pageHeight = Number(page.height || els.pageImage.naturalHeight || 1);

  for (const row of pageRows) {
    const box = document.createElement("button");
    const bbox = row.bbox;
    box.type = "button";
    box.className = `bubbleBox ${row.review_status === "reviewed" ? "reviewed" : ""} ${
      String(row.dialogue_id) === state.selectedId ? "active" : ""
    }`;
    box.style.left = `${(Number(bbox.x || 0) / pageWidth) * 100}%`;
    box.style.top = `${(Number(bbox.y || 0) / pageHeight) * 100}%`;
    box.style.width = `${(Number(bbox.w || 0) / pageWidth) * 100}%`;
    box.style.height = `${(Number(bbox.h || 0) / pageHeight) * 100}%`;
    box.innerHTML = `<span class="bubbleLabel">${escapeHtml(row.reading_order ?? row.bubble_id ?? "")}</span>`;
    box.addEventListener("click", () => selectDialogue(row.dialogue_id));
    els.bubbleOverlay.append(box);
  }

  const markers = state.characterPositions.filter((position) => position.page_id === page.page_id && position.point);
  for (const marker of markers) {
    const point = marker.point;
    const element = document.createElement("div");
    element.className = "characterMarker";
    element.style.left = `${(Number(point.x || 0) / pageWidth) * 100}%`;
    element.style.top = `${(Number(point.y || 0) / pageHeight) * 100}%`;
    element.innerHTML = `<span class="characterMarkerLabel">${escapeHtml(characterName(marker.character_id))}</span>`;
    els.bubbleOverlay.append(element);
  }
}

function renderInspector() {
  const row = selectedDialogue();
  const disabled = !row;
  for (const element of [
    els.dialogueText,
    els.textType,
    els.reviewStatus,
    els.speakerVerified,
    els.reviewerNote,
    els.saveButton,
    els.saveNextButton,
    els.prevButton,
    els.nextButton,
  ]) {
    element.disabled = disabled;
  }

  els.speakerCandidates.innerHTML = "";
  if (!row) {
    els.selectedMeta.textContent = "말풍선을 선택하면 여기에서 수정합니다.";
    els.dialogueText.value = "";
    els.reviewerNote.value = "";
    return;
  }

  els.selectedMeta.textContent = [
    row.dialogue_id,
    row.page_id,
    row.panel_id,
    row.bubble_id,
  ]
    .filter(Boolean)
    .join(" · ");
  els.dialogueText.value = row.dialogue_text || row.ocr_text || "";
  els.textType.value = row.text_type || "unknown";
  els.reviewStatus.value = row.review_status || "needs_review";
  els.speakerVerified.value = row.speaker_verified || "";
  els.reviewerNote.value = row.reviewer_note || "";

  const candidates = speakerCandidates(row);
  if (candidates.length === 0) {
    els.speakerCandidates.innerHTML = `<span class="muted">후보 없음</span>`;
  } else {
    for (const candidate of candidates) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "chip";
      const confidence = candidate.confidence == null ? "" : ` ${Math.round(Number(candidate.confidence) * 100)}%`;
      button.textContent = `${characterName(candidate.character_id) || candidate.character_id}${confidence}`;
      button.addEventListener("click", () => {
        els.speakerVerified.value = candidate.character_id;
      });
      els.speakerCandidates.append(button);
    }
  }
}

function renderCharacterLines() {
  const selectedCharacter = els.characterFilter.value;
  const rows = state.dialogues.filter((row) => {
    if (row.text_type !== "dialogue" || row.review_status !== "reviewed") {
      return false;
    }
    if (!row.speaker_verified) {
      return false;
    }
    return selectedCharacter === "all" || row.speaker_verified === selectedCharacter;
  });
  els.characterLines.innerHTML = "";
  if (rows.length === 0) {
    els.characterLines.innerHTML = `<p class="muted">검수 완료된 대사가 아직 없습니다.</p>`;
    return;
  }
  for (const row of rows) {
    const item = document.createElement("div");
    item.className = "characterLine";
    item.innerHTML = `<strong>${escapeHtml(characterName(row.speaker_verified))}</strong><br>${escapeHtml(
      row.dialogue_text || row.ocr_text || "",
    )}`;
    els.characterLines.append(item);
  }
}

function selectDialogue(dialogueId) {
  state.selectedId = String(dialogueId);
  const row = selectedDialogue();
  if (row?.page_id) {
    state.currentPageId = row.page_id;
    els.pageFilter.value = row.page_id;
  }
  els.saveStatus.textContent = "";
  renderAll();
}

function selectedDialogue() {
  return state.dialogues.find((row) => String(row.dialogue_id) === String(state.selectedId));
}

async function saveSelected({ moveNext = false } = {}) {
  const row = selectedDialogue();
  if (!row) {
    return;
  }
  const payload = {
    dialogue_text: els.dialogueText.value.trim(),
    text_type: els.textType.value,
    review_status: els.reviewStatus.value,
    speaker_verified: els.speakerVerified.value || null,
    reviewer_note: els.reviewerNote.value.trim(),
  };

  els.saveStatus.textContent = "저장 중...";
  const response = await fetch(`/api/dialogues/${encodeURIComponent(row.dialogue_id)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    els.saveStatus.textContent = "저장에 실패했습니다.";
    return;
  }
  const result = await response.json();
  const index = state.dialogues.findIndex((item) => String(item.dialogue_id) === String(row.dialogue_id));
  if (index >= 0) {
    state.dialogues[index] = result.dialogue;
  }
  els.saveStatus.textContent = "저장되었습니다.";
  if (moveNext) {
    moveSelection(1);
  } else {
    renderAll();
  }
}

async function createCandidateFromBox(bbox) {
  els.saveStatus.textContent = "후보를 추가하는 중...";
  const created = await postCandidateBox(bbox);
  if (!created) {
    return;
  }

  state.dialogues.push(created);
  state.selectedId = String(created.dialogue_id);
  state.addMode = false;
  els.addCandidateButton.textContent = "말풍선 후보 추가";
  els.saveStatus.textContent = "후보가 추가되었습니다.";
  renderAll();
}

async function postCandidateBox(bbox) {
  const page = currentPage();
  if (!page) {
    return null;
  }

  const response = await fetch("/api/dialogues", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      page_id: page.page_id,
      bbox,
      text_type: "dialogue",
      review_status: "needs_review",
    }),
  });
  if (!response.ok) {
    els.saveStatus.textContent = "후보 추가에 실패했습니다.";
    return null;
  }

  const result = await response.json();
  return result.dialogue;
}

function currentPage() {
  if (state.currentPageId !== "all") {
    return state.pageById.get(String(state.currentPageId));
  }
  const selected = selectedDialogue();
  if (selected?.page_id) {
    return state.pageById.get(String(selected.page_id));
  }
  return state.pages[0] || null;
}

function toggleAddMode() {
  state.addMode = !state.addMode;
  state.markerMode = false;
  state.draftStart = null;
  removeDraftBox();
  els.addCandidateButton.textContent = state.addMode ? "후보 추가 취소" : "말풍선 후보 추가";
  els.addCharacterPositionButton.textContent = "캐릭터 위치 표시";
  els.saveStatus.textContent = state.addMode ? "이미지 위에서 말풍선을 드래그하세요." : "";
  renderPage();
}

function imagePoint(event) {
  const rect = els.pageImage.getBoundingClientRect();
  if (!rect.width || !rect.height || !els.pageImage.naturalWidth || !els.pageImage.naturalHeight) {
    return null;
  }
  const x = Math.min(Math.max(event.clientX - rect.left, 0), rect.width);
  const y = Math.min(Math.max(event.clientY - rect.top, 0), rect.height);
  return {
    displayX: x,
    displayY: y,
    imageX: Math.round((x / rect.width) * els.pageImage.naturalWidth),
    imageY: Math.round((y / rect.height) * els.pageImage.naturalHeight),
  };
}

function beginDraft(event) {
  if (state.markerMode) {
    addCharacterPosition(event);
    return;
  }
  if (!state.addMode || event.target.closest(".bubbleBox")) {
    return;
  }
  const point = imagePoint(event);
  if (!point) {
    return;
  }
  event.preventDefault();
  state.draftStart = point;
  removeDraftBox();
  state.draftBox = document.createElement("div");
  state.draftBox.className = "draftBubbleBox";
  els.bubbleOverlay.append(state.draftBox);
  updateDraft(event);
}

function updateDraft(event) {
  if (!state.addMode || !state.draftStart || !state.draftBox) {
    return;
  }
  const point = imagePoint(event);
  if (!point) {
    return;
  }
  const left = Math.min(state.draftStart.displayX, point.displayX);
  const top = Math.min(state.draftStart.displayY, point.displayY);
  const width = Math.abs(state.draftStart.displayX - point.displayX);
  const height = Math.abs(state.draftStart.displayY - point.displayY);
  state.draftBox.style.left = `${left}px`;
  state.draftBox.style.top = `${top}px`;
  state.draftBox.style.width = `${width}px`;
  state.draftBox.style.height = `${height}px`;
}

function finishDraft(event) {
  if (!state.addMode || !state.draftStart) {
    return;
  }
  const end = imagePoint(event);
  const start = state.draftStart;
  state.draftStart = null;
  removeDraftBox();
  if (!end) {
    return;
  }

  const x = Math.min(start.imageX, end.imageX);
  const y = Math.min(start.imageY, end.imageY);
  const w = Math.abs(start.imageX - end.imageX);
  const h = Math.abs(start.imageY - end.imageY);
  if (w < 8 || h < 8) {
    els.saveStatus.textContent = "후보 영역이 너무 작습니다.";
    return;
  }
  createCandidateFromBox({ x, y, w, h });
}

function removeDraftBox() {
  if (state.draftBox) {
    state.draftBox.remove();
    state.draftBox = null;
  }
}

async function addCharacterPosition(event) {
  const characterId = els.characterMarkerSelect.value;
  if (!characterId) {
    els.saveStatus.textContent = "먼저 캐릭터를 선택하세요.";
    return;
  }
  const page = currentPage();
  const point = imagePoint(event);
  if (!page || !point) {
    return;
  }
  event.preventDefault();
  els.saveStatus.textContent = "캐릭터 위치를 저장하는 중...";
  const response = await fetch("/api/character-positions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      page_id: page.page_id,
      character_id: characterId,
      point: { x: point.imageX, y: point.imageY },
    }),
  });
  if (!response.ok) {
    els.saveStatus.textContent = "캐릭터 위치 저장에 실패했습니다.";
    return;
  }
  const result = await response.json();
  state.characterPositions.push(result.character_position);
  state.markerMode = false;
  els.addCharacterPositionButton.textContent = "캐릭터 위치 표시";
  els.saveStatus.textContent = `${characterName(characterId)} 위치를 저장했습니다.`;
  renderAll();
}

async function addCharacterGroup() {
  els.saveStatus.textContent = "캐릭터 그룹을 추가하는 중...";
  const response = await fetch("/api/characters", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
  if (!response.ok) {
    els.saveStatus.textContent = "캐릭터 그룹 추가에 실패했습니다.";
    return;
  }
  const result = await response.json();
  state.characters.push(result.character);
  refreshCharacterMaps();
  setupFilters();
  els.characterMarkerSelect.value = result.character.character_id;
  els.characterRenameSelect.value = result.character.character_id;
  syncCharacterNameInput();
  els.saveStatus.textContent = `${result.character.display_name} 그룹을 추가했습니다.`;
  renderAll();
}

async function renameCharacter() {
  const characterId = els.characterRenameSelect.value;
  const displayName = els.characterNameInput.value.trim();
  if (!characterId) {
    els.saveStatus.textContent = "이름을 바꿀 캐릭터를 선택하세요.";
    return;
  }
  if (!displayName) {
    els.saveStatus.textContent = "새 이름을 입력하세요.";
    return;
  }

  els.saveStatus.textContent = "캐릭터 이름을 저장하는 중...";
  const response = await fetch(`/api/characters/${encodeURIComponent(characterId)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ display_name: displayName }),
  });
  if (!response.ok) {
    els.saveStatus.textContent = "캐릭터 이름 저장에 실패했습니다.";
    return;
  }
  const result = await response.json();
  const index = state.characters.findIndex((character) => String(character.character_id) === String(characterId));
  if (index >= 0) {
    state.characters[index] = result.character;
  }
  refreshCharacterMaps();
  setupFilters();
  els.characterRenameSelect.value = characterId;
  els.characterMarkerSelect.value = characterId;
  syncCharacterNameInput();
  els.saveStatus.textContent = "캐릭터 이름을 변경했습니다.";
  renderAll();
}

function toggleMarkerMode() {
  state.markerMode = !state.markerMode;
  state.addMode = false;
  state.draftStart = null;
  removeDraftBox();
  els.addCandidateButton.textContent = "말풍선 후보 추가";
  els.addCharacterPositionButton.textContent = state.markerMode ? "위치 표시 취소" : "캐릭터 위치 표시";
  els.saveStatus.textContent = state.markerMode ? "이미지에서 캐릭터 위치를 클릭하세요." : "";
  renderPage();
}

async function inferSpeakers() {
  const page = currentPage();
  if (!page) {
    return;
  }
  els.saveStatus.textContent = "화자를 추정하는 중...";
  const response = await fetch("/api/infer-speakers", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ page_id: page.page_id }),
  });
  if (!response.ok) {
    els.saveStatus.textContent = "화자 추정에 실패했습니다.";
    return;
  }
  const result = await response.json();
  const updatedById = new Map((result.dialogues || []).map((row) => [String(row.dialogue_id), row]));
  state.dialogues = state.dialogues.map((row) => updatedById.get(String(row.dialogue_id)) || row);
  els.saveStatus.textContent = "화자 후보를 갱신했습니다.";
  renderAll();
}

async function autoDetectCandidates() {
  const page = currentPage();
  if (!page || !els.pageImage.complete || !els.pageImage.naturalWidth || !els.pageImage.naturalHeight) {
    els.saveStatus.textContent = "이미지를 먼저 불러와야 합니다.";
    return;
  }

  els.saveStatus.textContent = "말풍선 후보를 탐지하는 중...";
  await nextFrame();
  const detected = detectBubbleBoxes();
  const freshBoxes = detected.filter((box) => !hasDuplicateCandidate(box));
  if (freshBoxes.length === 0) {
    els.saveStatus.textContent = "새로 추가할 후보가 없습니다.";
    return;
  }

  const created = [];
  for (const box of freshBoxes) {
    const dialogue = await postCandidateBox(box);
    if (dialogue) {
      created.push(dialogue);
    }
  }
  state.dialogues.push(...created);
  if (created.length > 0) {
    state.selectedId = String(created[0].dialogue_id);
  }
  els.saveStatus.textContent = `자동 후보 ${created.length}개를 추가했습니다.`;
  renderAll();
}

function detectBubbleBoxes() {
  const canvas = document.createElement("canvas");
  const width = els.pageImage.naturalWidth;
  const height = els.pageImage.naturalHeight;
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  context.drawImage(els.pageImage, 0, 0, width, height);
  const data = context.getImageData(0, 0, width, height).data;
  const whiteMask = new Uint8Array(width * height);

  for (let i = 0, p = 0; i < data.length; i += 4, p += 1) {
    const luma = (data[i] * 299 + data[i + 1] * 587 + data[i + 2] * 114) / 1000;
    if (luma > 242) {
      whiteMask[p] = 1;
    }
  }

  const seen = new Uint8Array(width * height);
  const components = [];
  const minArea = Math.max(3000, Math.round(width * height * 0.008));
  const maxArea = Math.round(width * height * 0.055);

  for (let index = 0; index < whiteMask.length; index += 1) {
    if (!whiteMask[index] || seen[index]) {
      continue;
    }
    const component = floodFillWhite(index, width, height, whiteMask, seen);
    if (!component) {
      continue;
    }
    const { x, y, w, h, area } = component;
    const fill = area / (w * h);
    if (w < 45 || h < 45 || w > width * 0.4 || h > height * 0.32) {
      continue;
    }
    if (area < minArea || area > maxArea || fill < 0.45) {
      continue;
    }
    if (x <= 2 || y <= 2 || x + w >= width - 2 || y + h >= height - 2) {
      continue;
    }
    const darkDensity = darkPixelDensity(data, width, component);
    if (darkDensity < 0.03 || darkDensity > 0.16) {
      continue;
    }
    const textLikeParts = countTextLikeDarkParts(data, width, component);
    if (textLikeParts < 50) {
      continue;
    }
    components.push(expandBox(component, width, height, 4));
  }

  return nonMaxSuppression(components).sort((a, b) => a.y - b.y || a.x - b.x);
}

function floodFillWhite(start, width, height, mask, seen) {
  const stack = [start];
  seen[start] = 1;
  let area = 0;
  let minX = width;
  let minY = height;
  let maxX = 0;
  let maxY = 0;

  while (stack.length > 0) {
    const current = stack.pop();
    const y = Math.floor(current / width);
    const x = current - y * width;
    area += 1;
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;

    if (x > 0) addWhiteNeighbor(current - 1, stack, mask, seen);
    if (x < width - 1) addWhiteNeighbor(current + 1, stack, mask, seen);
    if (y > 0) addWhiteNeighbor(current - width, stack, mask, seen);
    if (y < height - 1) addWhiteNeighbor(current + width, stack, mask, seen);
  }

  if (area < 200) {
    return null;
  }
  return { x: minX, y: minY, w: maxX - minX + 1, h: maxY - minY + 1, area };
}

function addWhiteNeighbor(index, stack, mask, seen) {
  if (mask[index] && !seen[index]) {
    seen[index] = 1;
    stack.push(index);
  }
}

function darkPixelDensity(data, imageWidth, box) {
  let dark = 0;
  for (let y = box.y; y < box.y + box.h; y += 1) {
    for (let x = box.x; x < box.x + box.w; x += 1) {
      const offset = (y * imageWidth + x) * 4;
      const luma = (data[offset] * 299 + data[offset + 1] * 587 + data[offset + 2] * 114) / 1000;
      if (luma < 100) {
        dark += 1;
      }
    }
  }
  return dark / (box.w * box.h);
}

function countTextLikeDarkParts(data, imageWidth, box) {
  const width = box.w;
  const height = box.h;
  const mask = new Uint8Array(width * height);
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const offset = ((box.y + y) * imageWidth + box.x + x) * 4;
      const luma = (data[offset] * 299 + data[offset + 1] * 587 + data[offset + 2] * 114) / 1000;
      if (luma < 90) {
        mask[y * width + x] = 1;
      }
    }
  }

  const seen = new Uint8Array(width * height);
  let count = 0;
  for (let index = 0; index < mask.length; index += 1) {
    if (!mask[index] || seen[index]) {
      continue;
    }
    const part = floodFillDark(index, width, height, mask, seen);
    if (part.area >= 3 && part.area <= 800 && part.w <= 50 && part.h <= 50) {
      count += 1;
    }
  }
  return count;
}

function floodFillDark(start, width, height, mask, seen) {
  const stack = [start];
  seen[start] = 1;
  let area = 0;
  let minX = width;
  let minY = height;
  let maxX = 0;
  let maxY = 0;

  while (stack.length > 0) {
    const current = stack.pop();
    const y = Math.floor(current / width);
    const x = current - y * width;
    area += 1;
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
    if (x > 0) addDarkNeighbor(current - 1, stack, mask, seen);
    if (x < width - 1) addDarkNeighbor(current + 1, stack, mask, seen);
    if (y > 0) addDarkNeighbor(current - width, stack, mask, seen);
    if (y < height - 1) addDarkNeighbor(current + width, stack, mask, seen);
  }
  return { area, w: maxX - minX + 1, h: maxY - minY + 1 };
}

function addDarkNeighbor(index, stack, mask, seen) {
  if (mask[index] && !seen[index]) {
    seen[index] = 1;
    stack.push(index);
  }
}

function expandBox(box, imageWidth, imageHeight, padding) {
  const x = Math.max(0, box.x - padding);
  const y = Math.max(0, box.y - padding);
  const right = Math.min(imageWidth, box.x + box.w + padding);
  const bottom = Math.min(imageHeight, box.y + box.h + padding);
  return { x, y, w: right - x, h: bottom - y };
}

function nonMaxSuppression(boxes) {
  const sorted = [...boxes].sort((a, b) => b.w * b.h - a.w * a.h);
  const kept = [];
  for (const box of sorted) {
    if (kept.some((existing) => boxOverlapRatio(box, existing) > 0.55)) {
      continue;
    }
    kept.push(box);
  }
  return kept;
}

function hasDuplicateCandidate(box) {
  return state.dialogues.some((row) => row.page_id === currentPage()?.page_id && row.bbox && boxOverlapRatio(box, row.bbox) > 0.55);
}

function boxOverlapRatio(a, b) {
  const left = Math.max(Number(a.x), Number(b.x));
  const top = Math.max(Number(a.y), Number(b.y));
  const right = Math.min(Number(a.x) + Number(a.w), Number(b.x) + Number(b.w));
  const bottom = Math.min(Number(a.y) + Number(a.h), Number(b.y) + Number(b.h));
  if (right <= left || bottom <= top) {
    return 0;
  }
  const intersection = (right - left) * (bottom - top);
  const smaller = Math.min(Number(a.w) * Number(a.h), Number(b.w) * Number(b.h));
  return intersection / smaller;
}

function nextFrame() {
  return new Promise((resolve) => requestAnimationFrame(resolve));
}

function moveSelection(delta) {
  const rows = filteredDialogues();
  if (rows.length === 0) {
    return;
  }
  const index = rows.findIndex((row) => String(row.dialogue_id) === String(state.selectedId));
  const nextIndex = Math.min(Math.max(index + delta, 0), rows.length - 1);
  selectDialogue(rows[nextIndex].dialogue_id);
}

function speakerCandidates(row) {
  if (Array.isArray(row.speaker_candidates)) {
    return row.speaker_candidates
      .map((candidate) => {
        if (typeof candidate === "string") {
          return { character_id: candidate };
        }
        return candidate;
      })
      .filter((candidate) => candidate.character_id);
  }
  if (row.speaker_predicted) {
    return [{ character_id: row.speaker_predicted, confidence: row.confidence }];
  }
  return [];
}

function characterName(characterId) {
  if (!characterId) {
    return "";
  }
  const character = state.characterById.get(String(characterId));
  return character?.display_name || String(characterId);
}

function statusLabel(status) {
  return {
    reviewed: "완료",
    blocked: "보류",
    needs_review: "대기",
  }[status || "needs_review"] || status;
}

function typeLabel(type) {
  return {
    dialogue: "대사",
    narration: "내레이션",
    sfx: "효과음",
    sign_text: "배경",
    editorial: "편집",
    unknown: "불확실",
  }[type || "unknown"] || type;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function downloadCharacterJson() {
  const rows = state.dialogues
    .filter((row) => row.text_type === "dialogue" && row.review_status === "reviewed" && row.speaker_verified)
    .map((row) => ({
      character_id: row.speaker_verified,
      character_name: characterName(row.speaker_verified),
      dialogue_id: row.dialogue_id,
      page_id: row.page_id,
      panel_id: row.panel_id,
      bubble_id: row.bubble_id,
      reading_order: row.reading_order,
      dialogue_text: row.dialogue_text || row.ocr_text || "",
    }));
  const blob = new Blob([JSON.stringify(rows, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "manga_character_dialogues.json";
  link.click();
  URL.revokeObjectURL(url);
}

els.pageFilter.addEventListener("change", () => {
  state.currentPageId = els.pageFilter.value;
  renderAll();
});
els.statusFilter.addEventListener("change", renderAll);
els.searchBox.addEventListener("input", renderAll);
els.autoDetectButton.addEventListener("click", autoDetectCandidates);
els.addCharacterButton.addEventListener("click", addCharacterGroup);
els.addCharacterPositionButton.addEventListener("click", toggleMarkerMode);
els.inferSpeakersButton.addEventListener("click", inferSpeakers);
els.addCandidateButton.addEventListener("click", toggleAddMode);
els.imageStage.addEventListener("pointerdown", beginDraft);
els.imageStage.addEventListener("pointermove", updateDraft);
els.imageStage.addEventListener("pointerup", finishDraft);
els.imageStage.addEventListener("pointerleave", updateDraft);
els.characterRenameSelect.addEventListener("change", syncCharacterNameInput);
els.renameCharacterButton.addEventListener("click", renameCharacter);
els.characterFilter.addEventListener("change", renderCharacterLines);
els.saveButton.addEventListener("click", () => saveSelected());
els.saveNextButton.addEventListener("click", () => saveSelected({ moveNext: true }));
els.prevButton.addEventListener("click", () => moveSelection(-1));
els.nextButton.addEventListener("click", () => moveSelection(1));
els.downloadCharacterJson.addEventListener("click", downloadCharacterJson);

document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
    event.preventDefault();
    saveSelected();
  }
});

loadProject().catch((error) => {
  els.projectPaths.textContent = error.message;
});
