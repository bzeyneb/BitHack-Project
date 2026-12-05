import {useEffect,useState} from 'react';
import {publicEvent} from './api';
import './M2.css';
const date=v=>v?new Date(v).toLocaleDateString('fr-FR',{timeZone:'Africa/Algiers'}):'À annoncer';

export default function PublicEventDetails({ slug }) {
  const [retry, setRetry] = useState(0);

  return (
    <PublicEventContent
      key={`${slug}:${retry}`}
      slug={slug}
      setRetry={setRetry}
    />
  );
}

function PublicEventContent({ slug, setRetry }) {
  const [event, setEvent] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    publicEvent(slug)
      .then(data => {
        if (active) {
          setEvent(data);
        }
      })
      .catch(err => {
        if (active) {
          setError(err.message);
        }
      });

    return () => {
      active = false;
    };
  }, [slug]);

 return <main className="m2-page"><header><a href="/?publicEvents=1">← Toutes les manifestations</a><a href="/">Connexion</a></header>{error?<div className="m2-empty" role="alert"><h2>Manifestation inaccessible</h2><p>{error}</p><button onClick={()=>setRetry(x=>x+1)}>Réessayer</button></div>:!event?<p role="status">Chargement…</p>:<><section className="m2-hero"><small>{event.event_type_label}</small><h1>{event.title}</h1><p>{event.institution_name} · {event.location}</p><p>{date(event.start_date)} — {date(event.end_date)}</p></section><div className="m2-detail-grid"><div><article><h2>Présentation</h2><p>{event.description||'Présentation à compléter.'}</p><p><strong>Organisateur :</strong> {event.organizer_name}</p><h3>Objectifs scientifiques</h3><p>{event.objectives||'À annoncer'}</p></article><article><h2>Thèmes scientifiques</h2>{event.themes?.length?event.themes.map(t=><div className="m2-member" key={t.id}><h3>{t.name}</h3><p>{t.description}</p></div>):<p>Les thèmes seront annoncés prochainement.</p>}</article><article><h2>Comité scientifique</h2>{event.committee?.length?event.committee.map((m,i)=><div className="m2-member" key={i}><strong>{m.name}</strong><p>{m.role_label} · {m.affiliation}</p></div>):<p>Composition à annoncer.</p>}</article><article><h2>Comité d’organisation</h2>{event.organisation?.length?event.organisation.map((m,i)=><div className="m2-member" key={i}><strong>{m.name}</strong><p>{m.role_label} · {m.affiliation}</p></div>):<p>Composition à annoncer.</p>}</article><article><h2>Programme</h2><p><a href={`/programme/${encodeURIComponent(event.slug)}`}>Consulter le programme publié</a></p></article></div><aside><article><h2>Dates clés</h2>{[['Ouverture des soumissions',event.submission_start],['Clôture des soumissions',event.submission_deadline],['Évaluation',event.review_deadline],['Notification',event.notification_date]].map(([k,v])=><div className="m2-date-row" key={k}><span>{k}</span><strong>{date(v)}</strong></div>)}</article><article><h2>Appel à communications</h2><span className="m2-tag">{event.submission_open?'Appel ouvert':'Appel non ouvert actuellement'}</span><p>{event.submission_instructions}</p><p><a href="/communications">Soumettre une communication</a></p></article><article><h2>Inscription</h2><p><a href={`/inscription?event=${encodeURIComponent(event.slug)}`}>S’inscrire à cette manifestation</a></p></article></aside></div></>}</main>
}
