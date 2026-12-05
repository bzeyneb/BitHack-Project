import { useEffect, useState } from "react";
import { CalendarCheck, CalendarClock, CalendarRange, CheckCircle, AlertTriangle, Info, Lightbulb } from "lucide-react";
import { getOverlapWarnings } from "./api";
import "./OverlapWarning.css";

function displayDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleDateString("fr-FR", { timeZone: "Africa/Algiers" });
}
function CheckRow({ icon: Icon, title, description, state = "neutral", badge }) {
  return <div className="ow-row"><span className={`ow-icon ow-${state}`}><Icon size={19}/></span><div className="ow-copy"><strong>{title}</strong><small>{description}</small></div><span className={`ow-pill ow-${state}`}>{badge}</span></div>;
}
export default function OverlapWarning({ scope, startDate, endDate, eventId, result, planning }) {
  const eligible = ["NATIONAL", "INTERNATIONAL"].includes(scope) && Boolean(startDate && endDate && endDate >= startDate);
  const key = JSON.stringify([scope, startDate, endDate, eventId]);
  const [state, setState] = useState(null);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    if (!eligible || result !== undefined) return;
    let active = true;
    setState({ key, loading: true });
    const timer = setTimeout(async () => {
      try {
        const data = await getOverlapWarnings({ scope, startDate, endDate, eventId });
        if (typeof data?.has_conflict !== "boolean" || !Array.isArray(data.warnings)) throw new Error("Réponse de vérification invalide.");
        if (active) setState({ key, data });
      } catch (error) {
        if (active) setState({ key, error: error.message || "Vérification indisponible." });
      }
    }, 400);
    return () => { active = false; clearTimeout(timer); };
  }, [eligible, key, scope, startDate, endDate, eventId, result, retry]);
  if (!planning && result === undefined && !eligible) return null;
  const current = result !== undefined ? { data: result } : state?.key === key ? state : null;
  const data = current?.data;
  const verified = typeof data?.has_conflict === "boolean" && Boolean(data.faculty_id);
  const warnings = Array.isArray(data?.warnings) ? data.warnings : [];
  const hasConflict = verified && data.has_conflict;
  const applicable = result !== undefined || eligible;
  const loading = applicable && (!current || current.loading);
  const description = !applicable ? (scope === "LOCAL" ? "Règle RG15 non applicable aux manifestations locales." : "Renseignez la portée et une période valide.") : loading ? "Analyse des manifestations de votre faculté…" : current?.error ? "La vérification n’a pas pu aboutir." : !verified ? "Vérification non disponible pour ce dossier." : data.faculty_name || "Faculté de rattachement";
  const badge = !applicable ? (scope === "LOCAL" ? "Non applicable" : "À compléter") : loading ? "Analyse…" : !verified ? "Non vérifié" : hasConflict ? `${warnings.length || data.conflict_count || 1} conflit${(warnings.length || data.conflict_count || 1) > 1 ? "s" : ""}` : "Aucun conflit";
  const c = planning?.calendar;
  const cw = Array.isArray(c?.warnings) ? c.warnings : [];
  const calendarVerified = c?.configured === true;
  const delayKnown = Number.isFinite(planning?.minimumDays) && planning.minimumDays > 0 && Number.isFinite(planning?.remainingDays);
  const delayBlocked = delayKnown && planning.remainingDays < planning.minimumDays;
  const delayValid = delayKnown && !delayBlocked && !planning.delayError;
  const missingDays = delayBlocked ? planning.minimumDays - planning.remainingDays : 0;
  return <section className="ow-panel" aria-label="Assistant de planification" aria-live="polite">
    <header className="ow-header"><span className="ow-brand"><CalendarCheck size={23}/></span><div><h3>Assistant de planification</h3><small>Conformité et disponibilité de la période</small></div></header>
    {planning && <>
      <CheckRow icon={delayBlocked ? AlertTriangle : delayValid ? CheckCircle : CalendarClock} title={delayBlocked ? "Délai réglementaire non conforme" : "Délai réglementaire"} description={delayBlocked ? `${planning.remainingDays} jours disponibles · ${planning.minimumDays} jours requis` : delayValid ? `Minimum requis : ${planning.minimumDays} jours · Marge : ${planning.remainingDays - planning.minimumDays} jours` : planning.delayError || "Informations insuffisantes."} state={delayBlocked ? "blocked" : delayValid ? "clear" : "neutral"} badge={delayBlocked ? "Bloquant" : delayValid ? "Conforme" : "À vérifier"}/>
      {delayBlocked && <div className="ow-delay-detail"><div className="ow-delay-track" role="progressbar" aria-label="Délai réglementaire" aria-valuemin={0} aria-valuemax={planning.minimumDays} aria-valuenow={Math.max(0, planning.remainingDays)}><span style={{width: `${Math.max(0, Math.min(100, planning.remainingDays / planning.minimumDays * 100))}%`}}/></div><p>Reportez la date de début d’au moins {missingDays} jour{missingDays > 1 ? "s" : ""}. La soumission est bloquée ; le brouillon reste possible.</p></div>}
      <CheckRow icon={CalendarClock} title="Calendrier académique" description={planning.calendarLoading ? "Vérification en cours…" : planning.calendarError ? "Le calendrier n’a pas pu être vérifié." : c?.message || "Sélectionnez une période valide."} state={calendarVerified ? (cw.length ? "alert" : "clear") : "neutral"} badge={planning.calendarLoading ? "Analyse…" : calendarVerified ? (cw.length ? `${cw.length} observation(s)` : "Conforme") : "Non vérifié"}/>
      {cw.length > 0 && <div className="ow-academic">{cw.map((w,i)=><p key={w.id ?? i}>{w.message} · {displayDate(w.start_date)} – {displayDate(w.end_date)}</p>)}</div>}
    </>}
    <CheckRow icon={hasConflict ? AlertTriangle : CalendarRange} title="Compatibilité de la période" description={description} state={verified && applicable ? (hasConflict ? "alert" : "clear") : "neutral"} badge={badge}/>
    {applicable && current?.error && <button className="ow-retry" type="button" onClick={()=>setRetry(n=>n+1)}>Relancer la vérification</button>}
    {applicable && hasConflict && <div className="ow-conflicts">
      {warnings.map(item=><article className="ow-event" key={item.event_id}><div className="ow-date"><CalendarRange size={18}/><strong>{displayDate(item.start_date)}</strong><small>au {displayDate(item.end_date)}</small></div><div className="ow-copy"><strong>{item.title}</strong><small>{item.event_type_label} · {item.institution_name}</small><span className="ow-event-status">{item.status === "PUBLISHED" ? "Publiée" : "En validation"}</span></div></article>)}
      <div className="ow-advice"><Lightbulb size={19}/><div><strong>Recommandation</strong><p>Envisagez une autre période afin de limiter la concurrence entre les manifestations de votre faculté.</p></div></div>
      <footer className="ow-footer"><Info size={15}/> Cette observation n’empêche pas la soumission du dossier (RG15).</footer>
    </div>}
  </section>;
}
