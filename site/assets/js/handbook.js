/* Handbook pages (added 10 Nov 2026): OS tabs and copy buttons. No external requests. */
(function(){
  var tabs=[].slice.call(document.querySelectorAll('.hb-tab'));
  function show(t){
    tabs.forEach(function(x){var on=x===t;x.setAttribute('aria-selected',on?'true':'false');x.tabIndex=on?0:-1;
      var p=document.getElementById(x.getAttribute('aria-controls'));if(p)p.hidden=!on});
  }
  tabs.forEach(function(t,i){
    t.addEventListener('click',function(){show(t)});
    t.addEventListener('keydown',function(e){var d=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;
      if(d){e.preventDefault();var n=tabs[(i+d+tabs.length)%tabs.length];show(n);n.focus()}});
  });
  /* open the Mac tab for Mac visitors, Linux for Linux */
  var ua=navigator.userAgent||'';
  var pick=/Mac/i.test(ua)&&!/iPhone|iPad/i.test(ua)?'tab-mac':/Linux/i.test(ua)&&!/Android/i.test(ua)?'tab-lin':null;
  if(pick&&document.getElementById(pick))show(document.getElementById(pick));

  document.querySelectorAll('.hb-code').forEach(function(box){
    var pre=box.querySelector('pre'); if(!pre)return;
    var b=document.createElement('button'); b.type='button'; b.className='hb-copy'; b.textContent='Copy';
    b.addEventListener('click',function(){
      var txt=pre.innerText.split('\n').map(function(l){return l.replace(/\s+#\s.*$/,'')}).join('\n').trim();
      var ok=function(){b.textContent='Copied';setTimeout(function(){b.textContent='Copy'},1500)};
      var fb=function(){var ta=document.createElement('textarea');ta.value=txt;ta.setAttribute('readonly','');ta.style.position='fixed';ta.style.opacity='0';
        document.body.appendChild(ta);ta.select();try{document.execCommand('copy');ok()}catch(e){b.textContent='Select to copy'}ta.remove()};
      if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(txt).then(ok,fb);else fb();
    });
    box.appendChild(b);
  });
})();

/* 28 Nov 2026: phone menu button */
(function(){var b=document.querySelector('.menu-btn'),n=document.getElementById('main-nav');if(!b||!n||b.getAttribute('data-ready'))return;b.setAttribute('data-ready','1');
  var sr=b.querySelector('.sr-only');function set(o){n.classList.toggle('open',o);b.setAttribute('aria-expanded',o?'true':'false');if(sr)sr.textContent=o?'Close menu':'Menu'}
  b.addEventListener('click',function(){set(!n.classList.contains('open'))});
  n.addEventListener('click',function(e){if(e.target.closest&&e.target.closest('a'))set(false)});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&n.classList.contains('open')){set(false);b.focus()}});
  window.addEventListener('resize',function(){if(window.innerWidth>760)set(false)})})();
