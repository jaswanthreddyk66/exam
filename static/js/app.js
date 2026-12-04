/* ExamForge AI Frontend Controller */

(function () {
  "use strict";

  const STORAGE_KEY = "examforge_gemini_key";

  const state = {
    activeView: "forge",
    currentPaper: null,
    showAnswerKey: false,
    selectedFiles: [],
    samples: [],
    serverApiConfigured: false,
  };

  const $ = (id) => document.getElementById(id);

  const els = {
    navTabs: document.querySelectorAll(".nav-tab"),
    views: {
      forge: $("view-forge"),
      vault: $("view-vault"),
      bank: $("view-bank"),
    },
    navPaperCount: $("navPaperCount"),
    navQuestionCount: $("navQuestionCount"),
    apiIndicator: $("apiIndicator"),

    // Input controls
    sampleSelect: $("sampleSelect"),
    paperTitle: $("paperTitle"),
    courseCode: $("courseCode"),
    examType: $("examType"),
    difficulty: $("difficulty"),
    totalMarks: $("totalMarks"),
    duration: $("duration"),
    pdfDropzone: $("pdfDropzone"),
    pdfInput: $("pdfInput"),
    fileChipList: $("fileChipList"),
    syllabusInput: $("syllabusInput"),
    sourceWordMeta: $("sourceWordMeta"),
    formError: $("formError"),
    clearBtn: $("clearBtn"),
    generateBtn: $("generateBtn"),

    // Output controls
    outputToolbar: $("outputToolbar"),
    starCurrentBtn: $("starCurrentBtn"),
    toggleKeyBtn: $("toggleKeyBtn"),
    exportMdBtn: $("exportMdBtn"),
    printPaperBtn: $("printPaperBtn"),
    loadingBar: $("loadingBar"),
    outputEmpty: $("outputEmpty"),
    outputContent: $("outputContent"),
    engineNotice: $("engineNotice"),
    outCourseCode: $("outCourseCode"),
    outExamType: $("outExamType"),
    outDifficulty: $("outDifficulty"),
    outTitle: $("outTitle"),
    outDuration: $("outDuration"),
    outMarks: $("outMarks"),
    outSourcesBox: $("outSourcesBox"),
    outSources: $("outSources"),
    outInstructions: $("outInstructions"),
    outSections: $("outSections"),

    // Vault view
    statTotalPapers: $("statTotalPapers"),
    statStarredPapers: $("statStarredPapers"),
    vaultSearch: $("vaultSearch"),
    vaultTypeFilter: $("vaultTypeFilter"),
    vaultStarredOnly: $("vaultStarredOnly"),
    vaultTableBody: $("vaultTableBody"),
    vaultEmpty: $("vaultEmpty"),

    // Question Bank view
    bankSearch: $("bankSearch"),
    bankTypeFilter: $("bankTypeFilter"),
    bankGrid: $("bankGrid"),
    bankEmpty: $("bankEmpty"),

    // Modal & toast
    openSettingsBtn: $("openSettingsBtn"),
    settingsModal: $("settingsModal"),
    closeSettingsBtn: $("closeSettingsBtn"),
    serverKeyNote: $("serverKeyNote"),
    apiKeyInput: $("apiKeyInput"),
    saveApiKeyBtn: $("saveApiKeyBtn"),
    clearApiKeyBtn: $("clearApiKeyBtn"),
    toast: $("toast"),
  };

  let toastTimer = null;

  function showToast(msg) {
    els.toast.textContent = msg;
    els.toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => els.toast.classList.add("hidden"), 2700);
  }

  function escapeHtml(str) {
    const d = document.createElement("div");
    d.textContent = str == null ? "" : String(str);
    return d.innerHTML;
  }

  function getSavedApiKey() {
    return (localStorage.getItem(STORAGE_KEY) || "").trim();
  }

  function updateApiIndicator() {
    const active = Boolean(getSavedApiKey() || state.serverApiConfigured);
    els.apiIndicator.classList.toggle("connected", active);
    els.openSettingsBtn.title = active
      ? "Gemini API key configured"
      : "No API key set (offline fallback mode)";
  }

  async function apiFetch(url, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    const localKey = getSavedApiKey();
    if (localKey) {
      headers["X-Gemini-Key"] = localKey;
    }
    const resp = await fetch(url, Object.assign({}, options, { headers }));
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.error || `Request failed (${resp.status})`);
    }
    return data;
  }

  function formatDate(iso) {
    if (!iso) return "—";
    const norm = iso.includes("T") ? iso : iso.replace(" ", "T") + "Z";
    const dt = new Date(norm);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  }

  function setError(msg) {
    if (!msg) {
      els.formError.textContent = "";
      els.formError.classList.add("hidden");
    } else {
      els.formError.textContent = msg;
      els.formError.classList.remove("hidden");
    }
  }

  function updateWordCount() {
    const text = els.syllabusInput.value.trim();
    const count = text ? text.split(/\s+/).length : 0;
    const filesLabel = state.selectedFiles.length
      ? ` · ${state.selectedFiles.length} PDF${state.selectedFiles.length > 1 ? "s" : ""}`
      : "";
    els.sourceWordMeta.textContent = `${count} words${filesLabel}`;
  }

  // FILE ATTACHMENT MANAGEMENT (MULTI-PDF / TXT)
  function addFiles(fileList) {
    setError("");
    for (const f of Array.from(fileList)) {
      const lower = f.name.toLowerCase();
      if (!lower.endsWith(".pdf") && !lower.endsWith(".txt") && !lower.endsWith(".md")) {
        setError(`Unsupported file '${f.name}'. Please upload PDF or TXT files.`);
        continue;
      }
      if (!state.selectedFiles.some((x) => x.name === f.name && x.size === f.size)) {
        state.selectedFiles.push(f);
      }
    }
    renderFileChips();
    updateWordCount();
  }

  function renderFileChips() {
    if (state.selectedFiles.length === 0) {
      els.fileChipList.innerHTML = "";
      els.fileChipList.classList.add("hidden");
      return;
    }
    els.fileChipList.classList.remove("hidden");
    els.fileChipList.innerHTML = state.selectedFiles
      .map(
        (f, idx) => `
          <li class="file-chip">
            <span>${escapeHtml(f.name)} (${Math.max(1, Math.round(f.size / 1024))} KB)</span>
            <button type="button" data-remove-idx="${idx}" aria-label="Remove ${escapeHtml(f.name)}">&times;</button>
          </li>
        `
      )
      .join("");
  }

  function switchView(viewName) {
    state.activeView = viewName;
    els.navTabs.forEach((t) => t.classList.toggle("active", t.dataset.view === viewName));
    Object.entries(els.views).forEach(([k, sec]) => sec.classList.toggle("active", k === viewName));

    if (viewName === "vault") loadVault();
    if (viewName === "bank") loadBank();
  }

  async function loadStats() {
    try {
      const s = await apiFetch("/api/stats");
      els.navPaperCount.textContent = s.total_papers;
      els.navQuestionCount.textContent = s.total_questions;
      els.statTotalPapers.textContent = s.total_papers;
      els.statStarredPapers.textContent = s.starred_papers;
      state.serverApiConfigured = Boolean(s.server_api_configured);
      els.serverKeyNote.classList.toggle("hidden", !state.serverApiConfigured);
      updateApiIndicator();
    } catch (err) {
      console.error("Failed to load stats:", err);
    }
  }

  async function loadSamples() {
    try {
      const data = await apiFetch("/api/samples");
      state.samples = data.samples || [];
      state.samples.forEach((sample) => {
        const opt = document.createElement("option");
        opt.value = sample.id;
        opt.textContent = sample.label;
        els.sampleSelect.appendChild(opt);
      });
    } catch (err) {
      console.error("Failed to load samples:", err);
    }
  }

  // RENDER QUESTION PAPER
  function renderPaper(paper) {
    state.currentPaper = paper;
    state.showAnswerKey = false;
    updateKeyButton();

    els.outputEmpty.classList.add("hidden");
    els.outputContent.classList.remove("hidden");
    els.outputToolbar.classList.remove("hidden");
    els.engineNotice.classList.toggle("hidden", paper.engine !== "offline_fallback");
    els.starCurrentBtn.classList.toggle("starred", Boolean(paper.is_starred));

    els.outCourseCode.textContent = paper.course_code || "EXAM-01";
    els.outExamType.textContent = `${paper.exam_type || "Practice"} Paper`;
    els.outDifficulty.textContent = paper.difficulty || "Balanced";
    els.outTitle.textContent = paper.title || "Practice Question Paper";
    els.outDuration.textContent = paper.duration || "90 Minutes";
    els.outMarks.textContent = paper.total_marks || 50;

    if (paper.source_filenames) {
      els.outSources.textContent = paper.source_filenames;
      els.outSourcesBox.classList.remove("hidden");
    } else {
      els.outSourcesBox.classList.add("hidden");
    }

    const instructions = paper.instructions || [];
    els.outInstructions.innerHTML = instructions.map((i) => `<li>${escapeHtml(i)}</li>`).join("");

    // Group questions by Section A / B / C
    const grouped = {};
    (paper.questions || []).forEach((q) => {
      const sec = q.section || "A";
      if (!grouped[sec]) grouped[sec] = [];
      grouped[sec].push(q);
    });

    const sectionTitles = {
      A: "Section A — Multiple Choice Questions",
      B: "Section B — Short Answer Questions",
      C: "Section C — Long Answer & Analytical Questions",
    };

    els.outSections.innerHTML = Object.keys(grouped)
      .sort()
      .map((sec) => {
        const qs = grouped[sec];
        const secTotal = qs.reduce((acc, q) => acc + (Number(q.marks) || 0), 0);
        const heading = sectionTitles[sec] || `Section ${sec}`;

        const itemsHtml = qs
          .map((q) => {
            const optsHtml =
              q.options && q.options.length
                ? `<ul class="mcq-options">${q.options.map((o) => `<li>${escapeHtml(o)}</li>`).join("")}</ul>`
                : "";

            const keyHtml = q.answer_key
              ? `<div class="answer-key-box ${state.showAnswerKey ? "" : "hidden"}"><strong>Answer Key:</strong> ${escapeHtml(q.answer_key)}</div>`
              : "";

            return `
              <div class="question-item">
                <div class="question-top">
                  <p class="question-prompt"><span class="q-num-bold">Q${q.q_number}.</span>${escapeHtml(q.prompt)}</p>
                  <span class="q-marks-pill">[${q.marks} ${q.marks === 1 ? "Mark" : "Marks"}]</span>
                </div>
                <div class="q-tags-row no-print">
                  <span class="topic-chip">${escapeHtml(q.topic)}</span>
                  <span class="bloom-chip">${escapeHtml(q.bloom_level)}</span>
                </div>
                ${optsHtml}
                ${keyHtml}
              </div>
            `;
          })
          .join("");

        return `
          <section class="exam-section-block">
            <div class="section-banner">
              <h3 class="section-title">${escapeHtml(heading)}</h3>
              <span class="section-marks">${secTotal} Marks</span>
            </div>
            ${itemsHtml}
          </section>
        `;
      })
      .join("");
  }

  function updateKeyButton() {
    els.toggleKeyBtn.textContent = state.showAnswerKey ? "Hide Answer Key" : "Show Answer Key";
    els.toggleKeyBtn.classList.toggle("active-key", state.showAnswerKey);
    document.querySelectorAll("#outSections .answer-key-box").forEach((box) => {
      box.classList.toggle("hidden", !state.showAnswerKey);
    });
  }

  // GENERATE PAPER
  async function handleGenerate() {
    setError("");
    const syllabus = els.syllabusInput.value.trim();

    if (!syllabus && state.selectedFiles.length === 0) {
      setError("Please paste a syllabus or attach at least one lecture PDF / TXT file.");
      return;
    }

    els.generateBtn.disabled = true;
    els.generateBtn.querySelector(".btn-label").textContent = "Forging Paper...";
    els.loadingBar.classList.remove("hidden");

    try {
      const formData = new FormData();
      formData.append("title", els.paperTitle.value.trim());
      formData.append("course_code", els.courseCode.value.trim() || "CS-101");
      formData.append("exam_type", els.examType.value);
      formData.append("difficulty", els.difficulty.value);
      formData.append("total_marks", els.totalMarks.value);
      formData.append("duration", els.duration.value);
      formData.append("syllabus", syllabus);
      state.selectedFiles.forEach((f) => formData.append("files", f));

      const data = await apiFetch("/api/generate", {
        method: "POST",
        body: formData,
      });

      renderPaper(data.paper);
      els.paperTitle.value = data.paper.title;
      await loadStats();
      showToast("Practice question paper archived to SQLite.");
    } catch (err) {
      setError(err.message);
    } finally {
      els.generateBtn.disabled = false;
      els.generateBtn.querySelector(".btn-label").textContent = "Forge Question Paper";
      els.loadingBar.classList.add("hidden");
    }
  }

  // EXPORT MARKDOWN
  function exportMarkdown() {
    const p = state.currentPaper;
    if (!p) return;
    const lines = [
      `# ${p.title}`,
      `**Course:** ${p.course_code} | **Pattern:** ${p.exam_type} | **Time:** ${p.duration} | **Max Marks:** ${p.total_marks}`,
      "",
      "## General Instructions",
      ...(p.instructions || []).map((i) => `- ${i}`),
      "",
    ];

    let lastSec = "";
    (p.questions || []).forEach((q) => {
      if (q.section !== lastSec) {
        lastSec = q.section;
        lines.push(`## Section ${lastSec}`, "");
      }
      lines.push(`**Q${q.q_number}.** ${q.prompt} _[${q.marks} Marks]_`);
      if (q.options && q.options.length) {
        q.options.forEach((o) => lines.push(`- ${o}`));
      }
      if (state.showAnswerKey && q.answer_key) {
        lines.push(`> **Answer Key:** ${q.answer_key}`);
      }
      lines.push("");
    });

    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(p.title || "exam-paper").toLowerCase().replace(/[^a-z0-9]+/g, "-")}.md`;
    a.click();
    URL.revokeObjectURL(url);
    showToast("Exported question paper as Markdown.");
  }

  // VAULT VIEW
  async function loadVault() {
    const params = new URLSearchParams();
    if (els.vaultSearch.value.trim()) params.set("q", els.vaultSearch.value.trim());
    if (els.vaultTypeFilter.value !== "All") params.set("exam_type", els.vaultTypeFilter.value);
    if (els.vaultStarredOnly.checked) params.set("starred", "1");

    try {
      const data = await apiFetch(`/api/papers?${params.toString()}`);
      renderVaultRows(data.papers || []);
    } catch (err) {
      showToast(err.message);
    }
  }

  function renderVaultRows(papers) {
    if (papers.length === 0) {
      els.vaultTableBody.innerHTML = "";
      els.vaultEmpty.classList.remove("hidden");
      return;
    }

    els.vaultEmpty.classList.add("hidden");
    els.vaultTableBody.innerHTML = papers
      .map(
        (p) => `
          <tr>
            <td>
              <button class="icon-btn ${p.is_starred ? "starred" : ""}" data-action="star" data-id="${p.id}" type="button" title="Toggle bookmark">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                  <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"></polygon>
                </svg>
              </button>
            </td>
            <td>
              <button class="row-title-btn" data-action="open" data-id="${p.id}" type="button">${escapeHtml(p.title)}</button>
              <div class="row-snippet">${escapeHtml(p.course_code)}${p.source_filenames ? " · PDF: " + escapeHtml(p.source_filenames) : ""}</div>
            </td>
            <td><span class="pattern-badge">${escapeHtml(p.exam_type)}</span></td>
            <td class="mono-meta">${p.total_marks}</td>
            <td class="mono-meta">${p.question_count || 0}</td>
            <td class="mono-meta">${formatDate(p.created_at)}</td>
            <td class="align-right">
              <button class="btn btn-ghost btn-xs" data-action="open" data-id="${p.id}" type="button">Open</button>
              <button class="btn btn-danger-ghost btn-xs" data-action="delete" data-id="${p.id}" type="button">Delete</button>
            </td>
          </tr>
        `
      )
      .join("");
  }

  async function openPaper(id) {
    try {
      const data = await apiFetch(`/api/papers/${id}`);
      const p = data.paper;
      els.paperTitle.value = p.title;
      els.courseCode.value = p.course_code;
      els.examType.value = p.exam_type;
      els.difficulty.value = p.difficulty;
      els.duration.value = p.duration;
      els.syllabusInput.value = p.source_syllabus || "";
      state.selectedFiles = [];
      renderFileChips();
      updateWordCount();
      renderPaper(p);
      switchView("forge");
    } catch (err) {
      showToast(err.message);
    }
  }

  async function toggleStar(id) {
    try {
      const data = await apiFetch(`/api/papers/${id}/star`, { method: "PATCH" });
      if (state.currentPaper && state.currentPaper.id === id) {
        state.currentPaper.is_starred = data.is_starred;
        els.starCurrentBtn.classList.toggle("starred", data.is_starred);
      }
      await loadStats();
      if (state.activeView === "vault") loadVault();
      showToast(data.is_starred ? "Paper bookmarked." : "Bookmark removed.");
    } catch (err) {
      showToast(err.message);
    }
  }

  async function removePaper(id) {
    if (!window.confirm("Delete this question paper and its questions from SQLite?")) return;
    try {
      await apiFetch(`/api/papers/${id}`, { method: "DELETE" });
      if (state.currentPaper && state.currentPaper.id === id) {
        state.currentPaper = null;
        els.outputContent.classList.add("hidden");
        els.outputToolbar.classList.add("hidden");
        els.outputEmpty.classList.remove("hidden");
      }
      await loadStats();
      await loadVault();
      showToast("Question paper deleted.");
    } catch (err) {
      showToast(err.message);
    }
  }

  // QUESTION BANK VIEW
  async function loadBank() {
    const params = new URLSearchParams();
    if (els.bankSearch.value.trim()) params.set("q", els.bankSearch.value.trim());
    if (els.bankTypeFilter.value !== "All") params.set("q_type", els.bankTypeFilter.value);

    try {
      const data = await apiFetch(`/api/questions?${params.toString()}`);
      renderBank(data.questions || []);
    } catch (err) {
      showToast(err.message);
    }
  }

  function renderBank(questions) {
    if (questions.length === 0) {
      els.bankGrid.innerHTML = "";
      els.bankEmpty.classList.remove("hidden");
      return;
    }
    els.bankEmpty.classList.add("hidden");
    els.bankGrid.innerHTML = questions
      .map(
        (q) => `
          <article class="bank-card">
            <div class="bank-card-top">
              <span class="pattern-badge">${escapeHtml(q.q_type)}</span>
              <span class="q-marks-pill">${q.marks} Marks</span>
            </div>
            <p class="bank-card-prompt">${escapeHtml(q.prompt)}</p>
            <div class="q-tags-row">
              <span class="topic-chip">${escapeHtml(q.topic)}</span>
              <span class="bloom-chip">${escapeHtml(q.bloom_level)}</span>
            </div>
            <div class="answer-key-box hidden" id="bank-key-${q.id}">
              <strong>Answer Key:</strong> ${escapeHtml(q.answer_key || "—")}
            </div>
            <div class="bank-card-foot">
              <span>${escapeHtml(q.paper_title || "")}</span>
              <button type="button" class="btn btn-ghost btn-xs" data-toggle-bank-key="${q.id}">Reveal Key</button>
            </div>
          </article>
        `
      )
      .join("");
  }

  function bindEvents() {
    els.navTabs.forEach((tab) => {
      tab.addEventListener("click", () => switchView(tab.dataset.view));
    });

    $("brandHome").addEventListener("click", (e) => {
      e.preventDefault();
      switchView("forge");
    });

    els.syllabusInput.addEventListener("input", updateWordCount);
    els.syllabusInput.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        handleGenerate();
      }
    });

    els.sampleSelect.addEventListener("change", () => {
      const found = state.samples.find((s) => s.id === els.sampleSelect.value);
      if (!found) return;
      els.paperTitle.value = found.title;
      els.courseCode.value = found.course_code;
      els.examType.value = found.exam_type;
      els.difficulty.value = found.difficulty;
      els.totalMarks.value = String(found.total_marks);
      els.duration.value = found.duration;
      els.syllabusInput.value = found.syllabus;
      updateWordCount();
      setError("");
      els.sampleSelect.value = "";
    });

    // PDF dropzone
    els.pdfDropzone.addEventListener("click", () => els.pdfInput.click());
    els.pdfDropzone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        els.pdfInput.click();
      }
    });
    els.pdfInput.addEventListener("change", (e) => {
      if (e.target.files.length) addFiles(e.target.files);
      els.pdfInput.value = "";
    });
    els.pdfDropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      els.pdfDropzone.classList.add("dragover");
    });
    els.pdfDropzone.addEventListener("dragleave", () => {
      els.pdfDropzone.classList.remove("dragover");
    });
    els.pdfDropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      els.pdfDropzone.classList.remove("dragover");
      if (e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
    });
    els.fileChipList.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-remove-idx]");
      if (!btn) return;
      state.selectedFiles.splice(Number(btn.dataset.removeIdx), 1);
      renderFileChips();
      updateWordCount();
    });

    els.clearBtn.addEventListener("click", () => {
      els.paperTitle.value = "";
      els.syllabusInput.value = "";
      state.selectedFiles = [];
      renderFileChips();
      setError("");
      updateWordCount();
    });

    els.generateBtn.addEventListener("click", handleGenerate);

    els.starCurrentBtn.addEventListener("click", () => {
      if (state.currentPaper) toggleStar(state.currentPaper.id);
    });
    els.toggleKeyBtn.addEventListener("click", () => {
      state.showAnswerKey = !state.showAnswerKey;
      updateKeyButton();
    });
    els.exportMdBtn.addEventListener("click", exportMarkdown);
    els.printPaperBtn.addEventListener("click", () => window.print());

    // Vault filters
    let vaultTimer = null;
    els.vaultSearch.addEventListener("input", () => {
      clearTimeout(vaultTimer);
      vaultTimer = setTimeout(loadVault, 180);
    });
    els.vaultTypeFilter.addEventListener("change", loadVault);
    els.vaultStarredOnly.addEventListener("change", loadVault);

    els.vaultTableBody.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-action]");
      if (!btn) return;
      const id = Number(btn.dataset.id);
      if (btn.dataset.action === "open") openPaper(id);
      if (btn.dataset.action === "star") toggleStar(id);
      if (btn.dataset.action === "delete") removePaper(id);
    });

    // Question Bank filters & key toggle
    let bankTimer = null;
    els.bankSearch.addEventListener("input", () => {
      clearTimeout(bankTimer);
      bankTimer = setTimeout(loadBank, 180);
    });
    els.bankTypeFilter.addEventListener("change", loadBank);

    els.bankGrid.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-toggle-bank-key]");
      if (!btn) return;
      const box = document.getElementById(`bank-key-${btn.dataset.toggleBankKey}`);
      if (!box) return;
      const showing = box.classList.toggle("hidden") === false;
      btn.textContent = showing ? "Hide Key" : "Reveal Key";
    });

    // Settings Modal
    els.openSettingsBtn.addEventListener("click", () => {
      els.apiKeyInput.value = getSavedApiKey();
      els.settingsModal.classList.remove("hidden");
      els.apiKeyInput.focus();
    });
    const closeModal = () => els.settingsModal.classList.add("hidden");
    els.closeSettingsBtn.addEventListener("click", closeModal);
    els.settingsModal.addEventListener("click", (e) => {
      if (e.target === els.settingsModal) closeModal();
    });
    els.saveApiKeyBtn.addEventListener("click", () => {
      const val = els.apiKeyInput.value.trim();
      if (val) {
        localStorage.setItem(STORAGE_KEY, val);
        showToast("Gemini API key saved in browser.");
      } else {
        localStorage.removeItem(STORAGE_KEY);
        showToast("Switched to offline fallback mode.");
      }
      updateApiIndicator();
      closeModal();
    });
    els.clearApiKeyBtn.addEventListener("click", () => {
      localStorage.removeItem(STORAGE_KEY);
      els.apiKeyInput.value = "";
      updateApiIndicator();
      showToast("Saved API key removed.");
      closeModal();
    });
  }

  async function init() {
    bindEvents();
    updateWordCount();
    await Promise.all([loadStats(), loadSamples()]);
  }

  init();
})();
