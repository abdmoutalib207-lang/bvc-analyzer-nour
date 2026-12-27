/* Explanatory layer only. Optional tab access; no scoring, orders or provider keys. */
(function(root){
  'use strict';
  const TAB_ACCESS_KEY='nour.assistant.tab-access.v1',TAB_ACCESS_TTL=8*60*60*1000;
  function createTabAccess(getStorage,now=()=>Date.now()){
    function clear(){try{getStorage().removeItem(TAB_ACCESS_KEY);return true;}catch{return false;}}
    function read(endpoint){
      try{const raw=getStorage().getItem(TAB_ACCESS_KEY);if(!raw)return null;const saved=JSON.parse(raw),time=now();
        if(saved.endpoint!==endpoint||typeof saved.code!=='string'||!/^[^\s]{20,200}$/.test(saved.code)||
          !Number.isFinite(saved.expiresAt)||saved.expiresAt<=time||saved.expiresAt>time+TAB_ACCESS_TTL){clear();return null;}
        return saved;
      }catch{clear();return null;}
    }
    function save(code,endpoint){
      if(typeof code!=='string'||!/^[^\s]{20,200}$/.test(code))return null;
      const previous=read(endpoint),saved={code,endpoint,expiresAt:previous?.code===code?previous.expiresAt:now()+TAB_ACCESS_TTL};
      try{getStorage().setItem(TAB_ACCESS_KEY,JSON.stringify(saved));return saved;}catch{return null;}
    }
    return {read,save,clear};
  }
  const domains=typeof module==='object'&&module.exports?require('./assistant-domains.js'):root?.NourAssistantDomains;
  const queries=typeof module==='object'&&module.exports?require('./assistant-query.js'):root?.NourAssistantQuery;
  const normalize=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const fmt=(x,unit='')=>typeof x==='number'&&Number.isFinite(x)?x.toLocaleString('fr-FR',{maximumFractionDigits:2})+(unit?' '+unit:''):'indisponible';
  const quoteLine=row=>{
    if(typeof row.price==='number'&&Number.isFinite(row.price))return `Clôture : ${fmt(row.price,'MAD')}`;
    const p=row.price_observation;
    return p?.status==='price_fields_match_volume_disputed'&&typeof p.price==='number'&&Number.isFinite(p.price)&&p.price>0
      ?`Cours publié : ${fmt(p.price,'MAD')} · séance ${p.asof} · volume à vérifier (contrôle multisource non attesté)`
      :'Clôture : indisponible';
  };
  const validationLabel=status=>{
    if(typeof status==='string'&&status.startsWith('referenced_import'))return 'référence documentaire importée, vérification indépendante non attestée';
    if(typeof status==='string'&&status.startsWith('selected_pages_reconciled_with_reservations'))return 'pages sélectionnées rapprochées, avec réserves';
    if(typeof status==='string'&&status.startsWith('selected_pages_visually_checked'))return 'pages sélectionnées vérifiées visuellement, rapport entier non certifié';
    return 'niveau de vérification à consulter dans la fiche';
  };
  const validURL=(url,prefix='')=>{
    if(typeof url!=='string')return null;
    if(/^https:\/\//i.test(url)){try{const u=new URL(url);return u.username||u.password?null:u.href;}catch{return null;}}
    return /^sources\.html(?:#marche)?$/.test(url)?prefix+url:/^(?:index|recherche|macro|briefing(?:-(?:matin|midi|cloture))?|cloture|actualites|comptabilite)\.html$/.test(url)||/^titres\/[A-Z0-9]{2,5}\.html(?:#verifications)?$/.test(url)||/^historique\/[A-Z0-9]{2,5}\.csv$/.test(url)||/^(?:report|recherche|news|macro|runtime|market-integrity|error-memory)\.json$|^recherche\.csv$|^(?:briefing(?:-(?:matin|midi|cloture))?|cloture)\.txt$/.test(url)?prefix+url:null;
  };
  function symbolsFor(question,data,fallback,allowFallback=true){
    let q=' '+normalize(question).replace(/[^a-z0-9]+/g,' ').trim()+' ';
    const found=[], common=new Set(['les','car','dis','dar']);
    const originalWords=String(question).match(/[A-Za-z0-9]+/g)||[];
    // Full issuer names take precedence: the word Dar in RDS is not ticker DAR.
    const entries=Object.entries(data.symbols||{}).sort((a,b)=>b[1].name.length-a[1].name.length);
    for(const [s,row] of entries){const name=normalize(row.name).replace(/[^a-z0-9]+/g,' ').trim();
      if(name.length>=5&&q.includes(' '+name+' ')){found.push(s);q=q.replace(' '+name+' ',' ');}}
    const aliases={adi:'alliances',rds:'dar saada',msa:'marsa maroc',cash:'cash plus',mgl:'maghrebail',mrl:'maroc leasing',mdp:'med paper',bmc:'bmci',afm:'afma',agm:'agma',cfgb:'cfg bank',imi:'immorente',bal:'balima',saf:'sanlam'};
    for(const [s,name] of Object.entries(aliases))if(data.symbols?.[s.toUpperCase()]&&q.includes(' '+name+' ')){
      found.push(s.toUpperCase());q=q.replace(' '+name+' ',' ');
    }
    const words=q.match(/[a-z0-9]+/g)||[];
    if(words.includes('masi'))found.push('MASI');
    for(const s of Object.keys(data.symbols||{})){
      if(words.includes(s.toLowerCase())&&(!common.has(s.toLowerCase())||originalWords.includes(s)))found.push(s);
    }
    const unique=[...new Set(found)];
    const benchmark=/risque|beta|correlation|volatil|drawdown|rendement relatif|ecart.*masi|\bc?var(?:95)?\b|value at risk|expected shortfall/.test(normalize(question));
    const selected=benchmark&&unique.some(s=>s!=='MASI')?unique.filter(s=>s!=='MASI'):unique;
    return selected.length?selected:allowFallback?[fallback||'MASI']:[];
  }
  function datesIn(question){
    return [...String(question).matchAll(/\b(20\d{2}-\d{2}-\d{2}|\d{1,2}\/\d{1,2}\/(?:20\d{2}|\d{2}))\b/g)].map(m=>{
      const p=m[0].split('/'),date=p.length===3?`${p[2].length===2?'20'+p[2]:p[2]}-${p[1].padStart(2,'0')}-${p[0].padStart(2,'0')}`:m[0];
      const parsed=new Date(date+'T00:00:00Z');
      return {date,valid:Number.isFinite(parsed.getTime())&&parsed.toISOString().slice(0,10)===date};
    });
  }
  const dateIn=question=>datesIn(question).find(d=>d.valid)?.date||null;
  function latestClosedSession(data){
    const market=data.market||{};
    if(market.status==='closed')return market.masi?.asof||market.asof||null;
    return Object.keys(data.masi_history||{}).filter(d=>dateIn(d)===d&&d<=data.analysis_date&&(!market.asof||d<market.asof)).sort().pop()||null;
  }
  function measureFor(question){
    if(/\bc?var(?:95)?\b|value at risk|expected shortfall/.test(normalize(question)))return /\bcvar|expected shortfall/.test(normalize(question))?'CVaR':'VaR';
    const q=normalize(question),measures=[[/\bper\b|\bpe\b/,'PER'],[/\bbpa\b/,'BPA'],[/\bpb\b|p\s*\/\s*b/,'P/B'],[/\broe\b/,'ROE'],[/minoritaires/,'résultat minoritaires'],[/resultat.*total/,'résultat total'],[/rnpg|resultat.*part.*groupe/,'RNPG'],[/resultat|benefice/,'résultat'],[/pnb|produit net bancaire/,'PNB'],[/chiffre d.affaires|\bca\b/,'CA'],[/rsi/,'RSI'],[/\b(?:mm|sma)\s*(?:20|50|200)\b/,(q.match(/\b(?:mm|sma)\s*(20|50|200)\b/)||[])[0]],[/macd/,'MACD'],[/atr/,'ATR'],[/risque/,'risques'],[/beta/,'bêta'],[/correlation/,'corrélation'],[/liquidite/,'liquidité'],[/volume|quantite/,'volume'],[/bougie|ohlc/,'bougie'],[/cours|prix|cloture/,'clôture'],[/score/,'score'],[/statist/,'statistiques']];
    return measures.find(([p,label])=>label&&p.test(q))?.[1]||null;
  }
  function prepareQuestion(question,data,fallback,state={}){
    let q=normalize(question);const explicit=symbolsFor(question,data,null,false);
    const explain=/^(?:et )?(?:explique(?: moi)?(?: simplement)?|comment (?:ca|cela|il|elle) (?:marche|fonctionne)|ca veut dire quoi)\s*[?.!]*$/.test(q);
    const follow=explain||/^\s*et\b/.test(q)||(!explicit.length&&/\b(?:leurs?|son|sa|ses|ces deux|meme date|meme periode)\b/.test(q));
    const prior=(state.symbols||[]).filter(s=>s==='MASI'||data.symbols?.[s]).slice(0,2);
    const symbols=explicit.length?explicit:follow&&prior.length?prior:[fallback||'MASI'];
    let effective=question;
    if(!explicit.length&&follow&&prior.length)effective+=' · '+symbols.join(' ');
    const minimal=state.domain==='fundamentals'&&/^et\s+(?:en\s+annuel(?:le)?|(?:pour|en)\s+20\d{2})\b/.test(q)||explicit.length&&/^et\s+pour\b/.test(q)&&['fundamentals','technical','risk','liquidity','score','statistics'].includes(state.domain);
    const domainLabels={laboratory:'laboratoire',statistics:'statistiques',risk:'risques',liquidity:'liquidité',sector:'comparables',score:'score',news:'actualités',chart:'graphique',quality:'qualité',assistant:'assistant'};
    if(!measureFor(question)&&(minimal||explain)&&(state.measure||domainLabels[state.domain]))effective+=' '+(state.measure||domainLabels[state.domain]);
    q=normalize(effective);
    const financial=/fondament|\bper\b|\bpe\b|\bbpa\b|\broe\b|\bpb\b|p\s*\/\s*b|rnpg|resultat|benefice|minoritaires|pnb|chiffre d.affaires|\bca\b|dette|capitaux|fonds propres|dividende|actions|valeur comptable/.test(q);
    const annual=/annuel|annuelle|exercice/.test(q);
    const semester=/\bs2\b|(?:deuxieme|second) semestre/.test(q)?'S2':/semest|\bs1\b/.test(q)?'S1':null;
    const years=[...new Set([...q.matchAll(/\b(20\d{2})\b/g)].map(m=>Number(m[1])))];
    let period=financial||semester||annual?{semester,years}:null,inherited=false;
    if(follow&&state.domain==='fundamentals'&&financial&&!annual){
      const previous=state.period||{};
      if(!semester&&previous.semester){effective+=' '+previous.semester;period.semester=previous.semester;inherited=true;}
      if(!years.length&&(previous.years||[]).length){effective+=' '+previous.years.join(' et ');period.years=previous.years.slice();inherited=true;}
    }
    let dates=datesIn(question).filter(d=>d.valid).map(d=>d.date);
    if(follow&&!dates.length&&(state.dates||[]).length&&/volume|quantite|cours|prix|cloture|bougie|ohlc|ouverture|plus haut|plus bas|rsi|\bmm\s*\d|macd|actualite|radar|publication|briefing/.test(q)){
      dates=state.dates.slice(0,6);effective+=' le '+dates.join(' et le ');inherited=true;
    }
    return {question:effective,symbols,explicitSymbols:explicit,period,dates,inherited,measure:measureFor(effective)};
  }
  function parseHistory(csv,symbol,asof){
    const lines=String(csv).replace(/^\uFEFF/,'').split(/\r?\n/),history={};
    if(lines[0]!=='Séance;Ticker;Ouverture;Plus Haut;Plus Bas;Clôture;Titres Échangés;Contrôle OHLC')throw new Error('Format de l’historique non reconnu.');
    for(const line of lines.slice(1)){
      if(!line)continue;const [d,ticker,...values]=line.split(';');if(ticker!==symbol||dateIn(d)!==d||d>asof)continue;
      const nums=values.slice(0,5).map(x=>!x?.trim()?NaN:Number(x)),[o,h,l,c,v]=nums;
      if(values.length!==6||nums.some(x=>!Number.isFinite(x))||Math.min(o,h,l,c)<=0||h<Math.max(o,l,c)||l>Math.min(o,c)||v<0||values[5])continue;
      if(Object.hasOwn(history,d))throw new Error('Historique avec dates dupliquées; lecture bloquée.');history[d]={o,h,l,c,v};
    }return history;
  }
  // Explicit, read-only intents. Values are copied from the published report.
  // A missing intent or fact is stated; it never becomes a recommendation.
  function preciseAnswer(question,data,symbols,guardOnly=false){
    const q=normalize(question), sources=[],lines=[`Données Nour · analyse du ${data.analysis_date}.`];
    const result=()=>({text:lines.join('\n\n'),sources,symbols,mode:'local'});
    if(symbols.length>2){lines.push('Comparez au maximum deux titres par question.');return result();}
    const ignored=new Set(['MASI','PER','PE','PB','BPA','ROE','ROIC','ROI','RSI','MACD','ATR','PNB','CA','RNPG','EBITDA','EBE','MAD','DH','MDH','MMAD','MM','USD','EUR','VIX','DXY','CAC','API','LLM','IA','S1','S2','PDF','TVA','ECC','CSV','JSON','OHLC','OHLCV','IFRS','CGNC','CNC','BAM','AMMC','HCP','FED','BCE','NLP','PEA','EMA','SMA','TTM','FY','CAPEX','AISC','OPEX','TC','TM','CMG','CTT','SMM','MANUB','BOTO','TIZERT','SOMIFER']);
    const unknown=(question.match(/\b[A-Z][A-Z0-9]{1,5}\b/g)||[]).filter(s=>!ignored.has(s)&&!/^(MM|SMA|EMA|RSI)\d+$/.test(s)&&!data.symbols?.[s]&&!Object.values(data.symbols||{}).some(row=>normalize(row.name).split(/\W+/).includes(normalize(s))));
    if(unknown.length){lines.push(`Titre ou abréviation non reconnu : ${[...new Set(unknown)].join(', ')}. Précisez le nom ou le symbole; le contexte sélectionné n’a pas été utilisé à sa place.`);return result();}
    const dates=datesIn(question);
    if(dates.some(d=>!d.valid)){lines.push('Date invalide : '+dates.filter(d=>!d.valid).map(d=>d.date).join(', ')+'. Utilisez une date réelle, au format JJ/MM/AAAA.');return result();}
    if(dates.length>6){lines.push('Limitez la question à six dates.');return result();}
    if(guardOnly)return null;
    if(/collecte|mise a jour|actualis|fraicheur/.test(q)){
      const r=data.runtime||{};
      lines.push(`Dernière construction : ${r.built_at||'indisponible'} · édition ${r.label||r.slot||'indisponible'}. Horaire visé : ${r.target_time||'indisponible'} (${r.timezone||'Africa/Casablanca'}) · retard constaté : ${fmt(r.delay_minutes,'minutes')}.`);
      lines.push(data.knowledge?.definitions?.collection||'Consultez le suivi des mises à jour pour les horaires et retards réellement observés.');
      if(r.run_url)sources.push({label:'Dernière collecte',url:r.run_url});sources.push({label:'Tableau de bord · fraîcheur',url:'index.html'});return result();
    }
    if(/laboratoire/.test(q)&&!/probabil|demain|prochaine/.test(q)){
      lines.push('Le laboratoire rejoue une règle simple sur les anciennes séances. Vous choisissez un titre, une durée et des frais; il compte les cas et affiche les résultats obtenus dans le passé. Le bouton « ? » explique les étapes. Une fréquence passée ne dit pas ce qui se passera demain.');
      sources.push({label:'Laboratoire · aide et résultats',url:'recherche.html'});return result();
    }
    const macros=(data.macro?.groups||[]).flatMap(g=>g.rows||[]);
    const macroNames=[[/\bbrent\b|petrole/,'Brent'],[/\bcuivre\b/,'Cuivre'],[/\bcharbon\b/,'Charbon'],[/\bvix\b/,'VIX'],[/\bdxy\b|indice dollar/,'Indice dollar'],[/usd\s*\/\s*mad|dollar.*dirham/,'USD/MAD'],[/eur\s*\/\s*mad|euro.*dirham/,'EUR/MAD'],[/s&p|sp ?500/,'S&P 500'],[/cac\s*40/,'CAC 40'],[/dow jones/,'Dow Jones'],[/nikkei/,'Nikkei'],[/\bor\b.*(?:cours|prix|futures)|(?:cours|prix).*\bor\b/,'Or']];
    const requestedMacro=macroNames.filter(([pattern])=>pattern.test(q)).map(([,name])=>name);
    if(requestedMacro.length){
      if(dates.length){lines.push('Cet export contient les dernières observations internationales, pas leur historique à la date demandée.');return result();}
      for(const name of requestedMacro){const row=macros.find(x=>x.name.includes(name));
        if(!row){lines.push(`${name} : observation indisponible.`);continue;}
        lines.push(`${row.name} : ${fmt(row.value,row.unit)} · variation ${fmt(row.change_pct,'%')} · observation ${row.observed_at||'non datée'} · état ${row.state||'indisponible'} · ${row.notice||'délai à consulter dans la source'}.`);
        if(row.source_url)sources.push({label:row.name+' · '+row.source,url:row.source_url});
      }lines.push('Contexte international seulement; aucun effet calculé sur le score de Nour.');return result();
    }
    const entity=q.match(/\b(?:per|rsi|cours|prix|bpa|roe|roic)\s+(?:de\s+|du\s+|pour\s+)?([a-z][a-z ]+)[?.!]*$/)?.[1]?.trim();
    if(entity&&!symbolsFor(question,data,null,false).length&&!/^(?:son|sa|ce|cette|mon|le|la|aujourd|actuel|global|marche|place)\b/.test(entity)){
      lines.push(`Je n’ai pas identifié le titre « ${entity} ». Précisez son symbole ou sélectionnez-le dans le contexte.`);return result();
    }
    const metrics=[
      [/\bper\b|\bpe\b|cours.*benefice/,'PER','pe','', 'fundamental'],
      [/\bbpa\b/,'BPA','eps_mad','MAD','fundamental'],
      [/valeur comptable.*(?:action|titre)/,'Valeur comptable par action','book_value_per_share_mad','MAD','fundamental'],
      [/\bp\s*\/\s*b\b|\bpb\b/,'P/B','pb','','fundamental'],
      [/\broe\b(?!.*moyen)/,'ROE','roe_pct','%','fundamental'],
      [/\broe\b.*moyen/,'ROE sur fonds propres moyens','roe_average_equity_pct','%','fundamental'],
      [/rendement.*dividende/,'Rendement du dividende','dividend_yield_pct','%','fundamental'],
      [/dette nette.*(?:ebitda|ebe)/,'Dette nette / EBE','net_debt_ebitda','','fundamental'],
      [/dette nette(?!.*(?:ebitda|ebe))/,'Dette nette stricte','net_debt_strict_mmad','MDH','fundamental'],
      [/\bpnb\b|produit net bancaire/,'PNB','pnb_mmad','MDH','fundamental'],
      [/croissance.*(?:ca|chiffre d.affaires)/,'Croissance du CA','revenue_growth_pct','%','fundamental'],
      [/croissance.*pnb/,'Croissance du PNB','pnb_growth_pct','%','fundamental'],
      [/\brsi\b|\brsi\s*14\b/,'RSI 14','rsi14','','technical'],
      [/\b(?:mm|sma)\s*20\b|moyenne mobile\s*20/,'MM20','sma20','MAD','technical'],
      [/\b(?:mm|sma)\s*50\b|moyenne mobile\s*50/,'MM50','sma50','MAD','technical'],
      [/\b(?:mm|sma)\s*200\b|moyenne mobile\s*200/,'MM200','sma200','MAD','technical'],
      [/\bema\s*20\b/,'EMA20','ema20','MAD','technical'],
      [/\bema\s*50\b/,'EMA50','ema50','MAD','technical'],
      [/\bmacd\b/,'MACD','macd','MAD','technical'],
      [/\batr\b/,'ATR 14 (moyenne simple)','atr14','MAD','technical'],
      [/\batr\b|wilder/,'ATR 14 (Wilder)','atr14_wilder','MAD','technical'],
      [/support/,'Support descriptif sur 20 séances précédentes','support20','MAD','technical'],
      [/resistan/,'Résistance descriptive sur 20 séances précédentes','resistance20','MAD','technical'],
      [/\bbeta\b/,'Bêta historique','beta','','market_risk'],
      [/correlation/,'Corrélation historique au MASI','correlation','','market_risk']
    ].filter(([pattern])=>pattern.test(q));
    const prospective=/demain|prochaine|predi|va (?:monter|baisser)|dois.je (?:acheter|vendre)/.test(q);
    const volume=/volume|capitaux echanges|quantite|combien.*titres echanges|transactions?|contrats?/.test(q);
    const earnings=/rnpg|resultat|benefice|minoritaires/.test(q)&&!/cours.*benefice/.test(q);
    const shares=/nombre.*actions|combien.*actions|denominateur/.test(q);
    const equity=/capitaux propres|fonds propres/.test(q);
    const evidenceMetrics=[[/chiffre d.affaires|\bca\b/,'Chiffre d’affaires','chiffre_affaires'],[/\bebe\b|\bebitda\b/,'EBE utilisé pour dette/EBITDA','excedent_brut_exploitation'],[/dettes financieres/,'Dettes financières','dettes_financieres'],[/tresorerie/,'Trésorerie-actif','tresorerie_actif'],[/dividende(?!.*rendement)/,'Dividende par action','dividende_par_action']].filter(([p])=>p.test(q));
    const unsupported=/\broic\b|\broi\b|objectif.*cours|prix cible/.test(q);
    const close=/cloture|\bcours\b|\bprix\b/.test(q);
    if(/\bttm\b|douze mois glissants|12 mois glissants|previsionnel|\bforward\b/.test(q)&&metrics.some(m=>m[4]==='fundamental')){
      lines.push('Ce ratio TTM ou prévisionnel n’est pas calculé dans Nour. Le ratio annuel ne le remplace pas. Consultez les comptes annuels et la dernière publication séparément.');
      for(const s of symbols){const row=data.symbols[s];if(row)sources.push({label:`Fiche ${s} · sources et périodes`,url:row.url});}
      return result();
    }
    if(!metrics.length&&!dates.length&&!volume&&!earnings&&!shares&&!equity&&!evidenceMetrics.length&&!unsupported&&!close)return null;
    if(prospective||/probabil|statist|frequen/.test(q))return null;
    for(const s of symbols){
      if(s==='MASI'){
        const m=data.market||{},h=data.masi_history||{},official=domains?.officialReference(m);
        lines.push(`MASI · séance ${m.masi?.asof||m.asof||'non datée'}.`);
        if(dates.length){for(const {date} of dates)lines.push(Object.hasOwn(h,date)?`Clôture du ${date} : ${fmt(h[date],'points')}.`:`Aucune clôture MASI disponible au ${date}. Aucun cours n’est interpolé.`);if(/plus haut|plus bas|ouverture|ohlc|bougie/.test(q))lines.push('Les extrêmes et l’ouverture MASI à ces dates ne sont pas fournis par cet historique de clôtures.');}
        else if(close)lines.push(`Clôture : ${fmt(m.masi?.value,'points')} · variation ${fmt(m.masi?.change_pct,'%')}.`);
        if(volume){
          const history=data.volume_history||{}, requested=dates.length?dates.map(d=>d.date):[m.asof];
          const dated=history.source?.status==='user_supplied_export_reviewed'?
            requested.map(d=>(history.records||[]).find(r=>r.session===d&&r.market==='Marché central'&&d<=data.analysis_date)):[];
          for(const r of dated.filter(Boolean)){
            lines.push(`Export historique daté · ${r.session} · Marché central : ${fmt(Number(r.turnover_mad),'MAD')} · ${fmt(r.shares,'titres échangés')} · ${fmt(r.transactions,'transactions')}. Document fourni par l’utilisateur et relu ; origine réseau non attestée. Transferts et opérations sur capital exclus. Ce total ne valide pas la décomposition par titre.`);
            sources.push({label:`Historique des volumes · ${r.session} · ligne ${r.row}`,url:'historique-volumes.html'});
          }
          if(dates.some(d=>d.date!==m.asof)){
            for(const {date} of dates)if(!(dated.find(r=>r?.session===date)))lines.push(`Le volume global au ${date} n’est pas disponible dans cet export.`);
          }
          else{lines.push(`Volume global : ${fmt(m.turnover_mad,'MAD')} · ${Number.isFinite(m.shares)?fmt(m.shares,official?'unités comptant':'titres échangés'):'titres échangés : indisponible'} · ${fmt(m.transactions,'transactions')}.`);
            if(m.transactions_quality)lines.push(`Compteur fournisseur conservé : ${fmt(m.transactions_reported)} ; date propre non attestée. Il n’est pas validé pour cette séance et n’est pas rattaché à une autre date par déduction.`);
            if(official){const o=official;lines.push(`Référence officielle du ${o.asof} : ${fmt(o.contracts,'contrats')} · capture fournie par l’utilisateur et revue manuellement. Collecte officielle automatique non établie.`);sources.push({label:'Bourse de Casablanca · volumes au comptant',url:o.source_url});}
            const a=data.market_volume_audit||{};lines.push(`Rapprochement des lignes de la séance : ${a.status==='matched'?'totaux concordants':a.status==='discrepancy'?'écart constaté':'couverture non confirmée'} · ${a.observed_lines??'—'} / ${a.expected_lines??'—'} lignes. Les fiches anciennes sont exclues de la somme.`);
            const x=data.cross_source_volume_audit||{};
            if(x.publication_scope==='validated_title_lines'){
              const total=x.totals?.retained_after||{};
              lines.push(`${official?'Total global corroboré par la référence officielle revue ; décomposition à rapprocher.':'Total global annoncé non confirmé.'} Seules les ${total.quoted??'—'} lignes détaillées sont recoupées entre deux fournisseurs : ${fmt(Number(total.turnover_mad),'MAD')} · ${fmt(total.shares,'titres échangés')}. Aucun titre manquant n’est reconstitué.`);
            }else lines.push(x.cross_source_verified?`Recoupement entre deux fournisseurs ligne par ligne : montants confirmés · quantités ${x.quantities_cross_source_verified?'également confirmées':'non recoupées sur toutes les lignes'} · séance ${x.session} · contrôle ${x.observed_at}.`:`Recoupement externe non confirmé : ${x.status||'non observé'}.`);}
        }
        if(metrics.length||earnings||equity||shares||unsupported)lines.push('Le PER global du marché et son historique ne sont pas intégrés dans Nour. Les autres ratios et indicateurs techniques demandés ne sont pas disponibles pour le MASI dans cet export; aucun chiffre n’est déduit du graphique.');
        sources.push({label:'MASI · données et graphique',url:'index.html'});continue;
      }
      const row=data.symbols[s];if(!row){lines.push(`Titre ${s} absent du référentiel.`);continue;}
      const f=row.fundamental||{},latest=f.latest_report||{},ev=f.evidence||{};
      lines.push(`${s} · ${row.name} · séance ${row.asof||'non datée'}.`);
      const lastClosed=latestClosedSession(data);
      if(lastClosed&&row.asof!==lastClosed)lines.push('Attention : dernière séance du titre différente de la dernière clôture du marché; donnée ancienne ou indisponible.');
      sources.push({label:`Fiche ${s} · ${row.asof}`,url:row.url});
      if(dates.length){
        if(data.history_files?.[s])sources.push({label:`Historique OHLCV ${s}`,url:data.history_files[s].url});
        const history=row.history_by_date||Object.fromEntries((row.close_dates_last_60||[]).map((d,i)=>[d,{c:row.close_series_last_60?.[i]}]));
        for(const {date} of dates){const bar=history[date];lines.push(bar?`Clôture du ${date} : ${fmt(bar.c,'MAD')}.`:`Clôture du ${date} indisponible dans cet export${row.history_by_date?'':' de 60 observations'}. Aucun cours n’est interpolé.`);
          if(bar&&/ohlc|ouverture|plus haut|plus bas|bougie/.test(q))lines.push(`Ouverture ${fmt(bar.o,'MAD')} · plus haut ${fmt(bar.h,'MAD')} · plus bas ${fmt(bar.l,'MAD')} · quantité ${fmt(bar.v,'titres')}.`);
        }
        if(metrics.length||earnings||equity||shares)lines.push('Les ratios et indicateurs à ces dates ne sont pas reconstruits; les valeurs actuelles ne sont pas utilisées à leur place.');
        if(volume)for(const {date} of dates)lines.push(`Quantité échangée du ${date} : ${fmt(history[date]?.v,'titres')}. Le montant MAD historique n’est pas fourni par le CSV.`);
        continue;
      }
      const requestedYears=[...q.matchAll(/\b(20\d{2})\b/g)].map(m=>Number(m[1]));
      const semesterValues=(key,prior)=>[...new Set(requestedYears.length?requestedYears:[null])].map(year=>{
        const current=latest.period_end?.endsWith('-06-30')&&(!year||latest.period_end.startsWith(String(year))),previous=year&&latest.reported_net_previous_period_end?.endsWith('-06-30')&&latest.reported_net_previous_period_end.startsWith(String(year));
        return {period:previous?latest.reported_net_previous_period_end:current?latest.period_end:year+'-06-30',value:/\bs2\b|deuxieme semestre/.test(q)?null:current?latest[key]:previous?latest[prior]:null};
      });
      const wrongYear=requestedYears.some(y=>y!==f.exercise)&&!(/semest|\bs1\b|\bs2\b/.test(q)&&earnings);
      for(const [,label,key,unit,group] of metrics){
        if(key==='pnb_mmad'&&/semestre|\bs1\b|\bs2\b/.test(q)){
          for(const x of semesterValues('revenue_millions','revenue_previous_millions'))lines.push(`PNB semestriel : ${fmt(f.semester_activity_label==='PNB'?x.value:null,'MDH')} · période ${x.period||'indisponible'}. Le PNB annuel n’est pas utilisé à sa place.`);continue;
        }
        const unavailableSemester=group==='fundamental'&&/semest|\bs1\b|\bs2\b/.test(q);
        const value=(wrongYear||unavailableSemester)&&group==='fundamental'?null:row[group]?.[key];
        lines.push(`${label} : ${fmt(value,unit)}${group==='fundamental'?` · comptes annuels ${f.exercise||'indisponibles'}`:''}.`);
        if(unavailableSemester)lines.push('Ce ratio semestriel n’est pas calculé. Le ratio annuel ne le remplace pas.');
        if(wrongYear&&group==='fundamental')lines.push('L’exercice demandé ne correspond pas à la référence disponible; aucun ratio historique n’est reconstruit.');
        if(key==='macd')lines.push(`Signal MACD : ${fmt(row.technical?.macd_signal,'MAD')}.`);
        if(key==='eps_mad')lines.push(`Dénominateur : ${f.eps_denominator||'non vérifié'}.`);
        if(key==='net_debt_ebitda'||key==='net_debt_strict_mmad'){
          lines.push(f.net_debt_method||'Périmètre de dette à consulter dans la fiche.');
          const d=f.debt_reconciliation||{};
          if(!wrongYear&&!unavailableSemester&&d.status==='unresolved')lines.push(`Rapprochement en attente : calcul ${fmt(d.calculated_mmad,'MMAD')} ; chiffre publié ${fmt(d.reported_mmad,'MMAD')} ; écart ${fmt(d.difference_mmad,'MMAD')}. Ces chiffres de contrôle ne sont pas des ratios validés.`);
          if(!wrongYear&&!unavailableSemester&&d.status==='scope_reconciled'){
            lines.push(`Périmètres rapprochés : dette calculée ${fmt(d.calculated_mmad,'MMAD')} ; indicateur élargi société ${fmt(d.reported_mmad,'MMAD')}.`);
            for(const c of d.bridge.components)lines.push(`${c.label||c.key} : ${fmt(c.value_mmad,'MMAD')}.`);
            lines.push(`Pont ${fmt(d.bridge.reconstructed_reported_mmad,'MMAD')} ; résidu ${fmt(d.bridge.residual_mmad,'MMAD')} compatible avec les arrondis du document, non imputé dans une composante. Le crédit-bail déjà inclus n’est pas ajouté une deuxième fois.`);
          }
          if(!wrongYear&&!unavailableSemester&&d.primary_review?.conclusion)lines.push(d.primary_review.conclusion);
        }
        if(key==='roe_pct')lines.push(data.definitions.roe);
        if(key==='roe_average_equity_pct')lines.push('Résultat annuel / moyenne des fonds propres de début et fin d’exercice vérifiés. Mesure complémentaire, non utilisée dans le score ni substituée au ROE de clôture.');
      }
      if(earnings){
        const semi=/semest|\bs1\b|\bs2\b/.test(q);
        if(semi){const isS2=/\bs2\b|deuxieme semestre/.test(q);
          const wantsGroup=/rnpg|part (?:du )?groupe/.test(q),wantsTotal=/total|ensemble|minoritaires compris/.test(q),wantsMinority=/minoritaires/.test(q)&&!wantsTotal;
          const hasGroup=/part (?:du )?groupe|rnpg/i.test(latest.reported_net_label||latest.accounting_basis||'')&&!/non isolee/.test(normalize(latest.accounting_basis));
          for(const requested of [...new Set(requestedYears.length?requestedYears:[null])]){
            const current=latest.period_end?.endsWith('-06-30')&&(!requested||latest.period_end.startsWith(String(requested)));
            const previous=latest.reported_net_previous_period_end?.endsWith('-06-30')&&requested&&latest.reported_net_previous_period_end.startsWith(String(requested));
            const ok=!isS2&&(current||previous),period=previous?latest.reported_net_previous_period_end:latest.period_end,value=previous?latest.reported_net_previous_millions:latest.reported_net_millions;
            if(ok&&wantsGroup&&!hasGroup)lines.push('Résultat net part du groupe de ce semestre : indisponible. Le résultat total publié ne le remplace pas.');
            const selected=wantsMinority?(previous?null:latest.reported_minority_net_millions):wantsTotal?(previous?null:latest.reported_total_net_millions):value;
            const label=wantsMinority?'Résultat des minoritaires':wantsTotal?'Résultat net consolidé total':latest.reported_net_label||(hasGroup?'Résultat net part du groupe':'Résultat publié');
            lines.push(ok?`${label} : ${fmt(selected,'MDH')} · période ${period} · ${latest.accounting_basis||'périmètre non précisé'}${previous?' · comparatif publié dans le dernier rapport':''}.`:`Résultat de ce semestre${requested?' '+requested:''} indisponible dans cet export.`);
          }
        }else {const total=/total|ensemble|minoritaires/.test(q),social=/social|individuel/.test(q),group=/rnpg|part (?:du )?groupe/.test(q),specific=total||social||group;
          const e=total?ev.resultat_net_total:social?ev.resultat_net_social:group?ev.resultat_net_part_groupe:null;
          lines.push(`${total?'Résultat annuel total demandé':social?'Résultat annuel social demandé':group?'Résultat annuel part du groupe demandé':'Résultat annuel retenu'} : ${fmt(wrongYear?null:specific?e?.value:f.earnings_mmad,'MDH')} · exercice ${f.exercise||'indisponible'} · ${e?.accounting_basis||f.accounting_basis||'périmètre non précisé'}.`);if(specific&&!e)lines.push('Le résultat retenu pour le BPA ne remplace pas un résultat absent dans le périmètre demandé.');}
      }
      if(equity){const total=/totaux|total|minoritaires/.test(q),social=/sociau|social|individuel/.test(q),group=/part (?:du )?groupe/.test(q),e=total?ev.capitaux_propres_total:social?ev.capitaux_propres_sociaux:group?ev.capitaux_propres_part_groupe:ev.capitaux_propres_part_groupe||ev.capitaux_propres_sociaux;lines.push(`Capitaux propres${total?' totaux demandés':social?' sociaux demandés':group?' part du groupe demandés':''} : ${fmt(wrongYear||/semest|\bs1\b|\bs2\b/.test(q)?null:e?.value,'MDH')} · comptes annuels ${f.exercise||'indisponibles'} · ${e?.accounting_basis||f.accounting_basis||'périmètre non précisé'}.`);}
      for(const [,label,key] of evidenceMetrics){const e=ev[key];const semi=/semest|\bs1\b|\bs2\b/.test(q);
        if(semi){
          const isActivity=key==='chiffre_affaires',financial=f.net_debt_method?.startsWith('Non calculé pour cet établissement financier');
          for(const x of semesterValues('revenue_millions','revenue_previous_millions')){
            lines.push(`${label} semestriel : ${fmt(isActivity&&f.semester_activity_label!=='PNB'&&!financial?x.value:null,'MDH')} · période ${x.period||'indisponible'}.`);
            if(x.value!=null&&isActivity&&financial&&f.semester_activity_label!=='PNB')lines.push(`Montant d’activité semestrielle importé : ${fmt(x.value,'MDH')}. L’étiquette CA de cet import financier ne suffit pas à confirmer sa nature; consulter le document.`);
          }
        }else lines.push(`${label} : ${fmt(wrongYear?null:e?.value,key==='dividende_par_action'?'MAD/action':'MDH')} · exercice ${f.exercise||'indisponible'}${e?.page?' · page '+e.page:''}.`);
        if(e?.note)lines.push(e.note);
      }
      if(shares){
        for(const key of ['nombre_actions_retenu_pour_le_bpa','nombre_actions_existant','nombre_actions','nombre_actions_au_rapport','nombre_actions_annuel_verifie'])if(ev[key]){
          const e=ev[key];lines.push(`Actions · ${key==='nombre_actions_retenu_pour_le_bpa'?'moyenne pondérée publiée':'référence annuelle'} : ${fmt(wrongYear?null:e.value,'actions')} · page ${e.page}. ${e.note||''}`);
        }
        if(!Object.keys(ev).some(k=>k.startsWith('nombre_actions')))lines.push('Nombre d’actions vérifié : indisponible.');
        lines.push(`BPA : ${f.eps_denominator||'dénominateur non disponible'}. Valeur comptable : ${f.book_denominator||'dénominateur non disponible'}.`);
      }
      if(volume)lines.push(`Volume de la dernière séance du titre (${row.asof||'non datée'}) : ${fmt(row.day_turnover_mad_actual,'MAD')} · ${fmt(row.day_shares,'titres échangés')}.`);
      if(close)lines.push(quoteLine(row)+'.');
      if(unsupported)lines.push('Le ROIC, le ROI et les objectifs de cours ne sont pas calculés dans Nour. Aucune valeur n’est reprise du moteur principal comme résultat Nour.');
      if(metrics.some(m=>m[4]==='fundamental')||earnings||equity||shares||evidenceMetrics.length){
        lines.push(`Vérification annuelle : ${validationLabel(f.validation_status)}. Le semestre n’est pas annualisé; PNB et chiffre d’affaires restent distincts.`);
        if(latest.period_end)lines.push(`Dernière publication : ${latest.period_end} · ${validationLabel(latest.validation_status)}.`);
        const warnings=[latest.note||'',...(f.warnings||[])].filter(Boolean);if(warnings.length)lines.push('Réserves à lire :\n'+warnings.join('\n'));
        if(f.document_url)sources.push({label:`${s} · comptes annuels`,url:f.document_url});
        if(latest.document_url)sources.push({label:`${s} · dernière publication`,url:latest.document_url});
      }
      if(metrics.some(m=>m[4]==='technical'))lines.push('Les niveaux décrivent les observations disponibles; ils ne valident pas une probabilité de franchissement ou de maintien.');
      if(/(?:apres|au.dessus|au.dessous|a partir).*?\d/.test(q))lines.push('Aucun scénario conditionnel n’a été calculé au seuil mentionné dans votre question; les niveaux ci-dessus sont ceux de la fiche publiée.');
    }
    return result();
  }
  function titleOverview(data,symbols){
    if(!symbols.length||symbols.includes('MASI'))return null;
    const lines=[`Synthèse complète Nour · analyse du ${data.analysis_date}.`],sources=[];
    for(const symbol of symbols){
      const row=data.symbols[symbol];if(!row)continue;
      const f=row.fundamental||{},t=row.technical||{},latest=f.latest_report||{},risk=row.market_risk||{},tail=risk.tail_risk||{},liq=row.liquidity||{},guide=row.sector_guidance||{};
      lines.push(`${symbol} · ${row.name} · ${row.sector||'secteur non renseigné'}`);
      lines.push(`Marché · séance ${row.asof||'indisponible'}\n${quoteLine(row)}.\nQuantité : ${fmt(row.day_shares,'titres')} · montant échangé : ${fmt(row.day_turnover_mad_actual,'MAD')}.`);
      lines.push(`Technique · ${t.sessions??0} séances utilisées\nRSI 14 : ${fmt(t.rsi14)} · MM20 : ${fmt(t.sma20,'MAD')} · MM50 : ${fmt(t.sma50,'MAD')} · MM200 : ${fmt(t.sma200,'MAD')}.\nEMA20 : ${fmt(t.ema20,'MAD')} · EMA50 : ${fmt(t.ema50,'MAD')}.\nMACD : ${fmt(t.macd,'MAD')} · signal : ${fmt(t.macd_signal,'MAD')}.\nBollinger 20/2 : ${fmt(t.bollinger_lower)} à ${fmt(t.bollinger_upper)} MAD.\nATR 14 Wilder : ${fmt(t.atr14_wilder,'MAD')} · ATR 14 moyenne simple : ${fmt(t.atr14,'MAD')}.\nSupport / résistance des 20 séances précédentes : ${fmt(t.support20)} / ${fmt(t.resistance20)} MAD.`);
      lines.push(`Comptes annuels ${f.exercise||'indisponibles'} · fin de période ${f.period_end||'non renseignée'}\nPérimètre : ${f.accounting_basis||'non renseigné'} · devise ${f.currency||'non renseignée'}.\nRésultat annuel retenu : ${fmt(f.earnings_mmad,'MMAD')} · BPA : ${fmt(f.eps_mad,'MAD')}.\nPER : ${fmt(f.pe)} · P/B : ${fmt(f.pb)} · ROE de clôture : ${fmt(f.roe_pct,'%')}.\nPNB : ${fmt(f.pnb_mmad,'MMAD')} · croissance du CA : ${fmt(f.revenue_growth_pct,'%')}.\nDette nette stricte : ${fmt(f.net_debt_strict_mmad,'MMAD')} · dette nette / EBE : ${fmt(f.net_debt_ebitda)}.\nBPA : ${f.eps_denominator||'dénominateur non vérifié'}.\nVérification annuelle : ${validationLabel(f.validation_status)}.`);
      if(latest.period_end)lines.push(`Dernière publication · période ${latest.period_end}, distincte des comptes annuels\nPérimètre : ${latest.accounting_basis||'non renseigné'} · ${latest.reported_net_label||'résultat publié'} : ${fmt(latest.reported_net_millions,'millions '+(latest.currency||'MAD'))}.\nVérification : ${validationLabel(latest.validation_status)}. Le semestre n’est pas annualisé.`);
      else lines.push('Dernière publication : indisponible. Aucun semestre n’est déduit des comptes annuels.');
      lines.push(`Risques historiques · état ${risk.status||'indisponible'} · ${risk.paired_returns??0} rendements appariés\nBêta : ${fmt(risk.beta)} · corrélation au MASI : ${fmt(risk.correlation)} · volatilité annualisée : ${fmt(risk.volatility_pct,'%')}.\nDrawdown : ${fmt(risk.drawdown_pct,'%')} · VaR historique 95 % sur une séance : ${fmt(tail.var95_loss_pct,'%')} · CVaR : ${fmt(tail.cvar95_loss_pct,'%')}.\nLiquidité médiane : ${liq.ready?fmt(liq.median_turnover_mad_estimated,'MAD estimés'):'indisponible'}.\n${risk.note||'Les risques non calculés restent indisponibles.'}\n${tail.note||'Pas de mesure de perte future garantie.'}`);
      if(guide.metrics_to_verify?.length)lines.push(`Lecture métier · ${guide.family||row.sector}\nPoints à vérifier dans les publications : ${guide.metrics_to_verify.join(', ')}. ${guide.note||'Ces points ne sont pas des chiffres disponibles.'}`);
      const warnings=[latest.note,...(f.warnings||[]),...(row.quality?.issues||[])].filter(Boolean);
      lines.push(`Qualité et réserves · ${row.decision||'indisponible'}\n${warnings.length?warnings.join('\n'):'Aucune réserve supplémentaire dans cet export ; cela ne certifie pas les comptes.'}`);
      const debt=f.debt_reconciliation||{};
      if(debt.status==='unresolved')lines.push(`Dette non rapprochée : calcul ${fmt(debt.calculated_mmad,'MMAD')}, publication ${fmt(debt.reported_mmad,'MMAD')}, écart ${fmt(debt.difference_mmad,'MMAD')}. Ratios concernés suspendus ; aucun arbitrage automatique.`);
      lines.push('Lecture des méthodes · Les ratios ci-dessus sont annuels, pas des ratios TTM reconstruits. Les cours ne sont pas ajustés aux opérations sur titres. Sources, dates, périmètres et méthodes doivent être identiques pour comparer deux plateformes. Aucun objectif de cours ni probabilité de prochaine séance n’est déduit de cette synthèse.');
      sources.push({label:`Fiche ${symbol} · ${row.asof}`,url:row.url});
      if(f.document_url)sources.push({label:`${symbol} · comptes annuels ${f.exercise||''}`,url:f.document_url});
      if(latest.document_url)sources.push({label:`${symbol} · publication ${latest.period_end||''}`,url:latest.document_url});
      for(const [key,e] of Object.entries(f.evidence||{})){
        if(!e||!Number.isInteger(e.page)||e.page<=0)continue;
        const url=e.document_url||f.document_url;
        if(url&&validURL(url))sources.push({label:`${symbol} · ${key} · page PDF ${e.page}`,url:url.split('#')[0]+'#page='+e.page});
      }
    }
    return {text:lines.join('\n\n'),sources,symbols,mode:'local',domain:'overview'};
  }
  function baseAnswer(question,data,fallback){
    const q=normalize(question), symbols=symbolsFor(question,data,fallback), sources=[];
    const precise=preciseAnswer(question,data,symbols);if(precise)return precise;
    const lines=[`Données Nour · analyse du ${data.analysis_date}.`];
    const probability=/probabil|statist|frequen|prochaine|demain|predi|acheter|vendre/.test(q);
    const fundamental=/fondament|\bper\b|\bbpa\b|\bp\/b\b|\broe\b|resultat|benefice|semestre|dette|pnb|capital/.test(q);
    const score=/score|note/.test(q);
    const macro=/macro|international|petrole|brent|devis|dollar|s&p|cac 40|dow jones|nikkei/.test(q);
    if(!probability&&!fundamental&&!score&&!macro&&!/resume|resum|bilan|synthese|historique|masi/.test(q))return {
      text:`Données Nour · analyse du ${data.analysis_date}.\n\nJe ne reconnais pas assez précisément cette question. Précisez le titre et la mesure, par exemple « PER JET », « RSI ADI », « volume global MASI » ou « MASI le 31/03/2026 ».`,sources:[],symbols,mode:'local'};
    if(macro){
      for(const group of data.macro?.groups||[])for(const row of group.rows||[]){
        lines.push(`${row.name} : ${fmt(row.value,row.unit)} · observation ${row.observed_at||'non datée'} · état ${row.state||'indisponible'}.`);
        if(row.source_url)sources.push({label:row.name+' · '+row.source,url:row.source_url});
      }
      if(!(data.macro?.groups||[]).length)lines.push('Observations internationales indisponibles.');
      lines.push('Les dates et délais diffèrent selon les marchés. Aucune causalité ni influence sur le score n’est déduite de ces observations.');
      sources.push({label:'Macro / International',url:'macro.html'});
      return {text:lines.join('\n\n'),sources,symbols,mode:'local'};
    }
    for(const s of symbols){
      if(s==='MASI'){
        const m=data.market?.masi||{}, hist=data.masi_history||{}, dates=Object.keys(hist).sort(), d=dateIn(question);
        lines.push(`MASI : ${fmt(m.value,'points')} · séance ${m.asof||data.market?.asof||'non datée'} · variation ${fmt(m.change_pct,'%')}.`);
        lines.push(`Historique disponible : ${dates[0]||'—'} → ${dates.at(-1)||'—'} · ${dates.length} séances.`);
        if(d)lines.push(Object.hasOwn(hist,d)?`Clôture du ${d} : ${fmt(hist[d],'points')}.`:`Aucune clôture MASI disponible au ${d}. Aucun cours n’est interpolé.`);
        if(probability||/support|resistan/.test(q))lines.push('Un ancien niveau peut servir de zone à examiner. Nour ne dispose pas ici d’une probabilité validée de tenue du support à la prochaine séance. Le laboratoire permet d’explorer des fréquences historiques, avec effectifs et frais.');
        if(fundamental)lines.push('Le MASI est un indice : pas de BPA, de bénéfice part du groupe ou de PER d’entreprise dans cette fiche.');
        if(score)lines.push('Aucun score prospectif MASI validé n’est disponible. L’historique de cours ne constitue pas un historique de scores publiés.');
        sources.push({label:'MASI · données et graphique',url:'index.html'},{label:'Laboratoire historique',url:'recherche.html'});
        continue;
      }
      const row=data.symbols[s];
      if(!row){lines.push(`Le titre ${s} est absent du référentiel Nour.`);continue;}
      const f=row.fundamental||{}, t=row.technical||{}, cs=row.canonical_score||{}, latest=f.latest_report||{};
      lines.push(`${s} · ${row.name}\n${quoteLine(row)} · séance ${row.asof||'non datée'}. ${row.price_observation?'Statut des calculs':'Statut des données'} : ${row.decision||'indisponible'}.`);
      if(fundamental){
        lines.push(`Comptes annuels ${f.exercise||'indisponibles'} · ${f.accounting_basis||'périmètre non précisé'} · ${validationLabel(f.validation_status)}.\nBPA : ${fmt(f.eps_mad,'MAD')} · PER : ${fmt(f.pe)} · P/B : ${fmt(f.pb)} · ROE : ${fmt(f.roe_pct,'%')}.\nDette nette / EBITDA : ${fmt(f.net_debt_ebitda)} · PNB : ${fmt(f.pnb_mmad,'MDH')}.`);
        if(latest.period_end)lines.push(`Dernière publication : ${latest.period_end} · ${latest.accounting_basis||'périmètre non précisé'}.\n${latest.reported_net_label||'Résultat publié'} : ${fmt(latest.reported_net_millions,'millions '+(latest.currency||'MAD'))}.\nVérification : ${validationLabel(latest.validation_status)} · pages ${latest.pages||'non renseignées'}.`);
        const warnings=[latest.note||'',...(f.warnings||[])].filter(Boolean);
        if(warnings.length)lines.push('Réserves à lire :\n'+warnings.join('\n'));
        lines.push('Un ratio absent reste indisponible. Le semestre n’est pas annualisé; PNB et chiffre d’affaires restent distincts.');
      }else if(probability){
        const stats=row.historical_statistics||{}, horizons=stats.horizons||[];
        if(!horizons.length)lines.push('Statistiques historiques indisponibles : '+(stats.reason||'aucun horizon statistique validé dans cet export.'));
        for(const h of horizons)lines.push(`${h.horizon_sessions} séance(s) : ${h.observations} observations · fréquence de rendements positifs ${fmt(h.positive_frequency_pct,'%')} · médiane ${fmt(h.median_return_pct,'%')} · état ${h.state}.`);
        lines.push(stats.note||data.definitions.probability);
      }else if(score){
        lines.push(`Score descriptif : ${fmt(cs.value)} / 100 · couverture ${fmt(cs.coverage_pct,'%')} · état ${cs.state||'indisponible'} · version ${cs.version||'—'}.`);
        for(const [name,c] of Object.entries(cs.contributors||{}))lines.push(`${name} : ${fmt(c.points)} points / poids ${fmt(c.weight)}.`);
        lines.push(data.definitions.score);
      }else{
        lines.push(`Score descriptif : ${fmt(cs.value)} / 100 · ${cs.state||'indisponible'}.\nRSI 14 : ${fmt(t.rsi14)} · MM20 : ${fmt(t.sma20,'MAD')}.\nSupport / résistance descriptifs : ${fmt(t.support20)} / ${fmt(t.resistance20)} MAD.\nPER annuel : ${fmt(f.pe)} · dette nette / EBITDA : ${fmt(f.net_debt_ebitda)}.`);
        lines.push('Les niveaux techniques décrivent les séances disponibles; ils ne prédisent aucune trajectoire.');
      }
      sources.push({label:`Fiche ${s} · ${row.asof}`,url:row.url});
      if(fundamental){if(f.document_url)sources.push({label:`${s} · comptes annuels`,url:f.document_url});if(latest.document_url)sources.push({label:`${s} · dernière publication`,url:latest.document_url});}
    }
    if(probability)lines.push(data.definitions.probability);
    return {text:lines.join('\n\n'),sources,symbols,mode:'local'};
  }
  function localAnswer(question,data,fallback,state={}){
    if(state.queryQuestion&&/^\s*et\b/i.test(normalize(question))&&!symbolsFor(question,data,null,false).length)question=state.queryQuestion+' '+question;
    const prepared=prepareQuestion(question,data,fallback,state);
    question=prepared.question;
    const symbols=prepared.symbols;
    const accounting=domains?.accountingAnswer?.(question,data,symbols,state);
    if(accounting)return {...accounting,resolvedQuestion:question};
    const guard=preciseAnswer(question,data,symbols,true);
    if(guard)return guard;
    const q=normalize(question),dates=datesIn(question);
    if(!dates.length&&/releves|chiffres documentes|donnees publiees|trafic|carnet.*command|production|capex|investissement|cash.cost|aisc|cout.*(?:minier|production)|charges? (?:comptables|externes)|flux.*(?:investissement|tresorerie)/.test(q)){
      const business=domains?.answer(question,data,symbols,state);if(business?.domain==='business')return business;
    }
    for(const [p,allowed] of [[/\brsi\s*(\d+)\b/,[14]],[/\b(?:mm|sma)\s*(\d+)\b/,[20,50,200]],[/\bema\s*(\d+)\b/,[20,50]]]){const m=q.match(p);if(m&&!allowed.includes(Number(m[1])))return {text:'Cette période d’indicateur n’est pas implémentée dans les fiches Nour. RSI : 14; moyennes simples : 20, 50 et 200 séances; EMA : 20 et 50 séances.',sources:[],symbols,mode:'local'};}
    if(/\b(?:le|au|du)\s+\d{1,2}\s+[a-z]+\s+20\d{2}\b/.test(q)&&!dates.length)return {text:'Utilisez la date au format JJ/MM/AAAA ou AAAA-MM-JJ pour une lecture historique précise.',sources:[],symbols,mode:'local'};
    if(dates.length&&/risque|beta|correlation|volatil|drawdown|\bc?var(?:95)?\b|value at risk|expected shortfall|score|\bper\b|\brsi\b|\b(?:mm|sma|ema)\s*\d+|macd|bollinger|\batr\b|laboratoire|backtest/.test(q)&&!/publication|actualite|radar/.test(q))return {text:`Données Nour · analyse du ${data.analysis_date}.\n\nCette mesure n’est pas reconstruite aux dates demandées. Les valeurs actuelles ne remplacent pas un indicateur historique absent.`,sources:[],symbols,mode:'local'};
    const normalizedDates=question.replace(/\b(20\d{2}-\d{2}-\d{2}|\d{1,2}\/\d{1,2}\/(?:20\d{2}|\d{2}))\b/g,m=>dateIn(m)||m);
    if(dates.length&&!/cloture|cours|prix|masi|ohlc|ouverture|plus haut|plus bas|bougie|volume|quantite|briefing|publication|actualite|radar|macro|international|brent|cuivre|charbon|usd|eur|dollar|vix|nikkei|cac 40|s&p|\bfed\b|\bbce\b|\bhcp\b/.test(q))return {
      text:`Données Nour · analyse du ${data.analysis_date}.\n\nCette mesure n’est pas reconstruite aux dates demandées. Les valeurs actuelles ne remplacent pas un indicateur historique absent.`,sources:[],symbols,mode:'local'};
    const datedHistory=dates.length&&!/briefing|publication|actualite|radar|macro|international|brent|cuivre|charbon|usd|eur|dollar|vix|nikkei|cac 40|s&p|\bfed\b|\bbce\b|\bhcp\b/.test(q);
    const namedMacro=/brent|petrole|cuivre|charbon|vix|dxy|indice dollar|usd\s*\/\s*mad|eur\s*\/\s*mad|dollar.*dirham|euro.*dirham|s&p|sp ?500|cac\s*40|dow jones|nikkei/.test(q)&&!/actualite|radar|publication|fonction|capacit/.test(q);
    const comprehensive=!dates.length&&symbols.some(s=>s!=='MASI')&&/synthese|analyse complete|dossier complet|vue globale|vue d.ensemble|bilan complet/.test(q)&&!/briefing|edition/.test(q);
    const selection=!dates.length&&!prepared.explicitSymbols.length&&queries?.select(data,question);
    const families=[[/\bper\b|\bbpa\b|p\s*\/\s*b|\broe\b|rnpg|dette|fondamentaux/,'fondamentaux'],[/rsi|\b(?:mm|ema|sma)\s*\d|macd|bollinger|technique/,'technique'],[/risques?|\bc?var(?:95)?\b|beta|correlation|volatilite|drawdown/,'risques'],[/actualites|nouvelles|radar/,'actualités'],[/qualite|conflits|fiabilite/,'qualité'],[/cours|cloture|prix|volume|quantite/,'cours']].filter(([p])=>p.test(q));
    let composed=null;
    if(!selection&&!state._composing&&!dates.length&&!comprehensive&&families.length>1&&!/pourquoi|comment|explique|compare|comparaison|secteur|semestr|\bs[12]\b|\b20\d{2}\b/.test(q)){
      const parts=families.map(([,label])=>{
        const metricNames=queries.metrics(question,data.knowledge?.metric_catalog||[]).filter(m=>(label==='fondamentaux'?m.domain==='fundamentals':label==='technique'?m.domain==='technical':label==='risques'?m.domain==='risk':label==='cours'?m.domain==='market':false)).map(m=>m.id==='pe'?'PER':m.id==='eps'?'BPA':m.label);
        const focused=(metricNames.length?metricNames.join(', '):label==='cours'&&/volume|quantite/.test(q)?'cours et volume':label)+' '+symbols.join(' ');
        return localAnswer(focused,data,fallback,{_composing:true});
      });
      const header=`Données Nour · analyse du ${data.analysis_date}.`,sources=[...new Map(parts.flatMap(a=>a.sources).map(s=>[s.url,s])).values()];
      composed={text:header+'\n\n'+parts.map((a,i)=>{
        let text=a.text.replace(header,'').trim();
        for(const s of symbols){const label=data.symbols[s]?.history_readiness?.label;if(label)text=text.replaceAll('\n\nQualité historique : '+label+'.','');}
        return families[i][1]+'\n'+text;
      }).join('\n\n'),sources,symbols,mode:'local',domain:'overview'};
    }
    const statusQuestion=!dates.length&&symbols.some(s=>data.symbols[s]?.issuer_status)&&/cotation|cotee?s?\b|radie|suspend|derniers? comptes|retard.*publication/.test(q)&&!/\bper\b|\bbpa\b|\broe\b|dette/.test(q);
    const statusAnswer=statusQuestion?{text:`Données Nour · analyse du ${data.analysis_date}.`,sources:[],symbols,mode:'local',domain:'quality'}:null;
    const answer=statusAnswer||(selection&&queries.renderSelection(selection,data))||composed||(comprehensive&&titleOverview(data,symbols))||(namedMacro&&preciseAnswer(question,data,symbols))||(!datedHistory&&queries?.facts(question,data,symbols))||(!datedHistory&&domains?.answer(normalizedDates,data,symbols,{...state,explicitSymbols:prepared.explicitSymbols}))||baseAnswer(question,data,fallback);
    if(comprehensive&&/actualites|nouvelles|radar/.test(q)){const extra=domains.answer('actualités '+symbols.join(' '),data,symbols);if(extra){answer.text+='\n\n'+extra.text;answer.sources.push(...extra.sources);}}
    if(!answer.domain)answer.domain=/fondament|\bper\b|\bbpa\b|\broe\b|\bp\/b\b|rnpg|resultat|minoritaires|dette|pnb|chiffre d.affaires|capital|dividende/.test(q)?'fundamentals':/rsi|\bmm\s*\d|sma|macd|atr|support|resistan/.test(q)?'technical':/macro|international|brent|cuivre|charbon|dollar|vix|nikkei|cac 40|s&p/.test(q)?'macro':'market';
    if(/demain|prochaine seance|va (?:monter|baisser)/.test(q)&&!answer.text.includes(data.definitions.probability))answer.text+='\n\n'+data.definitions.probability;
    for(const s of answer.symbols||[]){const row=data.symbols?.[s];if(!row)continue;
      if(row.issuer_status){const st=row.issuer_status;answer.text+='\n\n'+s+' · '+st.label+(answer.text.includes(st.reason)?'':'\n'+st.reason)+'\nDernier dépôt identifié : '+(st.last_known_filing_date||'non renseigné')+' ; période '+(st.last_known_financial_period||'non renseignée')+'.';for(const source of st.sources||[])answer.sources.push({label:s+' · '+source.label,url:source.url});}
      if(row.history_readiness?.label)answer.text+='\n\nQualité historique : '+row.history_readiness.label+'.';
      for(const c of row.collection_conflicts||[])answer.text+='\nCollecte '+s+' · '+c.session+' : conflit sur '+(c.fields||[]).join(', ')+'. Historique conservé ; rapprochement requis.';
    }
    answer.context={domain:answer.domain,symbols:answer.symbols.slice(),period:answer.domain==='fundamentals'?prepared.period:null,dates:prepared.dates.slice(),labFilters:answer.labFilters,measure:prepared.measure,queryQuestion:selection?question:null};
    answer.resolvedQuestion=question;
    if(prepared.inherited)answer.text+='\n\nContexte conservé : '+[...(prepared.period?.semester?[prepared.period.semester]:[]),...(prepared.period?.years||[]),...prepared.dates].join(' · ')+'.';
    return domains?.decorate(question,data,answer)||answer;
  }
  const api={localAnswer,symbolsFor,dateIn,datesIn,validURL,parseHistory,prepareQuestion,createTabAccess};
  if(typeof module==='object'&&module.exports)module.exports=api;
  if(!root?.document)return;
  const doc=root.document, dialog=doc.getElementById('assistant-dialog');
  if(!dialog)return;
  const el=id=>doc.getElementById('assistant-'+id), prefix=dialog.dataset.prefix||'';
  let data=null, loading=null, config={endpoint:null}, busy=false, controller=null, generation=0, conversation={}, privateCode=null,rememberedUntil=0;
  const tabAccess=createTabAccess(()=>root.sessionStorage);
  function restoreAccess(){
    const saved=config.endpoint?tabAccess.read(config.endpoint):null;
    if(saved){privateCode=saved.code;rememberedUntil=saved.expiresAt;el('remember').checked=true;}
    else if(rememberedUntil){privateCode=null;rememberedUntil=0;el('remember').checked=false;}
  }
  function rememberAccess(){
    if(!el('remember').checked){tabAccess.clear();rememberedUntil=0;return;}
    if(!privateCode)return;
    const saved=tabAccess.save(privateCode,config.endpoint);
    if(saved)rememberedUntil=saved.expiresAt;
    else{rememberedUntil=0;el('remember').checked=false;el('remember-help').textContent='Mémorisation bloquée dans ce navigateur : le code reste utilisable dans cette page uniquement.';}
  }
  function showAccessState(){
    const enabled=el('ai').checked;
    el('access-option').hidden=!enabled||Boolean(privateCode);
    el('access-active').hidden=!enabled||!privateCode;
    el('remember-option').hidden=!enabled;
    el('access-scope').textContent=rememberedUntil?'Accès IA conservé dans cet onglet (8 h maximum).':'Accès IA actif pour cette page.';
  }
  async function loadHistory(question,symbols){
    if(!datesIn(question).length||/actualite|radar|briefing|publication/.test(normalize(question)))return;
    for(const s of symbols){
      const row=data.symbols[s],file=data.history_files?.[s];if(!row||row.history_by_date||!file)continue;
      const url=validURL(file.url,prefix);if(!url||!root.crypto?.subtle)throw new Error('Historique complet non vérifiable dans ce navigateur. Consultez le graphique ou le CSV.');
      const response=await root.fetch(url,{cache:'no-cache'});if(!response.ok)throw new Error('Historique du titre indisponible.');
      const bytes=await response.arrayBuffer(),hash=[...new Uint8Array(await root.crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');
      if(hash!==file.sha256)throw new Error('La publication a changé pendant la lecture. Rechargez la page pour conserver des données cohérentes.');
      row.history_by_date=parseHistory(new TextDecoder().decode(bytes),s,data.analysis_date);
    }
  }
  function message(role,text,sources=[],mode='local'){
    const box=doc.createElement('article');box.className='assistant-message';box.dataset.role=role;
    const label=doc.createElement('small');label.textContent=role==='user'?'Vous':mode==='llm'?'Explication IA · à vérifier avec les sources':'Nour · lecture des données';
    const p=doc.createElement('p');p.textContent=text;box.append(label,p);
    if(sources.length){const links=doc.createElement('div');links.className='assistant-sources';
      const seen=new Set();for(const source of sources){const url=validURL(source.url,prefix);if(!url||seen.has(url))continue;seen.add(url);
        const a=doc.createElement('a');a.href=url;a.textContent=source.label;if(url.startsWith('https:')){a.target='_blank';a.rel='noopener noreferrer';}links.append(a);}box.append(links);}
    el('messages').append(box);box.scrollIntoView({block:'start'});
  }
  async function loadData(){
    if(data)return;
    el('status').textContent='Chargement des données datées…';
    const response=await root.fetch(prefix+'assistant-data.json',{cache:'no-cache'});
    if(!response.ok)throw new Error('Données de l’assistant indisponibles. Les fiches restent consultables.');
    const snapshot=await response.json();
    if(snapshot.schema_version!=='nour-assistant-data-v1'||!snapshot.symbols)throw new Error('Format des données non reconnu.');
    data=snapshot;
    for(const [s,row] of Object.entries(data.symbols)){const option=doc.createElement('option');option.value=s;option.textContent=`${s} · ${row.name}`;el('symbol').append(option);}
    const current=root.location.pathname.match(/\/titres\/([A-Z0-9]{2,5})\.html$/)?.[1];
    if(current&&data.symbols[current])el('symbol').value=current;
    try{const res=await root.fetch(prefix+'assistant-config.json',{cache:'no-cache'});if(res.ok)config=await res.json();}
    catch{config={endpoint:null};}
    const trustedEndpoint='https://bvc-nour-assistant.abdmoutalib207.workers.dev/api/assistant';
    if(config.endpoint===trustedEndpoint){
      restoreAccess();showAccessState();
      el('ai-option').hidden=false;
      el('ai-label').textContent='Utiliser l’IA Cloudflare (Mistral) : envoi volontaire de la question et des données publiques sélectionnées.';
    }else config.endpoint=null;
    message('assistant',`Données chargées · analyse du ${data.analysis_date}. Je couvre ${data.knowledge?.capabilities?.length||0} domaines de Nour : comptes, graphiques, laboratoire, risques, actualités et autres fonctions. Cliquez sur « Toutes les fonctions » pour les exemples. Mode local : lecture déterministe des données. Mode IA facultatif : explication générée par Cloudflare/Mistral après activation et code privé. Les chiffres sourcés Nour restent la référence.`);
    el('status').textContent='Conversation conservée uniquement en mémoire dans cette page.';
  }
  function load(){
    if(loading)return loading;
    loading=loadData().catch(error=>{loading=null;throw error;});
    return loading;
  }
  function resetBusy(){busy=false;el('send').disabled=false;el('symbol').disabled=false;el('ai').disabled=false;}
  async function submit(question){
    if(busy)return;question=question.trim();if(!question)return;
    if(question.length>1200){el('status').textContent='Question limitée à 1 200 caractères.';return;}
    busy=true;el('send').disabled=true;el('symbol').disabled=true;el('ai').disabled=true;
    const epoch=generation;
    try{
      await load();if(epoch!==generation)return;message('user',question);el('question').value='';
      const prepared=prepareQuestion(question,data,el('symbol').value,conversation);
      await loadHistory(prepared.question,prepared.symbols);
      if(epoch!==generation)return;
      const answer=localAnswer(question,data,el('symbol').value,conversation);
      conversation=answer.context||{};
      if(answer.symbols.length===1&&(answer.symbols[0]==='MASI'||data.symbols[answer.symbols[0]]))el('symbol').value=answer.symbols[0];
      if(el('ai').checked&&config.endpoint){
        restoreAccess();showAccessState();
        const secret=privateCode||el('access').value.trim();
        if(secret.length<20||secret.length>200)throw new Error('Renseignez votre code privé Cloudflare (20 à 200 caractères).');
        el('status').textContent='Explication IA en cours…';controller=new AbortController();const timeout=setTimeout(()=>controller?.abort(),55000);
        let res;try{res=await root.fetch(config.endpoint,{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+secret},credentials:'omit',signal:controller.signal,
          body:JSON.stringify({question:answer.resolvedQuestion||question,symbols:answer.symbols,consent:true,snapshot_id:data.llm_snapshot_id})});}finally{clearTimeout(timeout);}
        const result=await res.json();
        if(res.status===401||res.status===403){
          privateCode=null;rememberedUntil=0;tabAccess.clear();el('access').value='';showAccessState();
          throw new Error('Code Cloudflare refusé. Saisissez-le à nouveau.');
        }
        if(result.snapshot_id&&data.llm_snapshot_id&&result.snapshot_id!==data.llm_snapshot_id)throw new Error('Les données ont changé pendant la conversation. Rechargez la page pour conserver des réponses cohérentes.');
        if(!res.ok||result.mode!=='llm'||typeof result.text!=='string')throw new Error(result.error||'Le fournisseur IA n’a pas répondu.');
        if(epoch!==generation)return;
        privateCode=secret;rememberAccess();el('access').value='';showAccessState();
        message('assistant',result.text,result.sources||answer.sources,'llm');
        message('assistant','Référence chiffrée Nour (distincte du texte IA) :\n\n'+answer.text,answer.sources);
      }else if(epoch===generation)message('assistant',answer.text,answer.sources);
      if(epoch===generation)el('status').textContent='Réponse datée. Consultez les sources et réserves avant toute décision.';
    }catch(error){if(epoch===generation){
      if(data){const fallback=localAnswer(question,data,el('symbol').value,conversation);message('assistant','Consultation locale Nour · aucune réponse IA produite :\n\n'+fallback.text,fallback.sources);}
      message('assistant',error.name==='AbortError'?'Délai IA dépassé. Désactivez le mode IA pour lire les données locales.':error.message);el('status').textContent='Réponse indisponible; aucun chiffre n’a été inventé.';}}
    finally{if(epoch===generation){controller=null;resetBusy();if(dialog.open)el('question').focus();}}
  }
  el('open').hidden=false;
  el('open').addEventListener('click',async()=>{dialog.showModal();el('question').focus();try{await load();restoreAccess();showAccessState();}catch(error){message('assistant',error.message);el('status').textContent='Chargement impossible.';}});
  el('close').addEventListener('click',()=>dialog.close());
  // Optional sessionStorage survives refresh/navigation in this tab. No
  // localStorage or cookies. Page-only codes are cleared even for bfcache.
  root.addEventListener('pagehide',()=>{generation++;controller?.abort();controller=null;resetBusy();privateCode=null;el('access').value='';showAccessState();});
  root.addEventListener('pageshow',()=>{restoreAccess();showAccessState();});
  el('remember').addEventListener('change',()=>{rememberAccess();showAccessState();});
  el('forget').addEventListener('click',()=>{generation++;controller?.abort();controller=null;resetBusy();privateCode=null;rememberedUntil=0;tabAccess.clear();el('remember').checked=false;el('access').value='';showAccessState();el('access').focus();});
  el('expand').addEventListener('click',()=>{
    const expanded=dialog.classList.toggle('assistant-expanded');
    el('expand').setAttribute('aria-pressed',String(expanded));
    el('expand').textContent=expanded?'Réduire':'Agrandir';
    el('expand').setAttribute('aria-label',expanded?'Réduire la fenêtre':'Agrandir la fenêtre');
  });
  el('symbol').addEventListener('change',()=>{conversation={};});
  el('clear').addEventListener('click',()=>{generation++;controller?.abort();controller=null;conversation={};resetBusy();el('messages').replaceChildren();el('question').value='';el('status').textContent='Conversation effacée de cette page.';el('question').focus();});
  el('form').addEventListener('submit',event=>{event.preventDefault();submit(el('question').value);});
  el('ai').addEventListener('change',()=>{
    restoreAccess();
    showAccessState();
    el('mode').textContent=el('ai').checked?'IA d’explication · sources Nour':'Lecture des données · sans IA générative';
  });
  for(const button of doc.querySelectorAll('[data-assistant-question]'))button.addEventListener('click',()=>{
    if(!dialog.open)dialog.showModal();
    submit(button.dataset.assistantQuestion);
  });
})(typeof window==='undefined'?null:window);
