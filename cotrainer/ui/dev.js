/* Wird nur im Entwicklermodus geladen und nicht mitgeliefert (build.ps1).
   Entwicklermodus (?dev=1 im Browser): Daten aus dev-data.json, Python wird nachgestellt */
async function devApi(){const d=await (await fetch('dev-data.json?v='+Date.now())).json();
 let theme='dark',info='aus',skip=false;try{theme=localStorage.getItem('cotrainer-dev-theme')||'dark';info=localStorage.getItem('cotrainer-dev-info')||'aus';skip=localStorage.getItem('cotrainer-dev-skip')==='1';}catch(e){}
 const dir='C:\\Entwicklung\\games',sv=[{path:'dev.fm',name:d.meta.save||'Entwicklerdaten.fm',saved:d.meta.created}];
 return{get_state:async()=>({saves_dir:dir,suggested_dir:dir,theme,info_level:info,skip_spoiler_warning:skip,version:'Entwicklermodus',saves:sv,lang_db_found:true}),
  set_info_level:async(l,s=null)=>{if(!['aus','scoutbericht','werte'].includes(l))return{ok:false,error:'Unbekannte Informationsstufe.'};
   info=l;if(s!==null)skip=!!s;try{localStorage.setItem('cotrainer-dev-info',l);localStorage.setItem('cotrainer-dev-skip',skip?'1':'0');}catch(e){}return{ok:true};},
  set_saves_dir:async p=>p?{ok:true,count:sv.length}:{ok:false,error:'Ordner nicht gefunden.'},
  browse_saves_dir:async()=>({path:null}),browse_game_dir:async()=>({path:null}),list_saves:async()=>({saves:sv}),
  summary:async()=>({ok:true,manager:d.meta.manager,club:d.meta.club_short,game_date:d.meta.date}),
  about:async()=>({version:'Entwicklermodus',license:'MIT',notices:null}),
  set_theme:async t=>{theme=t;try{localStorage.setItem('cotrainer-dev-theme',t);}catch(e){}return{ok:true};},
  set_game_dir:async()=>({ok:false,error:'Im Entwicklermodus nicht verfügbar.'}),
  export_plans:async pl=>{window.devExported=pl;return{ok:true,folder:'C:\\Entwicklung\\schedules',files:pl.map(p=>p.name+'.fmf')};},
  analyse:async()=>{const n=6;for(let i=1;i<=n;i++)setTimeout(()=>CT.onProgress(i,n,'Schritt '+i+' von '+n+' (Entwicklerdaten) …'),i*100);
   setTimeout(()=>CT.onResult(d),n*100+120);return{started:true};}};}
