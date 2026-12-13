// Standard-Konfiguration „Kern v5 · Gemma-4 E4B“, wie sie im Triage-Lab hinterlegt ist.
// Das Modell selbst wählt das lokale Backend (Umgebungsvariable LLM_MODEL); der Name hier ist nur die Bezeichnung.
export const STANDARD = {
  model: "google/gemma-4-E4B-it",
  harness: "kern",
  input_mode: "text",
  params: {
    politik: "wert", rot_kurz: false, sammel_k: 3, zahl_fix: true, max_runden: 6, max_tokens: 600, polaritaet: false,
    puls_streng: true, temperature: 0, verifiziere: true, fragekontext: true, verify_alarm: true, verify_sammel: false,
    geh_konsistenz: true,
  } as Record<string, unknown>,
};
