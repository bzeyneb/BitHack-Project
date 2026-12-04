import {useEffect,useState} from 'react';
import {CalendarDays,MapPin,Building2,ArrowRight} from 'lucide-react';
import {publicEvents} from './api';
import './M2.css';
const date=v=>v?new Date(v).toLocaleDateString('fr-FR',{timeZone:'Africa/Algiers'}):'À annoncer';
const normalize=v=>String(v??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
export default function PublicEvents(){
 const [events,setEvents]=useState([]),[error,setError]=useState(''),[loading,setLoading]=useState(true),[search,setSearch]=useState(''),[type,setType]=useState(''),[retry,setRetry]=useState(0);

useEffect(() => {
  let active = true;

  publicEvents()
    .then(data => {
      if (active) {
        setEvents(data);
      }
    })
    .catch(err => {
      if (active) {
        setError(err.message);
      }
    })
    .finally(() => {
      if (active) {
        setLoading(false);
      }
    });

  return () => {
    active = false;
  };
}, [retry]);

function handleRetry() {
  setLoading(true);
  setError("");
  setRetry(previous => previous + 1);
}

 const types=[...new Set(events.map(e=>e.event_type_label))].filter(Boolean).sort();
 const filtered=events.filter(e=>(!type||e.event_type_label===type)&&normalize([e.title,e.location,e.institution_name,e.event_type_label,...(e.themes||[]).map(t=>t.name)].join(' ')).includes(normalize(search.trim())));
 return <main className="m2-page"><header><strong>ScienceHub · Manifestations scientifiques</strong><a href="/">Connexion</a></header><section className="m2-hero"><small>ESPACE SCIENTIFIQUE UNIVERSITAIRE</small><h1>Découvrez les manifestations scientifiques</h1><p>Explorez les conférences, journées d’étude et rencontres universitaires publiées.</p><div className="m2-filters"><input aria-label="Rechercher une manifestation" placeholder="Titre, lieu, institution, thème…" value={search} onChange={e=>setSearch(e.target.value)}/><select aria-label="Type de manifestation" value={type} onChange={e=>setType(e.target.value)}><option value="">Tous les types</option>{types.map(t=><option key={t}>{t}</option>)}</select></div></section>{loading?<p role="status">Chargement des manifestations…</p>:error?<div className="m2-empty" role="alert"><p>{error}</p><button onClick={handleRetry}>Réessayer</button></div>:<><p className="m2-summary" aria-live="polite">{filtered.length} manifestation(s) publiée(s)</p>{filtered.length===0?<div className="m2-empty"><h2>{events.length?'Aucun résultat':'Aucune manifestation publiée'}</h2><p>{events.length?'Essayez une autre recherche.':'Les manifestations validées apparaîtront ici.'}</p>{events.length>0&&<button onClick={()=>{setSearch('');setType('')}}>Réinitialiser les filtres</button>}</div>:<div className="m2-grid">{filtered.map(e=><article key={e.id}><span className="m2-tag">{e.event_type_label}</span><h2>{e.title}</h2><p className="m2-meta"><Building2 size={17}/>{e.institution_name}</p><p className="m2-meta"><CalendarDays size={17}/>{date(e.start_date)} — {date(e.end_date)}</p><p className="m2-meta"><MapPin size={17}/>{e.location||'Lieu à annoncer'}</p><p>{(e.description||e.objectives||'').slice(0,140)}{(e.description||e.objectives||'').length>140?'…':''}</p><a className="m2-action" href={`/?publicEvent=${encodeURIComponent(e.slug)}`}>Découvrir <ArrowRight size={17}/></a></article>)}</div>}</>}</main>
}
