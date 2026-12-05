import { useEffect, useState } from "react";
import "./Verification.css";

const API = import.meta.env.VITE_API_URL;
const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;

const pick = (d, cles) => {
  for (const k of cles) if (d && d[k]) return d[k];
  return "";
};

export function Medaille() {
  return (
    <svg viewBox="0 0 120 150" role="img" aria-label="Sceau de certification">
      <polygon points="38,92 58,100 52,146 42,136 28,142" fill="currentColor" opacity="0.75" />
      <polygon points="82,92 62,100 68,146 78,136 92,142" fill="currentColor" opacity="0.9" />
      <circle cx="60" cy="60" r="56" fill="currentColor" />
      <circle cx="60" cy="60" r="47" fill="none" stroke="#fff" strokeWidth="2.5" />
      <path d="M38 62 L54 78 L83 44" fill="none" stroke="#fff" strokeWidth="9" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Coche() {
  return (
    <svg viewBox="0 0 120 120" role="img" aria-label="Inscription confirmée">
      <circle cx="60" cy="60" r="52" fill="#166534" />
      <path d="M38 62 L54 78 L83 44" fill="none" stroke="#fff" strokeWidth="9" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Croix() {
  return (
    <svg viewBox="0 0 120 120" role="img" aria-label="Non valide">
      <circle cx="60" cy="60" r="52" fill="#b91c1c" />
      <path d="M40 40 L80 80 M80 40 L40 80" stroke="#fff" strokeWidth="9" strokeLinecap="round" />
    </svg>
  );
}

export default function Verification({ code }) {
  const [data, setData] = useState(null);
  const [etat, setEtat] = useState("chargement");

  useEffect(() => {
    const trouve = code || (window.location.pathname.match(UUID) || [])[0];
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (!trouve) { setEtat("invalide"); return; }
    fetch(`${API}/api/payments/certificates/${trouve}/verify/`)
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((d) => { setData(d); setEtat(d.valid === false ? "invalide" : "valide"); })
      .catch(() => setEtat("invalide"));
  }, [code]);

  if (etat === "chargement") return <div className="verif"><p className="verif-sous">Vérification…</p></div>;

  const ok = etat === "valide";
  const date = pick(data, ["date", "generated_at", "issued_at", "delivree_le"]);
  const dateTxt = date
    ? new Date(date).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" })
    : "";

  return (
    <div className="verif">
      <div className={`verif-cadre ${ok ? "" : "invalide"}`}>
        <span className="coin hg" /><span className="coin hd" />
        <span className="coin bg" /><span className="coin bd" />
        <h2 className="verif-titre">{ok ? <>Certificat<br />d’authenticité</> : <>Attestation<br />non valide</>}</h2>
        <p className="verif-sous">
          {ok ? "Cette attestation a bien été délivrée." : "Aucune attestation ne correspond à ce code."}
        </p>
        {ok && (
          <>
            <div className="verif-champ"><span>Délivrée à :</span>
              <p>{pick(data, ["name", "nom", "holder", "participant", "full_name"])}</p></div>
            <div className="verif-champ"><span>Événement :</span>
              <p>{pick(data, ["event", "evenement", "event_title", "event_name"])}</p></div>
            <div className="verif-champ"><span>Date de délivrance :</span><p>{dateTxt}</p></div>
          </>
        )}
        <div className="verif-sceau">
          <p className="verif-pied">Vérification effectuée<br />par le serveur</p>
          {ok ? <Medaille /> : <Croix />}
        </div>
      </div>
    </div>
  );
}