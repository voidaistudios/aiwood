/* AIwood · Void AI Studios (19 Nov 2026). Talks only to /api on this site.
   Everything people type is inserted as text, never as HTML. */
(function(){
  'use strict';
  var page=document.body.getAttribute('data-page');
  var $=function(s,r){return (r||document).querySelector(s)};
  var $$=function(s,r){return [].slice.call((r||document).querySelectorAll(s))};
  var SVGNS='http://www.w3.org/2000/svg';
  /* an image that fails to load (e.g. a removed YouTube thumbnail) is hidden instead of showing a broken icon */
  document.addEventListener('error',function(e){var t=e.target;if(t&&t.tagName==='IMG')t.style.visibility='hidden'},true);
  function el(tag,attrs,kids){var e=document.createElement(tag);attrs=attrs||{};
    Object.keys(attrs).forEach(function(k){var v=attrs[k];if(v==null||v===false)return;
      if(k==='text')e.textContent=v;else if(k==='class')e.className=v;else if(k.slice(0,2)==='on')e.addEventListener(k.slice(2),v);else e.setAttribute(k,v===true?'':v)});
    (kids||[]).forEach(function(c){if(c!=null)e.appendChild(typeof c==='string'?document.createTextNode(c):c)});return e}
  function playIcon(fill,size){var s=document.createElementNS(SVGNS,'svg');s.setAttribute('aria-hidden','true');s.setAttribute('width',size||24);s.setAttribute('height',size||24);s.setAttribute('viewBox','0 0 24 24');
    var p=document.createElementNS(SVGNS,'path');p.setAttribute('d','M8 5v14l11-7z');p.setAttribute('fill',fill||'#D4A84B');s.appendChild(p);return s}
  function api(path,body){
    var o={credentials:'same-origin',headers:{'Accept':'application/json'}};
    if(body!==undefined){o.method='POST';o.headers['Content-Type']='application/json';o.headers['X-Void']='1';o.body=JSON.stringify(body)}
    return fetch('/api'+path,o).then(function(r){return r.json().catch(function(){return {ok:false,error:'The server sent a bad reply.'}}).then(function(j){j.status=r.status;return j})},
      function(){return {ok:false,error:'Could not reach the server. Check your connection.'}})}
  function param(k){var m=new RegExp('[?&]'+k+'=([^&]*)').exec(location.search);return m?decodeURIComponent(m[1].replace(/\+/g,' ')):null}
  function msg(text,kind){var b=$('#aw-msg');if(!b)return;b.textContent=text||'';b.className='aw-msg'+(kind?' '+kind:'');b.hidden=!text;if(text)b.scrollIntoView({block:'nearest',behavior:'smooth'})}
  function busy(btn,on,label){if(!btn)return;if(on){btn.dataset.l=btn.textContent;btn.textContent=label||'Working…';btn.disabled=true}else{btn.textContent=btn.dataset.l||btn.textContent;btn.disabled=false}}
  function rt(s){if(!s)return '';var h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return (h?h+':'+(m<10?'0':''):'')+m+':'+(x<10?'0':'')+x}
  function rtLong(s){if(!s)return '';var m=Math.floor(s/60),x=s%60;return (m?m+' min ':'')+(x?x+' s':'').trim()}
  function day(ts){if(!ts)return '';var d=new Date(ts*1000);try{return d.toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'})}catch(e){return d.toDateString()}}
  function plural(n,w){return n+' '+w+(n===1?'':'s')}
  function names(cast){return (cast||[]).map(function(c){return c.name}).join(', ')}
  var STYLE_DESC={'Realistic':'Looks like it was shot on a real camera.','Oil painting':'Brushstrokes, canvas texture, old-master light.',
    'Neon cyberpunk':'Rain, glow, chrome and night cities.','Epic myth':'Gods, monsters and golden light.','Anime':'Hand-drawn lines and cel shading.',
    'Storybook':'Picture-book art: ink lines, soft colour, warm light.','Film noir':'Black and white, hard shadows, smoke.','Claymation':'Stop-motion clay with fingerprints left in.','Watercolour':'Soft washes and paper grain.','Other':'Everything else.'};

  var CHILD='AI child character';
  function kindLabel(k){return k===CHILD?'Child character':k}
  function styles(a){return [a.style,a.style2].filter(Boolean).join(' · ')}
  /* ---------- shared pieces ---------- */
  function views(n){return n?(n>=1000?(n/1000).toFixed(n>=10000?0:1).replace(/\.0$/,'')+'K':String(n))+' watch'+(n===1?'':'es'):''}
  function filmCard(f,role){
    if(f.series&&!role)return seasonCard(f);
    var media=el('div',{class:'aw-media wide','data-yt':f.youtube_id||null,'data-rt':f.runtime||null},[f.poster?el('img',{src:f.poster,alt:'',loading:'lazy'}):null,
      f.runtime?el('span',{class:'aw-tag br',text:rt(f.runtime)}):null]);
    var sub=role?el('span',{class:'aw-sub',text:role+(f.year?' · '+f.year:'')}):
      f.kind==='Documentary'&&f.director?el('span',{class:'aw-sub'},['Directed by ',el('b',{text:f.director.name})]):
      (f.cast&&f.cast.length?el('span',{class:'aw-sub'},['Starring ',el('b',{text:names(f.cast)})]):(f.tagline?el('span',{class:'aw-sub',text:f.tagline}):null));
    return el('a',{class:'aw-card',href:'film.html?f='+encodeURIComponent(f.slug)},[media,el('div',{class:'aw-body'},[
      el('span',{class:'aw-kicker',text:[f.kind,f.style].filter(Boolean).join(' · ')}),el('span',{class:'aw-title',text:f.title}),sub,f.views?el('span',{class:'aw-views',text:views(f.views)}):null])])}
  function seasonCard(f){var s=f.series;
    var media=el('div',{class:'aw-media wide'},[f.poster?el('img',{src:f.poster,alt:'',loading:'lazy'}):null,el('span',{class:'aw-tag br',text:'Season '+s.season})]);
    return el('a',{class:'aw-card',href:'series.html?s='+encodeURIComponent(s.slug)+'#season-'+s.season},[media,el('div',{class:'aw-body'},[
      el('span',{class:'aw-kicker',text:['Series',f.style].filter(Boolean).join(' · ')}),el('span',{class:'aw-title',text:s.name}),
      el('span',{class:'aw-sub',text:'Season '+s.season+' · starts with “'+f.title+'”'}),f.views?el('span',{class:'aw-views',text:views(f.views)}):null])])}
  function epLabel(f){return f.series?'S'+f.series.season+' · E'+f.series.episode:''}
  function face(a,cls){return el('div',{class:'aw-media '+(cls||'tall')},a.headshot?[el('img',{src:a.headshot,alt:a.name+', AI-made '+kindLabel(a.kind||'AI actor').replace('AI ','').toLowerCase(),loading:'lazy'})]:
    [el('div',{class:'aw-mono-letter'},[el('b',{text:(a.name||'?').replace(/^THE\s+/i,'').charAt(0)}),el('span',{text:'Headshot coming'})])])}
  function actorCard(a,role){var m=face(a);m.appendChild(el('span',{class:'aw-tag tl sel',text:'✓ Selected'}));
    return el('a',{class:'aw-card',href:'actor.html?u='+encodeURIComponent(a.username)},[m,el('div',{class:'aw-body'},[
      el('span',{class:'aw-title',text:a.name}),el('span',{class:'aw-user',text:'@'+a.username}),
      el('span',{class:'aw-sub',text:role||[kindLabel(a.kind),styles(a)].filter(Boolean).join(' · ')})])])}
  function styleCard(s,on){return el('a',{class:'aw-style'+(on?' on':''),href:'films.html?style='+encodeURIComponent(s.name)},[
    s.poster?el('img',{src:s.poster,alt:'',loading:'lazy'}):null,
    el('small',{text:s.films?plural(s.films,'film'):'Open for submissions'}),el('b',{text:s.name}),el('span',{text:STYLE_DESC[s.name]||''})])}
  function fill(box,items,empty){box.textContent='';if(!items.length){box.appendChild(el('div',{class:'aw-empty',text:empty||'Nothing here yet.'}));return}
    items.forEach(function(n){box.appendChild(n)})}
  function failBox(box,j){box.textContent='';box.appendChild(el('div',{class:'aw-empty',text:j.error||'Could not load this. Please refresh.'}))}

  /* count a Watch click (one per visitor per film every 6 h, counted on the server) */
  document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-watch]');if(!a)return;
    try{fetch('/api/aiwood/films/'+encodeURIComponent(a.getAttribute('data-watch'))+'/watch',{method:'POST',keepalive:true,credentials:'same-origin',
      headers:{'Content-Type':'application/json','X-Void':'1'},body:'{}'})}catch(x){}});

  /* hover a film card on desktop: a silent preview starts after a short pause */
  var canHover=window.matchMedia&&matchMedia('(hover:hover) and (pointer:fine)').matches&&!matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(canHover){var hvT=null;
    document.addEventListener('mouseover',function(e){var card=e.target.closest&&e.target.closest('.aw-card');if(!card||card.contains(e.relatedTarget))return;
      var m=$('.aw-media[data-yt]',card);if(!m||$('iframe',m))return;clearTimeout(hvT);
      hvT=setTimeout(function(){var id=m.getAttribute('data-yt'),r=+m.getAttribute('data-rt')||0,st=r?Math.min(30,Math.floor(r/4)):10;
        if(!/^[\w-]{6,20}$/.test(id))return;
        m.appendChild(el('iframe',{class:'aw-preview',src:'https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1&mute=1&controls=0&disablekb=1&modestbranding=1&playsinline=1&rel=0&start='+st+'&loop=1&playlist='+id,
          title:'',tabindex:'-1','aria-hidden':'true',allow:'autoplay; encrypted-media',loading:'eager'}))},450)});
    document.addEventListener('mouseout',function(e){var card=e.target.closest&&e.target.closest('.aw-card');if(!card||card.contains(e.relatedTarget))return;
      clearTimeout(hvT);$$('iframe.aw-preview',card).forEach(function(f){f.remove()})})}

  /* email sign-ups: footer "new films every Friday" and "Notify me" on coming-soon cards */
  $$('form[data-notify]').forEach(function(f){var inp=$('input[type=email]',f),btn=$('button',f),out=$('.aw-note',f);
    f.addEventListener('submit',function(e){e.preventDefault();var v=inp.value.trim();
      if(!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)){out.textContent='Enter a valid email address.';out.className='aw-note err';inp.focus();return}
      busy(btn,true,'…');api('/aiwood/notify',{email:v,topic:f.getAttribute('data-notify')}).then(function(j){busy(btn,false);
        if(j.ok){inp.value='';out.textContent=f.getAttribute('data-done')||'You’re on the list.';out.className='aw-note ok'}
        else{out.textContent=j.error;out.className='aw-note err'}})})});
  $$('[data-notify-open]').forEach(function(b){b.addEventListener('click',function(){var f=$(b.getAttribute('data-notify-open'));b.hidden=true;f.hidden=false;$('input',f).focus()})});

  function shareRow(title,url){var u=encodeURIComponent(url),t=encodeURIComponent(title);
    var copy=el('button',{type:'button',class:'aw-btn sm ghost',text:'Copy link',onclick:function(){var done=function(){copy.textContent='Copied ✓';setTimeout(function(){copy.textContent='Copy link'},1800)};
      if(navigator.clipboard)navigator.clipboard.writeText(url).then(done,function(){prompt('Copy this link',url)});else prompt('Copy this link',url)}});
    var kids=[el('span',{class:'aw-share-l',text:'Share'}),
      el('a',{class:'aw-btn sm ghost',href:'https://wa.me/?text='+t+'%20'+u,target:'_blank',rel:'noopener',text:'WhatsApp'}),
      el('a',{class:'aw-btn sm ghost',href:'https://x.com/intent/post?text='+t+'&url='+u+'&via=voidaistudios',target:'_blank',rel:'noopener',text:'X'}),copy];
    if(navigator.share)kids.splice(1,0,el('button',{type:'button',class:'aw-btn sm ghost',text:'Share…',onclick:function(){navigator.share({title:title,url:url}).catch(function(){})}}));
    return el('div',{class:'aw-share'},kids)}

  /* nav: account link */
  var META=api('/aiwood/meta').then(function(j){
    var a=$('#aw-acct');if(a&&j.ok&&j.user){a.textContent='My casting';a.href='casting.html#mine'}
    return j.ok?j:{styles:[],actor_kinds:[],film_kinds:[],user:null}});
  var q0=param('q');if(q0&&$('#aw-q'))$('#aw-q').value=q0;

  /* ---------- home ---------- */
  if(page==='home'){
    api('/aiwood/home').then(function(j){
      if(!j.ok){failBox($('#aw-films'),j);return}
      var f=j.featured;if(f){
        var t=$('.aw-hero-text');t.textContent='';
        var lead=f.cast&&f.cast[0];
        t.appendChild(el('p',{class:'aw-eyebrow'},[el('span',{class:'aw-dot'}),f.featured?'Featured':'New release']));
        t.appendChild(el('h1',{id:'hero-h',text:f.title}));
        if(f.tagline)t.appendChild(el('p',{class:'aw-tagline',text:f.tagline}));
        t.appendChild(el('ul',{class:'aw-chips','aria-label':'Film details'},[f.runtime?el('li',{text:rtLong(f.runtime)}):null,f.year?el('li',{text:String(f.year)}):null,
          f.kind?el('li',{text:f.kind}):null,f.style?el('li',{text:f.style}):null]));
        if(lead)t.appendChild(el('a',{class:'aw-pill',href:'actor.html?u='+encodeURIComponent(lead.username)},[
          lead.headshot?el('img',{src:lead.headshot,alt:''}):el('span',{class:'aw-av',text:lead.name.charAt(0)}),
          el('span',{},[el('small',{text:'Starring'}),el('b',{text:lead.name}),el('i',{text:'@'+lead.username})])]));
        t.appendChild(el('div',{class:'aw-btns',style:'margin-top:6px'},[el('a',{class:'aw-btn',href:f.url,rel:'noopener',target:'_blank','data-watch':f.slug},[playIcon('#07080B',16),'Watch now']),
          el('a',{class:'aw-btn ghost',href:'film.html?f='+encodeURIComponent(f.slug),text:'Cast & details'})]));
        var m=$('.aw-hero-media');m.textContent='';
        if(f.poster)m.appendChild(el('img',{src:f.poster,alt:'Poster for '+f.title}));
        m.appendChild(el('a',{class:'aw-play',href:f.url,rel:'noopener',target:'_blank','data-watch':f.slug,'aria-label':'Watch '+f.title},[playIcon('#D4A84B',26)]));
        m.appendChild(el('span',{class:'aw-tag tr'},[el('span',{class:'aw-dot'}),'AI-made']));
      }
      fill($('#aw-films'),j.films.slice(0,6).map(function(x){return filmCard(x)}),'The first films are on their way.');
      var dk=$('#aw-docs');if(dk){var docs=(j.documentaries||[]).map(function(x){return filmCard(x)});
        if(docs.length<3)docs.push(el('a',{class:'aw-style open',href:'casting.html#film',style:'min-height:200px'},[el('small',{text:docs.length?'Add yours':'New on AIwood'}),
          el('b',{text:docs.length?'Made an AI documentary?':'The first AI documentaries'}),el('span',{text:'Real stories told with AI-made images: history, science, nature, people. Directors and production houses get credited.'}),el('i',{text:'Submit a documentary →'})]));
        fill(dk,docs)}
      /* most watched: only once there are enough films with real watch counts to make a row */
      var tr=(j.trending||[]).filter(function(x){return x.views>0});
      if(tr.length>=3&&$('#aw-trending')){fill($('#aw-trending'),tr.slice(0,3).map(function(x){return filmCard(x)}));$('#aw-trend-sec').hidden=false}
      /* styles: show the ones with films; fold the empty ones into one "open for submissions" card */
      var full=j.styles.filter(function(s){return s.films>0}),open=j.styles.filter(function(s){return !s.films});
      var sc=full.map(function(s){return styleCard(s)});
      if(open.length)sc.push(el('a',{class:'aw-style open',href:'casting.html#film'},[el('small',{text:plural(open.length,'more style')+' open'}),el('b',{text:'Make the first one'}),
        el('span',{text:open.map(function(s){return s.name}).join(' · ')}),el('i',{text:'Submit a film →'})]));
      fill($('#aw-styles'),sc);
      /* cast: actors with a headshot lead; faceless ones only fill a row when there aren't enough faces */
      var withFace=j.actors.filter(function(a){return a.headshot}),noFace=j.actors.filter(function(a){return !a.headshot});
      var cast=withFace.length>=4?withFace:withFace.concat(noFace);
      var per=Math.min(cast.length,6)||1;cast=cast.slice(0,Math.min(12,Math.floor(cast.length/per)*per));  /* full rows only */
      fill($('#aw-actors'),cast.map(function(a){return actorCard(a)}));
      $('#aw-actors').style.setProperty('--cols',String(Math.min(per||1,6)));
    });
  }

  /* ---------- films / actors lists ---------- */
  function listPage(kind){
    var box=$(kind==='films'?'#aw-films':'#aw-actors'),filt=$('#aw-style-filter'),style=param('style')||'',q=param('q')||'',fk=kind==='films'?(param('kind')||''):'';
    function heading(){if(kind!=='films')return;var doc=fk==='Documentary';$('#films-h').textContent=doc?'AI documentaries':'AI films';
      $('#aw-films-note').textContent=doc?'Real subjects, told with AI-made images. Every documentary credits its director.':'Every film is AI-made and credits the AI actors in it.';
      document.title=(doc?'AI documentaries':'AI films')+' · AIwood'}
    function load(){var qs=[];if(fk)qs.push('kind='+encodeURIComponent(fk));if(style)qs.push('style='+encodeURIComponent(style));if(q)qs.push('q='+encodeURIComponent(q));heading();
      try{history.replaceState(null,'',location.pathname+(qs.length?'?'+qs.join('&'):''))}catch(e){}
      box.setAttribute('aria-busy','true');
      api('/aiwood/'+kind+(qs.length?'?'+qs.join('&'):'')).then(function(j){box.removeAttribute('aria-busy');if(!j.ok){failBox(box,j);return}
        var items=j[kind].map(function(x){return kind==='films'?filmCard(x):actorCard(x)});
        fill(box,items,q?'Nothing matches “'+q+'”.':(style?'No '+(kind==='films'?'films':'AI actors')+' in '+style+' yet. Be the first: submit yours on the Casting page.':'Nothing here yet.'))})}
    var kf=$('#aw-kind-filter');if(kf)META.then(function(m){kf.textContent='';[''].concat(m.film_kinds).forEach(function(k){
      kf.appendChild(el('button',{type:'button','aria-pressed':k===fk?'true':'false',text:k===''?'All kinds':k==='Documentary'?'AI documentaries':k,
        onclick:function(){fk=k;$$('button',kf).forEach(function(b){b.setAttribute('aria-pressed',b===this?'true':'false')},this);load()}}))})});
    META.then(function(m){filt.textContent='';[''].concat(m.styles).forEach(function(s){
      filt.appendChild(el('button',{type:'button','aria-pressed':s===style?'true':'false',text:s||'All',onclick:function(){style=s;$$('button',filt).forEach(function(b){b.setAttribute('aria-pressed',b.textContent===(s||'All')?'true':'false')});load()}}))})});
    load()}
  if(page==='films')listPage('films');
  if(page==='actors')listPage('actors');

  /* ---------- one film ---------- */
  if(page==='film'){
    var slug=param('f')||'',fbox=$('#aw-film');
    api('/aiwood/films/'+encodeURIComponent(slug)).then(function(j){
      if(!j.ok){fbox.textContent='';fbox.appendChild(el('div',{class:'aw-wrap',style:'padding:60px 28px'},[el('div',{class:'aw-empty',text:'That film isn’t on AIwood (yet).'})]));return}
      var f=j.film;document.title=f.title+' · AIwood';$('#aw-crumb').textContent=f.title;
      fbox.textContent='';
      var media=el('div',{class:'aw-hero-media'},[f.poster?el('img',{src:f.poster,alt:'Poster for '+f.title}):null,
        el('a',{class:'aw-play',href:f.url,rel:'noopener',target:'_blank','data-watch':f.slug,'aria-label':'Watch '+f.title},[playIcon('#D4A84B',26)]),
        el('span',{class:'aw-tag tr'},[el('span',{class:'aw-dot'}),'AI-made'])]);
      var text=el('div',{class:'aw-hero-text'},[el('p',{class:'aw-eyebrow',text:[f.kind,f.style].filter(Boolean).join(' · ')}),
        el('h1',{text:f.title}),f.tagline?el('p',{class:'aw-tagline',text:f.tagline}):null,
        f.director||f.studio?el('p',{class:'aw-credits'},[f.director?el('span',{},['Directed by ',el('a',{href:'creator.html?c='+encodeURIComponent(f.director.handle),text:f.director.name})]):null,
          f.studio?el('span',{},['A ',el('a',{href:'creator.html?c='+encodeURIComponent(f.studio.handle),text:f.studio.name}),' production']):null]):null,
        el('ul',{class:'aw-chips','aria-label':'Film details'},[f.runtime?el('li',{text:rtLong(f.runtime)}):null,f.year?el('li',{text:String(f.year)}):null]),
        el('div',{class:'aw-btns'},[el('a',{class:'aw-btn',href:f.url,rel:'noopener',target:'_blank','data-watch':f.slug},[playIcon('#07080B',16),'Watch the film'])]),
        f.views?el('p',{class:'aw-sub',text:views(f.views)+' on AIwood'}):null,
        shareRow(f.title+(f.tagline?' · '+f.tagline:'')+' (AI film on AIwood)',location.origin+'/aiwood/film.html?f='+encodeURIComponent(f.slug))]);
      if(f.series)text.insertBefore(el('p',{class:'aw-eyebrow'},[el('a',{href:'series.html?s='+encodeURIComponent(f.series.slug),text:f.series.name}),
        ' · Season '+f.series.season+', episode '+f.series.episode]),text.firstChild);
      fbox.appendChild(el('section',{class:'aw-hero'},[el('div',{class:'aw-wrap'},[text,media])]));
      if(f.series){var strip=el('section',{class:'aw-sec alt',style:'padding:40px 0'});fbox.appendChild(strip);
        api('/aiwood/series/'+encodeURIComponent(f.series.slug)).then(function(k){if(!k.ok)return;
          var eps=(k.seasons.filter(function(x){return x.season===f.series.season})[0]||{episodes:[]}).episodes;
          var i=eps.map(function(x){return x.slug}).indexOf(f.slug),nx=eps[i+1];
          var g=el('div',{class:'aw-grid films'});fill(g,eps.map(function(x){var c=filmCard(x,epLabel(x)+(x.runtime?' · '+rt(x.runtime):''));if(x.slug===f.slug)c.classList.add('aw-now');return c}));
          strip.appendChild(el('div',{class:'aw-wrap'},[el('div',{class:'aw-head'},[el('div',{},[el('p',{class:'aw-eyebrow',text:'Season '+f.series.season+' · '+plural(eps.length,'episode')}),
            el('h2',{class:'aw-h2',text:f.series.name})]),nx?el('a',{class:'aw-btn',href:'film.html?f='+encodeURIComponent(nx.slug),text:'Next episode →'}):
            el('a',{href:'series.html?s='+encodeURIComponent(f.series.slug),text:'All seasons →'})]),g]))})}
      var cast=el('div',{class:'aw-grid actors'});
      fill(cast,f.cast.map(function(c){return actorCard({username:c.username,name:c.name,headshot:c.headshot},c.role||'Cast')}),'No AI actors credited yet.');
      fbox.appendChild(el('section',{class:'aw-sec'},[el('div',{class:'aw-wrap'},[el('div',{class:'aw-head'},[el('div',{},[el('p',{class:'aw-eyebrow',text:'Cast'}),el('h2',{class:'aw-h2',text:'Starring'})])]),cast])]));
      api('/aiwood/films').then(function(k){if(!k.ok)return;
        var others=k.films.filter(function(x){return x.slug!==f.slug&&!(f.series&&x.series&&x.series.slug===f.series.slug)}).sort(function(a,b){return (b.style===f.style)-(a.style===f.style)||(b.views||0)-(a.views||0)}).slice(0,3);
        if(!others.length)return;var g=el('div',{class:'aw-grid films'});fill(g,others.map(function(x){return filmCard(x)}));
        fbox.appendChild(el('section',{class:'aw-sec alt'},[el('div',{class:'aw-wrap'},[el('div',{class:'aw-head'},[el('div',{},[el('p',{class:'aw-eyebrow',text:'Keep watching'}),el('h2',{class:'aw-h2',text:'More on AIwood'})]),el('a',{href:'films.html',text:'All films →'})]),g])]))});
    });
  }


  /* ---------- feed: a grid of photos on the profile, opened one at a time in a viewer ---------- */
  function viewer(list,start,name){var i=start,prev0=document.activeElement;
    var img=el('img',{alt:''}),cap=el('p',{class:'aw-lb-cap'}),when=el('span',{class:'aw-lb-when'}),count=el('span',{class:'aw-lb-n'});
    function show(){var p=list[i];img.src=p.image;img.alt=p.caption||(name+', photo '+(i+1));cap.textContent=p.caption||'';cap.hidden=!p.caption;
      when.textContent=day(p.created_at);count.textContent=(i+1)+' / '+list.length;prev.disabled=i===0;next.disabled=i===list.length-1}
    function close(){document.removeEventListener('keydown',key);box.remove();document.body.style.overflow='';if(prev0&&prev0.focus)prev0.focus()}
    function key(e){if(e.key==='Escape')close();else if(e.key==='ArrowLeft'&&i>0){i--;show()}else if(e.key==='ArrowRight'&&i<list.length-1){i++;show()}}
    var prev=el('button',{type:'button',class:'aw-lb-nav l','aria-label':'Previous photo',text:'‹',onclick:function(){if(i>0){i--;show()}}}),
      next=el('button',{type:'button',class:'aw-lb-nav r','aria-label':'Next photo',text:'›',onclick:function(){if(i<list.length-1){i++;show()}}}),
      x=el('button',{type:'button',class:'aw-lb-x','aria-label':'Close',text:'×',onclick:close});
    var box=el('div',{class:'aw-lb',role:'dialog','aria-modal':'true','aria-label':name+' photos',onclick:function(e){if(e.target===box)close()}},[
      el('figure',{},[img,el('figcaption',{},[el('div',{class:'aw-row'},[el('b',{text:name}),count]),cap,when])]),prev,next,x]);
    document.body.appendChild(box);document.body.style.overflow='hidden';document.addEventListener('keydown',key);show();x.focus()}
  function feedSection(a,posts,more){var list=posts.slice(),grid=el('div',{class:'aw-feed'});
    function tile(p){return el('button',{type:'button',class:'aw-feed-tile','aria-label':'Open photo'+(p.caption?': '+p.caption:''),
      onclick:function(){viewer(list,list.indexOf(p),a.name)}},[el('img',{src:p.image,alt:'',loading:'lazy'})])}
    posts.forEach(function(p){grid.appendChild(tile(p))});
    var moreBtn=el('button',{type:'button',class:'aw-btn ghost',text:'Show more',hidden:!more,onclick:function(){busy(moreBtn,true,'Loading…');
      api('/aiwood/actors/'+encodeURIComponent(a.username)+'/posts?before='+list[list.length-1].id).then(function(j){busy(moreBtn,false);if(!j.ok)return;
        j.posts.forEach(function(p){list.push(p);grid.appendChild(tile(p))});moreBtn.hidden=!j.more})}});
    return el('section',{class:'aw-sec',style:'padding-top:0'},[el('div',{class:'aw-wrap'},[el('div',{class:'aw-head'},[el('div',{},[el('p',{class:'aw-eyebrow',text:'Feed'}),
      el('h2',{class:'aw-h2',text:a.name+'’s photos'})])]),grid,el('div',{class:'aw-btns',style:'justify-content:center;margin-top:20px'},[moreBtn])])])}

  /* ---------- one actor ---------- */
  /* 29 Nov 2026: "Hear <name>'s voice" on profiles that have a Void cast voice (Void Voice Studio) */
  function hearVoice(handle){var box=el('div',{class:'aw-btns',hidden:true});
    api('/voice/character/'+encodeURIComponent(handle)).then(function(j){if(!j||!j.ok||!j.voice)return;var v=j.voice,au=null,tries=0,
      lab=el('span',{text:'Hear '+v.name+'\u2019s voice'}),b=el('button',{type:'button',class:'aw-btn ghost'},[playIcon('#E9E4D8',14),lab]);
      function go(){fetch('/api/voice/preview/'+v.key,{credentials:'same-origin'}).then(function(r){return r.json()}).catch(function(){return null}).then(function(p){
        if(p&&p.status==='done'){lab.textContent='Hear '+v.name+'\u2019s voice';au=au||new Audio();au.src=p.url;au.play().catch(function(){});return}
        if(p&&p.ok&&(p.status==='queued'||p.status==='working')&&tries++<40){lab.textContent='Loading voice\u2026';setTimeout(go,900);return}
        lab.textContent='Voice unavailable right now'})}
      b.addEventListener('click',function(){if(au&&!au.paused){au.pause();return}tries=0;go()});
      box.appendChild(b);box.appendChild(el('a',{class:'aw-btn ghost',href:'/voice.html',text:'Void Voice Studio'}));box.hidden=false});
    return box}
  if(page==='actor'){
    var un=(param('u')||'').toLowerCase(),abox=$('#aw-actor');
    api('/aiwood/actors/'+encodeURIComponent(un)).then(function(j){
      if(!j.ok){abox.textContent='';abox.appendChild(el('div',{class:'aw-wrap',style:'padding:60px 28px'},[el('div',{class:'aw-empty',text:'That AI actor isn’t on AIwood (yet).'})]));return}
      var a=j.actor,films=j.films;document.title=a.name+' (@'+a.username+') · AIwood';$('#aw-crumb').textContent=a.name;
      abox.textContent='';
      var head=face(a);head.appendChild(el('span',{class:'aw-tag',style:'left:12px;bottom:12px'},[el('span',{class:'aw-dot'}),'AI-made']));
      var sheet=['front','side','body'].filter(function(k){return a[k]}).map(function(k){
        return el('a',{class:'aw-media',href:a[k],target:'_blank',rel:'noopener'},[el('img',{src:a[k],alt:a.name+', '+(k==='body'?'full body':k+' view'),loading:'lazy'}),el('span',{text:k==='body'?'FULL BODY':k.toUpperCase()})])});
      var debut=films.length?films[films.length-1]:null;
      var facts=el('dl',{class:'aw-facts'},[
        debut?el('div',{},[el('dt',{text:'Debut'}),el('dd',{text:debut.title})]):null,
        el('div',{},[el('dt',{text:'Films'}),el('dd',{text:String(films.length)})]),
        a.style?el('div',{},[el('dt',{text:'Style'}),el('dd',{text:styles(a)})]):null,
        el('div',{},[el('dt',{text:'Created by'}),el('dd',{text:a.original?'Void AI Studios':'Independent creator'})]),
        a.original?el('div',{},[el('dt',{text:'Available for'}),el('dd',{text:'Void films only'})]):null]);
      var latest=films[0];
      var manage=el('div',{class:'aw-btns',hidden:true},[el('a',{class:'aw-btn ghost',href:'studio.html?u='+encodeURIComponent(a.username),text:'Manage profile & feed'})]);
      META.then(function(mt){if(!mt.user||!mt.user.verified)return;if(mt.user.admin){manage.hidden=false;return}
        api('/aiwood/studio').then(function(k){if(k.ok&&k.actors.some(function(x){return x.username===a.username}))manage.hidden=false})});
      abox.appendChild(el('div',{class:'aw-wrap'},[el('section',{class:'aw-profile','aria-labelledby':'name-h'},[
        el('div',{class:'aw-profile-media'},[head,sheet.length?el('div',{class:'aw-sheet'},sheet):null]),
        el('div',{class:'aw-profile-text'},[
          el('div',{class:'aw-row',style:'justify-content:flex-start'},[el('span',{class:'aw-selected',text:'✓ Selected'}),
            el('span',{class:'aw-badge',text:[kindLabel(a.kind),a.original?'Void Original':null].filter(Boolean).join(' · ')})]),
          el('div',{},[el('h1',{id:'name-h',text:a.name}),el('p',{class:'aw-handle',text:'@'+a.username})]),
          a.bio?el('p',{class:'aw-bio',text:a.bio}):null,
          a.about?el('div',{class:'aw-about'},[el('h2',{class:'aw-eyebrow',text:'About '+a.name}),el('p',{text:a.about})]):null,facts,manage,
          shareRow(a.name+' (@'+a.username+'), AI '+((a.kind||'actor').replace(/^AI /,''))+' on AIwood',location.origin+'/aiwood/actor.html?u='+encodeURIComponent(a.username)),hearVoice(a.username),
          latest?el('div',{class:'aw-btns'},[el('a',{class:'aw-btn',href:latest.url,rel:'noopener',target:'_blank','data-watch':latest.slug},[playIcon('#07080B',14),'Watch '+latest.title])]):null])])]));
      var known=el('div',{class:'aw-grid films'});
      fill(known,films.slice(0,3).map(function(f){return filmCard(f,f.role||'Cast')}),a.name+'’s first role is announced when it’s cast.');
      if(j.posts&&j.posts.length)abox.appendChild(feedSection(a,j.posts,j.more));
      abox.appendChild(el('section',{class:'aw-sec',style:'padding-top:0'},[el('div',{class:'aw-wrap'},[el('p',{class:'aw-eyebrow',text:'Known for'}),known])]));
      var rows=films.map(function(f){return el('tr',{},[el('td',{class:'aw-mono',text:f.year?String(f.year):'–'}),
        el('td',{},[el('a',{href:'film.html?f='+encodeURIComponent(f.slug),text:f.title,style:'font-weight:600'})]),el('td',{text:f.role||'Cast'}),
        el('td',{class:'aw-mono',text:f.runtime?rt(f.runtime):'–'}),el('td',{text:f.kind||''})])});
      var table=films.length?el('div',{class:'aw-table'},[el('table',{},[el('thead',{},[el('tr',{},['Year','Film','Role','Runtime','Kind'].map(function(h){return el('th',{scope:'col',text:h})}))]),el('tbody',{},rows)])]):
        el('div',{class:'aw-empty',text:'No films yet.'});
      var rec=el('aside',{class:'aw-record','aria-labelledby':'rec-h'},[el('h2',{id:'rec-h',class:'aw-eyebrow',style:'font-family:var(--m)',text:'Selection record'}),
        el('ol',{},[el('li',{text:'Username @'+a.username+' approved and held'}),el('li',{text:'Declared not based on a real person'}),
          a.child?el('li',{text:'Child character, created by Void AI Studios'}):el('li',{text:'Declared clearly an adult'}),el('li',{text:'Look sheet reviewed by Void casting'}),
          el('li',{text:'Selected'+(a.approved_at?' on '+day(a.approved_at):'')})]),
        el('a',{href:'mailto:voidai.studio@gmail.com?subject='+encodeURIComponent('AIwood: report a likeness (@'+a.username+')'),style:'font-size:14px;color:#A7A294;text-decoration:underline',text:'Report a likeness or copy'})]);
      abox.appendChild(el('section',{class:'aw-sec alt'},[el('div',{class:'aw-wrap aw-split'},[el('div',{class:'main'},[el('h2',{class:'aw-h2',style:'margin-bottom:20px',text:'Filmography'}),table]),el('div',{class:'side'},[rec])])]));
      abox.appendChild(el('div',{class:'aw-wrap',style:'padding:28px 28px 0;color:#7D796F;font-size:14px',text:
        a.original?a.name+' is an original AI character owned by Void AI Studios. Casting '+(a.kind==='AI actress'?'her':a.child?'this character':'them')+' in other films needs written permission.':
        a.name+' is an AI character registered by an independent creator, who holds the rights to it.'}));
    });
  }


  /* ---------- directors and production houses (23 Nov 2026) ---------- */
  function creatorCard(c){var m=el('div',{class:'aw-media sq'},c.logo?[el('img',{src:c.logo,alt:c.name+' logo',loading:'lazy'})]:
      [el('div',{class:'aw-mono-letter'},[el('b',{text:c.name.charAt(0)}),el('span',{text:c.kind_label})])]);
    m.appendChild(el('span',{class:'aw-tag tl sel',text:'✓ '+c.kind_label}));
    return el('a',{class:'aw-card',href:'creator.html?c='+encodeURIComponent(c.handle)},[m,el('div',{class:'aw-body'},[el('span',{class:'aw-title',text:c.name}),
      el('span',{class:'aw-user',text:'@'+c.handle}),c.city?el('span',{class:'aw-sub',text:c.city}):null])])}
  if(page==='creators'){var cbox=$('#aw-creators'),ck=param('kind')||'';
    function loadC(){cbox.setAttribute('aria-busy','true');api('/aiwood/creators'+(ck?'?kind='+ck:'')).then(function(j){cbox.removeAttribute('aria-busy');if(!j.ok){failBox(cbox,j);return}
      fill(cbox,j.creators.map(creatorCard),'No '+(ck==='studio'?'production houses':ck==='director'?'directors':'directors or production houses')+' yet. Register yours on the Casting page and be the first.')})}
    $$('#cr-filter button').forEach(function(b){b.setAttribute('aria-pressed',b.getAttribute('data-kind')===ck?'true':'false');
      b.addEventListener('click',function(){ck=b.getAttribute('data-kind');$$('#cr-filter button').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});
        try{history.replaceState(null,'',location.pathname+(ck?'?kind='+ck:''))}catch(e){}loadC()})});
    loadC()}
  if(page==='creator'){var chd=(param('c')||'').toLowerCase(),cb=$('#aw-creator');
    api('/aiwood/creators/'+encodeURIComponent(chd)).then(function(j){cb.textContent='';
      if(!j.ok){cb.appendChild(el('div',{class:'aw-wrap',style:'padding:60px 28px'},[el('div',{class:'aw-empty',text:'That profile isn’t on AIwood (yet).'})]));return}
      var c=j.creator,films=j.films;document.title=c.name+' (@'+c.handle+') · AIwood';$('#aw-crumb').textContent=c.name;
      var logo=el('div',{class:'aw-media sq'},c.logo?[el('img',{src:c.logo,alt:c.name+' logo'})]:[el('div',{class:'aw-mono-letter'},[el('b',{text:c.name.charAt(0)}),el('span',{text:c.kind_label})])]);
      var site=c.website?el('a',{href:c.website,rel:'noopener nofollow ugc',target:'_blank',text:c.website.replace(/^https?:\/\//,'').replace(/\/$/,'')}):null;
      var facts=el('dl',{class:'aw-facts'},[el('div',{},[el('dt',{text:'Films on AIwood'}),el('dd',{text:String(films.length)})]),
        c.city?el('div',{},[el('dt',{text:'Based in'}),el('dd',{text:c.city})]):null,site?el('div',{},[el('dt',{text:'Website'}),el('dd',{},[site])]):null,
        c.approved_at?el('div',{},[el('dt',{text:'On AIwood since'}),el('dd',{text:day(c.approved_at)})]):null]);
      cb.appendChild(el('div',{class:'aw-wrap'},[el('section',{class:'aw-profile','aria-labelledby':'name-h'},[el('div',{class:'aw-profile-media',style:'flex-basis:300px'},[logo]),
        el('div',{class:'aw-profile-text'},[el('div',{class:'aw-row',style:'justify-content:flex-start'},[el('span',{class:'aw-selected',text:'✓ Reviewed'}),el('span',{class:'aw-badge',text:c.kind_label}),
            c.hire?el('span',{class:'aw-badge aw-open',text:'● Open for work'}):null]),
          el('div',{},[el('h1',{id:'name-h',text:c.name,style:'font-size:clamp(64px,9vw,128px)'}),el('p',{class:'aw-handle',text:'@'+c.handle})]),
          c.bio?el('div',{class:'aw-about'},[el('p',{text:c.bio})]):null,facts,
          c.hire?el('div',{class:'aw-hire-box'},[c.services.length?el('ul',{class:'aw-chips','aria-label':'Services'},c.services.map(function(x){return el('li',{text:x})})):null,
            c.rate?el('p',{class:'aw-sub',text:c.rate}):null,el('div',{class:'aw-btns'},[el('a',{class:'aw-btn',href:'#hire',text:'Hire '+c.name})])]):null,
          shareRow(c.name+' · '+c.kind_label+' on AIwood',location.origin+'/aiwood/creator.html?c='+encodeURIComponent(c.handle)),hearVoice(c.handle)])])]));
      if(j.work&&j.work.length){var wg=el('div',{class:'aw-grid films'});fill(wg,j.work.map(workCard));
        cb.appendChild(el('section',{class:'aw-sec',style:'padding-top:0'},[el('div',{class:'aw-wrap'},[el('p',{class:'aw-eyebrow',text:'Work & clients'}),wg])]))}
      if(j.series&&j.series.length){var sg=el('div',{class:'aw-grid films'});fill(sg,j.series.filter(Boolean).map(seriesCard));
        cb.appendChild(el('section',{class:'aw-sec',style:'padding-top:0'},[el('div',{class:'aw-wrap'},[el('p',{class:'aw-eyebrow',text:'Series'}),sg])]))}
      var single=films.filter(function(f){return !f.series});
      if(single.length||!(j.work&&j.work.length)){var g=el('div',{class:'aw-grid films'});fill(g,single.map(function(f){return filmCard(f,(f.director&&f.director.handle===c.handle?'Director':'Production')+(f.kind?' · '+f.kind:''))}),'No films credited yet.');
      cb.appendChild(el('section',{class:'aw-sec',style:'padding-top:0'},[el('div',{class:'aw-wrap'},[el('p',{class:'aw-eyebrow',text:'Filmography'}),g])]))}
      if(c.hire)cb.appendChild(briefForm(c));
      cb.appendChild(el('div',{class:'aw-wrap',style:'padding:8px 28px 0;color:#7D796F;font-size:14px',text:c.name+' registered this profile and was reviewed by Void AI Studios. Films belong to their makers; AIwood links to them.'}))})}

  /* ---------- hire a creator, portfolios and series (4 Dec 2026) ---------- */
  var HOSTS={'youtube.com':'YouTube','youtu.be':'YouTube','vimeo.com':'Vimeo','x.com':'X','twitter.com':'X','instagram.com':'Instagram',
    'tiktok.com':'TikTok','behance.net':'Behance','drive.google.com':'Google Drive','linkedin.com':'LinkedIn'};
  function workCard(w){var thumb=w.youtube_id?'https://i.ytimg.com/vi/'+w.youtube_id+'/hqdefault.jpg':null;
    var media=el('div',{class:'aw-media wide'},thumb?[el('img',{src:thumb,alt:'',loading:'lazy'})]:
      [el('div',{class:'aw-mono-letter'},[el('b',{text:(HOSTS[w.host]||w.host||'↗').charAt(0).toUpperCase()}),el('span',{text:HOSTS[w.host]||w.host})])]);
    if(w.kind)media.appendChild(el('span',{class:'aw-tag tl',text:w.kind}));
    return el('a',{class:'aw-card',href:w.url,target:'_blank',rel:'noopener nofollow ugc'},[media,el('div',{class:'aw-body'},[
      el('span',{class:'aw-kicker',text:(HOSTS[w.host]||w.host)+' ↗'}),el('span',{class:'aw-title',text:w.title}),w.client?el('span',{class:'aw-sub'},['For ',el('b',{text:w.client})]):null])])}
  function seriesCard(s){return el('a',{class:'aw-card',href:'series.html?s='+encodeURIComponent(s.slug)},[el('div',{class:'aw-media wide'},[s.poster?el('img',{src:s.poster,alt:'',loading:'lazy'}):null,
      el('span',{class:'aw-tag br',text:plural(s.seasons,'season')})]),el('div',{class:'aw-body'},[el('span',{class:'aw-kicker',text:['Series',s.style].filter(Boolean).join(' · ')}),
      el('span',{class:'aw-title',text:s.name}),el('span',{class:'aw-sub',text:plural(s.episodes,'episode')})])])}
  function briefForm(c){var note=el('p',{class:'aw-note',role:'status'});
    var f=el('form',{class:'aw-form',novalidate:true},[
      el('label',{},['Your name',el('input',{type:'text',name:'name',maxlength:80,autocomplete:'name',required:true})]),
      el('label',{},['Email',el('input',{type:'email',name:'email',maxlength:200,autocomplete:'email',required:true})]),
      el('label',{},['Company or brand',el('input',{type:'text',name:'company',maxlength:120,placeholder:'Optional'})]),
      el('label',{},['What you need',el('select',{name:'service'},[el('option',{value:'',text:'Not sure yet'})].concat(c.services.map(function(x){return el('option',{text:x})})))]),
      el('label',{},['Budget',el('input',{type:'text',name:'budget',maxlength:60,placeholder:'e.g. $300 to $800'})]),
      el('label',{},['Timeline',el('input',{type:'text',name:'timeline',maxlength:60,placeholder:'e.g. in 2 weeks'})]),
      el('label',{class:'full'},['The project',el('textarea',{name:'message',maxlength:2000,rows:5,placeholder:'What it’s for, how long, where it will run, links to anything you like.',required:true})]),
      el('div',{class:'full aw-row'},[el('span',{class:'aw-hint',text:'Sent to '+c.name+' by email. They reply to you directly.'}),el('button',{type:'submit',class:'aw-btn',text:'Send brief'})]),note]);
    f.addEventListener('submit',function(e){e.preventDefault();var b=$('button[type=submit]',f);
      if(f.name.value.trim().length<2||!/^\S+@\S+\.\S+$/.test(f.email.value.trim())||f.message.value.trim().length<20){note.className='aw-note err';note.textContent='Add your name, a valid email and a sentence or two about the project.';return}
      busy(b,true,'Sending…');api('/aiwood/creators/'+encodeURIComponent(c.handle)+'/brief',{name:f.name.value,email:f.email.value.trim(),company:f.company.value,
        service:f.service.value,budget:f.budget.value,timeline:f.timeline.value,message:f.message.value}).then(function(j){busy(b,false);
        if(!j.ok){note.className='aw-note err';note.textContent=j.error;return}
        f.reset();note.className='aw-note ok';note.textContent='Sent. '+c.name+' will reply to your email, usually within a couple of days.'})});
    return el('section',{class:'aw-sec alt',id:'hire','aria-labelledby':'hire-h'},[el('div',{class:'aw-wrap',style:'max-width:900px'},[el('p',{class:'aw-eyebrow',text:'Work with '+c.name}),
      el('h2',{class:'aw-h2',id:'hire-h',style:'margin-bottom:20px',text:'Send a brief'}),f])])}
  if(page==='hire'){var hbox=$('#aw-hire'),hs=param('service')||'',hf=$('#hire-filter');
    function hireCard(c){var card=creatorCard(c);var body=$('.aw-body',card);
      if(c.services.length)body.appendChild(el('span',{class:'aw-sub',text:c.services.slice(0,3).join(' · ')+(c.services.length>3?' +'+(c.services.length-3):'')}));
      if(c.rate)body.appendChild(el('span',{class:'aw-views',text:c.rate}));$('.aw-tag',card).textContent='● Open for work';return card}
    function loadH(){hbox.setAttribute('aria-busy','true');api('/aiwood/creators?hire=1'+(hs?'&service='+encodeURIComponent(hs):'')).then(function(j){hbox.removeAttribute('aria-busy');
      if(!j.ok){failBox(hbox,j);return}
      if(!hf.children.length)[''].concat(j.services).forEach(function(x){hf.appendChild(el('button',{type:'button','aria-pressed':x===hs?'true':'false',text:x||'All',onclick:function(){hs=x;
        $$('button',hf).forEach(function(b){b.setAttribute('aria-pressed',b.textContent===(x||'All')?'true':'false')});try{history.replaceState(null,'',location.pathname+(x?'?service='+encodeURIComponent(x):''))}catch(e){}loadH()}}))});
      fill(hbox,j.creators.map(hireCard),hs?'Nobody offers '+hs+' yet. Try another service, or ask Nisha’s team at hello@voidai.studio.':'No creators are open for work yet. Be the first: turn on hiring in My casting.')})}
    loadH()}
  if(page==='series'){var ss=(param('s')||'').toLowerCase(),sb=$('#aw-series');
    api('/aiwood/series/'+encodeURIComponent(ss)).then(function(j){sb.textContent='';
      if(!j.ok){sb.appendChild(el('div',{class:'aw-wrap',style:'padding:60px 28px'},[el('div',{class:'aw-empty',text:'That series isn’t on AIwood (yet).'})]));return}
      var s=j.series;document.title=s.name+' · Series on AIwood';$('#aw-crumb').textContent=s.name;
      var first=j.seasons[0].episodes[0];
      var text=el('div',{class:'aw-hero-text'},[el('p',{class:'aw-eyebrow',text:['Series',s.style].filter(Boolean).join(' · ')}),el('h1',{text:s.name}),
        first.tagline?el('p',{class:'aw-tagline',text:first.tagline}):null,
        s.director||s.studio?el('p',{class:'aw-credits'},[s.director?el('span',{},['Directed by ',el('a',{href:'creator.html?c='+encodeURIComponent(s.director.handle),text:s.director.name})]):null,
          s.studio?el('span',{},['A ',el('a',{href:'creator.html?c='+encodeURIComponent(s.studio.handle),text:s.studio.name}),' production']):null]):null,
        el('ul',{class:'aw-chips'},[el('li',{text:plural(j.seasons.length,'season')}),el('li',{text:plural(s.episodes,'episode')})]),
        el('div',{class:'aw-btns'},[el('a',{class:'aw-btn',href:'film.html?f='+encodeURIComponent(first.slug)},[playIcon('#07080B',16),'Start with episode 1'])]),
        shareRow(s.name+' (AI series on AIwood)',location.origin+'/aiwood/series.html?s='+encodeURIComponent(s.slug))]);
      var media=el('div',{class:'aw-hero-media'},[s.poster?el('img',{src:s.poster,alt:'Poster for '+s.name}):null,el('span',{class:'aw-tag tr'},[el('span',{class:'aw-dot'}),'AI-made'])]);
      sb.appendChild(el('section',{class:'aw-hero'},[el('div',{class:'aw-wrap'},[text,media])]));
      var tabs=j.seasons.length>1?el('div',{class:'aw-filters',role:'group','aria-label':'Season'}):null,secs=[];
      j.seasons.forEach(function(se){var g=el('div',{class:'aw-grid films'});fill(g,se.episodes.map(function(x){return filmCard(x,'Episode '+x.series.episode+(x.runtime?' · '+rt(x.runtime):''))}));
        var sec=el('div',{id:'season-'+se.season},[el('p',{class:'aw-eyebrow',text:'Season '+se.season+' · '+plural(se.episodes.length,'episode')}),g]);secs.push(sec);
        if(tabs)tabs.appendChild(el('button',{type:'button','aria-pressed':'false','data-s':se.season,text:'Season '+se.season,onclick:function(){show(se.season)}}))});
      function show(n){secs.forEach(function(x){x.hidden=x.id!=='season-'+n});if(tabs)$$('button',tabs).forEach(function(b){b.setAttribute('aria-pressed',b.getAttribute('data-s')==String(n)?'true':'false')})}
      sb.appendChild(el('section',{class:'aw-sec'},[el('div',{class:'aw-wrap'},[tabs].concat(secs))]));
      var h=/^#season-(\d+)$/.exec(location.hash);show(h&&secs.some(function(x){return x.id===h[0].slice(1)})?h[1]:j.seasons[0].season)})}

  /* ---------- image helper: shrink on the device before upload ---------- */
  function readImage(file,maxSide){return new Promise(function(res,rej){
    if(!file)return res(null);if(!/^image\/(png|jpeg|webp)$/.test(file.type))return rej(new Error('Use a PNG, JPG or WebP image.'));
    if(file.size>25e6)return rej(new Error('That image is over 25 MB.'));
    var fr=new FileReader();fr.onerror=function(){rej(new Error('Could not read that file.'))};
    fr.onload=function(){var im=new Image();im.onerror=function(){rej(new Error('That file isn’t a readable image.'))};
      im.onload=function(){if(im.width<300||im.height<300)return rej(new Error('Images must be at least 300 × 300 pixels.'));
        var k=Math.min(1,maxSide/Math.max(im.width,im.height)),w=Math.round(im.width*k),h=Math.round(im.height*k);
        var c=document.createElement('canvas');c.width=w;c.height=h;var x=c.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,w,h);x.drawImage(im,0,0,w,h);
        res(c.toDataURL('image/jpeg',0.9))};im.src=fr.result};fr.readAsDataURL(file)})}
  function slot(input,store,max){input.addEventListener('change',function(){var lab=input.parentNode,key=input.getAttribute('data-slot');
    readImage(input.files[0],max||1400).then(function(d){store[key]=d;var old=$('img',lab);if(old)old.remove();if(d)lab.appendChild(el('img',{src:d,alt:''}));msg('')},
      function(e){input.value='';msg(e.message,'err')})})}
  function clearSlots(form){$$('.aw-slot img',form).forEach(function(i){i.remove()});$$('input[type=file]',form).forEach(function(i){i.value=''})}
  function previewSlot(form,key,url){var inp=$('input[data-slot='+key+']',form);if(!inp||!url)return;var lab=inp.parentNode;var o=$('img',lab);if(o)o.remove();lab.appendChild(el('img',{src:url,alt:''}))}
  function statusChip(s){return el('span',{class:'aw-status '+s,text:s==='approved'?'Selected':s==='pending'?'In review':'Not selected'})}

  /* ---------- casting ---------- */
  if(page==='casting'){
    var fa=$('#f-actor'),ff=$('#f-film'),imgs={},poster={},editA=null,editF=null,mine={actors:[],films:[],castable:[]},IS_ADMIN=false;
    function kindChanged(){var child=fa.kind.value===CHILD;$('#a-adult').hidden=child;if(child)fa.adult.checked=false}
    fa.kind.addEventListener('change',kindChanged);
    function tab(id){$$('[data-tab]').forEach(function(b){b.setAttribute('aria-selected',b.getAttribute('data-tab')===id?'true':'false')});
      $$('[data-pane]').forEach(function(p){p.hidden=p.getAttribute('data-pane')!==id});if(id==='mine')loadMine();
      if(id==='season')api('/aiwood/mine').then(function(j){if(j.ok){mine=j;seasonPickers()}});
      if(id==='film')api('/aiwood/mine').then(function(j){if(!j.ok)return;var keep={director:ff.director.value,studio:ff.studio.value},
        cast=$$('.aw-cast-row',ff).map(function(r){var cb=$('input[type=checkbox]',r);return cb.checked?{username:cb.value,role:$('input[type=text]',r).value}:null}).filter(Boolean);
        mine=j;castPicker(cast);creditPicker(keep)})}
    $$('[data-tab]').forEach(function(b){b.addEventListener('click',function(){tab(b.getAttribute('data-tab'));try{history.replaceState(null,'','#'+b.getAttribute('data-tab'))}catch(e){}})});
    window.addEventListener('hashchange',function(){var h=(location.hash||'').slice(1);if(['actor','film','season','creator','mine'].indexOf(h)>=0&&!$('#aw-signedin').hidden)tab(h)});
    META.then(function(m){
      if(!m.user){$('#aw-signedout').hidden=false;return}
      if(!m.user.verified){msg('Confirm your email first: open the link we emailed to '+m.user.email+', then come back here.','err');$('#aw-signedout').hidden=false;return}
      $('#aw-signedin').hidden=false;
      if(param('welcome'))msg('Your email is confirmed. Welcome to AIwood casting.','ok');
      if(m.user.admin){$('#aw-adminlink').hidden=false;IS_ADMIN=true;$('#a-kind').appendChild(el('option',{value:CHILD,text:'Child character (Void only)'}))}
      [['#a-style2',m.styles],['#a-style',m.styles],['#f-style',m.styles],['#s-style',m.styles],['#f-kind',m.film_kinds]].forEach(function(p){var s=$(p[0]);p[1].forEach(function(v){s.appendChild(el('option',{text:v}))})});
      var h=(location.hash||'').slice(1);tab(['film','season','mine','creator'].indexOf(h)>=0?h:'actor');
      api('/aiwood/mine').then(function(j){if(j.ok){mine=j;castPicker();creditPicker()}});
    });
    $$('input[type=file]',fa).forEach(function(i){slot(i,imgs,1400)});
    $$('input[type=file]',ff).forEach(function(i){slot(i,poster,1600)});
    $$('[data-goto]').forEach(function(a){a.addEventListener('click',function(e){e.preventDefault();tab(a.getAttribute('data-goto'));try{history.replaceState(null,'','#'+a.getAttribute('data-goto'))}catch(x){}})});
    /* director / production house profile */
    var fc=$('#f-creator'),clogo={},editC=null,chin=$('#c-handle'),chint=$('#c-hint'),cht=null,chok=false;
    $$('input[type=file]',fc).forEach(function(i){slot(i,clogo,800)});
    function chHint(t,k){chint.textContent=t;chint.className='aw-hint'+(k?' '+k:'')}
    chin.addEventListener('input',function(){var v=chin.value.trim().toLowerCase().replace(/^@/,'');if(chin.value!==v)chin.value=v;chok=false;clearTimeout(cht);
      if(!v){chHint('3 to 20 lowercase letters, numbers, dots or underscores.');return}
      if(editC&&v===editC.handle){chok=true;chHint('This is your current handle.','ok');return}
      chHint('Checking…');cht=setTimeout(function(){api('/aiwood/handle?h='+encodeURIComponent(v)+(editC?'&id='+editC.id:'')).then(function(j){
        if(chin.value.trim()!==v)return;if(!j.ok){chHint(j.error,'err');return}chok=j.available;chHint(j.available?'@'+v+' is available.':j.reason,j.available?'ok':'err')})},350)});
    function resetCreator(){fc.reset();clearSlots(fc);clogo={};editC=null;chok=false;chin.disabled=false;chHint('3 to 20 lowercase letters, numbers, dots or underscores.');
      $('#c-submit').textContent='Send for review';$('#c-cancel').hidden=true}
    $('#c-cancel').addEventListener('click',resetCreator);
    fc.addEventListener('submit',function(e){e.preventDefault();var b=$('#c-submit');
      var miss=[];if(!chin.value.trim())miss.push('a handle');if(fc.name.value.trim().length<2)miss.push('the name in credits');if(!fc.represent.checked)miss.push('the confirmation');
      if(miss.length){msg('Please add '+miss.join(', ')+'.','err');return}
      if(!chok&&!(editC&&chin.value.trim()===editC.handle)){msg('Pick an available handle first.','err');chin.focus();return}
      var body={handle:chin.value.trim(),kind:fc.kind.value,name:fc.name.value,city:fc.city.value,website:fc.website.value.trim(),bio:fc.bio.value,represent:fc.represent.checked};
      if(clogo.logo)body.logo=clogo.logo;busy(b,true,'Sending…');
      api(editC?'/aiwood/creators/'+editC.id+'/update':'/aiwood/creators',body).then(function(j){busy(b,false);if(!j.ok){msg(j.error,'err');return}
        msg('@'+j.creator.handle+' is in review. We’ll email you when the profile is live.','ok');resetCreator();tab('mine');try{history.replaceState(null,'','#mine')}catch(x){}})});
    function hirePanel(c,work,services){var picked={};c.services.forEach(function(x){picked[x]=1});
      var on=el('input',{type:'checkbox',checked:c.hire}),rate=el('input',{type:'text',maxlength:40,placeholder:'e.g. From $150 per video',value:c.rate||''});
      var chips=el('div',{class:'aw-svc'},services.map(function(x){return el('label',{class:'aw-check'},[el('input',{type:'checkbox',value:x,checked:!!picked[x]}),x])}));
      var save=el('button',{type:'button',class:'aw-btn sm',text:'Save hiring',onclick:function(){busy(save,true,'Saving…');
        api('/aiwood/creators/'+c.id+'/hire',{hire:on.checked,rate:rate.value,services:$$('input:checked',chips).map(function(i){return i.value})}).then(function(k){busy(save,false);
          if(!k.ok){msg(k.error,'err');return}c.hire=k.creator.hire;c.services=k.creator.services;c.rate=k.creator.rate;
          msg(k.creator.hire?'@'+c.handle+' is open for work'+(c.status==='approved'?' and shows on the Hire page.':'. It shows on the Hire page once the profile is live.'):'Hiring is off for @'+c.handle+'.','ok')})}});
      var list=el('div',{class:'aw-items'});
      function draw(ws){list.textContent='';ws.forEach(function(w){list.appendChild(el('div',{class:'aw-item'},[el('div',{class:'info'},[el('div',{class:'aw-row'},[
          el('b',{text:w.title}),el('button',{type:'button',class:'aw-btn sm danger',text:'Remove',onclick:function(){api('/aiwood/work/'+w.id+'/delete',{}).then(function(k){if(k.ok)draw(k.work);else msg(k.error,'err')})}})]),
          el('span',{class:'aw-sub',text:[w.kind,w.client?'for '+w.client:null,w.host].filter(Boolean).join(' · ')})])]))});
        if(!ws.length)list.appendChild(el('span',{class:'aw-sub',text:'No work added yet. Add client videos, UGC, ads or templates so people can see what you make.'}))}
      draw(work);
      var wt=el('input',{type:'text',maxlength:80,placeholder:'Title, e.g. Sneaker launch ad','aria-label':'Work title'}),wu=el('input',{type:'url',maxlength:300,placeholder:'https://… (YouTube, Instagram, X, TikTok, Drive…)','aria-label':'Work link'}),
        wc=el('input',{type:'text',maxlength:60,placeholder:'Client (optional)','aria-label':'Client'}),wk=el('select',{'aria-label':'Kind of work'},['Client work','UGC','Template','Personal project'].map(function(x){return el('option',{text:x})}));
      var add=el('button',{type:'button',class:'aw-btn sm',text:'+ Add work',onclick:function(){busy(add,true,'Adding…');
        api('/aiwood/creators/'+c.id+'/work',{title:wt.value,url:wu.value.trim(),client:wc.value,kind:wk.value}).then(function(k){busy(add,false);if(!k.ok){msg(k.error,'err');return}
          wt.value='';wu.value='';wc.value='';draw(k.work)})}});
      return el('div',{class:'aw-hp'},[el('span',{class:'aw-lbl',text:'Hiring'}),el('label',{class:'aw-check'},[on,'Open for work: show me on the Hire page and let visitors send me briefs']),
        el('span',{class:'aw-lbl',text:'Services you offer'}),chips,el('label',{class:'aw-lbl'},['Starting rate',rate]),el('div',{},[save]),
        el('span',{class:'aw-lbl',style:'margin-top:12px',text:'Work & clients (shown on your profile)'}),list,el('div',{class:'aw-hp-add'},[wt,wu,wc,wk,add])])}
    function editCreator(c){resetCreator();editC=c;chin.value=c.handle;chok=true;chin.disabled=c.status==='approved';chHint(c.status==='approved'?'A live profile’s handle can’t be changed.':'This is your current handle.','ok');
      fc.kind.value=c.kind;fc.name.value=c.name;fc.city.value=c.city||'';fc.website.value=c.website||'';fc.bio.value=c.bio||'';previewSlot(fc,'logo',c.logo);
      $('#c-submit').textContent='Send changes for review';$('#c-cancel').hidden=false;tab('creator');
      msg('Editing @'+c.handle+'. Saving sends it back to review'+(c.status==='approved'?', and the profile is hidden until it’s approved again.':'.'),'')}
    function creditPicker(sel){sel=sel||{};var any=false;[['director','#f-director'],['studio','#f-studio']].forEach(function(p){var s=$(p[1]);s.textContent='';
      s.appendChild(el('option',{value:'',text:'Not credited'}));((mine.creditable||{})[p[0]]||[]).forEach(function(c){any=true;s.appendChild(el('option',{value:c.handle,text:c.name+' (@'+c.handle+')'}))});
      s.value=sel[p[0]]||''});$('#f-credit-hint').hidden=any}
    /* a whole season in one go (4 Dec 2026) */
    var fs=$('#f-season'),spost={},eplist=$('#s-eps');
    $$('input[type=file]',fs).forEach(function(i){slot(i,spost,1600)});
    function seasonPickers(){[['director','#s-director'],['studio','#s-studio']].forEach(function(p){var s=$(p[1]),keep=s.value;s.textContent='';
        s.appendChild(el('option',{value:'',text:'Not credited'}));((mine.creditable||{})[p[0]]||[]).forEach(function(c){s.appendChild(el('option',{value:c.handle,text:c.name+' (@'+c.handle+')'}))});s.value=keep});
      var box=$('#s-cast'),on={};$$('.aw-cast-row',box).forEach(function(r){var cb=$('input[type=checkbox]',r);if(cb.checked)on[cb.value]=$('input[type=text]',r).value});box.textContent='';
      if(!mine.castable||!mine.castable.length){box.appendChild(el('p',{class:'aw-hint',text:'You can credit your own AI actors once they’re Selected.'}));return}
      mine.castable.forEach(function(c){var cb=el('input',{type:'checkbox',value:c.username,checked:c.username in on}),role=el('input',{type:'text',maxlength:40,placeholder:'Role','aria-label':'Role for '+c.name,value:on[c.username]||''});
        box.appendChild(el('div',{class:'aw-cast-row'},[el('label',{class:'aw-check'},[cb,c.name+' ',el('span',{class:'aw-user',text:'@'+c.username})]),role]))})}
    function renumber(){$$('.aw-ep',eplist).forEach(function(r,i){$('.aw-ep-n',r).textContent='E'+(i+1)});$('#s-count').textContent=plural($$('.aw-ep',eplist).length,'episode')}
    function addEp(v){v=v||{};var r=el('div',{class:'aw-ep'},[el('span',{class:'aw-ep-n'}),
        el('input',{type:'text',maxlength:80,placeholder:'Episode title','aria-label':'Episode title',value:v.title||'','data-k':'title'}),
        el('input',{type:'url',maxlength:300,placeholder:'https://youtu.be/…','aria-label':'Episode link',value:v.url||'','data-k':'url'}),
        el('input',{type:'text',maxlength:8,placeholder:'5:10','aria-label':'Runtime',value:v.runtime||'','data-k':'runtime',class:'rt'}),
        el('button',{type:'button',class:'aw-btn sm ghost','aria-label':'Remove episode',text:'×',onclick:function(){r.remove();if(!$$('.aw-ep',eplist).length)addEp();renumber()}})]);
      eplist.appendChild(r);renumber();return r}
    $('#s-add').addEventListener('click',function(){$('input',addEp()).focus()});
    $('#s-paste-go').addEventListener('click',function(){var t=$('#s-paste'),n=0;
      t.value.split(/\n+/).forEach(function(line){line=line.trim();if(!line)return;var url=(line.match(/https?:\/\/\S+/)||[])[0];if(!url)return;
        var rest=line.replace(url,'').split('|').map(function(x){return x.trim()}).filter(Boolean),rtm=rest.filter(function(x){return /^\d{1,3}:\d{2}$/.test(x)})[0];
        var title=rest.filter(function(x){return x!==rtm}).join(' ').replace(/^[-–:\s]+|[-–:\s]+$/g,'');
        var blank=$$('.aw-ep',eplist).filter(function(r){return !$('[data-k=url]',r).value&&!$('[data-k=title]',r).value})[0];if(blank)blank.remove();
        addEp({title:title,url:url,runtime:rtm||''});n++});
      if(n){t.value='';msg(plural(n,'episode')+' added. Check the titles, then send the season.','ok')}else msg('Paste one link per line, e.g. “Pilot | https://youtu.be/… | 5:10”.','err')});
    addEp();
    fs.addEventListener('submit',function(e){e.preventDefault();var b=$('#s-submit');
      var eps=$$('.aw-ep',eplist).map(function(r){return {title:$('[data-k=title]',r).value,url:$('[data-k=url]',r).value.trim(),runtime:$('[data-k=runtime]',r).value}}).filter(function(x){return x.url||x.title});
      if(fs.series.value.trim().length<2){msg('Give the series a name.','err');fs.series.focus();return}
      if(!eps.length){msg('Add at least one episode link.','err');return}
      var bad=eps.map(function(x,i){return /^https?:\/\/\S+\.\S+/.test(x.url)?0:i+1}).filter(Boolean);
      if(bad.length){msg('Episode '+bad.join(', ')+': add the full link.','err');return}
      var cast=$$('#s-cast .aw-cast-row').map(function(r){var cb=$('input[type=checkbox]',r);return cb.checked?{username:cb.value,role:$('input[type=text]',r).value}:null}).filter(Boolean);
      var body={series:fs.series.value,season:fs.season.value,style:fs.style.value,year:fs.year.value,tagline:fs.tagline.value,cast:cast,director:fs.director.value,studio:fs.studio.value,episodes:eps};
      if(spost.poster)body.poster=spost.poster;busy(b,true,'Sending '+plural(eps.length,'episode')+'…');
      api('/aiwood/seasons',body).then(function(j){busy(b,false);if(!j.ok){msg(j.error,'err');return}
        msg(j.series.name+' season '+j.series.season+': '+plural(j.films.length,'episode')+' sent for review. We’ll email you when the season is live.','ok');
        fs.reset();clearSlots(fs);spost={};eplist.textContent='';addEp();tab('mine');try{history.replaceState(null,'','#mine')}catch(x){}})});
    /* username check */
    var uin=$('#a-username'),uh=$('#a-uhint'),ut=null,uok=false;
    function uhint(t,k){uh.textContent=t;uh.className='aw-hint'+(k?' '+k:'')}
    uin.addEventListener('input',function(){var v=uin.value.trim().toLowerCase().replace(/^@/,'');if(uin.value!==v)uin.value=v;uok=false;clearTimeout(ut);
      if(!v){uhint('3 to 20 lowercase letters, numbers, dots or underscores.');return}
      if(editA&&v===editA.username){uok=true;uhint('This is your current username.','ok');return}
      uhint('Checking…');ut=setTimeout(function(){api('/aiwood/username?u='+encodeURIComponent(v)+(editA?'&id='+editA.id:'')).then(function(j){
        if(uin.value.trim()!==v)return;if(!j.ok){uhint(j.error,'err');return}
        uok=j.available;uhint(j.available?'@'+v+' is available. It’s held for you once you send the application.':j.reason,j.available?'ok':'err')})},350)});
    function resetActor(){fa.reset();$('#a-adult').hidden=false;clearSlots(fa);imgs={};editA=null;uok=false;uhint('3 to 20 lowercase letters, numbers, dots or underscores.');
      $('#a-submit').textContent='Send for casting';$('#a-cancel').hidden=true;uin.disabled=false}
    $('#a-cancel').addEventListener('click',resetActor);
    fa.addEventListener('submit',function(e){e.preventDefault();var b=$('#a-submit');
      var miss=[];if(!uin.value.trim())miss.push('a username');if(fa.name.value.trim().length<2)miss.push('a screen name');
      if(!editA&&!imgs.headshot)miss.push('a headshot');
      var child=fa.kind.value===CHILD;if(!fa.not_real_person.checked||(!child&&!fa.adult.checked)||!fa.rights.checked)miss.push(child?'both declarations':'all three declarations');
      if(miss.length){msg('Please add '+miss.join(', ')+'.','err');return}
      if(!uok&&!(editA&&uin.value.trim()===editA.username)){msg('Pick an available username first.','err');uin.focus();return}
      var body={username:uin.value.trim(),name:fa.name.value,kind:fa.kind.value,style:fa.style.value,style2:fa.style2.value,bio:fa.bio.value,
        not_real_person:fa.not_real_person.checked,adult:fa.adult.checked,rights:fa.rights.checked};
      Object.keys(imgs).forEach(function(k){if(imgs[k])body[k]=imgs[k]});
      busy(b,true,'Sending…');
      api(editA?'/aiwood/actors/'+editA.id+'/update':'/aiwood/actors',body).then(function(j){busy(b,false);
        if(!j.ok){msg(j.error,'err');return}
        msg((editA?'Changes sent. ':'Application sent. ')+'@'+j.actor.username+' is in casting review now. We’ll email you when there’s a decision.','ok');
        resetActor();tab('mine');try{history.replaceState(null,'','#mine')}catch(e){}})});
    /* film form */
    function castPicker(sel){var box=$('#f-cast');box.textContent='';sel=sel||[];
      if(!mine.castable.length){box.appendChild(el('p',{class:'aw-hint',text:'You can credit your own AI actors once they’re Selected. You can still submit a film without cast.'}));return}
      mine.castable.forEach(function(c){var s=sel.filter(function(x){return x.username===c.username})[0];
        var cb=el('input',{type:'checkbox',value:c.username,checked:!!s}),role=el('input',{type:'text',maxlength:40,placeholder:'Role, e.g. Lead','aria-label':'Role for '+c.name,value:s?s.role:''});
        box.appendChild(el('div',{class:'aw-cast-row'},[el('label',{class:'aw-check'},[cb,c.name+' ',el('span',{class:'aw-user',text:'@'+c.username})]),role]))})}
    function resetFilm(){ff.reset();clearSlots(ff);poster={};editF=null;castPicker();if(mine.creditable)creditPicker();$('#f-submit').textContent='Submit film';$('#f-cancel').hidden=true}
    $('#f-cancel').addEventListener('click',resetFilm);
    ff.addEventListener('submit',function(e){e.preventDefault();var b=$('#f-submit');
      if(ff.title.value.trim().length<2||!/^https?:\/\/\S+\.\S+/.test(ff.url.value.trim())){msg('Add the title and the full link to the film.','err');return}
      var cast=$$('.aw-cast-row',ff).map(function(r){var cb=$('input[type=checkbox]',r);return cb.checked?{username:cb.value,role:$('input[type=text]',r).value}:null}).filter(Boolean);
      var body={title:ff.title.value,url:ff.url.value.trim(),kind:ff.kind.value,style:ff.style.value,runtime:ff.runtime.value,year:ff.year.value,tagline:ff.tagline.value,cast:cast,
        director:ff.director.value,studio:ff.studio.value};
      if(poster.poster)body.poster=poster.poster;
      busy(b,true,'Sending…');
      api(editF?'/aiwood/films/'+editF.id+'/update':'/aiwood/films',body).then(function(j){busy(b,false);
        if(!j.ok){msg(j.error,'err');return}
        msg('“'+j.film.title+'” is in review. We’ll email you when it’s live.','ok');resetFilm();tab('mine');try{history.replaceState(null,'','#mine')}catch(e){}})});
    /* my casting */
    function loadMine(){api('/aiwood/mine').then(function(j){if(!j.ok){msg(j.error,'err');return}mine=j;castPicker(editF?editF.cast:null);
      if(!editF)creditPicker();
      fill($('#my-creators'),(j.creators||[]).map(function(c){return el('div',{class:'aw-item'},[el('div',{class:'thumb sq'},c.logo?[el('img',{src:c.logo,alt:''})]:[]),
        el('div',{class:'info'},[el('div',{class:'aw-row'},[el('b',{text:c.name+' · @'+c.handle}),el('span',{class:'aw-status '+c.status,text:c.status==='approved'?'Live':c.status==='pending'?'In review':'Not approved'})]),
          el('span',{class:'aw-sub',text:[c.kind_label,c.city].filter(Boolean).join(' · ')}),c.reject_reason?el('span',{class:'aw-reason',text:'Reason: '+c.reject_reason}):null,
          el('span',{class:'aw-sub',text:c.hire?'● Open for work · '+c.services.join(', '):'Not taking work through AIwood'}),
          el('div',{class:'acts'},[c.status==='approved'?el('a',{class:'aw-btn sm ghost',href:'creator.html?c='+encodeURIComponent(c.handle),text:'View profile'}):null,
            el('button',{type:'button',class:'aw-btn sm',text:'Hiring & portfolio',onclick:function(e){var it=e.target.closest('.aw-item'),open=$('.aw-hp',it);if(open){open.remove();return}
              $('.info',it).appendChild(hirePanel(c,(j.work||{})[c.id]||[],j.services||[]))}}),
            el('button',{type:'button',class:'aw-btn sm ghost',text:'Edit',onclick:function(){editCreator(c)}}),
            el('button',{type:'button',class:'aw-btn sm danger',text:'Delete',onclick:function(){if(confirm('Delete @'+c.handle+'? Films stay, but lose this credit.'))
              api('/aiwood/creators/'+c.id+'/delete',{}).then(function(k){if(k.ok)loadMine();else msg(k.error,'err')})}})])])])}),
        'No director or production house profile yet. Register one in the Director / studio tab.');
      var la=$('#my-actors'),lf=$('#my-films');
      fill(la,j.actors.map(function(a){return el('div',{class:'aw-item'},[el('div',{class:'thumb'},a.headshot?[el('img',{src:a.headshot,alt:''})]:[]),
        el('div',{class:'info'},[el('div',{class:'aw-row'},[el('b',{text:a.name+' · @'+a.username}),statusChip(a.status)]),
          el('span',{class:'aw-sub',text:[kindLabel(a.kind),styles(a)].filter(Boolean).join(' · ')}),
          a.reject_reason?el('span',{class:'aw-reason',text:'Reason: '+a.reject_reason}):null,
          el('div',{class:'acts'},[a.status==='approved'?el('a',{class:'aw-btn sm',href:'studio.html?u='+encodeURIComponent(a.username),text:'Description & feed'}):null,
            a.status==='approved'?el('a',{class:'aw-btn sm ghost',href:'actor.html?u='+encodeURIComponent(a.username),text:'View profile'}):null,
            a.child&&!IS_ADMIN?null:el('button',{type:'button',class:'aw-btn sm ghost',text:'Edit look sheet',onclick:function(){editActor(a)}}),
            a.original?null:el('button',{type:'button',class:'aw-btn sm danger',text:'Delete',onclick:function(){if(confirm('Delete @'+a.username+'? The username becomes free for others.'))
              api('/aiwood/actors/'+a.id+'/delete',{}).then(function(k){if(k.ok)loadMine();else msg(k.error,'err')})}})])])])}),'No AI actors yet. Register one in the first tab.');
      fill(lf,j.films.map(function(f){return el('div',{class:'aw-item'},[el('div',{class:'thumb wide'},f.poster?[el('img',{src:f.poster,alt:''})]:[]),
        el('div',{class:'info'},[el('div',{class:'aw-row'},[el('b',{text:f.title}),el('span',{class:'aw-status '+f.status,text:f.status==='approved'?'Live':f.status==='pending'?'In review':'Not listed'})]),
          el('span',{class:'aw-sub',text:[f.series?f.series.name+' '+epLabel(f):null,f.kind,f.style,f.runtime?rt(f.runtime):null].filter(Boolean).join(' · ')}),
          f.reject_reason?el('span',{class:'aw-reason',text:'Reason: '+f.reject_reason}):null,
          el('div',{class:'acts'},[f.status==='approved'?el('a',{class:'aw-btn sm ghost',href:'film.html?f='+encodeURIComponent(f.slug),text:'View'}):null,
            el('button',{type:'button',class:'aw-btn sm ghost',text:'Edit',onclick:function(){editFilm(f)}}),
            el('button',{type:'button',class:'aw-btn sm danger',text:'Delete',onclick:function(){if(confirm('Delete “'+f.title+'”?'))
              api('/aiwood/films/'+f.id+'/delete',{}).then(function(k){if(k.ok)loadMine();else msg(k.error,'err')})}})])])])}),'No films yet. Submit one in the second tab.')})}
    function editActor(a){resetActor();editA=a;uin.value=a.username;uok=true;uhint(a.status==='approved'?'A Selected actor’s username can’t be changed.':'This is your current username.','ok');
      uin.disabled=a.status==='approved';fa.name.value=a.name;
      if(a.kind===CHILD&&!$('#a-kind option[value="'+CHILD+'"]'))$('#a-kind').appendChild(el('option',{value:CHILD,text:'Child character'}));
      fa.kind.value=a.kind;kindChanged();fa.style.value=a.style||'Other';fa.style2.value=a.style2||'';fa.bio.value=a.bio||'';
      ['headshot','front','side','body'].forEach(function(k){previewSlot(fa,k,a[k])});
      $('#a-submit').textContent='Send changes for review';$('#a-cancel').hidden=false;tab('actor');
      msg('Editing @'+a.username+'. Saving sends it back to casting review'+(a.status==='approved'?', and the profile is hidden until it’s Selected again.':'.'),'')}
    function editFilm(f){resetFilm();editF=f;ff.title.value=f.title;ff.url.value=f.url;ff.kind.value=f.kind;ff.style.value=f.style;ff.runtime.value=f.runtime?rt(f.runtime):'';
      ff.year.value=f.year||'';ff.tagline.value=f.tagline||'';castPicker(f.cast);creditPicker({director:f.director&&f.director.handle,studio:f.studio&&f.studio.handle});previewSlot(ff,'poster',f.poster);
      $('#f-submit').textContent='Send changes for review';$('#f-cancel').hidden=false;tab('film')}
  }


  /* ---------- studio: the owner edits the description and posts to the feed (22 Nov 2026) ---------- */
  if(page==='studio'){
    var sun=(param('u')||'').toLowerCase(),main=$('#st-main');
    META.then(function(m){
      if(!m.user){main.textContent='';$('#st-out').hidden=false;return}
      if(!m.user.verified){main.textContent='';msg('Confirm your email first: open the link we emailed to '+m.user.email+'.','err');return}
      if(!sun){api('/aiwood/studio').then(function(j){main.textContent='';if(!j.ok){msg(j.error,'err');return}
        if(j.actors.length===1){location.replace('studio.html?u='+encodeURIComponent(j.actors[0].username));return}
        $('#st-pick').hidden=false;
        fill($('#st-list'),j.actors.map(function(a){return el('a',{class:'aw-item',href:'studio.html?u='+encodeURIComponent(a.username),style:'color:inherit'},[
          el('div',{class:'thumb'},a.headshot?[el('img',{src:a.headshot,alt:''})]:[]),el('div',{class:'info'},[el('b',{text:a.name+' · @'+a.username}),
            el('span',{class:'aw-sub',text:[kindLabel(a.kind),styles(a)].filter(Boolean).join(' · ')})])])}),
          'You don’t manage any AI actors yet. When Void AI Studios gives you one, you’ll get an email with a link.')});return}
      api('/aiwood/studio/'+encodeURIComponent(sun)).then(function(j){main.textContent='';
        if(!j.ok){msg(j.error,'err');return}studio(j.actor,j.posts,j.admin)})});

    function counter(input,max){var c=el('span',{class:'aw-hint',style:'text-align:right'});function up(){c.textContent=input.value.length+' / '+max}input.addEventListener('input',up);up();return c}
    function studio(a,posts,admin){
      document.title=a.name+' · Studio · AIwood';$('#aw-crumb').textContent=a.name;
      var held=a.child&&!admin,live=a.status==='approved';
      if(param('welcome'))msg('Welcome. You now manage '+a.name+'. Edit the description and post as many photos as you like.','ok');
      var head=el('div',{class:'aw-st-head'},[el('div',{class:'aw-st-face'},a.headshot?[el('img',{src:a.headshot,alt:''})]:[el('b',{text:a.name.replace(/^THE\s+/i,'').charAt(0)})]),
        el('div',{class:'aw-st-id'},[el('p',{class:'aw-eyebrow',style:'margin:0',text:'Studio'}),el('h1',{text:a.name}),el('p',{class:'aw-handle',text:'@'+a.username}),
          el('span',{class:'aw-sub',text:[kindLabel(a.kind),styles(a),a.original?'Void Original':null].filter(Boolean).join(' · ')}),
          el('div',{class:'aw-btns'},[live?el('a',{class:'aw-btn sm ghost',href:'actor.html?u='+encodeURIComponent(a.username),text:'View public profile'}):el('span',{class:'aw-status pending',text:'In casting review'})])])]);
      main.appendChild(head);
      if(live){var faceBox=$('.aw-st-face',head),picNote=el('p',{class:'aw-hint',hidden:!a.pending_headshot,text:'Your new picture is waiting for review.'});
        var picIn=el('input',{type:'file',accept:'image/png,image/jpeg,image/webp',class:'sr',id:'st-pic'});
        var picBtn=el('label',{class:'aw-btn sm ghost',for:'st-pic',tabindex:'0',onkeydown:function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();picIn.click()}}},['Change picture',picIn]);
        picIn.addEventListener('change',function(){var file=picIn.files[0];picIn.value='';if(!file)return;
          readImage(file,1400).then(function(d){busy(picBtn,true,'Uploading…');return api('/aiwood/actors/'+a.id+'/headshot',{image:d}).then(function(k){busy(picBtn,false);picBtn.appendChild(picIn);
            if(!k.ok){msg(k.error,'err');return}
            if(k.held){picNote.hidden=false;msg('New picture sent. It replaces the current one once Void AI Studios approves it.','ok')}
            else{faceBox.textContent='';faceBox.appendChild(el('img',{src:k.actor.headshot,alt:''}));msg('Profile picture updated.','ok')}})},function(err){msg(err.message,'err')})});
        $('.aw-st-id .aw-btns',head).appendChild(picBtn);$('.aw-st-id',head).appendChild(picNote)}
      if(held)main.appendChild(el('p',{class:'aw-st-note',text:a.name+' is a child character, so Void AI Studios checks new photos, profile pictures and description changes before they appear on the profile. It usually takes a day.'}));

      /* description */
      var f=el('form',{class:'aw-form aw-st-card',novalidate:true});
      var bio=el('input',{type:'text',name:'bio',maxlength:160,value:(a.pending_at?a.pending_bio:a.bio)||'',placeholder:'One line, in their voice'});
      var about=el('textarea',{name:'about',maxlength:1500,rows:8,placeholder:'Who is '+a.name+'? Personality, backstory, what they love, the films they belong to…'});
      about.value=(a.pending_at?a.pending_about:a.about)||'';
      var save=el('button',{type:'submit',class:'aw-btn',text:'Save description'});
      f.appendChild(el('div',{class:'aw-head',style:'margin-bottom:4px'},[el('h2',{class:'aw-h2',style:'font-size:40px',text:'Character description'})]));
      if(a.pending_at)f.appendChild(el('p',{class:'aw-st-note',text:'Your last change is waiting for review. Saving again replaces it.'}));
      f.appendChild(el('label',{},['Short line',bio,counter(bio,160)]));
      f.appendChild(el('label',{},['Description',about,counter(about,1500)]));
      f.appendChild(el('div',{class:'aw-btns'},[save,el('span',{class:'aw-hint',text:held?'Changes go to review first.':'Changes show on the profile straight away.'})]));
      f.addEventListener('submit',function(e){e.preventDefault();busy(save,true,'Saving…');
        api('/aiwood/actors/'+a.id+'/about',{bio:bio.value,about:about.value}).then(function(k){busy(save,false);
          if(!k.ok){msg(k.error,'err');return}msg(k.held?'Saved. Void AI Studios will check it before it’s public.':'Saved. The profile is updated.','ok')})});
      main.appendChild(f);

      /* feed */
      var grid=el('div',{class:'aw-feed'}),queue=[],qbox=el('div',{class:'aw-st-queue'});
      function postTile(p){var t=el('div',{class:'aw-feed-tile mine'},[el('img',{src:p.image,alt:p.caption||'',loading:'lazy'}),
        p.status==='pending'?el('span',{class:'aw-tag tl',text:'In review'}):null,p.caption?el('span',{class:'aw-st-cap',text:p.caption}):null,
        el('button',{type:'button',class:'aw-st-del','aria-label':'Delete this photo',text:'×',onclick:function(){if(!confirm('Delete this photo?'))return;
          api('/aiwood/posts/'+p.id+'/delete',{}).then(function(k){if(k.ok){t.remove();countPosts()}else msg(k.error,'err')})}})]);return t}
      var countEl=el('span',{class:'aw-hint'});function countPosts(){var n=$$('.aw-feed-tile',grid).length;countEl.textContent=n?plural(n,'photo'):'No photos yet.'}
      posts.forEach(function(p){grid.appendChild(postTile(p))});
      var pick=el('input',{type:'file',accept:'image/png,image/jpeg,image/webp',multiple:true,class:'sr',id:'st-files'});
      var go=el('button',{type:'button',class:'aw-btn',text:'Post',hidden:true});
      function drawQueue(){qbox.textContent='';queue.forEach(function(q){qbox.appendChild(q.node)});go.hidden=!queue.length;go.textContent='Post '+plural(queue.length,'photo')}
      pick.addEventListener('change',function(){var files=[].slice.call(pick.files);pick.value='';
        files.reduce(function(pr,file){return pr.then(function(){return readImage(file,1600).then(function(d){
          var cap=el('input',{type:'text',maxlength:300,placeholder:'Caption (optional)','aria-label':'Caption for '+file.name});
          var q={data:d,cap:cap};q.node=el('div',{class:'aw-st-q'},[el('img',{src:d,alt:''}),cap,
            el('button',{type:'button',class:'aw-st-del','aria-label':'Remove',text:'×',onclick:function(){queue.splice(queue.indexOf(q),1);drawQueue()}})]);
          queue.push(q);drawQueue()},function(err){msg(file.name+': '+err.message,'err')})})},Promise.resolve())});
      go.addEventListener('click',function(){var total=queue.length,done=0,failed=0,kept=[];busy(go,true,'Posting 1 of '+total+'…');
        (function next(){if(!queue.length){queue=kept;busy(go,false);drawQueue();countPosts();
            msg(failed?plural(done,'photo')+' posted, '+failed+' didn’t go through (they’re still below).':(held?plural(done,'photo')+' sent. They appear once Void AI Studios checks them.':plural(done,'photo')+' posted.'),failed?'err':'ok');return}
          var q=queue[0];go.textContent='Posting '+(done+failed+1)+' of '+total+'…';
          api('/aiwood/actors/'+a.id+'/posts',{image:q.data,caption:q.cap.value}).then(function(k){
            if(k.ok){queue.shift();done++;grid.insertBefore(postTile(k.post),grid.firstChild);next()}
            else{failed++;var r=$('.aw-reason',q.node);if(r)r.remove();q.node.appendChild(el('span',{class:'aw-reason',text:k.error}));kept.push(queue.shift());
              if(k.status===429){queue=kept.concat(queue);busy(go,false);drawQueue();countPosts();msg(k.error,'err');return}next()}})})()});
      var feedSec=el('div',{class:'aw-st-card'},[el('div',{class:'aw-head',style:'margin-bottom:4px'},[el('div',{},[el('h2',{class:'aw-h2',style:'font-size:40px',text:'Feed'}),countEl]),
        live?el('label',{class:'aw-btn ghost',for:'st-files',tabindex:'0',onkeydown:function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();pick.click()}}},['+ Add photos',pick]):null]),
        live?el('p',{class:'aw-hint',text:'Pick as many as you like. PNG, JPG or WebP, at least 300 × 300 pixels. Newest shows first on the profile.'}):
          el('p',{class:'aw-st-note',text:'The feed opens once '+a.name+' is Selected.'}),
        qbox,el('div',{class:'aw-btns'},[go]),grid]);
      main.appendChild(feedSec);countPosts();
    }
  }

  /* ---------- admin ---------- */
  if(page==='admin'){
    api('/admin/aiwood/subscribers').then(function(j){var n=$('#adm-subs-n'),b=$('#adm-subs-csv');if(!n)return;
      if(!j.ok){n.textContent=j.error||'Could not load sign-ups.';return}
      var by={};j.subscribers.forEach(function(r){by[r.topic]=(by[r.topic]||0)+1});
      n.textContent=j.subscribers.length?plural(j.subscribers.length,'sign-up')+': '+Object.keys(by).map(function(k){return (k==='news'?'Friday list':k.replace('soon:','Notify · '))+' '+by[k]}).join(', '):'No sign-ups yet.';
      if(!j.subscribers.length)return;b.hidden=false;
      b.addEventListener('click',function(){var csv='email,list,joined\n'+j.subscribers.map(function(r){return [r.email,r.topic,new Date(r.created_at*1000).toISOString().slice(0,10)].map(function(v){return '"'+String(v).replace(/"/g,'""')+'"'}).join(',')}).join('\n');
        var u=URL.createObjectURL(new Blob([csv],{type:'text/csv'})),a=el('a',{href:u,download:'aiwood-signups.csv'});document.body.appendChild(a);a.click();a.remove();setTimeout(function(){URL.revokeObjectURL(u)},2000)})});
    var HT={'#posts':'posts','#creators':'creators'},type=HT[location.hash]||'actors',status='pending',list=$('#adm-list');
    $$('[data-type]').forEach(function(x){x.setAttribute('aria-selected',x.getAttribute('data-type')===type?'true':'false')});
    function load(){list.textContent='';list.appendChild(el('div',{class:'aw-empty',text:'Loading…'}));$('#adm-rejected').hidden=type==='posts';
      if(type==='posts')return loadPosts();
      api('/admin/aiwood?type='+type+'&status='+status).then(function(j){
        if(j.status===401){location.replace('/account.html?next='+encodeURIComponent('/aiwood/admin.html'));return}
        if(!j.ok){list.textContent='';msg(j.error,'err');return}
        badges(j.counts);
        fill(list,j.items.map({actors:actorItem,films:filmItem,creators:creatorItem}[type]),status==='pending'?'Nothing waiting.':'Nothing here.')})}
    function badges(counts){$$('[data-type]').forEach(function(b){var t=b.getAttribute('data-type'),n=(counts[t]||{}).pending||0;
      b.textContent=({actors:'AI actors',films:'Films',creators:'Directors & studios',posts:'Feed & edits'})[t]+(n?' ('+n+' waiting)':'')})}
    function loadPosts(){var st=status==='approved'?'live':'pending';
      api('/admin/aiwood/posts?status='+st).then(function(j){
        if(j.status===401){location.replace('/account.html?next='+encodeURIComponent('/aiwood/admin.html'));return}
        if(!j.ok){list.textContent='';msg(j.error,'err');return}
        var b=$('[data-type=posts]');b.textContent='Feed & edits'+(j.waiting?' ('+j.waiting+' waiting)':'');
        var items=(j.edits||[]).map(function(a){var txt=a.pending_bio!==null||a.pending_about!==null;
          return el('div',{class:'aw-item'},[el('div',{class:'info'},[
          el('div',{class:'aw-row'},[el('b',{text:'Profile change · '+a.name+' · @'+a.username}),el('span',{class:'aw-status pending',text:'In review'})]),
          el('span',{class:'aw-sub',text:'From '+(a.by||'?')+' · '+day(a.pending_at)}),
          a.pending_headshot?el('div',{class:'aw-adm-imgs'},[a.headshot?el('a',{href:a.headshot,target:'_blank',rel:'noopener'},[el('img',{src:a.headshot,alt:'Current picture'}),el('span',{text:'NOW'})]):null,
            el('a',{href:a.pending_headshot,target:'_blank',rel:'noopener'},[el('img',{src:a.pending_headshot,alt:'New picture'}),el('span',{text:'NEW PICTURE'})])]):null,
          txt?el('span',{class:'aw-sub',text:'Short line now: '+(a.bio||'(empty)')}):null,txt?el('span',{class:'aw-sub',text:'Short line new: '+(a.pending_bio||'(empty)')}):null,
          txt?el('p',{class:'aw-adm-about',text:a.pending_about||'(no description)'}):null,
          el('div',{class:'acts'},[el('button',{type:'button',class:'aw-btn sm',text:'Approve',onclick:function(){act('/admin/aiwood/actors/'+a.id+'/edit/approve')}}),
            el('button',{type:'button',class:'aw-btn sm danger',text:'Discard',onclick:function(){act('/admin/aiwood/actors/'+a.id+'/edit/discard')}})])])])});
        if(j.posts.length){var grid=el('div',{class:'aw-adm-posts'});j.posts.forEach(function(p){grid.appendChild(el('div',{class:'aw-adm-post'},[
          el('a',{href:p.image,target:'_blank',rel:'noopener'},[el('img',{src:p.image,alt:'Photo for @'+p.username,loading:'lazy'})]),
          el('b',{text:p.name+' · @'+p.username}),p.caption?el('span',{class:'aw-sub',text:'“'+p.caption+'”'}):null,
          el('span',{class:'aw-sub',text:(p.by||'Void')+' · '+day(p.created_at)}),
          el('div',{class:'acts'},[p.status==='pending'?el('button',{type:'button',class:'aw-btn sm',text:'Approve',onclick:function(){act('/admin/aiwood/posts/'+p.id+'/approve')}}):null,
            el('button',{type:'button',class:'aw-btn sm danger',text:'Delete',onclick:function(){act('/admin/aiwood/posts/'+p.id+'/delete',{},'Delete this photo for good?')}})])]))});
          items.push(grid)}
        fill(list,items,st==='pending'?'Nothing waiting. Photos for adult AI actors go live straight away; child characters’ photos and description changes wait here.':'No feed photos yet.')})}
    function transferBox(a){var email=el('input',{type:'email',maxlength:200,placeholder:'Their email','aria-label':'Email to give @'+a.username+' to',class:'aw-adm-in'}),
      name=el('input',{type:'text',maxlength:80,placeholder:'Their name (optional)','aria-label':'Their name',class:'aw-adm-in'});
      var go=el('button',{type:'button',class:'aw-btn sm',text:'Send link',onclick:function(){var v=email.value.trim();
        if(!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)){msg('Enter their email address.','err');email.focus();return}
        if(!confirm('Give @'+a.username+' to '+v+'? They get an email with a link to edit the description and post photos.'))return;
        busy(go,true,'Sending…');api('/admin/aiwood/actors/'+a.id+'/transfer',{email:v,name:name.value}).then(function(j){busy(go,false);
          if(j.ok){msg('@'+a.username+' now belongs to '+j.owner.email+'. They’ve been emailed the link.','ok');load()}else msg(j.error,'err')})}});
      var back=a.owner?el('button',{type:'button',class:'aw-btn sm ghost',text:'Take back',onclick:function(){
        act('/admin/aiwood/actors/'+a.id+'/transfer',{email:''},'Take @'+a.username+' back from '+a.owner.email+'? They lose access.')}}):null;
      var box=el('div',{class:'acts',hidden:true},[email,name,go]);
      return [el('button',{type:'button',class:'aw-btn sm ghost',text:a.owner?'Transfer / resend link':'Transfer',onclick:function(){box.hidden=!box.hidden;if(!box.hidden)email.focus()}}),back,box]}
    function act(path,body,confirmText){if(confirmText&&!confirm(confirmText))return;api(path,body||{}).then(function(j){if(j.ok){msg('Done.','ok');load()}else msg(j.error,'err')})}
    function buttons(kind,x){var base='/admin/aiwood/'+kind+'/'+x.id+'/',label=kind==='actors'?'@'+x.username:kind==='creators'?'@'+x.handle:'“'+x.title+'”';
      var reason=el('input',{type:'text',maxlength:300,placeholder:'Reason the creator will see','aria-label':'Reason for not selecting '+label,hidden:true,style:'flex:1 1 260px;background:#0F1115;border:1px solid #262932;color:#E9E4D8;padding:8px 10px;min-height:36px;border-radius:2px;font:inherit;font-size:14px'});
      var send=el('button',{type:'button',class:'aw-btn sm danger',text:'Send rejection',hidden:true,onclick:function(){act(base+'reject',{reason:reason.value})}});
      return el('div',{class:'acts'},[x.status!=='approved'?el('button',{type:'button',class:'aw-btn sm',text:kind==='actors'?'Select':'Approve',onclick:function(){act(base+'approve')}}):null,
        x.status!=='rejected'?el('button',{type:'button',class:'aw-btn sm ghost',text:kind==='actors'?'Don’t select':'Reject',onclick:function(){reason.hidden=false;send.hidden=false;reason.focus()}}):null,
        x.status==='approved'?el('button',{type:'button',class:'aw-btn sm ghost',text:x.featured?'Unfeature':'Feature',onclick:function(){act(base+(x.featured?'unfeature':'feature'))}}):null,
        kind==='actors'&&x.status==='approved'?el('a',{class:'aw-btn sm ghost',href:'studio.html?u='+encodeURIComponent(x.username),text:'Description & feed'}):null,
        el('button',{type:'button',class:'aw-btn sm danger',text:'Delete',onclick:function(){act(base+'delete',{},'Delete '+label+' for good?')}}),reason,send].concat(kind==='actors'?transferBox(x):[]))}
    function owner(x){return x.owner?el('span',{class:'aw-sub',text:(x.original?'Void Original · given to ':'From ')+(x.owner.name||'')+' <'+x.owner.email+'> · '+day(x.updated_at)}):el('span',{class:'aw-sub',text:'Void Original'})}
    function actorItem(a){var pics=['headshot','front','side','body'].filter(function(k){return a[k]}).map(function(k){return el('a',{href:a[k],target:'_blank',rel:'noopener'},[el('img',{src:a[k],alt:a.name+' '+k}),el('span',{text:k.toUpperCase()})])});
      return el('div',{class:'aw-item'},[el('div',{class:'info'},[el('div',{class:'aw-row'},[el('b',{text:a.name+' · @'+a.username}),statusChip(a.status)]),
        el('span',{class:'aw-sub',text:[kindLabel(a.kind),styles(a),a.featured?'Featured':null].filter(Boolean).join(' · ')}),a.bio?el('span',{class:'aw-sub',text:'“'+a.bio+'”'}):null,owner(a),
        el('span',{class:'aw-sub',text:a.child?'Child character · made by Void AI Studios':'Declared: not a real person · clearly an adult · has the rights'}),
        a.reject_reason?el('span',{class:'aw-reason',text:'Reason sent: '+a.reject_reason}):null,
        pics.length?el('div',{class:'aw-adm-imgs'},pics):null,buttons('actors',a)])])}
    function creatorItem(c){return el('div',{class:'aw-item'},[el('div',{class:'thumb sq'},c.logo?[el('img',{src:c.logo,alt:''})]:[]),el('div',{class:'info'},[
      el('div',{class:'aw-row'},[el('b',{text:c.name+' · @'+c.handle}),el('span',{class:'aw-status '+c.status,text:c.status==='approved'?'Live':c.status==='pending'?'In review':'Not approved'})]),
      el('span',{class:'aw-sub',text:[c.kind_label,c.city,c.featured?'Featured':null].filter(Boolean).join(' · ')}),
      c.website?el('a',{href:c.website,target:'_blank',rel:'noopener nofollow',text:c.website,style:'font-size:14px;overflow-wrap:anywhere'}):null,
      c.bio?el('span',{class:'aw-sub',text:'“'+c.bio+'”'}):null,owner(c),el('span',{class:'aw-sub',text:'Declared: this is them, or a company they represent'}),
      c.reject_reason?el('span',{class:'aw-reason',text:'Reason sent: '+c.reject_reason}):null,buttons('creators',c)])])}
    function loadLeads(){var box=$('#adm-leads');if(!box)return;api('/admin/leads').then(function(j){box.textContent='';
      if(!j.ok){box.appendChild(el('span',{class:'aw-sub',text:j.error||'Could not load.'}));return}
      if(!j.leads.length){box.appendChild(el('span',{class:'aw-sub',text:'No briefs yet. Visitors who ask Nisha about ad films, partnerships or production land here, and you’re emailed each one.'}));return}
      j.leads.forEach(function(l){box.appendChild(el('div',{class:'aw-item'},[el('div',{class:'info'},[
        el('div',{class:'aw-row'},[el('b',{text:(j.topics[l.topic]||l.topic)+(l.creator?' (@'+l.creator+')':'')+' · '+(l.name||l.email)+(l.company?' · '+l.company:'')}),el('span',{class:'aw-sub',text:day(l.created_at)})]),
        el('a',{href:'mailto:'+l.email+'?subject='+encodeURIComponent('Re: your '+(j.topics[l.topic]||'')+' brief with Void AI Studios'),text:l.email,style:'font-size:14px'}),
        el('span',{class:'aw-sub',text:[l.budget?'Budget: '+l.budget:null,l.timeline?'When: '+l.timeline:null,l.lang==='ja'?'Asked in Japanese':null].filter(Boolean).join(' · ')}),
        l.message?el('p',{class:'aw-adm-about',text:l.message}):null])]))})})}
    loadLeads();
    function filmItem(f){return el('div',{class:'aw-item'},[el('div',{class:'thumb wide'},f.poster?[el('img',{src:f.poster,alt:''})]:[]),el('div',{class:'info'},[
      el('div',{class:'aw-row'},[el('b',{text:f.title}),el('span',{class:'aw-status '+f.status,text:f.status==='approved'?'Live':f.status==='pending'?'In review':'Not listed'})]),
      el('a',{href:f.url,target:'_blank',rel:'noopener',text:f.url,style:'font-size:14px;overflow-wrap:anywhere'}),
      f.series?el('div',{class:'aw-row',style:'justify-content:flex-start'},[el('span',{class:'aw-badge',text:f.series.name+' · '+epLabel(f)}),
        f.status==='pending'?el('button',{type:'button',class:'aw-btn sm',text:'Approve all of season '+f.series.season,onclick:function(){
          act('/admin/aiwood/seasons/approve',{series:f.series.slug,season:f.series.season},'Approve every waiting episode of '+f.series.name+' season '+f.series.season+'?')}}):null]):null,
      el('span',{class:'aw-sub',text:[f.kind,f.style,f.runtime?rt(f.runtime):null,f.year,f.featured?'Featured':null].filter(Boolean).join(' · ')}),
      f.tagline?el('span',{class:'aw-sub',text:'“'+f.tagline+'”'}):null,
      el('span',{class:'aw-sub',text:f.cast.length?'Cast: '+f.cast.map(function(c){return c.name+' (@'+c.username+')'+(c.role?' as '+c.role:'')}).join(', '):'No cast credited'}),owner(f),
      f.reject_reason?el('span',{class:'aw-reason',text:'Reason sent: '+f.reject_reason}):null,buttons('films',f)])])}
    $$('[data-type]').forEach(function(b){b.addEventListener('click',function(){type=b.getAttribute('data-type');try{history.replaceState(null,'',type==='posts'||type==='creators'?'#'+type:location.pathname)}catch(e){}
      if(type==='posts'&&status==='rejected'){status='pending';$$('[data-status]').forEach(function(x){x.setAttribute('aria-pressed',x.getAttribute('data-status')==='pending'?'true':'false')})}
      $$('[data-type]').forEach(function(x){x.setAttribute('aria-selected',x===b?'true':'false')});load()})});
    $$('[data-status]').forEach(function(b){b.addEventListener('click',function(){status=b.getAttribute('data-status');
      $$('[data-status]').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});load()})});
    window.addEventListener('hashchange',function(){var b=$('[data-type='+(HT[location.hash]||'actors')+']');if(b&&b.getAttribute('aria-selected')!=='true')b.click()});
    load();
  }
})();
