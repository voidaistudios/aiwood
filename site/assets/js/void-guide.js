/* Void AI Studios · site guide (23 Nov 2026)
   Miwa, the welcome guide, asks a few tap-to-answer questions and sends visitors to the right place.
   Nisha, CEO of Void AI Studios, takes over for business: ad films, partnerships, production houses, press.
   Nothing opens until the visitor clicks the icon. English and Japanese. No tracking, no cookies.
   Questionnaire now; a typed AI chat can be plugged in later at ASK (see bottom). */
(function () {
  'use strict';
  if (window.__voidGuide) return; window.__voidGuide = 1;
  var D = document, LS = {get: function (k) { try { return localStorage.getItem(k) } catch (e) { return null } },
    set: function (k, v) { try { localStorage.setItem(k, v) } catch (e) {} }};
  var lang = LS.get('vg-lang') === 'ja' ? 'ja' : ((navigator.language || '').slice(0, 2) === 'ja' ? 'ja' : 'en');
  var MIWA_SVG = '<svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="31" fill="#14110b" stroke="#D4A84B" stroke-width="2"/>' +
    [0, 72, 144, 216, 288].map(function (a) { return '<ellipse cx="32" cy="20" rx="7.5" ry="11" fill="#F2B8C6" transform="rotate(' + a + ' 32 32)"/>' }).join('') +
    '<circle cx="32" cy="32" r="5" fill="#D4A84B"/><circle cx="32" cy="32" r="2" fill="#7a5a1a"/></svg>';
  var T = {
    en: {launch: 'Ask Miwa', close: 'Close', restart: 'Start over', back: 'Back', lang: '日本語', guide: 'Welcome guide', ceo: 'CEO, Void AI Studios',
      hi: 'Hi, I’m Miwa, Void’s welcome guide. What brings you here today?',
      o: {watch: 'Watch AI films', actor: 'Create or list my AI actor', director: 'I’m a director or production house', convert: 'Convert a file', mark: 'Watermark my images or videos', voice: 'Make a voiceover or clone my voice',
        tool: 'List my AI tool', biz: 'Work with Void (ad film, partnership)', look: 'Just looking around'},
      mood: 'Lovely. What are you in the mood for?', moods: {myth: 'Myths and epics', cyber: 'Neon cyberpunk', real: 'Realistic stories', doc: 'AI documentaries', any: 'Surprise me'},
      moodDone: 'Here you go. Every film credits the AI actors in it, so tap a face to see what else they’re in.', show: 'Show me the films', cast: 'Meet the AI actors',
      acct: 'Fun! Do you already have a Void account?', yes: 'Yes', no: 'Not yet',
      actorDone: 'Register your AI actor under a @username. A person at Void reviews every look sheet. AI actors must be original and clearly adults.',
      actorNew: 'Create a free account first (it takes a minute), then you’ll land on the casting form.', goCast: 'Open casting', goSign: 'Create my account',
      dirDone: 'Welcome! Register your director or production house profile. Once it’s live, every film you submit can credit you, and it gets its own page on AIwood.',
      goDir: 'Register my profile', goFilm: 'Submit a film', toNisha: 'Talk to Nisha about working together',
      conv: 'What do you want to convert?', convs: {audio: 'PDF to audiobook', word: 'PDF to Word', ocr: 'Text from a scan', other: 'Something else'},
      convDone: 'VoidConvert does that for free, no sign-up. It opens in a new tab.', goConv: 'Open VoidConvert',
      markDone: 'Void Watermark Studio is free. Design your mark once, then stamp it on all your images and videos. They never leave your device.', goMark: 'Open Watermark Studio', markHow: 'How it works',
      voiceDone: 'Void Voice Studio turns your script into an MP3 voiceover for free, and can clone your own voice from a 10-second recording.', goVoice: 'Open Voice Studio', goClone: 'Clone my voice',
      toolDone: 'Built an AI tool? List it free in our directory. We check every tool before it goes live.', goTool: 'Submit my tool', browse: 'Browse the directory',
      lookDone: 'Here’s a little map of Void.', goAiwood: 'Explore AIwood', goTools: 'Tools directory', goHome: 'Our films and studio',
      handoff: 'That’s Nisha’s department, our CEO. I’ll bring her in.',
      nHi: 'Hi, I’m Nisha, CEO of Void AI Studios. Tell me what you have in mind.',
      topics: {ad: 'An ad film for my brand', partner: 'A partnership', studio: 'Production house collaboration', press: 'Press or interview', other: 'Something else'},
      when: 'When would you like to start?', whens: {now: 'This month', soon: 'In 1–3 months', explore: 'Just exploring'},
      budget: 'Roughly what budget do you have in mind? (USD)', budgets: {a: 'Under $1,000', b: '$1,000–5,000', c: '$5,000+', d: 'Not sure yet'},
      form: 'Perfect. Leave your details and a line about it, and my team will reply by email.',
      name: 'Your name', email: 'Email (required)', company: 'Company or channel', msg: 'Tell us a little more (optional)', send: 'Send to Nisha', sending: 'Sending…',
      thanks: 'Thank you. It’s with me now. We reply from hello@voidai.studio, usually within 2 working days.',
      fail: 'That didn’t go through. You can also email hello@voidai.studio directly.', badEmail: 'Please enter a valid email.', mail: 'Email instead'},
    ja: {launch: 'Miwaに聞く', close: '閉じる', restart: '最初から', back: '戻る', lang: 'English', guide: 'ウェルカムガイド', ceo: 'Void AI Studios CEO',
      hi: 'こんにちは、Voidのウェルカムガイド、Miwaです。今日はどんなご用件でしょうか？',
      o: {watch: 'AI映画を観たい', actor: 'AI俳優を作りたい・登録したい', director: '監督・制作会社です', convert: 'ファイルを変換したい', mark: '画像・動画にウォーターマークを入れたい', voice: 'ナレーション音声を作りたい・声をクローンしたい',
        tool: '自分のAIツールを掲載したい', biz: 'Voidと仕事がしたい（広告映像・提携）', look: 'ちょっと見ているだけ'},
      mood: 'いいですね。どんな作品の気分ですか？', moods: {myth: '神話・叙事詩', cyber: 'ネオン・サイバーパンク', real: 'リアルな物語', doc: 'AIドキュメンタリー', any: 'おまかせ'},
      moodDone: 'どうぞ。どの作品にも出演AI俳優が載っているので、顔をタップすると他の出演作も見られます。', show: '作品を見る', cast: 'AI俳優に会う',
      acct: '楽しみです！Voidのアカウントはお持ちですか？', yes: 'はい', no: 'まだです',
      actorDone: '@ユーザー名でAI俳優を登録できます。すべてのルックシートをVoidのスタッフが確認します。AI俳優はオリジナルで、明らかに成人である必要があります。',
      actorNew: 'まず無料アカウントを作成してください（1分ほど）。そのままキャスティングフォームに進みます。', goCast: 'キャスティングを開く', goSign: 'アカウントを作成',
      dirDone: 'ようこそ！監督または制作会社のプロフィールを登録してください。公開後は、投稿する作品にクレジットされ、AIwoodに専用ページができます。',
      goDir: 'プロフィールを登録', goFilm: '作品を投稿', toNisha: 'Nishaに協業について相談する',
      conv: '何を変換しますか？', convs: {audio: 'PDFをオーディオブックに', word: 'PDFをWordに', ocr: 'スキャン画像から文字を', other: 'その他'},
      convDone: 'VoidConvertなら無料・登録不要です。新しいタブで開きます。', goConv: 'VoidConvertを開く',
      markDone: 'Void Watermark Studioは無料です。一度デザインすれば、画像も動画もまとめてウォーターマークを入れられます。ファイルは端末から出ません。', goMark: 'Watermark Studioを開く', markHow: '使い方',
      voiceDone: 'Void Voice Studioなら、台本から無料でMP3のナレーションを作れます。10秒の録音であなたの声もクローンできます（現在は英語のみ）。', goVoice: 'Voice Studioを開く', goClone: '自分の声をクローン',
      toolDone: 'AIツールを作りましたか？ディレクトリに無料で掲載できます。公開前にすべて確認します。', goTool: 'ツールを投稿', browse: 'ディレクトリを見る',
      lookDone: 'Voidの簡単な地図です。', goAiwood: 'AIwoodを見る', goTools: 'ツールディレクトリ', goHome: '作品とスタジオ',
      handoff: 'それはCEOのNishaの担当です。お呼びしますね。',
      nHi: 'こんにちは、Void AI Studios CEOのNishaです。どんなことをお考えですか？',
      topics: {ad: 'ブランドの広告映像', partner: '提携', studio: '制作会社としての協業', press: '取材・プレス', other: 'その他'},
      when: 'いつ頃から始めたいですか？', whens: {now: '今月中', soon: '1〜3か月以内', explore: 'まだ検討中'},
      budget: 'ご予算はどのくらいですか？（米ドル）', budgets: {a: '1,000ドル未満', b: '1,000〜5,000ドル', c: '5,000ドル以上', d: 'まだ未定'},
      form: 'ありがとうございます。ご連絡先と内容を一言どうぞ。チームからメールでご返信します。',
      name: 'お名前', email: 'メールアドレス（必須）', company: '会社名・チャンネル名', msg: '詳しい内容（任意）', send: 'Nishaに送る', sending: '送信中…',
      thanks: 'ありがとうございます。確かに受け取りました。通常2営業日以内に hello@voidai.studio からご返信します。',
      fail: '送信できませんでした。hello@voidai.studio へ直接メールすることもできます。', badEmail: '正しいメールアドレスを入力してください。', mail: 'メールで送る'}
  };
  var t = function () { return T[lang] };
  var nishaPic = null;

  /* ---- styles ---- */
  var css = '.vg-launch{position:fixed;right:20px;bottom:20px;z-index:80;display:flex;align-items:center;gap:10px;padding:6px 16px 6px 6px;border-radius:999px;border:1px solid #3A3F4A;background:#0F1115;color:#E9E4D8;font:600 14px/1 Inter,system-ui,sans-serif;cursor:pointer;box-shadow:0 10px 30px rgba(0,0,0,.45)}' +
    '.vg-launch:hover{border-color:#D4A84B}.vg-launch svg,.vg-av svg{width:44px;height:44px;display:block}.vg-launch[aria-expanded=true]{display:none}' +
    '.vg-panel{position:fixed;right:20px;bottom:20px;z-index:81;width:min(400px,calc(100vw - 24px));height:min(620px,calc(100vh - 40px));display:flex;flex-direction:column;background:#0B0D10;border:1px solid #3A3F4A;border-radius:10px;overflow:hidden;box-shadow:0 24px 70px rgba(0,0,0,.6);color:#E9E4D8;font:15px/1.5 Inter,system-ui,sans-serif}' +
    '.vg-panel[hidden]{display:none}.vg-head{display:flex;align-items:center;gap:12px;padding:12px 14px;border-bottom:1px solid #262932;background:#0F1115}' +
    '.vg-av{width:44px;height:44px;border-radius:50%;overflow:hidden;flex:none;background:#1B1E24;display:flex;align-items:center;justify-content:center;font:28px "Bebas Neue",Impact,sans-serif;color:#D4A84B}' +
    '.vg-av img{width:100%;height:100%;object-fit:cover;object-position:top}.vg-who{flex:1;min-width:0}.vg-who b{display:block;font-size:16px}.vg-who span{font-size:12px;color:#A7A294}' +
    '.vg-hb{background:transparent;border:1px solid #3A3F4A;color:#E9E4D8;border-radius:999px;font:600 12px/1 Inter,system-ui,sans-serif;padding:8px 10px;cursor:pointer;min-height:32px}.vg-hb:hover{border-color:#D4A84B;color:#D4A84B}' +
    '.vg-x{width:34px;height:34px;padding:0;font-size:20px}.vg-log{flex:1;overflow-y:auto;padding:16px 14px;display:flex;flex-direction:column;gap:10px;scroll-behavior:smooth}' +
    '.vg-m{max-width:86%;padding:10px 13px;border-radius:12px;white-space:pre-line}.vg-bot{align-self:flex-start;background:#1B1E24;border-top-left-radius:3px}.vg-bot.n{background:#1d1710;border:1px solid #3a2f18}' +
    '.vg-you{align-self:flex-end;background:#D4A84B;color:#07080B;font-weight:600;border-top-right-radius:3px}.vg-from{font:600 11px/1 "JetBrains Mono",monospace;letter-spacing:.12em;text-transform:uppercase;color:#D4A84B;margin:6px 0 -4px}' +
    '.vg-chips{display:flex;flex-wrap:wrap;gap:8px;padding:2px 0}.vg-chip{background:transparent;border:1px solid #D4A84B;color:#E9E4D8;border-radius:999px;padding:9px 14px;font:500 14px/1.2 Inter,system-ui,sans-serif;cursor:pointer;text-align:left}' +
    '.vg-chip:hover,.vg-chip:focus-visible{background:#D4A84B;color:#07080B;outline:none}.vg-go{display:inline-flex;align-items:center;justify-content:center;min-height:42px;padding:10px 16px;border-radius:3px;background:#D4A84B;color:#07080B !important;font:600 14px/1.2 Inter,system-ui,sans-serif;text-decoration:none}' +
    '.vg-go.g{background:transparent;color:#E9E4D8 !important;border:1px solid #3A3F4A}.vg-go:hover{filter:brightness(1.08)}' +
    '.vg-form{display:flex;flex-direction:column;gap:8px;background:#0F1115;border:1px solid #262932;border-radius:10px;padding:12px}' +
    '.vg-form input,.vg-form textarea{background:#07080B;border:1px solid #262932;color:#E9E4D8;border-radius:4px;padding:10px;font:14px Inter,system-ui,sans-serif;min-height:42px;width:100%;box-sizing:border-box}' +
    '.vg-form textarea{min-height:70px;resize:vertical}.vg-form input:focus,.vg-form textarea:focus{outline:none;border-color:#D4A84B}.vg-err{color:#E98B80;font-size:13px}' +
    '.vg-foot{padding:8px 14px;border-top:1px solid #262932;font-size:11px;color:#7D796F;text-align:center}' +
    '@media (max-width:520px){.vg-panel{left:0;right:0;top:0;bottom:0;width:auto;height:auto;max-height:none;border-radius:0;border:0}.vg-head{gap:8px;padding:10px}.vg-hb{padding:8px}.vg-launch{right:12px;bottom:12px}.vg-launch span{display:none}.vg-launch{padding:6px}}' +
    '@media (prefers-reduced-motion:reduce){.vg-log{scroll-behavior:auto}}';
  var st = D.createElement('style'); st.id = 'void-guide-css'; st.textContent = css; D.head.appendChild(st);

  /* ---- dom helpers (text only, never HTML from data) ---- */
  function el(tag, a, kids) { var e = D.createElement(tag); a = a || {};
    Object.keys(a).forEach(function (k) { var v = a[k]; if (v == null || v === false) return;
      if (k === 'text') e.textContent = v; else if (k === 'class') e.className = v; else if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? '' : v) });
    (kids || []).forEach(function (c) { if (c != null) e.appendChild(typeof c === 'string' ? D.createTextNode(c) : c) }); return e }
  function svgEl(html) { var s = D.createElement('span'); s.innerHTML = html; return s.firstChild }  /* our own constant SVG only */

  /* ---- launcher + panel ---- */
  var launch = el('button', {type: 'button', class: 'vg-launch', 'aria-haspopup': 'dialog', 'aria-expanded': 'false', 'aria-controls': 'vg-panel'}, [svgEl(MIWA_SVG), el('span', {text: t().launch})]);
  var av = el('div', {class: 'vg-av'}), who = el('div', {class: 'vg-who'}), log = el('div', {class: 'vg-log', 'aria-live': 'polite'});
  var langBtn = el('button', {type: 'button', class: 'vg-hb', onclick: function () { lang = lang === 'ja' ? 'en' : 'ja'; LS.set('vg-lang', lang); restart() }});
  var reBtn = el('button', {type: 'button', class: 'vg-hb', onclick: function () { restart() }});
  var xBtn = el('button', {type: 'button', class: 'vg-hb vg-x', onclick: function () { close() }, text: '×'});
  var panel = el('div', {class: 'vg-panel', id: 'vg-panel', role: 'dialog', 'aria-modal': 'false', 'aria-label': 'Void guide', hidden: true}, [
    el('div', {class: 'vg-head'}, [av, who, langBtn, reBtn, xBtn]), log, el('div', {class: 'vg-foot', text: 'Void AI Studios · voidai.studio'})]);
  function mount() { D.body.appendChild(launch); D.body.appendChild(panel) }
  if (D.body) mount(); else D.addEventListener('DOMContentLoaded', mount);
  launch.addEventListener('click', open);
  D.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !panel.hidden) close() });

  var started = false, speaker = 'miwa', history = [];
  function open() { panel.hidden = false; launch.setAttribute('aria-expanded', 'true'); if (!started) { started = true; restart() } else focusLast() }
  function close() { panel.hidden = true; launch.setAttribute('aria-expanded', 'false'); launch.focus() }
  function focusLast() { var c = log.querySelectorAll('.vg-chips .vg-chip, .vg-form input'); if (c.length) c[c.length - 1].focus({preventScroll: true}) }
  function head() { langBtn.textContent = t().lang; langBtn.setAttribute('lang', lang === 'ja' ? 'en' : 'ja'); reBtn.textContent = t().restart; xBtn.setAttribute('aria-label', t().close);
    launch.lastChild.textContent = t().launch; panel.setAttribute('lang', lang); av.textContent = ''; who.textContent = '';
    if (speaker === 'nisha') { if (nishaPic) av.appendChild(el('img', {src: nishaPic, alt: ''})); else av.textContent = 'N';
      who.appendChild(el('b', {text: 'Nisha'})); who.appendChild(el('span', {text: t().ceo})) }
    else { av.appendChild(svgEl(MIWA_SVG)); who.appendChild(el('b', {text: 'Miwa'})); who.appendChild(el('span', {text: t().guide})) } }
  function scroll() { log.scrollTop = log.scrollHeight }
  function say(text, n) { if (n !== undefined && n !== (log.lastSpeaker || 'miwa')) log.appendChild(el('div', {class: 'vg-from', text: n === 'nisha' ? 'Nisha · CEO' : 'Miwa'}));
    log.lastSpeaker = n || speaker; log.appendChild(el('div', {class: 'vg-m vg-bot' + ((n || speaker) === 'nisha' ? ' n' : ''), text: text})); scroll() }
  function you(text) { log.appendChild(el('div', {class: 'vg-m vg-you', text: text})); scroll() }
  function chips(map, fn) { var box = el('div', {class: 'vg-chips'});
    Object.keys(map).forEach(function (k) { box.appendChild(el('button', {type: 'button', class: 'vg-chip', text: map[k], onclick: function () {
      box.remove(); you(map[k]); history.push(k); fn(k) }}))}); log.appendChild(box); scroll(); var f = box.querySelector('button'); if (f && !panel.hidden) f.focus({preventScroll: true}) }
  function links(list) { var box = el('div', {class: 'vg-chips'}); list.forEach(function (l, i) {
      if (l.fn) box.appendChild(el('button', {type: 'button', class: 'vg-chip', text: l.t, onclick: function () { box.remove(); you(l.t); l.fn() }}));
      else box.appendChild(el('a', {class: 'vg-go' + (i ? ' g' : ''), href: l.h, target: l.blank ? '_blank' : null, rel: l.blank ? 'noopener' : null, text: l.t})) });
    log.appendChild(box); scroll() }

  /* ---- Miwa: welcome guide ---- */
  function restart() { log.textContent = ''; log.lastSpeaker = 'miwa'; speaker = 'miwa'; history = []; head(); say(t().hi); chips(t().o, route) }
  function route(k) { var x = t();
    if (k === 'watch') { say(x.mood); chips(x.moods, function (m) {
      var h = {myth: '/aiwood/films.html?style=Epic%20myth', cyber: '/aiwood/films.html?style=Neon%20cyberpunk', real: '/aiwood/films.html?style=Realistic',
        doc: '/aiwood/films.html?kind=Documentary', any: '/aiwood/films.html'}[m];
      say(x.moodDone); links([{h: h, t: x.show}, {h: '/aiwood/actors.html', t: x.cast}]) }) }
    else if (k === 'actor') { say(x.acct); chips({yes: x.yes, no: x.no}, function (a) {
      if (a === 'yes') { say(x.actorDone); links([{h: '/aiwood/casting.html', t: x.goCast}]) }
      else { say(x.actorNew); links([{h: '/account.html?signup=1&next=%2Faiwood%2Fcasting.html', t: x.goSign}]) } }) }
    else if (k === 'director') { say(x.dirDone); links([{h: '/aiwood/casting.html#creator', t: x.goDir}, {h: '/aiwood/casting.html#film', t: x.goFilm},
      {t: x.toNisha, fn: function () { nisha('studio') }}]) }
    else if (k === 'convert') { say(x.conv); chips(x.convs, function () { say(x.convDone); links([{h: 'https://convert.voidai.studio', t: x.goConv, blank: 1}]) }) }
    else if (k === 'voice') { say(x.voiceDone); links([{h: '/voice.html', t: x.goVoice}, {h: '/voice.html#clone', t: x.goClone}]) }
    else if (k === 'mark') { say(x.markDone); links([{h: '/watermark.html', t: x.goMark}, {h: '/watermark.html#guide', t: x.markHow}]) }
    else if (k === 'tool') { say(x.toolDone); links([{h: '/submit.html', t: x.goTool}, {h: '/tools.html', t: x.browse}]) }
    else if (k === 'biz') { nisha() }
    else { say(x.lookDone); links([{h: '/aiwood/', t: x.goAiwood}, {h: '/tools.html', t: x.goTools}, {h: '/#films', t: x.goHome}]) } }

  /* ---- Nisha: CEO, business briefs ---- */
  function nisha(topic) { var x = t(), brief = {topic: topic || null};
    say(x.handoff); speaker = 'nisha'; loadNisha(function () { head(); say(x.nHi, 'nisha'); if (topic) when(); else chips(x.topics, function (k) { brief.topic = k; when() }) });
    function when() { say(x.when, 'nisha'); chips(x.whens, function (k) { brief.timeline = x.whens[k]; if (brief.topic === 'ad') budget(); else form() }) }
    function budget() { say(x.budget, 'nisha'); chips(x.budgets, function (k) { brief.budget = x.budgets[k]; form() }) }
    function form() { say(x.form, 'nisha');
      var n = el('input', {type: 'text', maxlength: 80, placeholder: x.name, 'aria-label': x.name, autocomplete: 'name'}),
        em = el('input', {type: 'email', maxlength: 200, placeholder: x.email, 'aria-label': x.email, autocomplete: 'email', required: true}),
        co = el('input', {type: 'text', maxlength: 120, placeholder: x.company, 'aria-label': x.company, autocomplete: 'organization'}),
        m = el('textarea', {maxlength: 1500, placeholder: x.msg, 'aria-label': x.msg}), err = el('div', {class: 'vg-err', role: 'alert'}),
        b = el('button', {type: 'submit', class: 'vg-go', text: x.send});
      var f = el('form', {class: 'vg-form', novalidate: true}, [n, em, co, m, err, b]);
      f.addEventListener('submit', function (e) { e.preventDefault(); err.textContent = '';
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(em.value.trim())) { err.textContent = x.badEmail; em.focus(); return }
        b.disabled = true; b.textContent = x.sending;
        fetch('/api/leads', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-Void': '1'},
          body: JSON.stringify({topic: brief.topic || 'other', name: n.value, email: em.value.trim(), company: co.value, budget: brief.budget || '',
            timeline: brief.timeline || '', message: m.value, lang: lang, page: location.pathname})})
          .then(function (r) { return r.json() }).then(function (j) {
            if (j.ok) { f.remove(); you(em.value.trim()); say(x.thanks, 'nisha') }
            else { b.disabled = false; b.textContent = x.send; err.textContent = j.error || x.fail } },
          function () { b.disabled = false; b.textContent = x.send; err.textContent = x.fail;
            f.appendChild(el('a', {class: 'vg-go g', href: 'mailto:hello@voidai.studio?subject=' + encodeURIComponent('Void AI Studios: ' + (x.topics[brief.topic] || 'Hello')), text: x.mail})) }) });
      log.appendChild(f); scroll(); n.focus({preventScroll: true}) } }
  function loadNisha(cb) { if (nishaPic !== null) return cb();
    function get(u) { return fetch(u, {credentials: 'omit'}).then(function (r) { return r.ok ? r.json() : null }, function () { return null }) }
    get('/api/aiwood/creators/nisha').then(function (j) { var p = j && j.creator && j.creator.logo; if (p) return p;
      return get('/api/aiwood/actors/nisha').then(function (k) { return (k && k.actor && k.actor.headshot) || '' }) })
      .then(function (p) { nishaPic = p || ''; cb() }, function () { nishaPic = ''; cb() }) }
  /* ASK: when typed AI chat is added, a text box goes under the chips and posts to /api/guide; the questionnaire stays as the start. */
})();
