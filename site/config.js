/* إعدادات التشغيل المحلي. لا تضع مفاتيح API في هذا الملف أو في ملفات الواجهة. */
window.OGA_CONFIG = {
  portalUrl: "",
  auth: { mode: "dev", meUrl: "/api/me" },
  ai: { mode: "backend", endpoint: "/api/ai/ask", timeoutMs: 45000 },
  actions: { store: "api", endpoint: "/api/actions" },
  thresholds: {
    portTimeRatioUrgent: 2.0, portTimeRatioFollow: 1.5,
    gt24Urgent: 0.30, gt24Follow: 0.10,
    naUrgent: 0.50, naFollow: 0.20,
    burdenUrgent: 2.0, burdenFollow: 1.5,
    meanMedRatio: 4, inspShare: 0.6, minN: 30,
    matrix: { timeShare: 0.10, burdenStrategic: 1.2, burdenOperational: 1.5, gt24Operational: 0.30, minN: 30 }
  },
  refreshMinutes: 10,
  logos: { moph: "", mm: "", qgoss: "", mecc: "", moi: "", cra: "", moc: "", customs: "" }
};
