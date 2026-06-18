const state = {
  pages: [],
  pageById: new Map(),
  characters: [],
  characterById: new Map(),
  dialogues: [],
  selectedId: null,
  currentPageId: "all",
};

const els = {
  projectPaths: document.querySelector("#projectPaths"),
  statTotal: document.querySelector("#statTotal"),
  statReviewed: document.querySelector("#statReviewed"),
  statNeeds: document.querySelector("#statNeeds"),
  pageFilter: document.querySelector("#pageFilter"),
  statusFilter: document.querySelector("#statusFilter"),
  searchBox: document.querySelector("#searchBox"),
  dialogueList: document.querySelector("#dialogueList"),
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
  els.pageFilter.innerHTML = `<option value="all">전체 페이지</option>`;
  for (const page of state.pages) {
    const label = page.page_number ? `페이지 ${page.page_number}` : page.page_id;
    els.pageFilter.append(new Option(label, page.page_id));
  }

  els.speakerVerified.innerHTML = `<option value="">화자 미확정</option>`;
  for (const character of state.characters) {
    els.speakerVerified.append(new Option(character.display_name || character.character_id, character.character_id));
  }

  els.characterFilter.innerHTML = `<option value="all">전체 캐릭터</option>`;
  for (const character of state.characters) {
    els.characterFilter.append(new Option(character.display_name || character.character_id, character.character_id));
  }
}

function selectInitialDialogue() {
  if (state.dialogues.length > 0) {
    state.selectedId = String(state.dialogues[0].dialogue_id);
    state.currentPageId = state.dialogues[0].page_id || "all";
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
    els.dialogueList.innerHTML = `<p class="muted">조건에 맞는 대사가 없습니다.</p>`;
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

