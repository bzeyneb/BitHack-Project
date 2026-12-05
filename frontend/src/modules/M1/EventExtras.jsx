import { useCallback, useEffect, useState } from "react";
import {
  getRawEvent, getEntityRooms, getR13Rooms, setEventRoom,
  getOrganizing, addOrganizing, updateOrganizing, removeOrganizing,
  duplicateEvent, cancelEvent, postponeEvent,
} from "./extrasApi";

const box = { border: "1px solid #d0d7de", borderRadius: 8, padding: 12, marginTop: 12 };
const row = { display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", margin: "6px 0" };
const err = { color: "#b42318", margin: "6px 0" };
const ok = { color: "#067647", margin: "6px 0" };
const tabBtn = (a) => ({
  padding: "6px 12px", borderRadius: 6, cursor: "pointer",
  border: "1px solid #d0d7de", background: a ? "#1d4ed8" : "#fff", color: a ? "#fff" : "#111",
});

const toIso = (v) => (v ? new Date(v).toISOString() : "");

/** À afficher dans le détail d'une manifestation : <EventExtras eventId={event.id} /> */
export default function EventExtras({ eventId, onChanged }) {
  const [raw, setRaw] = useState(null);
  const [tab, setTab] = useState("room");
  const [msg, setMsg] = useState({ type: "", text: "" });

  const reload = useCallback(async () => {
    try { setRaw(await getRawEvent(eventId)); } catch (e) { setMsg({ type: "err", text: e.message }); }
  }, [eventId]);
  useEffect(() => { reload(); }, [reload]);

  const done = (text) => { setMsg({ type: "ok", text }); reload(); onChanged?.(); };
  const fail = (e) => setMsg({ type: "err", text: e.message });

  if (!raw) return <div style={box}>Chargement…</div>;

  return (
    <div style={box}>
      <div style={row}>
        <button type="button" style={tabBtn(tab === "room")} onClick={() => setTab("room")}>Lieu / salle</button>
        <button type="button" style={tabBtn(tab === "org")} onClick={() => setTab("org")}>Comité d'organisation</button>
        <button type="button" style={tabBtn(tab === "life")} onClick={() => setTab("life")}>Édition / report / annulation</button>
      </div>

      {raw.overlap_warnings?.length > 0 && (
        <div style={err}>
          {raw.overlap_warnings.map((w) => <div key={w.id}>⚠ {w.message}</div>)}
        </div>
      )}
      {msg.text && <div style={msg.type === "err" ? err : ok}>{msg.text}</div>}

      {tab === "room" && <RoomTab raw={raw} done={done} fail={fail} />}
      {tab === "org" && <OrgTab raw={raw} fail={fail} />}
      {tab === "life" && <LifeTab raw={raw} done={done} fail={fail} />}
    </div>
  );
}

// ---------- EV-08 ----------
function RoomTab({ raw, done, fail }) {
  const [entity, setEntity] = useState([]);
  const [r13, setR13] = useState([]);
  const draft = raw.status === "DRAFT";
  const hasDates = raw.start_date && raw.end_date;

  useEffect(() => {
    if (!hasDates) return;
    getEntityRooms(raw.start_date, raw.end_date, raw.id).then(setEntity).catch(fail);
    getR13Rooms(raw.start_date, raw.end_date, raw.id).then(setR13).catch(fail);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [raw.id, raw.start_date, raw.end_date]);

  const pick = async (id) => {
    try { await setEventRoom(raw.id, id); done(id ? "Salle réservée." : "Salle retirée."); }
    catch (e) { fail(e); }
  };

  const list = (title, rooms) => (
    <div>
      <strong>{title}</strong>
      {rooms.length === 0 && <div>Aucune salle.</div>}
      {rooms.map((r) => (
        <div key={r.id} style={row}>
          <span>{r.name} ({r.capacity} places)</span>
          {r.available ? <span style={ok}>Libre</span> : <span style={err}>Occupée</span>}
          <button type="button" disabled={!draft || !r.available || raw.room === r.id}
            onClick={() => pick(r.id)}>
            {raw.room === r.id ? "Choisie" : "Choisir"}
          </button>
        </div>
      ))}
    </div>
  );

  return (
    <div>
      <p>Lieu actuel : <strong>{raw.location || "—"}</strong></p>
      {!draft && <p>La salle n'est modifiable que sur un brouillon.</p>}
      {!hasDates ? <p>Renseignez d'abord les dates de la manifestation.</p> : (
        <>
          {list("Salles de l'entité", entity)}
          {list("Salles via R13 (API simulée)", r13)}
          {raw.room && draft && <button type="button" onClick={() => pick(null)}>Retirer la salle</button>}
        </>
      )}
    </div>
  );
}

// ---------- EV-06 ----------
function OrgTab({ raw, fail }) {
  const [data, setData] = useState({ roles: [], members: [] });
  const [ident, setIdent] = useState("");
  const [role, setRole] = useState("VOLUNTEER");

  const load = useCallback(() => getOrganizing(raw.id).then(setData).catch(fail), [raw.id]); // eslint-disable-line
  useEffect(() => { load(); }, [load]);

  const add = async (e) => {
    e.preventDefault();
    try {
      await addOrganizing(raw.id, { email: ident, role });
      setIdent(""); load();
    } catch (x) { fail(x); }
  };

  return (
    <div>
      <form onSubmit={add} style={row}>
        <input placeholder="Email ou nom d'utilisateur" value={ident}
          onChange={(e) => setIdent(e.target.value)} required />
        <select value={role} onChange={(e) => setRole(e.target.value)}>
          {data.roles.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
        </select>
        <button type="submit">Ajouter</button>
      </form>
      {data.members.length === 0 && <p>Aucun membre.</p>}
      {data.members.map((m) => (
        <div key={m.id} style={row}>
          <span>{m.full_name} ({m.email || m.username})</span>
          <select value={m.role}
            onChange={(e) => updateOrganizing(raw.id, m.id, e.target.value).then(load).catch(fail)}>
            {data.roles.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
          </select>
          <small>accès : {m.scopes.join(", ")}</small>
          <button type="button" onClick={() => removeOrganizing(raw.id, m.id).then(load).catch(fail)}>
            Retirer
          </button>
        </div>
      ))}
    </div>
  );
}

// ---------- EV-09 / EV-10 ----------
function LifeTab({ raw, done, fail }) {
  const [dup, setDup] = useState({ title: "", start: "", end: "" });
  const [post, setPost] = useState({ start: "", end: "", reason: "" });
  const [reason, setReason] = useState("");

  const doDup = async () => {
    try {
      const body = { title: dup.title || undefined };
      if (dup.start || dup.end) { body.start_date = toIso(dup.start); body.end_date = toIso(dup.end); }
      const r = await duplicateEvent(raw.id, body);
      done(`Nouvelle édition créée en brouillon (n°${r.id}). Elle repassera par le circuit de validation.`);
    } catch (e) { fail(e); }
  };
  const doPost = async () => {
    try {
      const r = await postponeEvent(raw.id, {
        start_date: toIso(post.start), end_date: toIso(post.end), reason: post.reason,
      });
      done(`Événement reporté. ${r.notified} personne(s) notifiée(s).`);
    } catch (e) { fail(e); }
  };
  const doCancel = async () => {
    if (!window.confirm("Annuler définitivement cette manifestation ?")) return;
    try {
      const r = await cancelEvent(raw.id, reason);
      done(`Événement annulé. ${r.notified} personne(s) notifiée(s).`);
    } catch (e) { fail(e); }
  };

  const published = raw.status === "PUBLISHED";
  const cancellable = ["PUBLISHED", "PENDING_N1", "PENDING_N4", "PENDING_N2", "PENDING_N3"].includes(raw.status);

  return (
    <div>
      <h4>Nouvelle édition (EV-09)</h4>
      <div style={row}>
        <input placeholder="Titre (facultatif)" value={dup.title}
          onChange={(e) => setDup({ ...dup, title: e.target.value })} />
        <input type="datetime-local" value={dup.start} onChange={(e) => setDup({ ...dup, start: e.target.value })} />
        <input type="datetime-local" value={dup.end} onChange={(e) => setDup({ ...dup, end: e.target.value })} />
        <button type="button" onClick={doDup}>Dupliquer</button>
      </div>

      <h4>Reporter (EV-10)</h4>
      {!published ? <p>Seule une manifestation publiée peut être reportée.</p> : (
        <div style={row}>
          <input type="datetime-local" value={post.start} onChange={(e) => setPost({ ...post, start: e.target.value })} />
          <input type="datetime-local" value={post.end} onChange={(e) => setPost({ ...post, end: e.target.value })} />
          <input placeholder="Motif" value={post.reason} onChange={(e) => setPost({ ...post, reason: e.target.value })} />
          <button type="button" onClick={doPost}>Reporter et notifier</button>
        </div>
      )}

      <h4>Annuler (EV-10)</h4>
      {raw.status === "CANCELLED" ? <p>Annulée : {raw.cancellation_reason}</p>
        : !cancellable ? <p>Annulation impossible dans cet état.</p> : (
          <div style={row}>
            <input placeholder="Motif (obligatoire)" value={reason} onChange={(e) => setReason(e.target.value)} />
            <button type="button" onClick={doCancel} disabled={!reason.trim()}>Annuler et notifier</button>
          </div>
        )}
    </div>
  );
}
