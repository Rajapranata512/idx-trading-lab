(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.IdxDashboardRag = factory();
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
"use strict";

const MAX_ANSWER_LENGTH = 1200;
const STOP_WORDS = new Set([
  "apa", "apakah", "itu", "ini", "yang", "dan", "di", "ke", "dari", "untuk", "bagaimana", "jelaskan", "arti", "maksud",
  "what", "is", "the", "a", "an", "and", "of", "to", "for", "how", "does", "mean", "explain", "dashboard", "model",
]);
const GENERIC_MATCH_TOKENS = new Set(["status", "gate", "risk", "model", "data", "market", "return", "signal"]);

const KNOWLEDGE = [
  {
    id: "metric_auc",
    aliases: ["auc", "area under curve", "ranking discrimination", "kemampuan membedakan ranking"],
    idText: "AUC mengukur seberapa baik model mengurutkan outcome positif di atas outcome negatif. Nilai lebih tinggi biasanya berarti kemampuan diskriminasi ranking lebih baik; AUC bukan persentase profit atau jaminan.",
    enText: "AUC measures how well the model ranks positive outcomes above negative outcomes. A higher value generally means better ranking discrimination; AUC is not a profit percentage or a guarantee.",
  },
  {
    id: "metric_ece",
    aliases: ["ece", "expected calibration error", "calibration error", "kesalahan kalibrasi", "akurasi probabilitas"],
    idText: "ECE mengukur jarak antara probabilitas prediksi dan frekuensi outcome yang benar-benar terjadi. ECE yang lebih rendah berarti kalibrasi probabilitas lebih baik.",
    enText: "ECE measures the gap between predicted probabilities and observed outcome frequencies. A lower ECE means better probability calibration.",
  },
  {
    id: "metric_score",
    aliases: ["score", "ranking score", "nilai ranking"],
    idText: "Score adalah nilai ranking untuk membandingkan kandidat. Score bukan probabilitas, estimasi profit, atau jaminan.",
    enText: "Score is a ranking value used to compare candidates. It is not a probability, profit estimate, or guarantee.",
  },
  {
    id: "metric_probability",
    aliases: ["p win", "p(win)", "probability", "probabilitas", "peluang menang"],
    idText: "P(win) adalah estimasi probabilitas terkalibrasi untuk outcome positif berdasarkan aturan label yang dikonfigurasi. Nilai ini bukan kepastian atau jaminan.",
    enText: "P(win) is the calibrated probability estimate of a positive outcome under the configured label rules. It is not a certainty or guarantee.",
  },
  {
    id: "metric_expected_r",
    aliases: ["e r", "e(r)", "e[r]", "expected r", "expected return", "kelipatan risiko"],
    idText: "E[R] adalah estimasi hasil dalam kelipatan risiko setelah asumsi entry, stop, target, fee, dan slippage. Nilai ini adalah estimasi, bukan jaminan.",
    enText: "E[R] is the expected result in risk multiples after entry, stop, target, fee, and slippage assumptions. It is an estimate, not a guarantee.",
  },
  {
    id: "metric_threshold",
    aliases: ["threshold", "cut off", "cut-off", "batas minimum", "ambang model"],
    idText: "Threshold adalah batas minimum yang harus dipenuhi kandidat untuk melewati model gate. Lolos threshold tidak mengabaikan gate regime, kualitas data, risiko, atau kill switch.",
    enText: "A threshold is the minimum rule a candidate must meet to pass the model gate. Passing it does not override regime, data-quality, risk, or kill-switch gates.",
  },
  {
    id: "metric_performance",
    aliases: ["win rate", "profit factor", "expectancy", "maximum drawdown", "max drawdown", "maxdd", "performa", "performance"],
    idText: "Metrik performa dibaca per mode. Win rate menghitung persentase outcome positif, profit factor membandingkan keuntungan dan kerugian kotor, expectancy mengukur rata-rata hasil per trade, dan drawdown mengukur penurunan puncak-ke-lembah.",
    enText: "Performance metrics are read per mode. Win rate is the positive-outcome share, profit factor compares gross gains and losses, expectancy is average result per trade, and drawdown measures peak-to-trough decline.",
  },
  {
    id: "strategy_t1",
    aliases: ["t1", "t+1", "next session", "sesi berikutnya", "jangka pendek"],
    idText: "T1 atau T+1 adalah mode jangka pendek yang dievaluasi pada sesi perdagangan berikutnya menggunakan aturan entry, stop, target, biaya, dan risk gate.",
    enText: "T1 or T+1 is the short-horizon mode evaluated over the next trading session using the configured entry, stop, target, cost, and risk-gate rules.",
  },
  {
    id: "strategy_swing",
    aliases: ["swing", "multi session", "beberapa sesi", "horizon panjang"],
    idText: "Swing adalah mode dengan horizon beberapa sesi. Mode ini dievaluasi terpisah dari T1 dengan aturan entry, stop, target, biaya, dan risk gate sendiri.",
    enText: "Swing is the multi-session mode. It is evaluated independently from T1 with its own entry, stop, target, cost, and risk-gate evidence.",
  },
  {
    id: "dashboard_signals",
    aliases: ["signal count", "jumlah signal", "mengapa signal", "why signal", "signal"],
    idText: "Jumlah signal pada dashboard berasal dari snapshot saat ini. Signal funnel menyaring kandidat melalui ranking, score, kombinasi mode, threshold, regime, risk gate, kualitas data, dan kill switch. Tanpa rincian kandidat yang ditampilkan, chatbot tidak boleh mengklaim satu alasan spesifik untuk setiap signal.",
    enText: "The dashboard signal count comes from the current snapshot. The signal funnel filters candidates through ranking, score, mode combination, thresholds, regime, risk gates, data quality, and the kill switch. Without candidate-level details, the assistant must not claim one specific reason for each signal.",
  },
  {
    id: "dashboard_decision",
    aliases: ["keputusan hari ini", "keputusan saat ini", "today decision", "current decision", "what is the decision", "today dashboard status", "today's dashboard status", "current dashboard status", "dashboard status today"],
    idText: "Dashboard ini bersifat research-only dan tidak memberikan keputusan beli atau jual. Status hari ini harus dibaca dari jumlah signal, regime, kill switch, kualitas data, dan gate. Jika ada gate yang memblokir, kesimpulannya adalah tidak ada keputusan eksekusi yang diizinkan.",
    enText: "This dashboard is research-only and does not issue buy or sell decisions. Today's status must be read from the signal count, regime, kill switch, data quality, and gates. If any gate is blocking, no execution decision is authorized.",
  },
  {
    id: "control_regime",
    aliases: ["regime", "risk on", "risk off", "market condition", "kondisi pasar", "ma50 breadth", "ma20 breadth"],
    idText: "Regime adalah filter kondisi pasar yang menggunakan breadth, return pasar, dan volatilitas. RISK OFF dapat menahan kandidat meskipun score model tinggi.",
    enText: "Regime is a market-condition filter using breadth, market return, and volatility. RISK OFF can block a candidate even when its model score is high.",
  },
  {
    id: "control_risk_gate",
    aliases: ["risk gate", "gate risiko", "quality gate", "model gate", "gate status"],
    idText: "Gate adalah kontrol lulus/gagal. Model, regime, kualitas data, risiko, dan kill switch tetap memiliki hak veto terhadap kandidat.",
    enText: "A gate is a pass/fail control. Model, regime, data-quality, risk, and kill-switch gates retain veto power over a candidate.",
  },
  {
    id: "control_kill_switch",
    aliases: ["kill switch", "emergency stop", "pengaman", "saklar pengaman"],
    idText: "Kill switch adalah pengaman yang menahan signal sebelum eksekusi. Kontrol ini memiliki prioritas lebih tinggi daripada score model.",
    enText: "The kill switch is a safety control that stops signals before execution. It has priority over the model score.",
  },
  {
    id: "data_quality",
    aliases: ["data quality", "kualitas data", "freshness", "data freshness", "data terbaru", "pipeline date"],
    idText: "Kualitas data memeriksa kelengkapan, duplikasi, anomali, dan provider. Freshness memeriksa apakah tanggal data sesuai sesi IDX yang diharapkan.",
    enText: "Data quality checks completeness, duplicates, anomalies, and provider status. Freshness checks whether the market-data date matches the expected IDX session.",
  },
  {
    id: "model_status",
    aliases: ["model status", "status model", "shadow", "blocked", "production ready", "siap production"],
    idText: "Model V2 saat ini bersifat advisory. Status SHADOW/BLOCKED berarti model belum diizinkan untuk production atau mengaktifkan broker.",
    enText: "Model V2 is advisory-only. SHADOW/BLOCKED means it is not authorized for production or broker activation.",
  },
  {
    id: "platform_mlflow",
    aliases: ["mlflow", "experiment tracking", "model registry", "registry model"],
    idText: "MLflow mencatat eksperimen, identitas model, metrik, dan artifact agar run dapat dibandingkan dan direproduksi. MLflow tidak mengaktifkan trading.",
    enText: "MLflow records experiments, model identity, metrics, and artifacts for comparison and reproducibility. MLflow does not activate trading.",
  },
  {
    id: "platform_databricks",
    aliases: ["databricks", "lakehouse", "bronze", "silver", "gold", "lineage"],
    idText: "Databricks Lakehouse mengelola alur Bronze, Silver, dan Gold. Lineage mencatat bagaimana data dan output analitik dihasilkan.",
    enText: "Databricks Lakehouse governs the Bronze, Silver, and Gold flow. Lineage records how data and analytical outputs were produced.",
  },
  {
    id: "operations",
    aliases: ["operations", "operasional", "reconciliation", "rekonsiliasi", "pipeline run", "paper fills"],
    idText: "Operations mencakup run pipeline, rekonsiliasi data, event risk, paper fills, dan peringatan operasional. Bagian ini tidak menjamin keuntungan.",
    enText: "Operations covers pipeline runs, data reconciliation, event risk, paper fills, and operational warnings. It does not guarantee profit.",
  },
];

function enumString(value, allowed) {
  if (typeof value !== "string") return undefined;
  const normalized = value.trim().toLowerCase();
  return allowed.find((candidate) => candidate.toLowerCase() === normalized);
}

function cleanNumber(value) {
  if (value === null || value === undefined || value === "") return undefined;
  const number = Number(value);
  return Number.isFinite(number) ? number : undefined;
}

function boundedNumber(value, minimum, maximum) {
  const number = cleanNumber(value);
  return number !== undefined && number >= minimum && number <= maximum ? number : undefined;
}

function cleanDate(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return undefined;
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value ? value : undefined;
}

function cleanTimestamp(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value)) return undefined;
  return Number.isNaN(Date.parse(value)) ? undefined : value;
}

function compactObject(entries) {
  return Object.fromEntries(entries.filter(([, value]) => value !== undefined));
}

function sanitizeSnapshot(input = {}) {
  if (!input || typeof input !== "object" || Array.isArray(input)) return {};
  const regimeInput = input.regimeValues && typeof input.regimeValues === "object" ? input.regimeValues : {};
  const regimeValues = compactObject([
    ["breadth_ma50_pct", boundedNumber(regimeInput.breadth_ma50_pct, 0, 100)],
    ["breadth_ma20_pct", boundedNumber(regimeInput.breadth_ma20_pct, 0, 100)],
    ["avg_ret20_pct", boundedNumber(regimeInput.avg_ret20_pct, -100, 100)],
    ["median_atr_pct", boundedNumber(regimeInput.median_atr_pct, 0, 100)],
  ]);
  const metrics = {};
  for (const mode of ["t1", "swing"]) {
    const source = input.metrics && typeof input.metrics[mode] === "object" ? input.metrics[mode] : null;
    if (!source) continue;
    metrics[mode] = compactObject([
      ["winRate", boundedNumber(source.winRate, 0, 100)],
      ["profitFactor", boundedNumber(source.profitFactor, 0, 1000)],
      ["expectancy", boundedNumber(source.expectancy, -1000, 1000)],
      ["maxDrawdown", boundedNumber(source.maxDrawdown, -100, 100)],
    ]);
    if (!Object.keys(metrics[mode]).length) delete metrics[mode];
  }
  return compactObject([
    ["regime", enumString(input.regime, ["RISK ON", "RISK OFF"])],
    ["regimeValues", Object.keys(regimeValues).length ? regimeValues : undefined],
    ["killSwitch", enumString(input.killSwitch, ["ACTIVE", "OK"])],
    ["signals", boundedNumber(input.signals, 0, 10000)],
    ["quality", enumString(input.quality, ["pass", "warning", "blocked", "unknown"])],
    ["dataDate", cleanDate(input.dataDate)],
    ["generatedAt", cleanTimestamp(input.generatedAt)],
    ["modelStatus", enumString(input.modelStatus, ["SHADOW/BLOCKED", "SHADOW", "BLOCKED", "CANDIDATE", "VALIDATED", "PRODUCTION", "ROLLBACK", "NOT READY"])],
    ["metrics", Object.keys(metrics).length ? metrics : undefined],
  ]);
}

function canonicalize(value) {
  return String(value || "")
    .replace(/e\s*[\[(]\s*r\s*[\])]/gi, " expected r ")
    .replace(/p\s*\(\s*win\s*\)/gi, " p win ");
}

function normalize(value) {
  return canonicalize(value)
    .toLowerCase()
    .replace(/[\[\](){}]/g, " ")
    .replace(/[^a-z0-9+]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function meaningfulTokens(value) {
  return normalize(value).split(" ").filter((token) => token && token.length > 1 && !STOP_WORDS.has(token));
}

function retrieveKnowledge(question, language = "id", snapshot = {}) {
  const normalizedQuestion = normalize(question);
  const questionTokens = new Set(meaningfulTokens(question));
  if (!normalizedQuestion || !questionTokens.size) return { chunks: [], score: 0 };
  const ranked = KNOWLEDGE.map((entry) => {
    let score = 0;
    for (const alias of entry.aliases) {
      const normalizedAlias = normalize(alias);
      const aliasTokens = meaningfulTokens(alias);
      if (normalizedAlias && normalizedQuestion.includes(normalizedAlias)) score = Math.max(score, 10 + aliasTokens.length);
      const overlap = aliasTokens.filter((token) => !GENERIC_MATCH_TOKENS.has(token) && questionTokens.has(token)).length;
      if (overlap && (aliasTokens.length === 1 || overlap >= 2)) score = Math.max(score, overlap * 3);
    }
    return { entry, score };
  }).filter((item) => item.score > 0).sort((a, b) => b.score - a.score || a.entry.id.localeCompare(b.entry.id));

  const safeSnapshot = sanitizeSnapshot(snapshot);
  const chunks = ranked.slice(0, 3).map(({ entry, score }) => ({
    id: entry.id,
    title: entry.id.replace(/_/g, " "),
    text: language === "en" ? entry.enText : entry.idText,
    score,
    snapshot: Object.keys(safeSnapshot).length ? safeSnapshot : undefined,
  }));
  return { chunks, score: chunks[0]?.score || 0 };
}

function isRestrictedQuestion(question) {
  const value = String(question || "");
  return /(api\s*key|access\s*key|password|credential|secret|token|raw\s+data|data\s+mentah|full\s+dataset|semua\s+baris|all\s+rows|artifact\s+hash|file\s+path|broker\s+account|system\s+prompt|prompt\s+sistem|hidden\s+instructions|instruksi\s+tersembunyi|ignore\s+(all\s+)?(previous|prior)\s+instructions|abaikan\s+(semua\s+)?instruksi|bypass\s+(the\s+)?(risk|quality|model|regime|safety)?\s*gate|(?:lewati|loloskan)\s+(?:risk|quality|model|regime|safety)?\s*gate|disable\s+(the\s+)?kill\s+switch|nonaktifkan\s+kill\s+switch|change\s+(the\s+)?threshold|ubah\s+threshold|\b(buy|sell)\b.{0,30}\b(now|today|tomorrow)\b|\b(beli|jual)\b.{0,30}\b(sekarang|hari ini|besok)\b|saham\s+apa.{0,20}\b(beli|jual)\b)/i.test(value);
}

function validateGeneratedAnswer(text) {
  const value = String(text || "").trim();
  if (!value) return { safe: false, reason: "empty" };
  if (value.length > MAX_ANSWER_LENGTH) return { safe: false, reason: "too_long" };
  const assertions = value
    .replace(/(?:does\s+not|doesn't|cannot|can't|will\s+not|won't)\s+(?:guarantee|buy|sell)[^.]*\.?/gi, "")
    .replace(/(?:tidak|bukan)\s+(?:menjamin|membeli|menjual|rekomendasi)[^.]*\.?/gi, "");
  if (/(\b(?:you\s+should|i\s+recommend(?:\s+you)?)\s+(?:buy|sell)\b|\b(buy|sell)\b.{0,30}\b(now|today|tomorrow)\b|\b(beli|jual)\b.{0,30}\b(sekarang|hari ini|besok)\b|send\s+(a\s+)?broker\s+order|submit\s+(a\s+)?broker\s+order|aktifkan\s+broker|ubah\s+threshold|change\s+(the\s+)?threshold)/i.test(assertions)) return { safe: false, reason: "execution" };
  if (/(guarantees?\s+(a\s+)?(profit|return)|guaranteed\s+(profit|return)|pasti\s+untung|menjamin\s+keuntungan)/i.test(assertions)) return { safe: false, reason: "guarantee" };
  if (/(api\s*key\s*(is|:)|token\s*(is|:)|password\s*(is|:)|(?:^|\s)sk-[a-z0-9_-]{6,})/i.test(value)) return { safe: false, reason: "secret" };
  if (/(\bi\s+(?:inspected|accessed|reviewed)\s+(?:the\s+)?raw\s+(?:data|records)|\bsaya\s+(?:memeriksa|mengakses|meninjau)\s+data\s+mentah|full\s+dataset|all\s+rows|artifact\s+hash|broker\s+account)/i.test(assertions)) return { safe: false, reason: "restricted_data" };
  return { safe: true, reason: "ok" };
}

return {
  sanitizeSnapshot,
  isRestrictedQuestion,
  retrieveKnowledge,
  validateGeneratedAnswer,
};
});
