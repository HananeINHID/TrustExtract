import { useEffect, useId, useRef } from "react";
import { usePipeline } from "../contexts/PipelineContext";
import { useI18n } from "../i18n";
import { Button } from "./ui/Button";

const copy = {
  en: {
    title: "Local AI Companion", token: "Local pairing token", connect: "Connect", disconnect: "Disconnect",
    retry: "Retry connection", real: "Switch to Real Mode to connect the companion.",
    setup: "From the repository root, run scripts/setup_local_ai and scripts/start_local_ai (.ps1 on Windows, .sh on Linux). Open the ignored local-ai/.env in a local editor and copy the LOCAL_API_TOKEN value. Keep it private.",
    disconnected: "Disconnected", checking: "Checking companion…", unavailable: "Companion unavailable",
    "not-ready": "Companion running. Model not ready. Check that its files are installed and loading has completed.",
    "pairing-not-configured": "Companion running. Server pairing is not configured. Run setup and restart the companion.",
    ready: "Companion running. Model and server pairing configuration ready.",
    "connection-error": "Could not confirm model readiness.",
    troubleshoot: "Start the companion, allow loopback access if your browser asks, and check the allowed origin, network and browser compatibility.",
    required: "Pairing token required.", entered: "Token entered. Authentication will be checked with your first PDF upload.",
    authenticated: "Authenticated by a successful PDF upload.", invalid: "Token rejected. Re-enter the current token.",
    format: "Enter the complete private token from the companion setup.",
  },
  fr: {
    title: "Compagnon IA locale", token: "Jeton d’association local", connect: "Connecter", disconnect: "Déconnecter",
    retry: "Réessayer la connexion", real: "Passez en mode réel pour connecter le compagnon.",
    setup: "Depuis la racine, lancez scripts/setup_local_ai et scripts/start_local_ai (.ps1 sous Windows, .sh sous Linux). Ouvrez le fichier ignoré local-ai/.env dans un éditeur local et copiez la valeur de LOCAL_API_TOKEN. Gardez-la privée.",
    disconnected: "Déconnecté", checking: "Vérification du compagnon…", unavailable: "Compagnon indisponible",
    "not-ready": "Compagnon actif. Modèle indisponible. Vérifiez les fichiers et attendez la fin du chargement.",
    "pairing-not-configured": "Compagnon actif. Association non configurée. Lancez l’installation et redémarrez le compagnon.",
    ready: "Compagnon actif. Modèle et configuration serveur prêts.",
    "connection-error": "Impossible de confirmer que le modèle est prêt.",
    troubleshoot: "Démarrez le compagnon, autorisez l’accès local si le navigateur le demande et vérifiez l’origine autorisée, le réseau et la compatibilité du navigateur.",
    required: "Jeton requis.", entered: "Jeton saisi. Le premier envoi de PDF vérifiera l’association.",
    authenticated: "Association confirmée par un envoi de PDF réussi.", invalid: "Jeton rejeté. Saisissez le jeton actuel.",
    format: "Saisissez le jeton privé complet généré lors de l’installation.",
  },
};

export function LocalCompanionPanel({ autoCheck = false }: { autoCheck?: boolean }) {
  const { state, companion, setMode } = usePipeline();
  const { locale } = useI18n();
  const text = copy[locale];
  const inputId = useId();
  const input = useRef<HTMLInputElement>(null);
  const { check, readiness, pairing } = companion;
  const active = state.mode === "real";
  const hasToken = pairing === "entered" || pairing === "authenticated";
  const busy = state.stage === "importing" || state.stage === "extracting_text";
  useEffect(() => {
    if (active && autoCheck) return check();
  }, [active, autoCheck, check]);

  return (
    <section className="mb-6 rounded-sm border border-[#E2DDD4] bg-[#FFFEF8] p-5" aria-label={text.title}>
      <h2 className="mb-2 font-mono text-xs uppercase tracking-widest text-[#842D42]">{text.title}</h2>
      {!active ? (
        <Button type="button" variant="secondary" size="sm" onClick={() => setMode("real")}>{text.real}</Button>
      ) : (
        <>
          <div role="status" className="mb-3 space-y-1 text-sm text-[#20201E]">
            <p className="font-medium">{text[readiness]}</p>
            <p>{text[pairing]}</p>
            {(readiness === "unavailable" || readiness === "connection-error") && (
              <p className="text-xs text-[#66645F]">{text.troubleshoot}</p>
            )}
          </div>
          {!hasToken && (
            <form autoComplete="off" onSubmit={event => {
              event.preventDefault();
              if (!input.current) return;
              companion.connect(input.current.value);
              input.current.value = "";
            }}>
              <label htmlFor={inputId} className="block pb-1 text-sm text-[#20201E]">{text.token}</label>
              <div className="mb-3 flex flex-wrap gap-2">
                <input id={inputId} ref={input} type="password" required autoComplete="off" spellCheck={false}
                  className="min-w-0 grow rounded-sm border border-[#D8CDBD] bg-[#F4F0E6] px-3 py-2 text-sm" />
                <Button type="submit" size="sm" disabled={busy}>{text.connect}</Button>
              </div>
            </form>
          )}
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="secondary" size="sm" disabled={readiness === "checking" || busy}
              onClick={() => check()}>{text.retry}</Button>
            {(hasToken || readiness === "checking") && (
              <Button type="button" variant="ghost" size="sm" onClick={() => {
                if (input.current) input.current.value = "";
                companion.disconnect();
              }}>{text.disconnect}</Button>
            )}
          </div>
        </>
      )}
      <details className="mt-3 text-xs text-[#66645F]">
        <summary className="cursor-pointer font-medium">{locale === "fr" ? "Installation" : "Setup and pairing token"}</summary>
        <p className="mt-1">{text.setup}</p>
      </details>
    </section>
  );
}
