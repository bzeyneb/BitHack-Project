import { useEffect, useState } from "react";
import { getMyOrganizing, scanBadge } from "./extrasApi";

const box = { border: "1px solid #d0d7de", borderRadius: 8, padding: 12, margin: "12px 0" };

/** Espace des membres du comité d'organisation : chaque rôle ne voit que son périmètre (RG-17). */
export default function OrganizingSpace() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const load = () => getMyOrganizing().then(setItems).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  if (error) return <p style={{ color: "#b42318" }}>{error}</p>;
  if (!items) return <p>Chargement…</p>;
  if (items.length === 0) return <p>Vous ne faites partie d'aucun comité d'organisation.</p>;

  return (
    <div>
      <h2>Mes manifestations (organisation)</h2>
      {items.map((it) => (
        <div key={it.event_id} style={box}>
          <h3>{it.title}</h3>
          <p>Rôle : <strong>{it.role_label}</strong></p>

          {it.info && <p>{it.info.description}<br />Lieu : {it.info.location || "—"}</p>}

          {it.budget && (
            <div>
              <strong>Budget : {it.budget.estimated_budget} DA</strong>
              <ul>{it.budget.items.map((b) => <li key={b.label}>{b.label} : {b.amount} DA</li>)}</ul>
            </div>
          )}

          {it.logistics && <p>Salle : {it.logistics.room || it.logistics.location || "—"}
            {it.logistics.capacity ? ` (${it.logistics.capacity} places)` : ""}</p>}

          {it.registrations && <p>Inscrits : {it.registrations.total} (payés : {it.registrations.paid})</p>}

          {it.team && (
            <ul>{it.team.map((m) => <li key={m.id}>{m.full_name} — {m.role_label}</li>)}</ul>
          )}

          {it.checkin && <Scanner eventId={it.event_id} enabled={it.checkin.can_scan}
            scanned={it.checkin.scanned} onScan={load} />}
        </div>
      ))}
    </div>
  );
}

function Scanner({ eventId, enabled, scanned, onScan }) {
  const [ref, setRef] = useState("");
  const [res, setRes] = useState(null);

  const submit = async (e) => {
    e.preventDefault();
    try {
      const r = await scanBadge(eventId, ref);
      setRes({ ok: true, text: `✔ ${r.name} (${r.category})` });
      setRef(""); onScan?.();
    } catch (x) {
      setRes({ ok: false, text: x.message });
    }
  };

  return (
    <div>
      <strong>Scan des badges ({scanned} pointés)</strong>
      {!enabled && <p>Scan disponible une fois la manifestation publiée.</p>}
      <form onSubmit={submit} style={{ display: "flex", gap: 8, margin: "6px 0" }}>
        <input autoFocus placeholder="Référence du badge (QR / saisie)" value={ref}
          onChange={(e) => setRef(e.target.value)} disabled={!enabled} required style={{ flex: 1 }} />
        <button type="submit" disabled={!enabled}>Valider</button>
      </form>
      {res && <div style={{ color: res.ok ? "#067647" : "#b42318" }}>{res.text}</div>}
    </div>
  );
}
