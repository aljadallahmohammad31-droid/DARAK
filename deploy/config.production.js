/* إعدادات الإنتاج: انسخ هذا الملف فوق site/config.js عند النشر الداخلي */
window.OGA_CONFIG = {
  portalUrl: "",                                   // فارغ = يُولَّد رمز QR من عنوان الخادم المستضاف (HTTPS)
  auth: { mode: "sso", meUrl: "/api/me" },
  ai: { mode: "backend", endpoint: "/api/ai/ask", timeoutMs: 20000 },
  actions: { store: "api", endpoint: "/api/actions" },
  thresholds: { portTimeRatioUrgent: 2.0, portTimeRatioFollow: 1.5, gt24Urgent: 0.30, gt24Follow: 0.10, naUrgent: 0.50, naFollow: 0.20,
    burdenUrgent: 2.0, burdenFollow: 1.5, meanMedRatio: 4, inspShare: 0.6, minN: 30,
    matrix: { timeShare: 0.10, burdenStrategic: 1.2, burdenOperational: 1.5, gt24Operational: 0.30, minN: 30 } },
  refreshMinutes: 10,
  logos: { moph: "", mm: "", qgoss: "", mecc: "", moi: "", cra: "", moc: "", customs: "" }
};
