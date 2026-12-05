
import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";

const labels = [
  "Transport",
  "Hébergement",
  "Restauration",
  "Logistique",
  "Communication",
  "Autre",
];

const box = {
  display: "block",
  width: "100%",
  boxSizing: "border-box",
  padding: "12px",
  borderRadius: 10,
  border: "1px solid #cfd8e6",
  marginBottom: 12,
  font: "inherit",
};


// SMART VALIDATION RG-03 / RG-14
export function useProposalOptions(start, end, type) {
  const [options, setOptions] = useState({
    entities: [],
    formats: [],
    calendar_warnings: [],
    deadline: null,
  });

  const [error, setError] = useState("");

  // Identifie exactement les paramètres de la dernière vérification.
  const requestKey = JSON.stringify({
    start: start || "",
    end: end || "",
    type: type || "",
  });

  const [resolvedKey, setResolvedKey] = useState("");

  const loading =
    Boolean(start && end && type) &&
    resolvedKey !== requestKey;

  useEffect(() => {
    let active = true;
    const controller = new AbortController();

    async function loadOptions() {
      // Pas de validation RG-14 sans les trois informations.
      if (!start || !end || !type) {
        setError("");
        setResolvedKey(requestKey);
        setOptions(previous => ({
          ...previous,
          deadline: null,
          calendar_warnings: [],
        }));
        return;
      }

      setError("");

      // Invalider immédiatement l'ancienne validation.
      setOptions(previous => ({
        ...previous,
        deadline: null,
        calendar_warnings: [],
      }));

      try {
        const query = new URLSearchParams({
          start: start,
          end: end,
          type: type,
        });

        const response = await fetch(
          `/api/m1/proposal-options/?${query.toString()}`,
          {
            method: "GET",
            credentials: "include",
            signal: controller.signal,
          }
        );

        if (!response.ok) {
          throw new Error(
            "Impossible de vérifier les règles RG-14."
          );
        }

        const data = await response.json();

        if (!active) return;

        setOptions(previous => ({
          ...previous,
          ...data,
        }));

        setResolvedKey(requestKey);

      } catch (err) {
        if (err.name === "AbortError" || !active) return;

        setError(err.message);

        setOptions(previous => ({
          ...previous,
          deadline: null,
        }));

        setResolvedKey(requestKey);

      }
    }

    loadOptions();

    return () => {
      active = false;
      controller.abort();
    };
  }, [start, end, type]);

  return {
    ...options,
    loading,
    error,
  };
}

export function FormatAndEntity({ form, setForm, options }) {
  return (
    <>
      <label>Format *</label>

      <select
        style={box}
        value={form.format || "ONSITE"}
        onChange={e =>
          setForm(previous => ({
            ...previous,
            format: e.target.value,
          }))
        }
      >
        {(options?.formats || []).map(f => (
          <option key={f.code} value={f.code}>
            {f.label}
          </option>
        ))}
      </select>

      <label>Entité organisatrice</label>

      <select
        style={box}
        value={form.entity || ""}
        onChange={e =>
          setForm(previous => ({
            ...previous,
            entity: e.target.value,
          }))
        }
      >
        <option value="">Entité par défaut</option>

        {(options?.entities || []).map(e => (
          <option key={e.id} value={e.id}>
            {e.name} ({e.type})
          </option>
        ))}
      </select>
    </>
  );
}

// ALERTES CALENDRIER ET DELAI MINIMAL
export function CalendarWarnings({ form, options }) {
  if (!form.startDate || !form.type) return null;

  if (options.loading) {
    return (
      <p role="status">
        Vérification des règles et du calendrier universitaire...
      </p>
    );
  }

  if (options.error) {
    return (
      <p role="alert" className="m1-form-error">
        Vérification indisponible. Veuillez réessayer avant de continuer.
      </p>
    );
  }

  const deadline = options.deadline;

  return (
    <div className="m1-smart-validation">
      {deadline && (
        <div
          role={deadline.valid ? "status" : "alert"}
          className={
            deadline.valid
              ? "m1-validation-success"
              : "m1-validation-error"
          }
        >
          <strong>
            {deadline.valid
              ? "Délai de dépôt respecté"
              : "Délai de dépôt non respecté"}
          </strong>

          <p>
            Délai minimal requis : {deadline.min_days} jours.
          </p>

          <p>
            Jours restants avant la manifestation :{" "}
            {deadline.days_remaining}.
          </p>

          {!deadline.valid && (
            <p>
              Vous devez choisir une date respectant le délai
              minimal de dépôt.
            </p>
          )}
        </div>
      )}

      {(options.calendar_warnings || []).map((warning, index) => (
        <p key={index} role="status" className="m1-calendar-warning">
          {warning}
        </p>
      ))}
    </div>
  );
}

// BUDGET
export function BudgetLines({ form, setForm }) {
  const lines = form.budgetLines || [];

  function update(next) {
    const total = next.reduce(
      (sum, line) => sum + (Number(line.amount) || 0),
      0
    );

    setForm(previous => ({
      ...previous,
      budgetLines: next,
      budget: next.length ? total : previous.budget,
    }));
  }

  return (
    <div style={{ margin: "12px 0" }}>
      <label>Budget prévisionnel par poste (DA)</label>

      {lines.map((line, i) => (
        <div key={i} className="m1-budget-line">
          <select
            style={{ ...box, flex: "1 1 160px", width: "auto", marginBottom: 0 }}
            value={line.label}
            onChange={e =>
              update(lines.map((l, j) =>
                j === i ? { ...l, label: e.target.value } : l
              ))
            }
          >
            {labels.map(label => (
              <option key={label}>{label}</option>
            ))}
          </select>

          <input
            style={{ ...box, flex: "1 1 120px", width: "auto", marginBottom: 0 }}
            aria-label="Montant en DA"
            type="number"
            min="0"
            value={line.amount}
            onChange={e =>
              update(lines.map((l, j) =>
                j === i ? { ...l, amount: e.target.value } : l
              ))
            }
          />

          <button
            type="button"
            className="m1-budget-remove"
            onClick={() => update(lines.filter((_, j) => j !== i))}
          >
            <Trash2 size={17} aria-hidden="true" /> Retirer
          </button>
        </div>
      ))}

      <button
        type="button"
        className="m1-budget-add"
        onClick={() =>
          update([
            ...lines,
            { label: labels[lines.length % labels.length], amount: 0 },
          ])
        }
      >
        <Plus size={18} aria-hidden="true" /> Ajouter un poste
      </button>

      {lines.length > 0 && (
        <p className="m1-budget-total">
          <span>Total des postes</span>
          <strong>
            {Number(form.budget).toLocaleString("fr-FR")} DA
          </strong>
        </p>
      )}
    </div>
  );
}

// SALLES
export function RoomSelect({ form, setForm }) {
  const [rooms, setRooms] = useState([]);

  useEffect(() => {
    let active = true;

    const query = new URLSearchParams({
      entity: form.entity || "",
    });

    if (form.startDate && form.endDate) {
      query.set("start", `${form.startDate}T00:00:00+01:00`);
      query.set("end", `${form.endDate}T23:59:59+01:00`);
    }

    fetch(`/api/m1/rooms/?${query}`, {
      credentials: "include",
    })
      .then(r => (r.ok ? r.json() : []))
      .then(data => active && setRooms(data))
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
        onChange={e => {
          const room = rooms.find(
            r => String(r.id) === e.target.value
          );

          setForm(previous => ({
            ...previous,
            room: e.target.value,
            location: room ? room.name : previous.location,
          }));
        }}
      >
        <option value="">Autre lieu (saisi ci-dessous)</option>

        {rooms.map(r => (
          <option key={r.id} value={r.id} disabled={!r.available}>
            {r.name} · {r.capacity} places · {r.source_label}
            {r.available ? "" : " (occupée)"}
          </option>
        ))}
      </select>
    </>
  );
}
