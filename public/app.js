"use strict";

const state = {
  inputMode: "text",
  maxChars: 15000,
  quizId: null,
  questions: [],
};

const els = {
  pillModel: document.getElementById("pill-model"),
  pillVersion: document.getElementById("pill-version"),
  globalAlert: document.getElementById("global-alert"),

  step1: document.getElementById("step-ind-1"),
  step2: document.getElementById("step-ind-2"),
  step3: document.getElementById("step-ind-3"),

  secNotes: document.getElementById("section-notes"),
  secQuiz: document.getElementById("section-quiz"),
  secEval: document.getElementById("section-evaluation"),
  secPlan: document.getElementById("section-plan"),

  tabText: document.getElementById("tab-text"),
  tabFile: document.getElementById("tab-file"),
  panelText: document.getElementById("panel-text"),
  panelFile: document.getElementById("panel-file"),

  notesInput: document.getElementById("notes-input"),
  charCounter: document.getElementById("char-counter"),
  btnClearNotes: document.getElementById("btn-clear-notes"),
  btnSample: document.getElementById("btn-sample"),
  fileInput: document.getElementById("file-input"),
  fileSelectedName: document.getElementById("file-selected-name"),
  rejectionBox: document.getElementById("rejection-box"),
  btnGenerateQuiz: document.getElementById("btn-generate-quiz"),

  btnBackNotes: document.getElementById("btn-back-notes"),
  detectedTopics: document.getElementById("detected-topics"),
  quizTurkishWarning: document.getElementById("quiz-turkish-warning"),
  quizForm: document.getElementById("quiz-form"),
  quizQuestions: document.getElementById("quiz-questions"),
  btnSubmitQuiz: document.getElementById("btn-submit-quiz"),

  btnRestart: document.getElementById("btn-restart"),
  scoreOverall: document.getElementById("score-overall"),
  scoreMcq: document.getElementById("score-mcq"),
  scoreOpen: document.getElementById("score-open"),
  coachSummary: document.getElementById("coach-summary"),
  weakTopicsList: document.getElementById("weak-topics-list"),
  evaluationDetails: document.getElementById("evaluation-details"),

  planForm: document.getElementById("plan-form"),
  planAlert: document.getElementById("plan-alert"),
  examDate: document.getElementById("exam-date"),
  dailyHours: document.getElementById("daily-hours"),
  btnGeneratePlan: document.getElementById("btn-generate-plan"),
  planOutput: document.getElementById("plan-output"),
  planMeta: document.getElementById("plan-meta"),
  planWarning: document.getElementById("plan-warning"),
  planDayWarning: document.getElementById("plan-day-warning"),
  planAdjustedNote: document.getElementById("plan-adjusted-note"),
  planDays: document.getElementById("plan-days"),
  planRemainingBox: document.getElementById("plan-remaining-box"),
  planRemainingText: document.getElementById("plan-remaining-text"),
  planMotivation: document.getElementById("plan-motivation"),
};

function clearChildren(node) {
  while (node.firstChild) {
    node.removeChild(node.firstChild);
  }
}

function showError(message) {
  els.globalAlert.textContent = message;
  els.globalAlert.className = "alert alert-error";
  els.globalAlert.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function clearError() {
  els.globalAlert.textContent = "";
  els.globalAlert.className = "alert hidden";
  if (els.planAlert) {
    els.planAlert.textContent = "";
    els.planAlert.className = "alert hidden";
  }
}

function showPlanError(message) {
  if (els.planAlert) {
    els.planAlert.textContent = message;
    els.planAlert.className = "alert alert-error";
    els.planAlert.style.marginTop = "12px";
    els.planAlert.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else {
    showError(message);
  }
}

function setLoading(button, loading, loadingLabel, defaultLabel) {
  button.disabled = loading;
  const textSpan = button.querySelector(".btn-text");
  const spinner = button.querySelector(".spinner");
  if (textSpan) {
    textSpan.textContent = loading ? loadingLabel : defaultLabel;
  }
  if (spinner) {
    spinner.classList.toggle("hidden", !loading);
  }
}

function setStep(activeStep) {
  const steps = [els.step1, els.step2, els.step3];
  steps.forEach((el, idx) => {
    const num = idx + 1;
    el.classList.remove("active", "done");
    if (num < activeStep) {
      el.classList.add("done");
    } else if (num === activeStep) {
      el.classList.add("active");
    }
  });
}

function updateCharCounter() {
  const len = els.notesInput.value.length;
  els.charCounter.textContent = `${len.toLocaleString("tr-TR")} / ${state.maxChars.toLocaleString("tr-TR")} karakter`;
  els.charCounter.style.color = len > state.maxChars ? "#b91c1c" : "";
}

function setDefaultExamDate() {
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  const minStr = tomorrow.toISOString().split("T")[0];
  els.examDate.min = minStr;

  const nextWeek = new Date();
  nextWeek.setDate(nextWeek.getDate() + 5);
  els.examDate.value = nextWeek.toISOString().split("T")[0];
}

async function fetchJson(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch (_) {
    throw new Error("Sunucuya bağlanılamadı. Uygulamanın çalıştığından emin ol.");
  }

  let data = null;
  try {
    data = await response.json();
  } catch (_) {
    data = null;
  }

  if (!response.ok) {
    const msg = (data && data.detail) || `İstek başarısız oldu (HTTP ${response.status}).`;
    throw new Error(msg);
  }
  return data;
}

async function loadHealth() {
  try {
    const data = await fetchJson("/api/health");
    state.maxChars = data.max_notes_chars || 15000;
    els.pillModel.textContent = `Model: ${data.model} (${data.thinking_level})`;
    els.pillVersion.textContent = `Prompt: ${data.prompt_version}`;
    updateCharCounter();
    if (!data.api_configured) {
      showError("GEMINI_API_KEY tanımlı değil. Proje ana dizinindeki .env dosyasına anahtarını ekle.");
    }
  } catch (err) {
    els.pillModel.textContent = "Sunucu bağlantısı yok";
    showError(err.message);
  }
}

function switchTab(mode) {
  state.inputMode = mode;
  const isText = mode === "text";
  els.tabText.classList.toggle("active", isText);
  els.tabText.setAttribute("aria-selected", String(isText));
  els.tabFile.classList.toggle("active", !isText);
  els.tabFile.setAttribute("aria-selected", String(!isText));
  els.panelText.classList.toggle("hidden", !isText);
  els.panelFile.classList.toggle("hidden", isText);
}

function renderQuiz(data) {
  state.quizId = data.quiz_id;
  state.questions = data.questions || [];

  clearChildren(els.detectedTopics);
  (data.detected_topics || []).forEach((topic) => {
    const span = document.createElement("span");
    span.className = "topic-tag";
    span.textContent = topic;
    els.detectedTopics.appendChild(span);
  });

  if (data.turkish_warning && els.quizTurkishWarning) {
    els.quizTurkishWarning.textContent = data.turkish_warning;
    els.quizTurkishWarning.classList.remove("hidden");
  } else if (els.quizTurkishWarning) {
    els.quizTurkishWarning.textContent = "";
    els.quizTurkishWarning.classList.add("hidden");
  }

  clearChildren(els.quizQuestions);
  state.questions.forEach((q, idx) => {
    const card = document.createElement("div");
    card.className = "question-card";

    const meta = document.createElement("div");
    meta.className = "question-meta";

    const badge = document.createElement("span");
    badge.className = "q-badge";
    badge.textContent = q.type === "mcq" ? `Soru ${idx + 1} • Çoktan Seçmeli` : `Soru ${idx + 1} • Açık Uçlu`;

    const topic = document.createElement("span");
    topic.className = "q-topic";
    topic.textContent = q.topic;

    meta.appendChild(badge);
    meta.appendChild(topic);
    card.appendChild(meta);

    const qText = document.createElement("p");
    qText.className = "question-text";
    qText.textContent = q.question;
    card.appendChild(qText);

    if (q.type === "mcq" && Array.isArray(q.options)) {
      const optList = document.createElement("div");
      optList.className = "options-list";

      q.options.forEach((opt) => {
        const label = document.createElement("label");
        label.className = "option-label";

        const radio = document.createElement("input");
        radio.type = "radio";
        radio.name = `q_${q.id}`;
        radio.value = opt.key;

        const textSpan = document.createElement("span");
        textSpan.textContent = `${opt.key}) ${opt.text}`;

        label.appendChild(radio);
        label.appendChild(textSpan);
        optList.appendChild(label);
      });
      card.appendChild(optList);
    } else {
      const textarea = document.createElement("textarea");
      textarea.name = `q_${q.id}`;
      textarea.rows = 3;
      textarea.placeholder = "Kısa ve net cevabını buraya yaz...";
      card.appendChild(textarea);
    }

    els.quizQuestions.appendChild(card);
  });

  els.secNotes.classList.add("hidden");
  els.secEval.classList.add("hidden");
  els.secPlan.classList.add("hidden");
  els.secQuiz.classList.remove("hidden");
  setStep(2);
  els.secQuiz.scrollIntoView({ behavior: "smooth", block: "start" });
}

const STATUS_LABELS = {
  dogru: "Doğru",
  kismen_dogru: "Kısmen Doğru",
  yanlis: "Yanlış",
  bos: "Boş",
};

const PRIORITY_LABELS = {
  yuksek: "Yüksek Öncelik",
  orta: "Orta Öncelik",
  dusuk: "Düşük Öncelik",
};

function renderEvaluation(data) {
  els.scoreOverall.textContent = `${data.overall_score} / 100`;
  els.scoreMcq.textContent = `${data.mcq_score} / 100`;
  els.scoreOpen.textContent = `${data.open_ended_score} / 100`;
  els.coachSummary.textContent = data.coach_summary || "";

  clearChildren(els.weakTopicsList);
  if (!data.weak_topics || data.weak_topics.length === 0) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "Belirgin bir eksik konu tespit edilmedi. Sınav öncesi kısa tekrar planı oluşturabilirsin.";
    els.weakTopicsList.appendChild(empty);
  } else {
    data.weak_topics.forEach((wt) => {
      const item = document.createElement("div");
      item.className = "weak-item";

      const head = document.createElement("div");
      head.className = "weak-head";

      const title = document.createElement("strong");
      title.textContent = wt.topic;

      const pBadge = document.createElement("span");
      pBadge.className = `priority-badge priority-${wt.priority}`;
      pBadge.textContent = PRIORITY_LABELS[wt.priority] || wt.priority;

      head.appendChild(title);
      head.appendChild(pBadge);

      const reason = document.createElement("p");
      reason.className = "muted";
      reason.textContent = wt.reason;

      item.appendChild(head);
      item.appendChild(reason);
      els.weakTopicsList.appendChild(item);
    });
  }

  clearChildren(els.evaluationDetails);
  (data.evaluations || []).forEach((ev, idx) => {
    const card = document.createElement("div");
    card.className = "eval-card";

    const head = document.createElement("div");
    head.className = "question-meta";

    const left = document.createElement("strong");
    left.textContent = `Soru ${idx + 1} — ${ev.topic} (${ev.score}/100)`;

    const right = document.createElement("div");
    right.style.display = "flex";
    right.style.gap = "6px";

    const stBadge = document.createElement("span");
    stBadge.className = `status-badge status-${ev.status}`;
    stBadge.textContent = STATUS_LABELS[ev.status] || ev.status;

    const grBadge = document.createElement("span");
    grBadge.className = "pill";
    grBadge.textContent = ev.graded_by === "code" ? "Kodla puanlandı" : "LLM ile puanlandı";

    right.appendChild(stBadge);
    right.appendChild(grBadge);
    head.appendChild(left);
    head.appendChild(right);
    card.appendChild(head);

    const addRow = (labelText, valueText) => {
      const p = document.createElement("p");
      p.className = "eval-row";
      const lbl = document.createElement("span");
      lbl.className = "eval-label";
      lbl.textContent = `${labelText}: `;
      const val = document.createTextNode(valueText);
      p.appendChild(lbl);
      p.appendChild(val);
      card.appendChild(p);
    };

    addRow("Soru", ev.question);
    addRow("Senin Cevabın", ev.student_answer);
    addRow("Beklenen / Doğru Cevap", ev.correct_answer);
    addRow("Koç Geri Bildirimi", ev.feedback);

    els.evaluationDetails.appendChild(card);
  });

  els.secQuiz.classList.add("hidden");
  els.secEval.classList.remove("hidden");
  els.secPlan.classList.remove("hidden");
  els.planOutput.classList.add("hidden");
  setStep(3);
  els.secEval.scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderPlan(data) {
  clearChildren(els.planMeta);
  const pills = [
    `Sınava kalan: ${data.days_until_exam} gün`,
    `Detaylı plan: ${data.planned_days} gün`,
    `Günlük sınır: ${data.daily_max_minutes} dk`,
    data.duration_check_passed ? "Süre kontrolü: Uygun" : "Süre kontrolü: Kodla sınırlandı",
  ];
  pills.forEach((text) => {
    const span = document.createElement("span");
    span.className = "pill";
    span.textContent = text;
    els.planMeta.appendChild(span);
  });

  if (!data.is_realistic || data.feasibility_warning) {
    els.planWarning.textContent =
      data.feasibility_warning ||
      "Verilen süre tüm eksik konular için sınırlı görünüyor; plan en kritik konulara öncelik verecek şekilde oluşturuldu.";
    els.planWarning.classList.remove("hidden");
  } else {
    els.planWarning.classList.add("hidden");
  }

  if (data.day_count_warning) {
    els.planDayWarning.textContent = data.day_count_warning;
    els.planDayWarning.classList.remove("hidden");
  } else {
    els.planDayWarning.classList.add("hidden");
  }

  if (data.duration_adjusted_note) {
    els.planAdjustedNote.textContent = data.duration_adjusted_note;
    els.planAdjustedNote.classList.remove("hidden");
  } else {
    els.planAdjustedNote.classList.add("hidden");
  }

  clearChildren(els.planDays);
  (data.daily_plan || []).forEach((day) => {
    const card = document.createElement("div");
    card.className = "day-card";

    const header = document.createElement("div");
    header.className = "day-header";

    const title = document.createElement("span");
    title.className = "day-title";
    title.textContent = day.date_label || `Gün ${day.day}`;

    const total = document.createElement("span");
    total.className = "day-total";
    total.textContent = `Toplam: ${day.total_minutes} / ${data.daily_max_minutes} dk`;

    header.appendChild(title);
    header.appendChild(total);
    card.appendChild(header);

    (day.sessions || []).forEach((s) => {
      const row = document.createElement("div");
      row.className = "session-item";

      const info = document.createElement("div");
      const topic = document.createElement("div");
      topic.className = "session-topic";
      topic.textContent = s.topic;

      const task = document.createElement("div");
      task.className = "session-task";
      task.textContent = s.task;

      info.appendChild(topic);
      info.appendChild(task);

      const dur = document.createElement("span");
      dur.className = "session-duration";
      dur.textContent = `${s.duration_minutes} dk`;

      row.appendChild(info);
      row.appendChild(dur);
      card.appendChild(row);
    });

    els.planDays.appendChild(card);
  });

  if (data.remaining_days_after_plan > 0 && data.remaining_period_note) {
    els.planRemainingText.textContent = data.remaining_period_note;
    els.planRemainingBox.classList.remove("hidden");
  } else {
    els.planRemainingBox.classList.add("hidden");
  }

  els.planMotivation.textContent = data.motivation_note || "";
  els.planOutput.classList.remove("hidden");
  els.planOutput.scrollIntoView({ behavior: "smooth", block: "start" });
}

function resetToStart() {
  clearError();
  els.rejectionBox.classList.add("hidden");
  if (els.quizTurkishWarning) {
    els.quizTurkishWarning.classList.add("hidden");
  }
  els.secQuiz.classList.add("hidden");
  els.secEval.classList.add("hidden");
  els.secPlan.classList.add("hidden");
  els.secNotes.classList.remove("hidden");
  state.quizId = null;
  state.questions = [];
  setStep(1);
}

// Event Listeners
els.tabText.addEventListener("click", () => switchTab("text"));
els.tabFile.addEventListener("click", () => switchTab("file"));
els.notesInput.addEventListener("input", updateCharCounter);

els.btnClearNotes.addEventListener("click", () => {
  els.notesInput.value = "";
  els.rejectionBox.classList.add("hidden");
  updateCharCounter();
});

els.fileInput.addEventListener("change", () => {
  const file = els.fileInput.files && els.fileInput.files[0];
  if (file) {
    els.fileSelectedName.textContent = `Seçilen dosya: ${file.name}`;
    els.fileSelectedName.classList.remove("hidden");
  } else {
    els.fileSelectedName.classList.add("hidden");
  }
});

els.btnSample.addEventListener("click", async () => {
  clearError();
  els.rejectionBox.classList.add("hidden");
  switchTab("text");
  try {
    const data = await fetchJson("/api/sample-note");
    els.notesInput.value = data.notes || "";
    updateCharCounter();
  } catch (err) {
    showError(err.message);
  }
});

els.btnGenerateQuiz.addEventListener("click", async () => {
  clearError();
  els.rejectionBox.classList.add("hidden");

  setLoading(els.btnGenerateQuiz, true, "Quiz üretiliyor...", "Quiz Oluştur (5 Soru)");
  try {
    let data;
    if (state.inputMode === "text") {
      const notes = els.notesInput.value.trim();
      if (!notes) {
        throw new Error("Lütfen bir ders notu yapıştır veya 'Örnek notla dene' düğmesine tıkla.");
      }
      data = await fetchJson("/api/quiz", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ notes }),
      });
    } else {
      const file = els.fileInput.files && els.fileInput.files[0];
      if (!file) {
        throw new Error("Lütfen .txt, .md veya .pdf biçiminde bir dosya seç.");
      }
      const formData = new FormData();
      formData.append("file", file);
      data = await fetchJson("/api/quiz/upload", {
        method: "POST",
        body: formData,
      });
    }

    if (!data.is_valid_notes) {
      els.rejectionBox.textContent =
        `Not geçerli bulunmadı — akış durduruldu:\n${data.rejection_reason || "Yetersiz veya ders notu olmayan içerik."}`;
      els.rejectionBox.classList.remove("hidden");
      return;
    }

    renderQuiz(data);
  } catch (err) {
    showError(err.message);
  } finally {
    setLoading(els.btnGenerateQuiz, false, "Quiz üretiliyor...", "Quiz Oluştur (5 Soru)");
  }
});

els.quizForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();
  if (!state.quizId) {
    showError("Aktif bir quiz oturumu bulunamadı. Lütfen yeniden başlat.");
    return;
  }

  const answers = state.questions.map((q) => {
    if (q.type === "mcq") {
      const checked = els.quizForm.querySelector(`input[name="q_${q.id}"]:checked`);
      return { question_id: q.id, answer: checked ? checked.value : "" };
    }
    const ta = els.quizForm.querySelector(`textarea[name="q_${q.id}"]`);
    return { question_id: q.id, answer: ta ? ta.value.trim() : "" };
  });

  setLoading(els.btnSubmitQuiz, true, "Değerlendiriliyor...", "Cevapları Değerlendir");
  try {
    const data = await fetchJson("/api/evaluate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quiz_id: state.quizId, answers }),
    });
    renderEvaluation(data);
  } catch (err) {
    showError(err.message);
  } finally {
    setLoading(els.btnSubmitQuiz, false, "Değerlendiriliyor...", "Cevapları Değerlendir");
  }
});

els.planForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();

  const examDate = els.examDate.value;
  const dailyHours = parseFloat(els.dailyHours.value);

  if (!examDate) {
    showPlanError("Lütfen geçerli bir sınav tarihi seç.");
    return;
  }
  if (Number.isNaN(dailyHours) || dailyHours < 0.5 || dailyHours > 12) {
    showPlanError("Günlük müsait çalışma saati 0.5 ile 12 saat arasında olmalıdır.");
    return;
  }

  setLoading(els.btnGeneratePlan, true, "Plan oluşturuluyor...", "Çalışma Planı Oluştur");
  try {
    const data = await fetchJson("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        quiz_id: state.quizId,
        exam_date: examDate,
        daily_hours: dailyHours,
      }),
    });
    renderPlan(data);
  } catch (err) {
    showPlanError(err.message);
  } finally {
    setLoading(els.btnGeneratePlan, false, "Plan oluşturuluyor...", "Çalışma Planı Oluştur");
  }
});

els.btnBackNotes.addEventListener("click", resetToStart);
els.btnRestart.addEventListener("click", resetToStart);

setDefaultExamDate();
loadHealth();
