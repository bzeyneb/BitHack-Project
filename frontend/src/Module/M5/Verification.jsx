import { useEffect, useState } from "react";
import "./Verification.css";

const API = import.meta.env.VITE_API_BASE_URL || '/api'
const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;

const pick = (d, cles) => {
  for (const k of cles) if (d && d[k]) return d[k];
  return "";
};

export function Medaille() {
  const feuille = (cote, a) => {
    const r = (a * Math.PI) / 180;
    const x = 60 + cote * 33 * Math.sin(r);
    const y = 62 + 33 * Math.cos(r);
    const rot = cote * (90 - a + 20);
    return (
      <ellipse key={`${cote}${a}`} cx="0" cy="0" rx="3.2" ry="8" fill="#b8860b"
        transform={`translate(${x} ${y}) rotate(${rot})`} />
    );
  };
  const angles = [15, 35, 55, 75, 95, 115, 135];
  return (
    <svg viewBox="0 0 120 150" role="img" aria-label="Sceau de certification">
      <defs>
        <radialGradient id="or" cx="35%" cy="30%" r="80%">
          <stop offset="0" stopColor="#fff2b0" />
          <stop offset="0.5" stopColor="#e8bd45" />
          <stop offset="1" stopColor="#b8860b" />
        </radialGradient>
      </defs>
      <polygon points="38,92 58,100 52,146 42,136 28,142" fill="#c0262d" />
      <polygon points="82,92 62,100 68,146 78,136 92,142" fill="#a71d24" />
      <circle cx="60" cy="60" r="56" fill="url(#or)" />
      <circle cx="60" cy="60" r="56" fill="none" stroke="#b8860b" strokeWidth="3" strokeDasharray="1.6 1.6" />
      <circle cx="60" cy="60" r="48" fill="url(#or)" stroke="#d9a62e" strokeWidth="1.5" />
      {angles.map((a) => feuille(1, a))}
      {angles.map((a) => feuille(-1, a))}
    </svg>
  );
}

export function Croix() {
  return (
    <svg viewBox="0 0 120 120" role="img" aria-label="Attestation non valide">
      <circle cx="60" cy="60" r="52" fill="#b91c1c" />
      <path d="M40 40 L80 80 M80 40 L40 80" stroke="#fff" strokeWidth="9" strokeLinecap="round" />
    </svg>
  );
}

export default function Verification({ code }) {
  const trouve =
    code || (window.location.pathname.match(UUID) || [])[0];

  const [resultat, setResultat] = useState(null);

  useEffect(() => {
    if (!trouve) return;

    const controller = new AbortController();

    fetch(`${API}/payments/certificates/${trouve}/verify/`, {
      signal: controller.signal,
    })
      .then((r) => {
        if (!r.ok) throw new Error("Verification impossible");
        return r.json();
      })
      .then((d) => {
        setResultat({
          code: trouve,
          data: d,
          etat: d.valid === true ? "valide" : "invalide",
        });
      })
      .catch((error) => {
        if (error.name !== "AbortError") {
          setResultat({
            code: trouve,
            data: null,
            etat: "invalide",
          });
        }
      });

    return () => controller.abort();
  }, [trouve]);

  const data =
    resultat?.code === trouve ? resultat?.data : null;

  const etat = !trouve
    ? "invalide"
    : resultat?.code === trouve
      ? resultat.etat
      : "chargement";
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
            {data?.kind_label && (
              <div className="verif-champ"><span>Attestation de :</span><p>{data.kind_label}</p></div>
            )}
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