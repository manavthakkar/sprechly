export const VOCAB_BUCKET_LABELS = {
  all: "All",
  due: "Due",
  new: "New",
  learning: "Learning",
  review: "Review",
};

function defaultNormalizePracticeLineNote(value) {
  return String(value || "").trim();
}

function defaultNormalizeVocabText(value) {
  return String(value || "").trim();
}

export function createVocabDeckHelpers({
  normalizePracticeLineNote = defaultNormalizePracticeLineNote,
  normalizeVocabText = defaultNormalizeVocabText,
  root = document,
} = {}) {
  function normalizeVocabSummary(summary) {
    return {
      total: Math.max(0, Number(summary?.total) || 0),
      due: Math.max(0, Number(summary?.due) || 0),
      new: Math.max(0, Number(summary?.new) || 0),
      learning: Math.max(0, Number(summary?.learning) || 0),
      review: Math.max(0, Number(summary?.review) || 0),
    };
  }

  function normalizeVocabContexts(items) {
    if (!Array.isArray(items)) {
      return [];
    }

    const contexts = [];
    const seen = new Set();

    for (const item of items) {
      if (!item || typeof item !== "object") {
        continue;
      }

      const context = String(item.context || "").trim();
      const sourceTitle = String(item.source_title || "").trim();
      const meaningMarkdown = normalizePracticeLineNote(item.meaning_markdown);
      const surfaceWord = String(item.surface_word || "").trim();
      const savedAt = String(item.saved_at || "").trim();
      if (!context) {
        continue;
      }

      const key = `${context}\n${sourceTitle}`.toLocaleLowerCase();
      if (seen.has(key)) {
        continue;
      }
      seen.add(key);
      contexts.push({
        context,
        source_title: sourceTitle,
        meaning_markdown: meaningMarkdown,
        surface_word: surfaceWord,
        saved_at: savedAt,
      });
    }

    return contexts;
  }

  function normalizeSavedVocabCard(card) {
    const word = String(card?.word || "").trim();
    const surfaceWord = String(card?.surface_word || "").trim() || word;
    const srs = card?.srs && typeof card.srs === "object" ? card.srs : {};
    const status = ["new", "learning", "review", "relearning"].includes(String(srs.status || "").trim())
      ? String(srs.status || "").trim()
      : "new";
    const bucket = status === "new" ? "new" : (status === "review" ? "review" : "learning");

    return {
      key: String(card?.key || word).trim() || word,
      word,
      surface_word: surfaceWord,
      contexts: normalizeVocabContexts(card?.contexts),
      saved_count: Math.max(0, Number(card?.saved_count) || 0),
      created_at: String(card?.created_at || "").trim(),
      updated_at: String(card?.updated_at || "").trim(),
      is_due: Boolean(card?.is_due),
      bucket,
      srs: {
        status,
        due_at: String(srs.due_at || "").trim(),
        interval_days: Math.max(0, Number(srs.interval_days) || 0),
        ease: Math.max(1.3, Number(srs.ease) || 2.5),
        step_index: Math.max(0, Number(srs.step_index) || 0),
        review_count: Math.max(0, Number(srs.review_count) || 0),
        lapse_count: Math.max(0, Number(srs.lapse_count) || 0),
        last_reviewed_at: String(srs.last_reviewed_at || "").trim(),
        last_rating: String(srs.last_rating || "").trim(),
      },
    };
  }

  function formatVocabDueLabel(value) {
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) {
      return "";
    }

    const deltaMs = parsed.getTime() - Date.now();
    const absMinutes = Math.max(1, Math.round(Math.abs(deltaMs) / 60000));

    if (Math.abs(deltaMs) < 60000) {
      return "Due now";
    }
    if (deltaMs < 0) {
      if (absMinutes < 60) {
        return `${absMinutes}m overdue`;
      }
      const overdueHours = Math.round(absMinutes / 60);
      if (overdueHours < 48) {
        return `${overdueHours}h overdue`;
      }
      return `${Math.round(overdueHours / 24)}d overdue`;
    }
    if (absMinutes < 60) {
      return `Due in ${absMinutes}m`;
    }
    const hours = Math.round(absMinutes / 60);
    if (hours < 48) {
      return `Due in ${hours}h`;
    }
    return `Due in ${Math.round(hours / 24)}d`;
  }

  function formatVocabContextMeta(context) {
    return normalizeVocabText(context?.source_title);
  }

  function markdownPreviewText(markdown, limit = 180) {
    const source = normalizePracticeLineNote(markdown);
    if (!source) {
      return "";
    }

    const text = source
      .replace(/```[\s\S]*?```/gu, " ")
      .replace(/`([^`]+)`/gu, "$1")
      .replace(/\[([^\]]+)\]\([^)]+\)/gu, "$1")
      .replace(/^[#>\s-]*[-*+]?\s*/gmu, "")
      .replace(/[*_~|]/gu, "")
      .replace(/\s+/gu, " ")
      .trim();

    if (text.length <= limit) {
      return text;
    }
    return `${text.slice(0, Math.max(0, limit - 1)).trim()}...`;
  }

  function firstVocabMarkdownMeaning(contexts) {
    if (!Array.isArray(contexts)) {
      return "";
    }
    const context = contexts.find((item) => normalizePracticeLineNote(item?.meaning_markdown));
    return normalizePracticeLineNote(context?.meaning_markdown);
  }

  function firstVocabMarkdownMeaningContext(contexts) {
    if (!Array.isArray(contexts)) {
      return null;
    }
    return contexts.find((item) => normalizePracticeLineNote(item?.meaning_markdown)) || null;
  }

  function formatVocabMeaningPreview(card) {
    return markdownPreviewText(firstVocabMarkdownMeaning(card?.contexts));
  }

  function createVocabReviewSection(label) {
    const section = root.createElement("div");
    section.className = "vocab-review-section";

    const sectionLabel = root.createElement("p");
    sectionLabel.className = "field-label";
    sectionLabel.textContent = label;

    section.append(sectionLabel);
    return section;
  }

  return {
    VOCAB_BUCKET_LABELS,
    normalizeVocabSummary,
    normalizeVocabContexts,
    normalizeSavedVocabCard,
    formatVocabDueLabel,
    formatVocabContextMeta,
    markdownPreviewText,
    firstVocabMarkdownMeaning,
    firstVocabMarkdownMeaningContext,
    formatVocabMeaningPreview,
    createVocabReviewSection,
  };
}

export function installVocabDeckBridge(target = window) {
  target.sprechlyVocabDeck = {
    VOCAB_BUCKET_LABELS,
    createVocabDeckHelpers,
  };
}
