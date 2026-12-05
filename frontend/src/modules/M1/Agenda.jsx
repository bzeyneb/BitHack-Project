import { useEffect, useMemo, useState } from 'react';
import { CalendarDays, ChevronLeft, ChevronRight, List, RefreshCw, AlertTriangle, MapPin, X } from 'lucide-react';
import { getInternalAgenda, getPublicAgenda } from './api';
import './Agenda.css';

const dayKey = d => new Intl.DateTimeFormat('en-CA', {timeZone:'Africa/Algiers',year:'numeric',month:'2-digit',day:'2-digit'}).format(d);
const dateKey = v => !v ? '' : /^\d{4}-\d{2}-\d{2}$/.test(v) ? v : Number.isNaN(new Date(v).getTime()) ? '' : dayKey(new Date(v));
const makeDate = (y,m,d) => new Date(Date.UTC(y,m,d,12));
const label = d => d.toLocaleDateString('fr-FR',{timeZone:'UTC',month:'long',year:'numeric'});
const pretty = v => v ? new Date(v+'T12:00:00Z').toLocaleDateString('fr-FR',{timeZone:'UTC'}) : '—';
const conflict = e => Boolean(e.overlap?.has_conflict);
const tone = e => conflict(e) ? 'conflict' : e.status === 'PUBLISHED' ? 'published' : 'pending';
const status = e => e.status === 'PUBLISHED' ? 'Publié' : e.status_label || e.status;

export default function Agenda({ publicMode = false }) {
  return <AgendaPanel key={publicMode ? 'public' : 'internal'} publicMode={publicMode}/>;
}
function AgendaPanel({publicMode}) {
  const today = dayKey(new Date());
  const [month,setMonth] = useState(() => makeDate(Number(today.slice(0,4)),Number(today.slice(5,7))-1,1));
  const [view,setView] = useState('calendar');
  const [faculty,setFaculty] = useState('');
  const [type,setType] = useState('');
  const [search,setSearch] = useState('');
  const [events,setEvents] = useState([]);
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState('');
  const [revision,setRevision] = useState(0);
  const [selected,setSelected] = useState(null);
  const [period,setPeriod] = useState('month');
  const [from,setFrom] = useState(today);
  const [to,setTo] = useState(today);
  const y=month.getUTCFullYear(), m=month.getUTCMonth();
  const start=period==='custom'?from:dayKey(makeDate(y,m,1));
  const end=period==='custom'?to:dayKey(makeDate(y,m+1,0));
  useEffect(()=>{
    let active=true;
    setLoading(true);setError('');setEvents([]);setSelected(null);
    if(!start || !end || start>end){setError('Sélectionnez une période valide.');setLoading(false);return;}
    const fetchAgenda=publicMode?getPublicAgenda:getInternalAgenda;
    Promise.resolve().then(()=>fetchAgenda({startDate:start,endDate:end})).then(data=>{
      if(!Array.isArray(data?.events)) throw new Error('Format de réponse agenda invalide.');
      if(active) setEvents(data.events.filter(e=>!publicMode||e.status==='PUBLISHED').map(e=>({...e,...(publicMode?{overlap:null}:{}),start:dateKey(e.start_date),end:dateKey(e.end_date)})).filter(e=>e.start&&e.end&&e.start<=e.end));
    }).catch(err=>{if(active)setError(err.message||'Impossible de charger l’agenda.');}).finally(()=>{if(active)setLoading(false);});
    return ()=>{active=false;};
  },[start,end,publicMode,revision]);
  const faculties=useMemo(()=>Array.from(new Map(events.filter(e=>e.faculty_id!=null).map(e=>[String(e.faculty_id),e.faculty_name||String(e.faculty_id)])).entries()).sort((a,b)=>a[1].localeCompare(b[1],'fr')), [events]);
  const types=useMemo(()=>Array.from(new Map(events.map(e=>[e.event_type,e.event_type_label||e.event_type])).entries()).filter(([k])=>k).sort((a,b)=>a[1].localeCompare(b[1],'fr')), [events]);
  const filtered=events.filter(e=>(!faculty||String(e.faculty_id)===faculty)&&(!type||e.event_type===type)&&[e.title,e.location,e.institution_name].some(v=>String(v||'').toLowerCase().includes(search.trim().toLowerCase())));
  const offset=(makeDate(y,m,1).getUTCDay()+6)%7;
  const days=Array.from({length:Math.ceil((offset+makeDate(y,m+1,0).getUTCDate())/7)*7},(_,i)=>makeDate(y,m,i-offset+1));
  function navigate(delta){setMonth(makeDate(y,m+delta,1));setFaculty('');setType('');setSelected(null);}
  function selectEvent(e){setSelected(e);}
  return <section className="evagenda">
    <header className="eva-head"><div><span className="eva-kicker">VIE SCIENTIFIQUE · EV04</span><h2><CalendarDays size={28}/> Agenda scientifique</h2><p>{publicMode?'Découvrez les manifestations publiées.':'Planifiez les manifestations et anticipez les chevauchements.'}</p></div><button type="button" onClick={()=>setRevision(v=>v+1)} disabled={loading}><RefreshCw size={17}/> Actualiser</button></header>
    <div className="eva-stats"><div><span>Manifestations</span><strong>{loading?'—':filtered.length}</strong></div><div><span>Publiées</span><strong>{loading?'—':filtered.filter(e=>e.status==='PUBLISHED').length}</strong></div>{!publicMode&&<><div><span>En validation</span><strong>{loading?'—':filtered.filter(e=>String(e.status||'').startsWith('PENDING_')).length}</strong></div><div><span>Avec chevauchement</span><strong>{loading?'—':filtered.filter(conflict).length}</strong></div></>}</div>
    <div className="eva-filters"><label>Faculté<select value={faculty} onChange={e=>{setFaculty(e.target.value);setSelected(null);}}><option value="">Toutes les facultés</option>{faculty&&!faculties.some(([id])=>id===faculty)&&<option value={faculty}>Faculté sélectionnée</option>}{faculties.map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></label><label>Type<select value={type} onChange={e=>{setType(e.target.value);setSelected(null);}}><option value="">Tous les types</option>{type&&!types.some(([id])=>id===type)&&<option value={type}>{type}</option>}{types.map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></label><label>Recherche<input value={search} onChange={e=>{setSearch(e.target.value);setSelected(null);}} placeholder="Titre, lieu, institution…"/></label><label>Période<select value={period} onChange={e=>{setPeriod(e.target.value);if(e.target.value==='custom')setView('list');}}><option value="month">Mois</option><option value="custom">Personnalisée</option></select></label>{period==='custom'&&<><label>Du<input type="date" value={from} onChange={e=>setFrom(e.target.value)}/></label><label>Au<input type="date" value={to} onChange={e=>setTo(e.target.value)}/></label></>}</div>
    <div className="eva-toolbar">{period==='month'?<div className="eva-nav"><button type="button" aria-label="Mois précédent" onClick={()=>navigate(-1)}><ChevronLeft/></button><h3>{label(month)}</h3><button type="button" aria-label="Mois suivant" onClick={()=>navigate(1)}><ChevronRight/></button><button type="button" onClick={()=>{setMonth(makeDate(Number(today.slice(0,4)),Number(today.slice(5,7))-1,1));setFaculty('');setType('');}}>Aujourd'hui</button></div>:<h3>{pretty(start)} – {pretty(end)}</h3>}<div className="eva-nav"><button type="button" disabled={period==='custom'} aria-pressed={view==='calendar'} onClick={()=>setView('calendar')}><CalendarDays size={16}/> Calendrier</button><button type="button" aria-pressed={view==='list'} onClick={()=>setView('list')}><List size={16}/> Liste</button></div></div>
    <div className="eva-legend"><span className="published">Publié</span>{!publicMode&&<><span className="pending">En validation</span><span className="conflict">Chevauchement</span></>}</div>
    {loading?<p role="status" className="eva-message">Chargement de l’agenda…</p>:error?<div role="alert" className="eva-message eva-error">{error} <button type="button" onClick={()=>setRevision(v=>v+1)}>Réessayer</button></div>:<>{view==='calendar'&&period==='month'?<div className="eva-scroll"><div className="eva-calendar">{['Lun','Mar','Mer','Jeu','Ven','Sam','Dim'].map(d=><div key={d} className="eva-weekday">{d}</div>)}{Array.from({length:days.length/7},(_,weekIndex)=>{
      const week=days.slice(weekIndex*7,weekIndex*7+7);
      const keys=week.map(dayKey);
      const lanes=[];
      const segments=filtered.map(e=>{
        const columns=keys.map((key,i)=>week[i].getUTCMonth()===m&&e.start<=key&&e.end>=key?i:-1).filter(i=>i>=0);
        return columns.length?{event:e,first:columns[0],last:columns[columns.length-1]}:null;
      }).filter(Boolean).sort((a,b)=>a.first-b.first||b.last-a.last||String(a.event.id).localeCompare(String(b.event.id)));
      segments.forEach(segment=>{
        let lane=lanes.findIndex(last=>last<segment.first);
        if(lane===-1) lane=lanes.length;
        lanes[lane]=segment.last;
        segment.lane=lane;
      });
      return <div className="eva-week" key={keys[0]} style={{gridTemplateRows:`30px repeat(${Math.max(2,lanes.length)}, 25px)`}}>
        {week.map((d,i)=><div key={keys[i]} className={'eva-week-cell'+(d.getUTCMonth()!==m?' outside':'')+(keys[i]===today?' today':'')} style={{gridColumn:i+1,gridRow:`1 / ${Math.max(2,lanes.length)+2}`}}><strong>{d.getUTCDate()}</strong></div>)}
        {segments.map(({event:e,first,last,lane})=><button type="button" key={e.id} className={'eva-event eva-span '+tone(e)} style={{gridColumn:`${first+1} / ${last+2}`,gridRow:lane+2}} title={`${e.title} · ${pretty(e.start)} – ${pretty(e.end)}`} onClick={()=>selectEvent(e)}>{!publicMode&&conflict(e)&&<AlertTriangle size={12}/>} {e.title}</button>)}
      </div>;
    })}</div></div>:<div className="eva-list">{filtered.map(e=><button type="button" key={e.id} className="eva-list-item" onClick={()=>selectEvent(e)}><span className={'eva-dot '+tone(e)}/><span><strong>{e.title}</strong><small>{pretty(e.start)} – {pretty(e.end)} · {e.institution_name}</small></span><span className={'eva-tag '+tone(e)}>{status(e)}</span></button>)}</div>}{!filtered.length&&<p className="eva-message">Aucune manifestation pour cette période et ces filtres.</p>}</>}
    {selected&&<aside className="eva-detail" aria-label="Détails de la manifestation"><div className="eva-detail-head"><h3>{selected.title}</h3><button type="button" aria-label="Fermer les détails" onClick={()=>setSelected(null)}><X size={20}/></button></div><span className={'eva-tag '+tone(selected)}>{status(selected)}</span><p>{selected.event_type_label} · {selected.scope_label} · {selected.format_label}</p><p><CalendarDays size={16}/> {pretty(selected.start)} – {pretty(selected.end)}</p><p><MapPin size={16}/> {selected.location||'Lieu non renseigné'}</p><p>{selected.institution_name} {selected.faculty_name&&`· ${selected.faculty_name}`}</p>{!publicMode&&conflict(selected)&&<div className="eva-warning"><strong><AlertTriangle size={17}/> Chevauchement détecté — non bloquant</strong>{selected.overlap.warnings?.map(w=><p key={w.event_id}>{w.title} · {pretty(dateKey(w.start_date))} – {pretty(dateKey(w.end_date))}</p>)}</div>}{selected.status==='PUBLISHED'&&selected.slug&&<a href={`/?publicEvent=${encodeURIComponent(selected.slug)}`}>Consulter la page publique</a>}</aside>}
  </section>;
}
