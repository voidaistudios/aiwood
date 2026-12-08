/* Void AI Studios · tools directory, accounts, submissions and admin (added 10 Nov 2026).
   Talks only to /api on this site. User text is always inserted as text, never as HTML. */
(function(){
  var page=document.body.getAttribute('data-page');
  var $=function(s,r){return (r||document).querySelector(s)};
  var $$=function(s,r){return [].slice.call((r||document).querySelectorAll(s))};
  function el(tag,attrs,kids){var e=document.createElement(tag);attrs=attrs||{};
    Object.keys(attrs).forEach(function(k){var v=attrs[k];if(v==null||v===false)return;
      if(k==='text')e.textContent=v;else if(k==='class')e.className=v;else if(k.slice(0,2)==='on')e.addEventListener(k.slice(2),v);else e.setAttribute(k,v===true?'':v)});
    (kids||[]).forEach(function(c){if(c!=null)e.appendChild(typeof c==='string'?document.createTextNode(c):c)});return e}
  function api(path,body){
    var o={credentials:'same-origin',headers:{'Accept':'application/json'}};
    if(body!==undefined){o.method='POST';o.headers['Content-Type']='application/json';o.headers['X-Void']='1';o.body=JSON.stringify(body)}
    return fetch('/api'+path,o).then(function(r){return r.json().catch(function(){return {ok:false,error:'The server sent a bad reply.'}}).then(function(j){j.status=r.status;return j})},
      function(){return {ok:false,error:'Could not reach the server. Check your connection.'}});
  }
  function msg(box,text,kind){if(!box)return;box.textContent=text||'';box.className='td-msg'+(kind?' '+kind:'');box.hidden=!text;if(text)box.scrollIntoView({block:'nearest'})}
  function param(k){var m=new RegExp('[?&]'+k+'=([^&]*)').exec(location.search);return m?decodeURIComponent(m[1].replace(/\+/g,' ')):null}
  function busy(btn,on,label){if(!btn)return;if(on){btn.dataset.l=btn.textContent;btn.textContent=label||'Working…';btn.disabled=true}else{btn.textContent=btn.dataset.l||btn.textContent;btn.disabled=false}}
  function logoEl(t,big){var box=el('div',{class:'td-logo'});
    if(t.logo){box.appendChild(el('img',{src:t.logo,alt:'',loading:'lazy',width:52,height:52}))}else box.textContent=(t.name||'?').trim().charAt(0).toUpperCase();
    return box}
  function ago(ts){if(!ts)return'';var d=new Date(ts*1000);try{return d.toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'})}catch(e){return d.toDateString()}}

  /* account link in the nav, on every tools page */
  var ME=null;
  var meReady=api('/me').then(function(j){ME=j.ok?j:{user:null,categories:[],pricing:[]};
    var nav=$('#main-nav');if(nav&&!$('.acct',nav)){
      var a=el('a',{class:'acct',href:ME.user?'submit.html':'account.html',text:ME.user?'My tools':'Sign in'});
      var cta=$('.btn',nav);nav.insertBefore(a,cta||null)}
    return ME});

  /* ---------------- directory ---------------- */
  if(page==='directory'){
    var grid=$('#td-grid'),q=$('#td-q'),cats=$('#td-cats'),count=$('#td-count'),cur='',timer;
    function card(t){
      return el('a',{class:'td-card'+(t.featured?' feat':''),href:t.url,target:'_blank',rel:'nofollow ugc noopener'},[
        el('div',{class:'td-top'},[logoEl(t),el('div',{},[el('div',{class:'td-name',text:t.name})])]),
        el('p',{class:'td-tag',text:t.tagline}),
        el('div',{class:'td-meta'},[t.featured?el('span',{class:'f',text:'Featured'}):null,el('span',{text:t.category}),el('span',{text:t.pricing}),el('span',{class:'go',text:'Visit ↗'})])
      ])}
    function load(){
      var qs='?q='+encodeURIComponent(q.value.trim())+(cur?'&cat='+encodeURIComponent(cur):'');
      api('/tools'+qs).then(function(j){
        grid.textContent='';
        if(!j.ok){grid.appendChild(el('div',{class:'td-empty',text:j.error||'The directory is offline right now.'}));return}
        if(!cats.childElementCount){
          ['All'].concat(j.categories).forEach(function(c){
            var b=el('button',{type:'button',class:'td-cat','aria-pressed':c==='All'?'true':'false',text:c,onclick:function(){
              cur=c==='All'?'':c;$$('.td-cat',cats).forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});load()}});
            cats.appendChild(b)})}
        count.textContent=j.tools.length+(j.tools.length===1?' tool':' tools');
        if(!j.tools.length){grid.appendChild(el('div',{class:'td-empty'},['No tools match that yet. ',el('a',{href:'submit.html',style:'color:var(--gold)',text:'Submit yours'}),'.']));return}
        j.tools.forEach(function(t){grid.appendChild(card(t))});
      })}
    q.addEventListener('input',function(){clearTimeout(timer);timer=setTimeout(load,250)});
    load();
  }

  /* ---------------- account: sign in / sign up / forgot / reset ---------------- */
  if(page==='account'){
    var box=$('#td-msg');
    var errs={link:'That confirmation link has expired or was already used. Sign in and we can send a new one.',
      google:'Google sign-in didn’t finish. Please try again.',google_off:'Google sign-in isn’t switched on yet. Use email and password for now.',
      google_email:'Your Google account’s email isn’t confirmed, so we can’t use it.',banned:'This account is suspended.',
      manage:'That AIwood link has expired or was already used. Sign in with the same email to manage your AI actor. No password yet? Use “Forgot password” to set one.'};
    if(param('error'))msg(box,errs[param('error')]||'Something went wrong. Please try again.','err');
    function show(id){$$('[data-pane]').forEach(function(p){p.hidden=p.getAttribute('data-pane')!==id});
      $$('.td-tabs button').forEach(function(b){b.setAttribute('aria-selected',b.getAttribute('data-to')===id?'true':'false')})}
    $$('[data-to]').forEach(function(b){b.addEventListener('click',function(){show(b.getAttribute('data-to'));msg(box,'')})});
    var nxt=param('next');var safeNext=nxt&&/^\/[\w.\/-]*$/.test(nxt)&&nxt.slice(0,2)!=='//'?nxt:'/submit.html';
    var g=$('#td-google');if(g)g.href='/api/auth/google/start?next='+encodeURIComponent(safeNext);
    meReady.then(function(me){
      if(!me.google&&g){g.hidden=true;var or=$('.td-or');if(or)or.hidden=true}
      if(me.user&&!param('reset')){location.replace(safeNext)}});
    var tok=param('reset');if(tok)show('reset');else if(param('signup'))show('signup');
    function bind(id,fn){var f=$(id);if(!f)return;f.addEventListener('submit',function(e){e.preventDefault();var b=$('button[type=submit]',f);busy(b,true);fn(f).then(function(){busy(b,false)})})}
    bind('#f-login',function(f){return api('/auth/login',{email:f.email.value,password:f.password.value}).then(function(j){
      if(j.ok){location.href=safeNext;return}
      msg(box,j.error,'err');
      if(/Confirm your email/.test(j.error||'')){var r=el('button',{type:'button',class:'td-link',text:'Send the link again',onclick:function(){
        api('/auth/resend',{email:f.email.value}).then(function(k){msg(box,k.message||k.error,k.ok?'ok':'err')})}});box.appendChild(document.createTextNode(' '));box.appendChild(r)}})});
    bind('#f-signup',function(f){
      if(f.password.value!==f.password2.value){msg(box,'The two passwords don’t match.','err');return Promise.resolve()}
      if(!f.agree.checked){msg(box,'Please accept the listing rules and privacy policy.','err');return Promise.resolve()}
      return api('/auth/signup',{name:f.name.value,email:f.email.value,password:f.password.value,next:safeNext}).then(function(j){
        if(j.ok){f.reset();msg(box,j.message+' (It can take a minute. Check spam too.)','ok')}else msg(box,j.error,'err')})});
    bind('#f-forgot',function(f){return api('/auth/forgot',{email:f.email.value}).then(function(j){msg(box,j.message||j.error,j.ok?'ok':'err')})});
    bind('#f-reset',function(f){
      if(f.password.value!==f.password2.value){msg(box,'The two passwords don’t match.','err');return Promise.resolve()}
      return api('/auth/reset',{token:tok,password:f.password.value}).then(function(j){
        if(j.ok){location.href=safeNext}else msg(box,j.error,'err')})});
  }

  /* ---------------- submit + my submissions ---------------- */
  if(page==='submit'){
    var box2=$('#td-msg'),form=$('#f-tool'),list=$('#td-mine'),editing=null,logoData=null;
    meReady.then(function(me){
      if(!me.user){location.replace('account.html?next='+encodeURIComponent('/submit.html'));return}
      $('#td-who-name').textContent=me.user.name||me.user.email;$('#td-who-email').textContent=me.user.email;
      if(me.user.admin){var ad=$('#td-admin-link');if(ad)ad.hidden=false}
      [['category',me.categories],['pricing',me.pricing]].forEach(function(p){var s=form[p[0]];
        p[1].forEach(function(v){s.appendChild(el('option',{value:v,text:v}))})});
      $('#td-app').hidden=false;
      if(param('welcome'))msg(box2,'Your email is confirmed. Submit your first tool below.','ok');
      mine();
    });
    $('#td-logout').addEventListener('click',function(){api('/auth/logout',{}).then(function(){location.href='tools.html'})});
    form.logo.addEventListener('change',function(){
      logoData=null;var file=form.logo.files[0];if(!file)return;
      if(file.size>600000){msg(box2,'That logo is over 600 KB. Use a smaller image.','err');form.logo.value='';return}
      var r=new FileReader();r.onload=function(){logoData=r.result};r.readAsDataURL(file)});
    function fill(t){editing=t;form.name.value=t?t.name:'';form.url.value=t?t.url:'';form.tagline.value=t?t.tagline:'';
      form.description.value=t?t.description:'';if(t){form.category.value=t.category;form.pricing.value=t.pricing}
      form.logo.value='';logoData=null;$('#td-form-h').textContent=t?'Edit '+t.name:'Submit a tool';
      $('#td-cancel').hidden=!t;$('button[type=submit]',form).textContent=t?'Save and send for review':'Send for review';
      if(t)form.scrollIntoView({behavior:'smooth',block:'start'})}
    $('#td-cancel').addEventListener('click',function(){fill(null)});
    form.addEventListener('submit',function(e){e.preventDefault();var b=$('button[type=submit]',form);
      if(!form.rules.checked){msg(box2,'Please confirm the listing rules.','err');return}
      var body={name:form.name.value,url:form.url.value.trim(),tagline:form.tagline.value,description:form.description.value,
        category:form.category.value,pricing:form.pricing.value};if(logoData)body.logo=logoData;
      busy(b,true,'Sending…');
      api(editing?'/tools/'+editing.id+'/update':'/tools',body).then(function(j){busy(b,false);
        if(!j.ok){msg(box2,j.error,'err');return}
        msg(box2,(editing?'Saved. ':'Thanks! ')+'“'+j.tool.name+'” is waiting for review. We usually check within 2 working days and email you either way.','ok');
        form.reset();fill(null);mine()})});
    function mine(){api('/tools/mine').then(function(j){list.textContent='';
      if(!j.ok){list.appendChild(el('p',{class:'td-why',text:j.error}));return}
      if(!j.tools.length){list.appendChild(el('p',{class:'td-why',text:'Nothing yet. Your submissions and their review status show up here.'}));return}
      j.tools.forEach(function(t){
        var st={pending:'Waiting for review',approved:'Live',rejected:'Not approved'}[t.status];
        list.appendChild(el('div',{class:'td-row'},[logoEl(t),
          el('div',{},[el('h3',{text:t.name}),el('p',{text:t.tagline}),el('span',{class:'td-st '+t.status,text:st}),
            t.reject_reason?el('p',{text:'Reason: '+t.reject_reason}):null]),
          el('div',{class:'acts'},[
            t.status==='approved'?el('a',{class:'btn ghost sm',href:'tools.html',text:'View'}):null,
            el('button',{type:'button',class:'btn ghost sm',text:'Edit',onclick:function(){fill(t)}}),
            el('button',{type:'button',class:'btn ghost sm',text:'Delete',onclick:function(){
              if(!this.dataset.sure){this.dataset.sure='1';this.textContent='Tap again to delete';return}
              api('/tools/'+t.id+'/delete',{}).then(function(){mine()})}})])]))})})}
  }

  /* ---------------- admin ---------------- */
  if(page==='admin'){
    var box3=$('#td-msg'),rows=$('#td-queue'),status='pending';
    meReady.then(function(me){
      if(!me.user){location.replace('account.html?next='+encodeURIComponent('/tools-admin.html'));return}
      if(!me.user.admin){msg(box3,'This page is for Void AI admins.','err');return}
      $('#td-app').hidden=false;load()});
    $$('[data-st]').forEach(function(b){b.addEventListener('click',function(){status=b.getAttribute('data-st');
      $$('[data-st]').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});load()})});
    function act(t,a,extra){return api('/admin/tools/'+t.id+'/'+a,extra||{}).then(function(j){if(!j.ok)msg(box3,j.error,'err');load()})}
    function load(){api('/admin/tools?status='+status).then(function(j){rows.textContent='';
      if(!j.ok){msg(box3,j.error,'err');return}
      var c=j.counts||{};$('#td-counts').textContent=(c.pending||0)+' waiting · '+(c.approved||0)+' live · '+(c.rejected||0)+' rejected · '+j.users+' accounts';
      if(!j.tools.length){rows.appendChild(el('p',{class:'td-why',text:'Nothing here.'}));return}
      j.tools.forEach(function(t){
        var reason=el('input',{type:'text',placeholder:'Reason (sent to the submitter)',maxlength:300,style:'min-height:40px;background:var(--void);border:1px solid var(--line);color:var(--bone);padding:8px 10px;width:100%;margin-top:8px'});
        rows.appendChild(el('div',{class:'td-row'},[logoEl(t),
          el('div',{},[el('h3',{text:t.name}),
            el('p',{},[el('a',{href:t.url,target:'_blank',rel:'nofollow noopener',style:'color:var(--gold)',text:t.url})]),
            el('p',{text:t.tagline}),t.description?el('p',{text:t.description}):null,
            el('p',{text:t.category+' · '+t.pricing+' · '+(t.owner?t.owner.name+' <'+t.owner.email+'>':'Void AI')+' · '+ago(t.updated_at)}),
            t.reject_reason?el('p',{text:'Rejected: '+t.reject_reason}):null,status!=='rejected'?reason:null]),
          el('div',{class:'acts'},[
            status!=='approved'?el('button',{type:'button',class:'btn solid sm',text:'Approve',onclick:function(){act(t,'approve')}}):null,
            status!=='rejected'?el('button',{type:'button',class:'btn ghost sm',text:'Reject',onclick:function(){act(t,'reject',{reason:reason.value})}}):null,
            status==='approved'?el('button',{type:'button',class:'btn ghost sm',text:t.featured?'Unfeature':'Feature',onclick:function(){act(t,t.featured?'unfeature':'feature')}}):null,
            el('button',{type:'button',class:'btn ghost sm',text:'Delete',onclick:function(){
              if(!this.dataset.sure){this.dataset.sure='1';this.textContent='Tap again';return}act(t,'delete')}})])]))})})}
  }
})();

/* 28 Nov 2026: phone menu button */
(function(){var b=document.querySelector('.menu-btn'),n=document.getElementById('main-nav');if(!b||!n||b.getAttribute('data-ready'))return;b.setAttribute('data-ready','1');
  var sr=b.querySelector('.sr-only');function set(o){n.classList.toggle('open',o);b.setAttribute('aria-expanded',o?'true':'false');if(sr)sr.textContent=o?'Close menu':'Menu'}
  b.addEventListener('click',function(){set(!n.classList.contains('open'))});
  n.addEventListener('click',function(e){if(e.target.closest&&e.target.closest('a'))set(false)});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&n.classList.contains('open')){set(false);b.focus()}});
  window.addEventListener('resize',function(){if(window.innerWidth>760)set(false)})})();
