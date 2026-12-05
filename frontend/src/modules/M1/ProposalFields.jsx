import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";

const labels = ["Transport", "Hébergement", "Restauration", "Logistique", "Communication", "Autre"];
const box = { display: "block", width: "100%", boxSizing: "border-box", padding: "12px", borderRadius: 10, border: "1px solid #cfd8e6", marginBottom: 12, font: "inherit" };

function useOptions(start, end) {
  const [options, setOptions] = useState({ entities: [], formats: [], calendar_warnings: [] });

  useEffect(() => {
    let active = true;
    const query = new URLSearchParams({ start: start || "", end: end || "" });
    fetch(`/api/m1/proposal-options/?${query}`, { credentials: "include" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => active && data && setOptions(data))
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [start, end]);

  return options;
}

export function FormatAndEntity({ form, setForm }) {
  const options = useOptions();

  return (
    <>
      <label>Format *</label>
      <select style={box} value={form.format || "ONSITE"} onChange={(e) => setForm({ ...form, format: e.target.value })}>
        {options.formats.map((f) => <option key={f.code} value={f.code}>{f.label}</option>)}
      </select>
      <label>Entité organisatrice</label>
      <select style={box} value={form.entity || ""} onChange={(e) => setForm({ ...form, entity: e.target.value })}>
        {options.entities.map((e, i) => <option key={e.id} value={i === 0 && !form.entity ? "" : e.id}>{e.name} ({e.type})</option>)}
      </select>
    </>
  );
}

export function CalendarWarnings({ form }) {
  const { calendar_warnings: warnings } = useOptions(form.startDate, form.endDate);

  return warnings.map((text) => (
    <p key={text} role="alert" style={{ background: "#fff4d6", border: "1px solid #f0c75e", borderRadius: 10, padding: 12, color: "#6b4e00" }}>⚠ {text}</p>
  ));
}

export function BudgetLines({ form, setForm }) {
  const lines = form.budgetLines || [];

  function update(next) {
    const total = next.reduce((sum, line) => sum + (Number(line.amount) || 0), 0);
    setForm({ ...form, budgetLines: next, budget: next.length ? total : form.budget });
  }

  return (
    <div style={{ margin: "12px 0" }}>
      <label>Budget prévisionnel par poste (DA)</label>
      {lines.map((line, i) => (
        <div key={i} className="m1-budget-line">
          <select style={{ ...box, flex: "1 1 160px", width: "auto", marginBottom: 0 }} value={line.label} onChange={(e) => update(lines.map((l, j) => (j === i ? { ...l, label: e.target.value } : l)))}>
            {labels.map((label) => <option key={label}>{label}</option>)}
          </select>
          <input style={{ ...box, flex: "1 1 120px", width: "auto", marginBottom: 0 }} aria-label="Montant en DA" type="number" min="0" value={line.amount} onChange={(e) => update(lines.map((l, j) => (j === i ? { ...l, amount: e.target.value } : l)))} />
          <button type="button" className="m1-budget-remove" onClick={() => update(lines.filter((_, j) => j !== i))}>
            <Trash2 size={17} aria-hidden="true" /> Retirer
          </button>
        </div>
      ))}
      <button type="button" className="m1-budget-add" onClick={() => update([...lines, { label: labels[lines.length % labels.length], amount: 0 }])}>
        <Plus size={18} aria-hidden="true" /> Ajouter un poste
      </button>
      {lines.length > 0 && (
        <p className="m1-budget-total">
          <span>Total des postes</span>
          <strong>{Number(form.budget).toLocaleString("fr-FR")} DA</strong>
        </p>
      )}
    </div>
  );
}

export function RoomSelect({ form, setForm }) {
  const [rooms, setRooms] = useState([]);

  useEffect(() => {
    let active = true;
    const query = new URLSearchParams({ entity: form.entity || "" });
    if (form.startDate && form.endDate) {
      query.set("start", `${form.startDate}T00:00:00+01:00`);
      query.set("end", `${form.endDate}T23:59:59+01:00`);
    }
    fetch(`/api/m1/rooms/?${query}`, { credentials: "include" })
      .then((r) => (r.ok ? r.json() : []))
      .then((data) => active && setRooms(data))
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [form.entity, form.startDate, form.endDate]);

  return (
    <>
      <label>Salle (entité ou R13)</label>
      <select
        style={box}
        value={form.room || ""}
        onChange={(e) => {
          const room = rooms.find((r) => String(r.id) === e.target.value);
          setForm({ ...form, room: e.target.value, location: room ? room.name : form.location });
        }}
      >
        <option value="">Autre lieu (saisi ci-dessous)</option>
        {rooms.map((r) => (
          <option key={r.id} value={r.id} disabled={!r.available}>
            {r.name} · {r.capacity} places · {r.source_label}{r.available ? "" : " (occupée)"}
          </option>
        ))}
      </select>
    </>
  );
}
