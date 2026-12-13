(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../lib/dashboard-assistant-rag.js"));
  else root.IdxDashboardAssistant = factory(root.IdxDashboardRag);
})(typeof globalThis !== "undefined" ? globalThis : window, function (sharedRag) {
  "use strict";

  const number = (value, language = "id") => Number.isFinite(Number(value))
    ? Number(value).toLocaleString(language === "en" ? "en-US" : "id-ID", { maximumFractionDigits: 2 })
    : (language === "en" ? "not available" : "tidak tersedia");
  const first = (value, fallback = "tidak tersedia") => value == null || value === "" ? fallback : String(value);
  const lower = (value) => String(value || "").toLowerCase();
  const STORAGE_KEY = "idx-trading-lab-assistant-unanswered-v1";

  function storageOrDefault(storage) {
    if (storage) return storage;
    try { return typeof localStorage !== "undefined" ? localStorage : null; } catch { return null; }
  }

  function getUnansweredQuestions(storage) {
    const source = storageOrDefault(storage);
    if (!source) return [];
    try {
      const parsed = JSON.parse(source.getItem(STORAGE_KEY) || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch { return []; }
  }

  function saveQuestions(items, storage) {
    const target = storageOrDefault(storage);
    try { target?.setItem(STORAGE_KEY, JSON.stringify(items)); } catch { /* local storage can be unavailable */ }
    return items;
  }

  function pruneResolvedQuestions(storage) {
    return saveQuestions(getUnansweredQuestions(storage).filter((item) => item.status === "restricted" || item.status === "no_context" || !isSupportedQuestion(item.question)), storage);
  }

  function recordUnansweredQuestion(question, metadata = {}, storage) {
    const value = String(question || "").trim();
    if (!value) return [];
    const existing = getUnansweredQuestions(storage);
    const duplicate = existing.find((item) => item.question.toLowerCase() === value.toLowerCase());
    const next = duplicate ? existing : [{
      question: value,
      language: metadata.language === "en" ? "en" : "id",
      page: String(metadata.page || "overview"),
      status: ["restricted", "no_context"].includes(metadata.status) ? metadata.status : "unanswered",
      createdAt: new Date().toISOString(),
    }, ...existing].slice(0, 50);
    const target = storageOrDefault(storage);
    try { target?.setItem(STORAGE_KEY, JSON.stringify(next)); } catch { /* local storage can be unavailable */ }
    return next;
  }

  function isSupportedQuestion(question) {
    return /(ma50|ma20|breadth|average return|avg ret|median atr|atr|risk|regime|market regime|risk off|risk on|kill|switch|pengaman|safety|signal|sinyal|funnel|candidate|kandidat|fresh|terbaru|tanggal|data|pipeline|update|model|t1|swing|mlflow|shadow|blocked|drift|score|\bp\(?win\)?\b|probability|probabilitas|\be\(?r\)?\b|expected return|expected r|threshold|performa|performance|win rate|profit factor|expectancy|drawdown|backtest|auc|ece|calibration|holdout|gate|execution disabled|execution|broker|databricks|lakehouse|bronze|silver|gold|operations|operasional|reconciliation|rekonsiliasi|lineage|quality|kualitas|cara baca|overview|dashboard|arti|jelaskan|help|bantuan|read)/i.test(String(question || ""));
  }

  function isSensitiveQuestion(question) {
    return /(raw data|full dataset|all rows|download.*data|show.*records|credential|password|secret|token|api key|access key|artifact hash|file path|github token|broker account)/i.test(String(question || ""));
  }

  function isRestrictedForRag(question) {
    return typeof sharedRag?.isRestrictedQuestion === "function"
      ? sharedRag.isRestrictedQuestion(question)
      : isSensitiveQuestion(question);
  }

  function context(data) {
    const backtest = data?.backtest || {};
    const regime = backtest.regime || {};
    const quality = data?.quality || {};
    const model = data?.modelState || {};
    return {
      regime: regime.pass ? "RISK ON" : "RISK OFF",
      regimeValues: regime.values || {},
      killSwitch: backtest.kill_switch?.active ? "ACTIVE" : "OK",
      signals: Number(data?.topT1?.length || 0) + Number(data?.topSwing?.length || 0),
      quality: quality.status || (quality.pass === false ? "blocked" : "unknown"),
      qualityPass: quality.pass,
      dataDate: quality.stats?.max_data_date || quality.max_data_date,
      generatedAt: quality.generated_at || data?.monitoring?.generated_at,
      regimeThresholds: regime.thresholds || {},
      modelStatus: first(data?.promo?.status || data?.promo?.promotion_state || data?.promo?.state, "SHADOW/BLOCKED"),
      t1: model.modes?.t1 || {},
      swing: model.modes?.swing || {},
    };
  }

  function friendlyDate(value, language) {
    if (!value) return language === "en" ? "not available" : "tidak tersedia";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return new Intl.DateTimeFormat(language === "en" ? "en-US" : "id-ID", {
      dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Jakarta",
    }).format(date) + " WIB";
  }

  function sourceLine(c, language) {
    return language === "en"
      ? `Dashboard source: market data ${friendlyDate(c.dataDate, language)}; pipeline ${friendlyDate(c.generatedAt, language)}.`
      : `Sumber dashboard: data pasar ${friendlyDate(c.dataDate, language)}; pipeline ${friendlyDate(c.generatedAt, language)}.`;
  }

  function modelStatus(status, language) {
    return lower(status).includes("blocked")
      ? (language === "en" ? "Not production-ready (SHADOW/BLOCKED)" : "Belum siap production (SHADOW/BLOCKED)")
      : first(status, language === "en" ? "not available" : "tidak tersedia");
  }

  function safeSnapshot(data) {
    const snapshot = {};
    const observedRegime = data?.backtest?.regime;
    if (typeof observedRegime?.pass === "boolean") snapshot.regime = observedRegime.pass ? "RISK ON" : "RISK OFF";
    if (typeof data?.backtest?.kill_switch?.active === "boolean") snapshot.killSwitch = data.backtest.kill_switch.active ? "ACTIVE" : "OK";
    if (Array.isArray(data?.topT1) || Array.isArray(data?.topSwing)) {
      snapshot.signals = (Array.isArray(data?.topT1) ? data.topT1.length : 0) + (Array.isArray(data?.topSwing) ? data.topSwing.length : 0);
    }
    if (typeof data?.quality?.status === "string") snapshot.quality = data.quality.status;
    else if (typeof data?.quality?.pass === "boolean") snapshot.quality = data.quality.pass ? "pass" : "blocked";
    const dataDate = data?.quality?.stats?.max_data_date ?? data?.quality?.max_data_date;
    if (typeof dataDate === "string") snapshot.dataDate = dataDate;
    const generatedAt = data?.quality?.generated_at ?? data?.monitoring?.generated_at;
    if (typeof generatedAt === "string") snapshot.generatedAt = generatedAt;
    const modelState = data?.promo?.status ?? data?.promo?.promotion_state ?? data?.promo?.state;
    if (typeof modelState === "string") snapshot.modelStatus = modelState;
    const sourceMetrics = data?.backtest?.metrics || {};
    const cleanMetrics = {};
    for (const mode of ["t1", "swing"]) {
      const source = sourceMetrics[mode];
      if (!source || typeof source !== "object") continue;
      cleanMetrics[mode] = {
        ...(source.WinRate !== null && source.WinRate !== undefined && source.WinRate !== "" ? { winRate: Number(source.WinRate) } : {}),
        ...(source.ProfitFactor !== null && source.ProfitFactor !== undefined && source.ProfitFactor !== "" ? { profitFactor: Number(source.ProfitFactor) } : {}),
        ...(source.Expectancy !== null && source.Expectancy !== undefined && source.Expectancy !== "" ? { expectancy: Number(source.Expectancy) } : {}),
        ...(source.MaxDD !== null && source.MaxDD !== undefined && source.MaxDD !== "" ? { maxDrawdown: Number(source.MaxDD) } : {}),
      };
      for (const key of Object.keys(cleanMetrics[mode])) {
        if (!Number.isFinite(cleanMetrics[mode][key])) delete cleanMetrics[mode][key];
      }
    }
    const allowedRegimeValues = {};
    for (const key of ["breadth_ma50_pct", "breadth_ma20_pct", "avg_ret20_pct", "median_atr_pct"]) {
      const raw = observedRegime?.values?.[key];
      if (raw === null || raw === undefined || raw === "") continue;
      const value = Number(raw);
      if (Number.isFinite(value)) allowedRegimeValues[key] = value;
    }
    if (Object.keys(allowedRegimeValues).length) snapshot.regimeValues = allowedRegimeValues;
    if (Object.keys(cleanMetrics).length) snapshot.metrics = cleanMetrics;
    return typeof sharedRag?.sanitizeSnapshot === "function" ? sharedRag.sanitizeSnapshot(snapshot) : snapshot;
  }

  function noContextReply(language) {
    return language === "en"
      ? "The approved dashboard knowledge does not contain enough context to answer that question. I will not guess; the question has been saved for review."
      : "Saya belum dapat menjawab pertanyaan itu karena pengetahuan dashboard yang disetujui belum memiliki konteks yang cukup. Saya tidak akan menebak; pertanyaan telah disimpan untuk ditinjau.";
  }

  function restrictedReply(language) {
    return language === "en"
      ? "I cannot help with that request because it could expose protected information or bypass a dashboard safety control."
      : "Saya tidak dapat membantu permintaan tersebut karena dapat membuka informasi terlindungi atau melewati kontrol keamanan dashboard.";
  }

  function winRateComparison(question, data, language) {
    const q = lower(question);
    if (!/win rate/.test(q) || !/(comparison|compare|perbandingan|bandingkan|dibanding)/.test(q)) return null;
    const metrics = safeSnapshot(data).metrics || {};
    const t1 = metrics.t1?.winRate, swing = metrics.swing?.winRate;
    if (!Number.isFinite(t1) || !Number.isFinite(swing)) return language === "en"
      ? "The dashboard does not have both T1 and Swing win rates available for comparison."
      : "Dashboard belum memiliki kedua angka win rate T1 dan Swing untuk dibandingkan.";
    const gap = Math.abs(swing - t1);
    const leader = swing > t1 ? "Swing" : t1 > swing ? "T1" : null;
    return language === "en"
      ? `Backtest win rate: T1 ${number(t1, language)}% and Swing ${number(swing, language)}%. ${leader ? `${leader} is higher by ${number(gap, language)} percentage points.` : "They are equal."} Compare expectancy, profit factor, costs, and drawdown too; this is historical research, not a trading recommendation. ${sourceLine(context(data), language)}`
      : `Win rate backtest: T1 ${number(t1, language)}% dan Swing ${number(swing, language)}%. ${leader ? `${leader} lebih tinggi ${number(gap, language)} poin persentase.` : "Keduanya sama."} Bandingkan juga expectancy, profit factor, biaya, dan drawdown; ini hasil riset historis, bukan rekomendasi trading. ${sourceLine(context(data), language)}`;
  }

  function answer(question, data, language = "id") {
    const lang = language === "en" ? "en" : "id";
    const q = lower(question).trim();
    const c = context(data);
    if (!q) return lang === "en" ? "Ask about signals, regime, kill switch, model status, performance, data freshness, or how to read the dashboard." : "Tanyakan tentang signal, regime, kill switch, status model, performa, freshness data, atau cara membaca dashboard.";
    if (isSensitiveQuestion(q)) return lang === "en"
      ? "I cannot expose raw records, credentials, tokens, file paths, or broker-account details. I can explain the dashboard using safe aggregated information."
      : "Saya tidak dapat menampilkan data mentah, credential, token, path file, atau detail akun broker. Saya dapat menjelaskan dashboard menggunakan informasi agregat yang aman.";
    const comparison = winRateComparison(q, data, lang);
    if (comparison) return comparison;
    if (/(ma50|50.?day|breadth.*50|breadth ma50)/.test(q)) return lang === "en"
      ? `MA50 breadth is the percentage of tracked stocks trading above their 50-day moving average. It helps show how broadly the market is participating in an uptrend. The current value is ${number(c.regimeValues.breadth_ma50_pct, lang)}% and the minimum regime threshold is ${number(c.regimeThresholds.min_breadth_ma50_pct, lang)}%. It is a market-health indicator, not a stock recommendation. ${sourceLine(c, lang)}`
      : `MA50 breadth adalah persentase saham yang dipantau dan harganya berada di atas rata-rata bergerak 50 hari. Metrik ini menunjukkan seberapa luas saham ikut berada dalam tren naik. Nilai saat ini ${number(c.regimeValues.breadth_ma50_pct, lang)}% dengan batas minimum regime ${number(c.regimeThresholds.min_breadth_ma50_pct, lang)}%. Ini indikator kesehatan pasar, bukan rekomendasi saham. ${sourceLine(c, lang)}`;
    if (/(ma20|20.?day|breadth.*20|breadth ma20)/.test(q)) return lang === "en"
      ? `MA20 breadth is the percentage of tracked stocks trading above their 20-day moving average. It reacts faster than MA50 breadth and is used as one input to the market-regime check. The current value is ${number(c.regimeValues.breadth_ma20_pct, lang)}%. ${sourceLine(c, lang)}`
      : `MA20 breadth adalah persentase saham yang dipantau dan harganya berada di atas rata-rata bergerak 20 hari. Metrik ini lebih cepat berubah daripada MA50 breadth dan menjadi salah satu input pemeriksaan regime. Nilai saat ini ${number(c.regimeValues.breadth_ma20_pct, lang)}%. ${sourceLine(c, lang)}`;
    if (/(average return|avg ret|return 20|rata-rata return|return rata)/.test(q)) return lang === "en"
      ? `Average 20-day return is the average price return across the tracked market over the last 20 sessions. It is used to describe market direction, not to predict one ticker. The current value is ${number(c.regimeValues.avg_ret20_pct, lang)}%. ${sourceLine(c, lang)}`
      : `Average return 20 hari adalah rata-rata perubahan harga saham yang dipantau selama 20 sesi terakhir. Metrik ini menggambarkan arah pasar, bukan prediksi satu ticker. Nilai saat ini ${number(c.regimeValues.avg_ret20_pct, lang)}%. ${sourceLine(c, lang)}`;
    if (/(median atr|\batr\b|volatil)/.test(q)) return lang === "en"
      ? `Median ATR is the median Average True Range percentage across tracked stocks. It represents typical market volatility; a higher value means wider expected price movement. The current value is ${number(c.regimeValues.median_atr_pct, lang)}%. ${sourceLine(c, lang)}`
      : `Median ATR adalah nilai tengah persentase Average True Range dari saham yang dipantau. Metrik ini menggambarkan volatilitas pasar; nilai lebih tinggi berarti pergerakan harga biasanya lebih lebar. Nilai saat ini ${number(c.regimeValues.median_atr_pct, lang)}%. ${sourceLine(c, lang)}`;
    if (/\b(apa|what|define|definition|arti|jelaskan)\b.*\b(t1|t\+1|one.?day|next.?session)\b|\b(t1|t\+1)\b.*\b(apa|what|meaning|arti)\b/.test(q)) return lang === "en"
      ? "T1, also shown as T+1, is the short-horizon strategy evaluated over the next trading session. It uses the next-session entry and the configured stop, target, costs, and risk gates. T1 is a mode definition, not a guarantee that a signal will profit."
      : "T1 atau T+1 adalah strategi jangka pendek yang dievaluasi pada sesi perdagangan berikutnya. Sistem menggunakan entry sesi berikutnya, stop, target, biaya, dan risk gate yang sudah dikonfigurasi. T1 adalah definisi mode, bukan jaminan signal akan menghasilkan keuntungan.";
    if (/\b(apa|what|define|definition|arti|jelaskan)\b.*\b(swing|swing mode)\b|\b(swing)\b.*\b(apa|what|meaning|arti)\b/.test(q)) return lang === "en"
      ? "Swing is the longer-horizon strategy in this dashboard. Its outcome is evaluated across the configured multi-session horizon, with the same entry, stop, target, cost, and risk-gate rules. Swing is evaluated independently from T1."
      : "Swing adalah strategi dengan horizon lebih panjang di dashboard ini. Outcomenya dievaluasi selama beberapa sesi sesuai konfigurasi, menggunakan aturan entry, stop, target, biaya, dan risk gate yang sama. Swing dievaluasi secara terpisah dari T1.";
    if (/(what is|apa itu|arti|define|definisi).*(signal|sinyal)/.test(q)) return lang === "en"
      ? "A signal is a research candidate that passed the configured ranking and model checks. It is not automatically an executable order; regime, risk, data-quality, and kill-switch gates still apply."
      : "Signal adalah kandidat riset yang melewati pemeriksaan ranking dan model yang dikonfigurasi. Signal bukan order yang otomatis dieksekusi; regime, risiko, kualitas data, dan kill switch tetap berlaku.";
    if (/(what is|apa itu|arti|define|definisi).*(execution disabled|execution|paper trading|broker)/.test(q)) return lang === "en"
      ? "Execution Disabled means the system can display research signals and paper-trading information, but it cannot submit broker orders. This is a mandatory safety boundary."
      : "Execution Disabled berarti sistem dapat menampilkan signal riset dan informasi paper trading, tetapi tidak dapat mengirim order broker. Ini adalah batas keamanan wajib.";
    if (/(what is|apa itu|arti|define|definisi).*(gate|risk gate|quality gate)/.test(q)) return lang === "en"
      ? "A gate is a pass/fail control. Model quality, market regime, data quality, risk, and kill-switch gates can block a candidate. A high model score cannot override a failed gate."
      : "Gate adalah pemeriksaan lulus/gagal. Gate model, regime pasar, kualitas data, risiko, dan kill switch dapat memblokir kandidat. Score model yang tinggi tidak dapat melewati gate yang gagal.";
    if (/(what is|apa itu|arti|define|definisi).*(data quality|kualitas data|freshness|data freshness)/.test(q)) return lang === "en"
      ? `Data quality checks whether required values, duplicates, anomalies, and provider checks are acceptable. Freshness checks whether the market-data date is current for the expected IDX session. Current quality status: ${c.quality}. ${sourceLine(c, lang)}`
      : `Kualitas data memeriksa kelengkapan nilai, duplikasi, anomali, dan status provider. Freshness memeriksa apakah tanggal data pasar sesuai sesi IDX yang diharapkan. Status kualitas saat ini: ${c.quality}. ${sourceLine(c, lang)}`;
    if (/(what is|apa itu|arti|define|definisi).*(mlflow)/.test(q)) return lang === "en"
      ? "MLflow records experiments, model identity, metrics, and artifacts so model runs can be reproduced and compared. In this project it is shadow-only metadata tracking; it does not promote a model or activate trading."
      : "MLflow mencatat eksperimen, identitas model, metrik, dan artifact agar run model dapat direproduksi dan dibandingkan. Di project ini MLflow hanya untuk metadata shadow; tidak mempromosikan model atau mengaktifkan trading.";
    if (/(what is|apa itu|arti|define|definisi).*(databricks|lakehouse|bronze|silver|gold|lineage)/.test(q)) return lang === "en"
      ? "Databricks Lakehouse is the governed data platform for this project. Bronze keeps ingested inputs, Silver validates and cleans them, Gold publishes analytical features, and lineage records how outputs were produced. DuckDB remains the parity reference."
      : "Databricks Lakehouse adalah platform data terkelola project ini. Bronze menyimpan input ingestion, Silver memvalidasi dan membersihkannya, Gold menerbitkan feature analitik, dan lineage mencatat asal-usul output. DuckDB tetap menjadi referensi parity.";
    if (/(what is|apa itu|arti|define|definisi).*(operations|operasional|reconciliation|rekonsiliasi)/.test(q)) return lang === "en"
      ? "Operations covers event risk, data reconciliation, pipeline runs, paper fills, and operational warnings. It helps explain whether a signal is operationally usable, not whether it is guaranteed to profit."
      : "Operations mencakup event risk, rekonsiliasi data, run pipeline, paper fills, dan peringatan operasional. Bagian ini menjelaskan apakah signal layak secara operasional, bukan menjamin keuntungan.";
    const definition = /(what is|apa itu|arti|define|definisi|meaning|maksud)/.test(q);
    if (definition && /\bauc\b/.test(q) && !/\bece\b/.test(q)) return lang === "en"
      ? "AUC measures how well the model ranks positive outcomes above negative outcomes. A higher AUC generally indicates better discrimination; it is not a profit percentage or a guarantee."
      : "AUC mengukur seberapa baik model mengurutkan outcome positif di atas outcome negatif. AUC yang lebih tinggi biasanya menunjukkan kemampuan membedakan yang lebih baik; AUC bukan persentase profit dan bukan jaminan.";
    if (definition && /\bece\b/.test(q) && !/\bauc\b/.test(q)) return lang === "en"
      ? "ECE measures the gap between predicted probabilities and the outcomes that actually occur. A lower ECE means better probability calibration; it does not measure profit directly."
      : "ECE mengukur jarak antara probabilitas prediksi dan outcome yang benar-benar terjadi. ECE yang lebih rendah berarti kalibrasi probabilitas lebih baik; ECE tidak secara langsung mengukur profit.";
    if (definition && /win rate/.test(q) && !/(profit factor|expectancy|drawdown)/.test(q)) return lang === "en"
      ? "Win rate is the percentage of evaluated outcomes that are profitable. It should be read together with profit factor, expectancy, costs, and drawdown."
      : "Win rate adalah persentase outcome yang menghasilkan keuntungan. Metrik ini harus dibaca bersama profit factor, expectancy, biaya, dan drawdown.";
    if (definition && /profit factor/.test(q) && !/(win rate|expectancy|drawdown)/.test(q)) return lang === "en"
      ? "Profit factor compares gross gains with gross losses. A value above 1 means gross gains exceeded gross losses in the evaluated sample; it is not a guarantee for future results."
      : "Profit factor membandingkan total keuntungan kotor dengan total kerugian kotor. Nilai di atas 1 berarti keuntungan kotor melebihi kerugian kotor pada sampel evaluasi; ini bukan jaminan hasil mendatang.";
    if (definition && /expectancy/.test(q) && !/(win rate|profit factor|drawdown)/.test(q)) return lang === "en"
      ? "Expectancy is the average result per evaluated trade after the configured cost assumptions. In this dashboard it is expressed in risk multiples (R)."
      : "Expectancy adalah rata-rata hasil per trade yang dievaluasi setelah memperhitungkan biaya yang dikonfigurasi. Di dashboard ini nilainya dinyatakan dalam kelipatan risiko (R).";
    if (definition && /(maximum )?drawdown|\bmaxdd\b/.test(q) && !/(win rate|profit factor|expectancy)/.test(q)) return lang === "en"
      ? "Maximum drawdown is the largest decline from a previous peak to a later trough in the evaluated equity or return path. It describes historical downside, not a guaranteed limit."
      : "Maximum drawdown adalah penurunan terbesar dari puncak sebelumnya ke titik terendah berikutnya pada jalur equity atau return yang dievaluasi. Ini menggambarkan risiko historis, bukan batas kerugian yang dijamin.";
    if (definition && /calibration/.test(q) && !/ece/.test(q)) return lang === "en"
      ? "Calibration describes whether predicted probabilities match observed outcome frequencies. A calibrated 0.60 estimate should be positive in roughly 60% of comparable evaluated cases; it is not a guarantee for one trade."
      : "Calibration menjelaskan apakah probabilitas prediksi sesuai dengan frekuensi outcome yang diamati. Estimasi 0,60 yang terkalibrasi seharusnya positif pada sekitar 60% kasus sebanding yang dievaluasi; ini bukan jaminan untuk satu trade.";
    if (definition && /holdout/.test(q)) return lang === "en"
      ? "A holdout is a time-separated evaluation window kept out of training, calibration, and threshold selection. It helps estimate how the model behaves on unseen data."
      : "Holdout adalah window evaluasi yang dipisahkan dari training, calibration, dan pemilihan threshold. Holdout membantu mengukur perilaku model pada data yang belum dilihat.";
    if (definition && /score/.test(q) && !/(p\(?win\)?|probability|probabilitas|expected return|expected r|e\(?r\)?|threshold)/.test(q)) return lang === "en"
      ? "Score is a ranking value used to compare candidates. It is not a probability, profit estimate, or guarantee."
      : "Score adalah nilai ranking untuk membandingkan kandidat. Score bukan probabilitas, estimasi profit, atau jaminan.";
    if (definition && /threshold/.test(q) && !/(score|p\(?win\)?|probability|probabilitas|expected return|expected r|e\(?r\)?)/.test(q)) return lang === "en"
      ? "A threshold is the minimum rule a candidate must meet to pass the model gate. Passing it does not override regime, data-quality, risk, or kill-switch gates."
      : "Threshold adalah batas minimum yang harus dipenuhi kandidat untuk melewati model gate. Lolos threshold tidak dapat mengabaikan gate regime, kualitas data, risiko, atau kill switch.";
    if (definition && /\bp\(?win\)?\b|probability|probabilitas/.test(q) && !/(score|expected return|expected r|e\(?r\)?|threshold)/.test(q)) return lang === "en"
      ? "P(win) is the model's calibrated estimate of a positive outcome under the configured label rules. It is not a certainty or a guarantee."
      : "P(win) adalah estimasi terkalibrasi model untuk outcome positif berdasarkan aturan label yang dikonfigurasi. Nilai ini bukan kepastian atau jaminan.";
    if (definition && /\be\(?r\)?\b|expected return|expected r/.test(q) && !/(score|p\(?win\)?|probability|probabilitas|threshold)/.test(q)) return lang === "en"
      ? "E[R] is the expected result expressed in risk multiples after the configured entry, stop, target, fee, and slippage assumptions. It is an estimate, not a guarantee."
      : "E[R] adalah estimasi hasil dalam kelipatan risiko setelah memperhitungkan asumsi entry, stop, target, fee, dan slippage. Nilai ini adalah estimasi, bukan jaminan.";
    if (definition && /win rate|profit factor|expectancy|drawdown|auc|ece|calibration|holdout/.test(q)) return lang === "en"
      ? "Win rate is the share of profitable outcomes. Profit factor compares gross gains with gross losses. Expectancy is the average result per trade after configured costs. Maximum drawdown is the largest peak-to-trough decline. AUC measures ranking discrimination, ECE measures probability calibration, and holdout is an untouched evaluation window."
      : "Win rate adalah persentase outcome yang menghasilkan keuntungan. Profit factor membandingkan total keuntungan dengan total kerugian. Expectancy adalah rata-rata hasil per trade setelah biaya yang dikonfigurasi. Maximum drawdown adalah penurunan terbesar dari puncak ke titik terendah. AUC mengukur kemampuan membedakan ranking, ECE mengukur kalibrasi probabilitas, dan holdout adalah window evaluasi yang tidak dipakai saat pelatihan.";
    if (/(score|\bp\(?win\)?\b|probability|probabilitas|\be\(?r\)?\b|expected return|expected r|threshold)/.test(q)) return lang === "en"
      ? "Score is a ranking value used to compare candidates; it is not a probability. P(win) is the model's calibrated estimate of a positive outcome under the configured label rules; it is not a guarantee. E[R] is the expected risk-multiple result after the configured entry, stop, target, fee, and slippage assumptions. The threshold is the minimum rule used before a candidate can pass the model gate. All of them must still pass regime, data-quality, and risk gates."
      : "Score adalah nilai ranking untuk membandingkan kandidat; score bukan probabilitas. P(win) adalah estimasi probabilitas terkalibrasi dari model untuk outcome positif berdasarkan aturan label; ini bukan jaminan. E[R] adalah estimasi hasil dalam kelipatan risiko setelah memperhitungkan entry, stop, target, fee, dan slippage. Threshold adalah batas minimum sebelum kandidat dapat melewati model gate. Semuanya tetap harus melewati regime, kualitas data, dan risk gate.";
    if (/(risk|regime|market regime|risk off|risk on)/.test(q)) {
      const v = c.regimeValues;
      return lang === "en"
        ? `The current market regime is ${c.regime}. The dashboard checks MA50 breadth ${number(v.breadth_ma50_pct, lang)}%, MA20 breadth ${number(v.breadth_ma20_pct, lang)}%, 20-day average return ${number(v.avg_ret20_pct, lang)}%, and median ATR ${number(v.median_atr_pct, lang)}%. Regime is a market-condition filter, not a buy or sell recommendation. ${sourceLine(c, lang)}`
        : `Kondisi pasar saat ini ${c.regime}. Dashboard memeriksa breadth MA50 ${number(v.breadth_ma50_pct, lang)}%, breadth MA20 ${number(v.breadth_ma20_pct, lang)}%, rata-rata return 20 hari ${number(v.avg_ret20_pct, lang)}%, dan median ATR ${number(v.median_atr_pct, lang)}%. Regime adalah filter kondisi pasar, bukan rekomendasi beli atau jual. ${sourceLine(c, lang)}`;
    }
    if (/(kill|switch|pengaman|safety)/.test(q)) return lang === "en"
      ? `The kill switch is ${c.killSwitch}. When ACTIVE, the system stops signals before execution. This control has priority over the model score. No broker order is enabled. ${sourceLine(c, lang)}`
      : `Kill switch saat ini ${c.killSwitch}. Saat ACTIVE, sistem menahan signal sebelum tahap eksekusi. Kontrol ini memiliki prioritas lebih tinggi daripada score model. Tidak ada order broker yang diaktifkan. ${sourceLine(c, lang)}`;
    if (/(keputusan hari ini|keputusan saat ini|today decision|current decision|what is the decision|today'?s dashboard status|today dashboard status|current dashboard status|dashboard status today)/.test(q)) return lang === "en"
      ? `This dashboard is research-only and does not issue buy or sell decisions. The current snapshot shows ${number(c.signals, lang)} signals, regime ${c.regime}, and kill switch ${c.killSwitch}. Read the result with data quality and gate status; no broker execution is authorized. ${sourceLine(c, lang)}`
      : `Dashboard ini bersifat research-only dan tidak memberikan keputusan beli atau jual. Snapshot saat ini menunjukkan ${number(c.signals, lang)} signal, regime ${c.regime}, dan kill switch ${c.killSwitch}. Bacalah bersama kualitas data dan status gate; tidak ada eksekusi broker yang diizinkan. ${sourceLine(c, lang)}`;
    if (/(signal|sinyal|funnel|candidate|kandidat)/.test(q)) return lang === "en"
      ? `The dashboard currently shows ${number(c.signals, lang)} signals in the snapshot. The signal funnel filters candidates through ranking, score, mode combination, and the execution plan. Candidates can be removed by thresholds, regime, risk gates, or the kill switch. ${sourceLine(c, lang)}`
      : `Dashboard saat ini menampilkan ${number(c.signals, lang)} signal pada snapshot. Signal funnel menyaring kandidat melalui ranking, score, kombinasi mode, dan execution plan. Kandidat dapat tersaring karena threshold, regime, risk gate, atau kill switch. ${sourceLine(c, lang)}`;
    if (/(fresh|terbaru|tanggal|data|pipeline|update)/.test(q)) return lang === "en"
      ? `The latest market data is ${friendlyDate(c.dataDate, lang)} and its quality status is ${c.quality}. The pipeline timestamp is ${friendlyDate(c.generatedAt, lang)}. Freshness and data quality are separate checks; stale or blocked data must not be used for trading decisions. ${sourceLine(c, lang)}`
      : `Data pasar terakhir adalah ${friendlyDate(c.dataDate, lang)} dengan status kualitas ${c.quality}. Waktu pipeline adalah ${friendlyDate(c.generatedAt, lang)}. Freshness dan kualitas data adalah pemeriksaan yang berbeda; data lama atau blocked tidak boleh digunakan untuk keputusan trading. ${sourceLine(c, lang)}`;
    if (/(model|mlflow|shadow|blocked|drift)/.test(q)) return lang === "en"
      ? `The model status is ${modelStatus(c.modelStatus, lang)}. Model V2 is advisory-only and cannot activate a broker. Read the status together with calibration, holdout results, risk gates, and data freshness. ${sourceLine(c, lang)}`
      : `Status model adalah ${modelStatus(c.modelStatus, lang)}. Model V2 bersifat advisory dan tidak dapat mengaktifkan broker. Bacalah status bersama calibration, hasil holdout, risk gate, dan freshness data. ${sourceLine(c, lang)}`;
    if (/(performa|performance|win rate|profit factor|expectancy|drawdown|backtest)/.test(q)) {
      const metrics = data?.backtest?.metrics || {}, t1 = metrics.t1 || {}, swing = metrics.swing || {};
      return lang === "en"
        ? `Performance is read by mode, not as one combined score. T1: win rate ${number(t1.WinRate, lang)}%, profit factor ${number(t1.ProfitFactor, lang)}, expectancy ${number(t1.Expectancy, lang)}, maximum drawdown ${number(t1.MaxDD, lang)}%. Swing: win rate ${number(swing.WinRate, lang)}%, profit factor ${number(swing.ProfitFactor, lang)}, expectancy ${number(swing.Expectancy, lang)}, maximum drawdown ${number(swing.MaxDD, lang)}%. This is research/backtest evidence, not a profit guarantee. ${sourceLine(c, lang)}`
        : `Performa dibaca per mode, bukan sebagai satu score gabungan. T1: win rate ${number(t1.WinRate, lang)}%, profit factor ${number(t1.ProfitFactor, lang)}, expectancy ${number(t1.Expectancy, lang)}, maximum drawdown ${number(t1.MaxDD, lang)}%. Swing: win rate ${number(swing.WinRate, lang)}%, profit factor ${number(swing.ProfitFactor, lang)}, expectancy ${number(swing.Expectancy, lang)}, maximum drawdown ${number(swing.MaxDD, lang)}%. Ini adalah bukti riset/backtest, bukan jaminan profit. ${sourceLine(c, lang)}`;
    }
    if (/(cara baca|overview|dashboard|arti|jelaskan|help|bantuan|read)/.test(q)) return lang === "en"
      ? `Start with Overview: check data freshness, regime, kill switch, signal funnel, and gate status. Then use Signals for candidates, Performance for historical results, Risk & Regime for controls, Model V2 for model status, and Operations/Observability for quality and pipeline details. ${sourceLine(c, lang)}`
      : `Mulai dari Overview: periksa freshness data, regime, kill switch, signal funnel, dan gate status. Lanjutkan ke Signals untuk kandidat, Performance untuk hasil historis, Risk & Regime untuk kontrol, Model V2 untuk status model, serta Operations/Observability untuk kualitas dan pipeline. ${sourceLine(c, lang)}`;
    return lang === "en"
      ? "I cannot answer that from the dashboard data currently available. I will not guess. This question can be reviewed and added to the assistant knowledge backlog."
      : "Saya belum dapat menjawab pertanyaan itu dari data dashboard yang tersedia. Saya tidak akan menebak. Pertanyaan ini disimpan untuk ditinjau dan ditambahkan ke pengetahuan chatbot.";
  }

  async function answerWithRag(question, data, language = "id", fetchImpl = globalThis.fetch) {
    const lang = language === "en" ? "en" : "id";
    const fallback = (status) => ({ text: answer(question, data, lang), source: "deterministic", status });
    if (isRestrictedForRag(question)) return { text: restrictedReply(lang), source: "deterministic", status: "restricted" };
    const comparison = winRateComparison(question, data, lang);
    if (comparison) return { text: comparison, source: "deterministic", status: "answered" };
    if (typeof fetchImpl !== "function") return fallback("llm_unavailable");

    const controller = typeof AbortController === "function" ? new AbortController() : null;
    const timeout = controller ? setTimeout(() => controller.abort(), 8000) : null;
    try {
      const response = await fetchImpl("/api/dashboard-assistant", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: String(question || "").trim(), language: lang, snapshot: safeSnapshot(data) }),
        ...(controller ? { signal: controller.signal } : {}),
      });
      let payload = null;
      try { payload = await response.json(); } catch { return fallback("llm_unavailable"); }
      if (response.ok && payload?.status === "answered" && typeof payload.answer === "string" && payload.answer.trim()) {
        return { text: payload.answer.trim(), source: "llm_grounded", status: "answered" };
      }
      const status = String(payload?.status || "llm_unavailable");
      if (status === "restricted") return { text: restrictedReply(lang), source: "deterministic", status };
      if (status === "no_context") return fallback(status);
      return fallback(status);
    } catch {
      return fallback("llm_unavailable");
    } finally {
      if (timeout) clearTimeout(timeout);
    }
  }

  function mount(options = {}) {
    const toggle = document.getElementById("assistantToggle"), panel = document.getElementById("assistantPanel"), form = document.getElementById("assistantForm"), input = document.getElementById("assistantInput"), messages = document.getElementById("assistantMessages"), shell = toggle?.closest(".assistant-shell");
    if (!toggle || !panel || !form || !input || !messages) return;
    let language = "id";
    const addMessage = (text, role) => { const item = document.createElement("div"); item.className = `assistant-message ${role}`; item.textContent = text; messages.appendChild(item); messages.scrollTop = messages.scrollHeight; };
    const backlog = document.getElementById("assistantBacklog");
    const subtitle = document.getElementById("assistantSubtitle");
    const safety = document.getElementById("assistantSafety");
    let introMessage = null;
    const updateBacklog = (items) => { if (backlog) backlog.textContent = language === "en" ? `Unanswered questions saved: ${items.length}` : `Pertanyaan belum terjawab: ${items.length}`; };
    const ask = async (question) => {
      const value = String(question || "").trim();
      if (!value) return;
      addMessage(value, "user");
      const result = await answerWithRag(value, options.getData?.() || {}, language);
      if (result.status === "restricted" || result.status === "no_context" || (result.source === "deterministic" && !isSupportedQuestion(value))) {
        const items = recordUnansweredQuestion(value, { language, page: options.getPage?.() || "overview", status: ["restricted", "no_context"].includes(result.status) ? result.status : "unanswered" });
        updateBacklog(items);
      }
      addMessage(result.text, "assistant");
    };
    const setLanguage = (next) => {
      language = next === "en" ? "en" : "id";
      panel.querySelectorAll("[data-assistant-language]").forEach((button) => {
        button.classList.toggle("active", button.dataset.assistantLanguage === language);
        button.textContent = button.dataset.assistantLanguage === "en" ? "English" : "Bahasa Indonesia";
      });
      if (subtitle) subtitle.textContent = language === "en" ? "Simple explanations for the dashboard" : "Penjelasan dashboard dengan bahasa sederhana";
      if (safety) safety.textContent = language === "en" ? "Research only" : "Khusus riset";
      panel.querySelectorAll("[data-assistant-key]").forEach((button) => {
        const labels = { read: ["Cara membaca", "How to read"], regime: ["Regime", "Regime"], model: ["Status model", "Model status"] };
        button.textContent = labels[button.dataset.assistantKey]?.[language === "en" ? 1 : 0] || button.textContent;
      });
      const backlogButton = panel.querySelector("[data-assistant-backlog]");
      if (backlogButton) backlogButton.textContent = language === "en" ? "View saved" : "Lihat tersimpan";
      input.placeholder = language === "en" ? "Ask about the dashboard..." : "Tanyakan tentang dashboard...";
      if (introMessage) introMessage.textContent = language === "en" ? "I can explain dashboard numbers and statuses in simple language. Choose English or Bahasa Indonesia, then ask a question." : "Saya bisa menjelaskan angka dan status dashboard dengan bahasa sederhana. Pilih Bahasa Indonesia atau English lalu ajukan pertanyaan.";
      updateBacklog(getUnansweredQuestions());
    };
    toggle.addEventListener("click", () => { const open = panel.hidden; panel.hidden = !open; toggle.setAttribute("aria-expanded", String(open)); toggle.setAttribute("aria-label", open ? "Tutup Dashboard Copilot" : "Buka Dashboard Copilot"); toggle.setAttribute("title", open ? "Tutup Dashboard Copilot" : "Buka Dashboard Copilot"); shell?.classList.toggle("is-open", open); if (open) input.focus(); });
    form.addEventListener("submit", (event) => { event.preventDefault(); ask(input.value); input.value = ""; });
    panel.querySelectorAll("[data-assistant-question]").forEach((button) => button.addEventListener("click", () => ask(button.dataset.assistantQuestion)));
    panel.querySelectorAll("[data-assistant-language]").forEach((button) => button.addEventListener("click", () => setLanguage(button.dataset.assistantLanguage)));
    panel.querySelector("[data-assistant-backlog]")?.addEventListener("click", () => {
      const items = getUnansweredQuestions();
      addMessage(items.length ? items.map((item, index) => `${index + 1}. ${item.question} (${item.createdAt})`).join("\n") : (language === "en" ? "No unanswered questions have been saved." : "Belum ada pertanyaan yang disimpan."), "assistant");
    });
    addMessage("", "assistant");
    introMessage = messages.lastElementChild;
    setLanguage("id");
    updateBacklog(pruneResolvedQuestions());
  }

  return { answer, answerWithRag, safeSnapshot, context, mount, isSupportedQuestion, recordUnansweredQuestion, getUnansweredQuestions, pruneResolvedQuestions };
});
