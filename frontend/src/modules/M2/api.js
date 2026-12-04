const base='/api/m1/public/events/';
async function get(url){const r=await fetch(url,{headers:{Accept:'application/json'}});if(!r.ok)throw new Error(`Manifestation inaccessible (HTTP ${r.status})`);return r.json();}
export async function publicEvents(){let url=base;const events=[],seen=new Set();while(url){if(seen.has(url))throw new Error('Pagination invalide');seen.add(url);const d=await get(url);if(Array.isArray(d))return [...events,...d];if(!Array.isArray(d.results))throw new Error('Réponse API invalide');events.push(...d.results);if(!d.next)break;const next=new URL(d.next,window.location.origin);if(next.pathname!==base)throw new Error('Pagination invalide');url=next.pathname+next.search;}return events;}
export function publicEvent(slug){return get(base+encodeURIComponent(slug)+'/');}
