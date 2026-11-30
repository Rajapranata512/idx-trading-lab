(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.IdxDashboardAssistant = factory();
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  const number = (value) => Number.isFinite(Number(value))
    ? Number(value).toLocaleString("id-ID", { maximumFractionDigits: 2 })
    : "tidak tersedia";
  const first = (value, fallback = "tidak tersedia") => value == null || value === "" ? fallback : String(value);
  const lower = (value) => String(value || "").toLowerCase();

  function context(data) {
    const backtest = data?.backtest || {};
    const regime = backtest.regime || {};
    const quality = data?.quality || {};
    const funnel = data?.funnel || {};
    const model = data?.modelState || {};
    return {
      regime: regime.pass ? "RISK ON" : "RISK OFF",
      regimeValues: regime.values || {},
      killSwitch: backtest.kill_switch?.active ? "ACTIVE" : "OK",
      signals: Number(data?.topT1?.length || 0) + Number(data?.topSwing?.length || 0),
      funnel: funnel.combined || {},
      quality: quality.status || (quality.pass === false ? "blocked" : "unknown"),
      dataDate: quality.stats?.max_data_date || quality.max_data_date,
      generatedAt: quality.generated_at || data?.monitoring?.generated_at,
      modelStatus: first(data?.promo?.status || data?.promo?.promotion_state || data?.promo?.state, "SHADOW/BLOCKED"),
      t1: model.modes?.t1 || {},
      swing: model.modes?.swing || {},
    };
  }

  function sourceLine(c) {
    return `Sumber dashboard: data ${first(c.dataDate)}; pipeline ${first(c.generatedAt)}.`;
  }

  function answer(question, data) {
    const q = lower(question).trim();
    const c = context(data);
    if (!q) return "Tanyakan tentang signal, regime, kill switch, model, performa, freshness, atau cara membaca dashboard.";
    if (/(risk|regime|market regime|risk off|risk on)/.test(q)) {
      const v = c.regimeValues;
      return `Regime saat ini ${c.regime}. Dashboard menilai breadth MA50 ${number(v.breadth_ma50_pct)}%, breadth MA20 ${number(v.breadth_ma20_pct)}%, average return 20 hari ${number(v.avg_ret20_pct)}%, dan median ATR ${number(v.median_atr_pct)}%. Regime adalah filter kondisi pasar, bukan rekomendasi beli/jual. ${sourceLine(c)}`;
    }
    if (/(kill|switch|pengaman|safety)/.test(q)) return `Kill switch saat ini ${c.killSwitch}. Jika ACTIVE, sistem menahan signal dari tahap eksekusi. Status ini memiliki prioritas lebih tinggi daripada score model. Tidak ada broker order yang diaktifkan. ${sourceLine(c)}`;
    if (/(signal|sinyal|funnel|candidate|kandidat)/.test(q)) return `Dashboard menampilkan ${number(c.signals)} signal yang lolos hingga snapshot saat ini. Signal funnel menunjukkan penyaringan kandidat dari ranking, score, kombinasi mode, sampai execution plan. Kandidat yang hilang di tahap akhir biasanya ditolak oleh threshold, regime, risk gate, atau kill switch. ${sourceLine(c)}`;
    if (/(fresh|terbaru|tanggal|data|pipeline|update)/.test(q)) return `Tanggal data pasar terakhir adalah ${first(c.dataDate)} dan status kualitas data ${c.quality}. Waktu pipeline tercatat ${first(c.generatedAt)}. Freshness dan kualitas isi adalah dua pemeriksaan berbeda; data yang lama atau kualitasnya blocked tidak boleh dipakai untuk keputusan trading. ${sourceLine(c)}`;
    if (/(model|t1|swing|mlflow|shadow|blocked|drift)/.test(q)) return `Model berada pada status ${c.modelStatus}. T1 memiliki ${number(c.t1.rows || c.t1.training_rows)} baris pada artifact dan Swing memiliki ${number(c.swing.rows || c.swing.training_rows)} baris. Model V2 masih bersifat shadow dan belum mengaktifkan broker; hasil model harus dibaca bersama calibration, holdout, risk gate, dan data freshness. ${sourceLine(c)}`;
    if (/(performa|performance|win rate|profit factor|expectancy|drawdown|backtest)/.test(q)) {
      const metrics = data?.backtest?.metrics || {};
      const t1 = metrics.t1 || {}, swing = metrics.swing || {};
      return `Performance dibaca per mode, bukan dari satu angka gabungan. T1: win rate ${number(t1.WinRate)}%, profit factor ${number(t1.ProfitFactor)}, expectancy ${number(t1.Expectancy)}, max drawdown ${number(t1.MaxDD)}%. Swing: win rate ${number(swing.WinRate)}%, profit factor ${number(swing.ProfitFactor)}, expectancy ${number(swing.Expectancy)}, max drawdown ${number(swing.MaxDD)}%. Ini adalah bukti riset/backtest, bukan jaminan profit. ${sourceLine(c)}`;
    }
    if (/(cara baca|overview|dashboard|arti|jelaskan|help|bantuan)/.test(q)) return `Mulai dari Overview: baca freshness data, regime, kill switch, signal funnel, dan gate status. Lanjutkan ke Signals untuk kandidat, Performance untuk hasil historis, Risk & Regime untuk kontrol risiko, Model v2 untuk status model, dan Operations/Observability untuk kualitas serta pipeline. ${sourceLine(c)}`;
    return `Saya dapat menjelaskan regime, signal funnel, kill switch, freshness data, performa, Model V2, risk gate, dan Operations. Saya tidak memberikan jaminan profit atau instruksi trading. ${sourceLine(c)}`;
  }

  function mount(options = {}) {
    const toggle = document.getElementById("assistantToggle"), panel = document.getElementById("assistantPanel"), form = document.getElementById("assistantForm"), input = document.getElementById("assistantInput"), messages = document.getElementById("assistantMessages");
    if (!toggle || !panel || !form || !input || !messages) return;
    const addMessage = (text, role) => { const item = document.createElement("div"); item.className = `assistant-message ${role}`; item.textContent = text; messages.appendChild(item); messages.scrollTop = messages.scrollHeight; };
    const ask = (question) => { const value = String(question || "").trim(); if (!value) return; addMessage(value, "user"); addMessage(answer(value, options.getData?.() || {}), "assistant"); };
    toggle.addEventListener("click", () => { const open = panel.hidden; panel.hidden = !open; toggle.setAttribute("aria-expanded", String(open)); if (open) input.focus(); });
    form.addEventListener("submit", (event) => { event.preventDefault(); ask(input.value); input.value = ""; });
    panel.querySelectorAll("[data-assistant-question]").forEach((button) => button.addEventListener("click", () => ask(button.dataset.assistantQuestion)));
    addMessage("Saya bisa menjelaskan angka dan status yang sedang tampil di dashboard. Tanyakan apa saja tentang regime, signal, model, risiko, atau freshness data.", "assistant");
  }

  return { answer, context, mount };
});
