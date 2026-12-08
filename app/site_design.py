"""Presentation assets for the public website; no customer data or external fonts."""
from html import escape

# Original vector illustration, deliberately not a photograph of the premises.
HERO_ART="""<svg class="hero-art" viewBox="0 0 520 420" fill="none" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">
<defs><linearGradient id="board" x1="80" y1="80" x2="420" y2="360" gradientUnits="userSpaceOnUse"><stop stop-color="#e7f4ea" stop-opacity=".95"/><stop offset="1" stop-color="#91c0ae" stop-opacity=".68"/></linearGradient><linearGradient id="screen" x1="150" y1="100" x2="380" y2="270" gradientUnits="userSpaceOnUse"><stop stop-color="#294d43"/><stop offset="1" stop-color="#152a28"/></linearGradient><pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#d7f0df" opacity=".22"/></pattern></defs>
<rect x="22" y="22" width="476" height="376" rx="28" fill="url(#dots)"/><circle cx="280" cy="213" r="176" stroke="#d7f0df" stroke-opacity=".18"/><circle cx="280" cy="213" r="137" stroke="#d7f0df" stroke-opacity=".18" stroke-dasharray="3 9"/>
<g stroke="#a9d4bf" stroke-width="2" stroke-linecap="round" opacity=".65"><path d="M64 116h54l24 24h26m-98 175h72l22-22h40M374 91h44l20 20h20M404 293h30l22 22h23"/><circle cx="64" cy="116" r="5"/><circle cx="70" cy="315" r="5"/><circle cx="458" cy="111" r="5"/><circle cx="479" cy="315" r="5"/></g>
<g class="hero-device"><rect x="124" y="93" width="277" height="193" rx="17" fill="#102822" stroke="#9cd4bf" stroke-width="2"/><rect x="137" y="106" width="251" height="164" rx="9" fill="url(#screen)"/><path d="M151 237h224M151 218h224M151 199h224M151 180h224M151 161h224M151 142h224" stroke="#a0ccb5" stroke-opacity=".1"/><path d="M164 216l40-32 33 16 46-60 40 28 40-22" stroke="#a8e7bf" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="283" cy="140" r="7" fill="#f4b96b"/><path d="M101 286h322l26 22c3 3 1 7-4 7H79c-5 0-7-4-4-7l26-22Z" fill="url(#board)"/><path d="M220 286h85l-8 9h-69l-8-9Z" fill="#385e50"/></g>
<g class="hero-chip"><rect x="325" y="228" width="112" height="112" rx="19" fill="#e9f4ec" stroke="#c2e3cf" stroke-width="2"/><rect x="348" y="251" width="66" height="66" rx="10" fill="#244c3d"/><path d="M360 284l13 13 28-30" stroke="#d9f8e2" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/><g stroke="#608b76" stroke-width="3" stroke-linecap="round"><path d="M353 240v-8m18 8v-8m18 8v-8m18 8v-8m-54 96v8m18-8v8m18-8v8m18-8v8M337 256h-8m8 18h-8m8 18h-8m8 18h-8m96-54h8m-8 18h8m-8 18h8m-8 18h8"/></g></g>
<g fill="#f4b96b"><circle class="signal" cx="72" cy="192" r="5"/><circle cx="444" cy="165" r="4"/><circle cx="197" cy="70" r="3"/></g></svg>"""

ICONS={
 'pc':'<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M9 21h6m-3-4v4"/>',
 'laptop':'<rect x="4" y="3" width="16" height="13" rx="2"/><path d="m4 16-2 4h20l-2-4"/>',
 'phone':'<rect x="6" y="2" width="12" height="20" rx="3"/><path d="M10 18h4"/>',
 'tablet':'<rect x="4" y="2" width="16" height="20" rx="3"/><path d="M11 18h2"/>',
 'printer':'<path d="M7 8V3h10v5m-10 9H4V8h16v9h-3"/><rect x="7" y="14" width="10" height="7" rx="1"/><path d="M16 11h1"/>',
 'cartridge':'<rect x="3" y="7" width="18" height="10" rx="3"/><path d="M7 7V4h10v3M7 13h10m-8 4v3m6-3v3"/>',
 'tv':'<rect x="2" y="4" width="20" height="14" rx="2"/><path d="m7 22 2-4m8 4-2-4"/>',
 'monitor':'<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 22h8m-4-4v4"/>',
 'console':'<path d="M7 8h10c3 0 4 3 5 8 .5 3-2 4-4 2l-3-3H9l-3 3c-2 2-4.5 1-4-2 1-5 2-8 5-8Z"/><path d="M6 11v4m-2-2h4m8-1h.1m2 2h.1"/>',
 'network':'<rect x="3" y="14" width="18" height="6" rx="2"/><path d="M7 17h.1M11 17h.1M8 10a6 6 0 0 1 8 0M5 7a10 10 0 0 1 14 0"/>',
 'audio':'<path d="M4 14v-3a8 8 0 0 1 16 0v3"/><rect x="3" y="12" width="5" height="8" rx="2"/><rect x="16" y="12" width="5" height="8" rx="2"/>',
 'ups':'<rect x="5" y="3" width="14" height="18" rx="2"/><path d="m13 6-4 6h4l-2 5 5-7h-4l1-4Z"/>',
 'navigation':'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m7 14 10-5-5 10-1-4-4-1Z"/>',
}
def category_icon(key):
    content=ICONS.get(key,'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M9 12h6m-3-3v6"/>')
    return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'+content+'</svg>'

EXTRA_CSS="""body{background:#f5f7f6}header{position:sticky;top:0;z-index:10;background:#fff;box-shadow:0 1px 12px #163c2e06}nav{padding-top:14px;padding-bottom:14px}.links{align-items:center}.links a{padding:8px 0;transition:color .18s}.links a:hover{text-decoration:underline;text-underline-offset:5px}.account-nav{border:1px solid #d0ddd4;border-radius:9px;padding:8px 13px!important}.hero{position:relative;isolation:isolate;overflow:hidden;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);min-height:420px;gap:8px;padding:clamp(24px,4.8vw,64px)}.hero:before{content:"";position:absolute;inset:0;background:radial-gradient(ellipse at 80% 40%,#aad6b91f,transparent 62%);z-index:-1}.hero h1{max-width:640px}.hero-art{width:100%;height:auto;display:block;max-height:440px}.hero .hero-actions{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin-top:26px}.hero .secondary-action{padding:12px 0;font-weight:600;text-underline-offset:4px}.section{scroll-margin-top:100px}.section-kicker{font-size:12px;text-transform:uppercase;font-weight:750;letter-spacing:.12em;color:#53645c;margin:0 0 10px}.service-card{display:flex;align-items:center;gap:16px;padding:22px;transition:transform .2s,box-shadow .2s,border-color .2s}.service-card h3{margin:0}.service-icon{flex:0 0 48px;width:48px;height:48px;background:#e8f2eb;color:#245c43;display:grid;place-items:center;border-radius:12px}.service-icon svg{width:29px;height:29px}.price-groups{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:14px;align-items:start}.price-search{display:grid;gap:8px;max-width:480px;margin-bottom:18px}.price-search[hidden],[hidden]{display:none!important}.price-group h3{padding-bottom:10px;border-bottom:1px solid #dce5df}.process{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}.process .step{border-top:2px solid #9bbfa8;padding:17px 2px}.step strong{display:block;font-size:17px;margin:8px 0}.step-number{font-size:12px;letter-spacing:.1em;color:#53645c}.tracking-section{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px;align-items:center}.tracking-section .card{padding:clamp(20px,3vw,32px)}.remember{font-size:14px;font-weight:500;display:flex;gap:9px;align-items:center}.remember input{width:18px;height:18px;flex:none;accent-color:#166348}.form .muted{margin:0}.button,button{transition:transform .18s,box-shadow .18s,filter .18s}.button:hover,button:hover{filter:brightness(1.07);box-shadow:0 3px 12px #173d3222}.button:active,button:active{transform:translateY(1px)}.account-head{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}.account-head .eyebrow{color:#53645c}.account-head h1{font-size:clamp(32px,4vw,48px)}.account-head form button{background:#fff;color:#173d32;border:1px solid #ccd9d1;padding:8px 16px}.account-note{margin:12px 0 30px}.repair-card .status{margin:16px 0 0;padding:10px 14px}.repair-card .status p{margin:4px 0;color:#53645c;font-size:14px}.repair-card h3{font-size:21px;margin:10px 0}.status-card .form{margin:20px 0}.status-card h1{font-size:clamp(28px,5vw,38px)}.status-card .button{margin-top:6px}.contact-card{display:flex;justify-content:space-between;align-items:start;gap:20px;flex-wrap:wrap}.contact-card p{margin:7px 0}.muted{overflow-wrap:anywhere}@media(hover:hover){.service-card:hover{transform:translateY(-4px);border-color:#9bbfa8;box-shadow:0 8px 24px #173d3210}}@media(prefers-reduced-motion:no-preference){.hero>div:first-child{animation:enter .65s cubic-bezier(.2,.7,.2,1) both}.hero-art{animation:enter .85s .08s cubic-bezier(.2,.7,.2,1) both}.hero-chip{transform-origin:380px 285px;animation:float 5s ease-in-out infinite}.signal{animation:pulse 2.8s ease-in-out infinite}.status-card,.repair-card{animation:enter .28s ease-out both}@keyframes enter{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:translateY(0)}}@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}@keyframes pulse{0%,100%{opacity:.6}50%{opacity:1}}}@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}@media(max-width:720px){header{position:relative}.hero{grid-template-columns:1fr;min-height:0}.hero-art{max-height:260px}.hero h1{font-size:clamp(30px,7.5vw,46px)}.tracking-section{grid-template-columns:1fr;gap:10px}.process{grid-template-columns:repeat(2,minmax(0,1fr))}.section{scroll-margin-top:18px}.links a{font-size:13px}.wrap{padding:16px}.service-card{padding:16px}.hero .hero-actions{gap:10px}.account-head h1{margin-bottom:6px}}@media(max-width:360px){.process{grid-template-columns:1fr}.brand{font-size:18px}.hero{padding:20px}}"""

EXTRA_CSS+=""" .account-tabs{padding:0;justify-content:flex-start;gap:5px;border-bottom:1px solid #d0ddd4;max-width:none}.account-tabs a{padding:12px 16px;text-decoration:none;font-weight:600;color:#53645c;border-bottom:3px solid transparent}.account-tabs a[aria-current=page]{border-bottom-color:#166348;color:#173d32}.account-pager{display:flex;justify-content:center;align-items:center;gap:20px;margin-top:20px;font-size:14px}.account-tabs+.section{margin-top:24px}.price-group .price{font-size:14px}.price-group .price b{font-size:15px}.hero-art .hero-chip{will-change:transform}@media(prefers-reduced-motion:reduce){.hero-art .hero-chip{will-change:auto}} """


# A deliberately light motion system: no WebGL, remote fonts, or animation libraries.
LANDING_CSS=r"""
.skip-link{position:absolute;left:16px;top:-60px;z-index:1000;background:#fff;color:#172722;padding:10px 14px;border-radius:10px}
.skip-link:focus{top:12px}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.site-home{background:#f5f7f4;color:#18251e}
.site-home header{position:sticky;top:0;z-index:30;background:#f8faf7ed;backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border-bottom:1px solid #dce5dc}
.site-home header nav{max-width:1360px;padding:14px 28px;flex-wrap:nowrap;gap:28px}
.site-home .brand{gap:11px;font-size:19px;letter-spacing:-.035em;color:#172a20;white-space:nowrap}
.site-home .brand img,.site-home .brand-mark{width:40px;height:40px;flex:none;border-radius:12px}
.site-home .brand-mark{display:grid;place-items:center;background:var(--brand-ink);color:#fff;font-size:20px;font-weight:800}
.site-home .links{gap:clamp(12px,2vw,28px);flex-wrap:nowrap;align-items:center;overflow-x:auto;scrollbar-width:none}
.site-home .links::-webkit-scrollbar{display:none}
.site-home .links a{font-size:13px;font-weight:650;color:#46584c;white-space:nowrap;text-decoration:none;transition:color .2s,opacity .2s}
.site-home .links a:hover{color:var(--brand-accent);text-decoration:none}
.site-home .links .account-nav{padding:9px 14px!important;border:1px solid #cbd9ce;border-radius:999px;color:#1d5138}
.site-home main.wrap{max-width:none;width:100%;padding:0;overflow:hidden}
.site-home .site-section{scroll-margin-top:92px}
.site-home .hero{position:relative;isolation:isolate;max-width:1440px;margin:26px auto 0;padding:0;border-radius:34px;overflow:hidden;background:radial-gradient(ellipse at 78% 46%,color-mix(in srgb,var(--brand-accent) 28%,transparent),transparent 38%),linear-gradient(122deg,var(--brand-deep) 0%,var(--brand-ink) 56%,var(--brand-deep) 100%);color:#fff;box-shadow:0 28px 80px #122c1d22}
.site-home .hero:before{content:"";position:absolute;inset:0;z-index:-1;background-image:linear-gradient(#ffffff08 1px,transparent 1px),linear-gradient(90deg,#ffffff08 1px,transparent 1px);background-size:54px 54px;mask-image:linear-gradient(90deg,#000,transparent 88%);opacity:.45}
.site-home .hero:after{content:"";position:absolute;z-index:-1;width:520px;height:520px;right:-170px;top:-240px;border:1px solid #d9f4df22;border-radius:50%;box-shadow:0 0 0 54px #d9f4df08,0 0 0 110px #d9f4df05}
.hero-grid{max-width:1360px;min-height:590px;margin:auto;padding:clamp(34px,6vw,88px);display:grid;grid-template-columns:minmax(0,1.02fr) minmax(0,.98fr);gap:clamp(18px,3vw,54px);align-items:center}
.hero-copy{position:relative;z-index:2;max-width:650px}
.hero-copy .eyebrow{display:flex;align-items:center;gap:10px;color:#b6d8c2;font-size:11px;letter-spacing:.17em}
.eyebrow-mark{width:7px;height:7px;border-radius:50%;background:#b9e4bf;box-shadow:0 0 0 5px #b9e4bf20}
.site-home .hero h1{max-width:760px;margin:22px 0 20px;color:#fff;font-size:clamp(42px,6.3vw,82px);line-height:.98;letter-spacing:-.065em;font-weight:760;overflow-wrap:normal}
.site-home .hero h1 span{color:#b8e3c2}
.site-home .hero .hero-lead{max-width:590px;margin:0;color:#d1e2d5;font-size:clamp(16px,1.45vw,19px);line-height:1.65;white-space:pre-wrap}
.hero-actions{display:flex;align-items:center;flex-wrap:wrap;gap:12px;margin-top:30px}
.site-home .hero .button{display:inline-flex;align-items:center;gap:14px;padding:14px 20px;border-radius:999px;background:#e4f1e5;color:#173c2b;font-size:14px;font-weight:750;text-decoration:none;box-shadow:0 8px 26px #07180f30;transition:transform .22s,box-shadow .22s,background .22s}
.site-home .hero .button:hover{transform:translateY(-3px);background:#fff;box-shadow:0 14px 32px #07180f45}
.site-home .hero .secondary-action,.site-home .hero .hero-status-link{color:#e2eee4;font-size:13px;font-weight:650;text-decoration:none;padding:12px 4px;transition:color .2s}
.site-home .hero .secondary-action:hover,.site-home .hero .hero-status-link:hover{color:#b8e3c2}
.hero-proof{display:flex;align-items:center;flex-wrap:wrap;gap:12px;margin-top:34px;color:#c2d9c8;font-size:11px;letter-spacing:.09em;text-transform:uppercase}
.hero-proof i{width:4px;height:4px;border-radius:50%;background:#83b895}
.hero-visual{min-width:0;position:relative}
.hero-art-wrap{position:relative;max-width:650px;margin:auto;isolation:isolate}
.hero-art-glow{position:absolute;inset:12% 8%;z-index:-1;border-radius:50%;background:#8bd6a52b;filter:blur(50px);animation:ambient-glow 7s ease-in-out infinite}
.hero-art{width:100%;height:auto;display:block;max-height:500px;overflow:visible;filter:drop-shadow(0 26px 34px #071a1233)}
.hero-art .hero-device{transform-origin:260px 190px;animation:device-breathe 7s ease-in-out infinite}
.hero-art .hero-chip{transform-origin:380px 285px;animation:float-soft 5.5s ease-in-out infinite}
.hero-art .signal{animation:signal-pulse 2.8s ease-in-out infinite}
.hero-float{position:absolute;z-index:3;display:flex;align-items:center;gap:10px;padding:11px 14px;border:1px solid #ffffff3b;border-radius:15px;background:#f5fff0e8;color:#1a4330;box-shadow:0 18px 40px #071a1230;font-size:12px;font-weight:750;white-space:nowrap;backdrop-filter:blur(10px)}
.hero-float svg{width:24px;height:24px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.hero-float--left{left:1%;top:22%;animation:float-soft 6s ease-in-out infinite}
.hero-float--right{right:0;bottom:15%;animation:float-soft 6.8s .5s ease-in-out infinite}
.hero-float--status{right:5%;top:5%;background:var(--brand-ink);color:#e8f5e9;border-color:#a4d4b64d;animation:float-soft 7s .2s ease-in-out infinite}
.live-dot{width:7px;height:7px;border-radius:50%;background:#9be1a8;box-shadow:0 0 0 5px #9be1a822}
.hero-bottomline{max-width:1360px;margin:auto;padding:0 clamp(34px,6vw,88px) 24px;display:flex;justify-content:space-between;gap:16px;color:#9bbda6;font-size:9px;font-weight:700;letter-spacing:.17em}
.category-ticker{max-width:1440px;margin:0 auto;overflow:hidden;border-bottom:1px solid #dfe7df;background:#eef3ed}
.ticker-track{width:max-content;display:flex;align-items:center;gap:44px;padding:18px 28px;animation:ticker-drift 42s linear infinite}
.ticker-track span{display:flex;align-items:center;gap:10px;color:#4e6556;font-size:12px;font-weight:700;white-space:nowrap}
.ticker-track svg{width:18px;height:18px;stroke:var(--brand-accent);fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.category-ticker:hover .ticker-track{animation-play-state:paused}
.site-section{max-width:1360px;margin:0 auto;padding:clamp(66px,8vw,112px) 28px}
.section-heading{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(260px,.65fr);align-items:end;gap:42px;margin-bottom:36px}
.section-kicker{margin:0 0 14px;color:var(--brand-accent);font-size:10px;font-weight:800;letter-spacing:.18em}
.site-home .section-heading h2,.site-home .price-intro h2,.site-home .tracking-copy h2,.site-home .contact-grid h2{margin:0;color:#17291f;font-size:clamp(34px,4.7vw,58px);line-height:1.02;letter-spacing:-.06em;font-weight:760}
.site-home .section-heading h2 span,.site-home .price-intro h2 span{color:var(--brand-accent)}
.section-heading>p{max-width:470px;margin:0 0 4px;color:#627267;font-size:15px;line-height:1.75}
.showcase{margin-top:36px;border-radius:30px;overflow:hidden;background:linear-gradient(135deg,var(--brand-deep),var(--brand-ink) 60%,var(--brand-deep));color:#fff;box-shadow:0 24px 70px #173e2e20}
.showcase-tabs{display:flex;gap:8px;overflow-x:auto;padding:18px 22px;border-bottom:1px solid #ffffff1c;scrollbar-width:none}
.showcase-tabs::-webkit-scrollbar{display:none}
.showcase-tabs button{flex:none;border:1px solid transparent;border-radius:999px;background:transparent;color:#b6cbbd;padding:10px 15px;font-size:12px;font-weight:700;transition:background .2s,color .2s,border-color .2s}
.showcase-tabs button:hover{background:#ffffff12;color:#fff}
.showcase-tabs button[aria-pressed=true]{background:#e3f0e4;color:#173c2b;border-color:#e3f0e4}
.showcase-panel{min-height:400px;padding:clamp(26px,5vw,60px);display:grid;grid-template-columns:minmax(0,.95fr) minmax(300px,1.05fr);align-items:center;gap:36px}
.showcase-copy{max-width:550px}
.showcase-overline{margin:0 0 18px;color:#9cc9a8;font-size:10px;font-weight:800;letter-spacing:.16em}
.site-home .showcase-copy h3{margin:0 0 16px;color:#fff;font-size:clamp(30px,4vw,48px);line-height:1.02;letter-spacing:-.055em}
.showcase-copy>p:not(.showcase-overline){max-width:490px;color:#c2d6c7;font-size:15px;line-height:1.7}
.category-tags{display:flex;flex-wrap:wrap;gap:8px;margin-top:24px}
.category-tag{display:inline-flex;align-items:center;gap:7px;padding:8px 11px;border:1px solid #ffffff2b;border-radius:999px;color:#dcebe0;font-size:11px;font-weight:650}
.category-tag svg{width:16px;height:16px;stroke:#a7d5b1;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.text-link{display:inline-flex;align-items:center;gap:9px;margin-top:25px;color:#b7e3c1;font-size:13px;font-weight:750;text-decoration:none}
.text-link:hover{text-decoration:underline;text-underline-offset:5px}
.showcase-visual{position:relative;min-height:310px;overflow:hidden;border:1px solid #ffffff1c;border-radius:24px;background:radial-gradient(ellipse at center,color-mix(in srgb,var(--brand-accent) 28%,transparent),transparent 64%),#ffffff08}
.showcase-orbit{position:absolute;left:50%;top:50%;width:260px;height:260px;border:1px solid #b7e1c22a;border-radius:50%;transform:translate(-50%,-50%)}
.showcase-orbit--two{width:360px;height:360px;border-style:dashed;opacity:.6}
.showcase-device{position:absolute;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;width:142px;height:150px;padding:16px;border:1px solid #ffffff40;border-radius:22px;background:linear-gradient(145deg,#f2f8f0,#d5e7d7);color:#204c34;box-shadow:0 18px 42px #061a1138}
.showcase-device-icon{display:grid;place-items:center;width:74px;height:74px;border-radius:20px;background:#e0eee0;color:#285b3d}
.showcase-device-icon svg{width:48px;height:48px;stroke:currentColor;fill:none;stroke-width:1.4;stroke-linecap:round;stroke-linejoin:round}
.showcase-device-label{font-size:11px;font-weight:750;text-align:center}
.showcase-device--0{left:calc(50% - 150px);top:calc(50% - 80px);transform:rotate(-8deg);z-index:2}
.showcase-device--1{left:calc(50% - 8px);top:calc(50% - 95px);transform:rotate(7deg);z-index:3}
.showcase-device--2{left:calc(50% - 78px);top:calc(50% + 22px);transform:rotate(-2deg);z-index:4}
.showcase-visual--count-1 .showcase-device--0{left:calc(50% - 71px);top:calc(50% - 75px);transform:none}
.showcase-visual--count-2 .showcase-device--0{left:calc(50% - 132px);top:calc(50% - 75px);transform:rotate(-6deg)}
.showcase-visual--count-2 .showcase-device--1{left:calc(50% - 8px);top:calc(50% - 75px);transform:rotate(6deg)}
.showcase.is-interactive .showcase-panel[hidden]{display:none}
.showcase.is-interactive .showcase-panel:not([hidden]){animation:panel-arrive .38s cubic-bezier(.2,.75,.2,1) both}
.devices-section{padding-bottom:72px}
.principles-section{padding-top:70px}
.feature-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
.feature-card{min-height:220px;padding:25px;border:1px solid #dce5dc;border-radius:20px;background:#fbfcfa;transition:transform .25s,border-color .25s,box-shadow .25s}
.feature-card:hover{transform:translateY(-5px);border-color:#b7d0bc;box-shadow:0 18px 38px #183e2c10}
.feature-number{display:inline-grid;place-items:center;width:38px;height:38px;border-radius:12px;background:var(--brand-soft);color:var(--brand-accent);font-size:11px;font-weight:800}
.site-home .feature-card h3{margin:26px 0 10px;color:#203329;font-size:18px;letter-spacing:-.025em}
.feature-card p{margin:0;color:#647369;font-size:13px;line-height:1.7}
.pricing-section{max-width:none;padding:0;background:#eaf0e9}
.price-layout{max-width:1360px;margin:auto;padding:clamp(68px,8vw,112px) 28px;display:grid;grid-template-columns:minmax(240px,.68fr) minmax(0,1.32fr);gap:clamp(30px,6vw,84px);align-items:start}
.price-intro{position:sticky;top:112px}
.price-intro>p:not(.section-kicker){max-width:390px;margin:22px 0;color:#607166;font-size:15px;line-height:1.75}
.price-assurance{display:flex;align-items:center;gap:11px;margin-top:28px;color:#315c3d;font-size:12px;font-weight:750}
.price-summary{display:flex;align-items:baseline;gap:10px;margin-top:36px;padding-top:18px;border-top:1px solid #d0ddd1;color:#718075}
.price-summary strong{color:#1d5132;font-size:36px;line-height:1;font-weight:800;letter-spacing:-.06em;font-variant-numeric:tabular-nums}
.price-summary span{font-size:11px;font-weight:700}
.assurance-icon{display:grid;place-items:center;width:28px;height:28px;border-radius:50%;background:#d5e8d7;color:#2d7045}
.price-content{min-width:0}
.price-toolbar{margin-bottom:18px}
.price-filters{display:flex;gap:7px;overflow-x:auto;padding:2px 0 12px;scrollbar-width:none}
.price-filters::-webkit-scrollbar{display:none}
.price-filter{flex:none;border:1px solid #cad8cc;border-radius:999px;background:#f8faf7;color:#506256;padding:9px 13px;font-size:11px;font-weight:700;transition:background .18s,color .18s,border-color .18s}
.price-filter:hover{border-color:var(--brand-accent)}
.price-filter.is-active{background:var(--brand-ink);border-color:var(--brand-ink);color:#fff}
.price-search{position:relative;display:block;margin-top:8px}
.price-search svg{position:absolute;left:15px;top:50%;width:19px;height:19px;transform:translateY(-50%);stroke:#728177;fill:none;stroke-width:1.7;stroke-linecap:round}
.price-search input{height:48px;padding:10px 14px 10px 44px;border:1px solid #d1ddd2;border-radius:14px;background:#fbfcfa;color:#1c2b22;font-size:14px}
.price-search input:focus{border-color:var(--brand-accent);outline:3px solid #6a9e7722}
.price-count{min-height:18px;margin:7px 2px 0;color:#6a796e;font-size:11px}
.price-groups{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;align-items:start}
.price-group{min-width:0;padding:20px;border:1px solid #dbe4dc;border-radius:18px;background:#fbfcfa;box-shadow:0 8px 22px #1a3b2410}
.price-group-heading{display:flex;align-items:center;gap:11px;padding-bottom:15px;border-bottom:1px solid #e6ece6}
.price-category-icon{display:grid;place-items:center;width:40px;height:40px;flex:none;border-radius:13px;background:var(--brand-soft);color:var(--brand-accent)}
.price-category-icon svg{width:23px;height:23px;stroke:currentColor;fill:none;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
.site-home .price-group-heading h3{margin:0;color:#24362a;font-size:15px}
.price-group-heading span:not(.price-category-icon){color:#849087;font-size:10px}
.price-row{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:start;gap:12px;padding:13px 0;border-bottom:1px solid #e9eee9}
.price-row:last-child{border-bottom:0;padding-bottom:0}
.price-description{min-width:0;display:grid;gap:3px}
.price-description strong{color:#2b3a30;font-size:12px;line-height:1.45;font-weight:700}
.price-model{color:#77847a;font-size:10px}
.price-value{display:flex;flex-direction:column;align-items:flex-end;gap:4px;text-align:right}
.price-value b{color:var(--brand-accent);font-size:13px;white-space:nowrap;font-variant-numeric:tabular-nums}
.price-qualifier{padding:3px 6px;border-radius:5px;background:#f5edda;color:#80622b;font-size:9px;font-weight:750}
.price-disclaimer{margin:15px 3px 0;color:#748076;font-size:10px;line-height:1.6}
.price-empty{padding:34px;border:1px dashed #c4d3c6;border-radius:18px;background:#f7faf6}
.site-home .price-empty h3{margin:0 0 8px;font-size:20px;color:#26392b}
.price-empty p{color:#66766a;font-size:13px;line-height:1.65}
.process-section{padding-top:90px;padding-bottom:100px}
.process-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:18px;margin-top:46px}
.process-step{position:relative;min-height:200px;padding:0 16px 20px 0;border-top:1px solid #cbd8cc}
.process-index{display:inline-block;margin-top:-1px;padding:0 12px 0 0;background:#f5f7f4;color:var(--brand-accent);font-size:12px;font-weight:850;letter-spacing:.1em;transform:translateY(-50%)}
.process-line{width:7px;height:7px;margin-top:-4px;border-radius:50%;background:var(--brand-accent);box-shadow:0 0 0 5px #e0eae1}
.site-home .process-step h3{margin:30px 0 10px;color:#25382b;font-size:18px;letter-spacing:-.03em}
.process-step p{max-width:250px;color:#657469;font-size:13px;line-height:1.7}
.faq-section{padding-top:70px;padding-bottom:100px}
.faq-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:36px}
.faq-item{padding:0 20px;border:1px solid #dce5dc;border-radius:16px;background:#fbfcfa;transition:border-color .2s,box-shadow .2s}
.faq-item[open]{border-color:#b6cdb9;box-shadow:0 12px 26px #1a3b2410}
.faq-item summary{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:66px;cursor:pointer;list-style:none;color:#26382b;font-size:13px;font-weight:750}
.faq-item summary::-webkit-details-marker{display:none}
.faq-item summary span{display:grid;place-items:center;width:25px;height:25px;flex:none;border-radius:50%;background:#e8efe8;color:#386b46;font-size:18px;transition:transform .2s}
.faq-item[open] summary span{transform:rotate(45deg)}
.faq-item p{padding:0 30px 20px 0;color:#66756a;font-size:12px;line-height:1.75}
.tracking-section{max-width:1440px;margin:0 auto 30px;padding:0;border-radius:32px;overflow:hidden;background:linear-gradient(120deg,var(--brand-deep),var(--brand-ink));color:#fff}
.tracking-grid{display:grid;grid-template-columns:1fr minmax(320px,.78fr);gap:clamp(28px,6vw,88px);align-items:center;padding:clamp(34px,6vw,78px)}
.site-home .tracking-copy h2{color:#fff;font-size:clamp(38px,5vw,62px)}
.site-home .tracking-copy h2 span{color:#b7e1c0}
.tracking-copy>p:not(.section-kicker){max-width:500px;margin:20px 0;color:#c8d9cc;font-size:14px;line-height:1.75}
.tracking-points{display:grid;gap:10px;margin:24px 0;color:#d9e8dc;font-size:12px}
.tracking-points span{display:flex;align-items:center;gap:9px}
.tracking-points span:first-letter{color:#b7e1c0}
.tracking-copy .text-link{margin-top:8px}
.tracking-form-card{padding:26px;border:1px solid #ffffff2a;border-radius:22px;background:#f8fbf7;color:#1b2b20;box-shadow:0 22px 50px #071a1233}
.tracking-card-heading{display:flex;align-items:center;gap:12px;margin-bottom:20px}
.tracking-card-icon{display:grid;place-items:center;width:40px;height:40px;border-radius:13px;background:#e0eee0;color:#255d39;font-size:21px}
.tracking-card-heading strong,.tracking-card-heading span{display:block}
.tracking-card-heading strong{font-size:15px;color:#1c3425}
.tracking-card-heading div>span{margin-top:3px;color:#728075;font-size:11px}
.tracking-form-card .form{gap:10px;margin:0}
.tracking-form-card label{color:#415246;font-size:11px}
.tracking-form-card input:not([type=checkbox]){height:44px;border:1px solid #cdd9ce;border-radius:10px;background:#fff;font-size:14px}
.tracking-form-card .remember{display:flex;align-items:center;gap:8px;font-size:11px;font-weight:550}
.tracking-form-card .remember input{width:16px;height:16px}
.tracking-form-card .muted{font-size:10px}
.tracking-form-card button{border-radius:999px;background:var(--brand-ink);padding:12px 18px;font-size:13px}
.tracking-login{margin:14px 0 0;color:#6b796f;font-size:11px}
.tracking-login a{color:#28603c;font-weight:750}
.contact-section{padding-top:78px;padding-bottom:90px}
.contact-grid{display:grid;grid-template-columns:1fr minmax(300px,.7fr);gap:clamp(28px,6vw,90px);align-items:center}
.site-home .contact-grid h2{font-size:clamp(34px,4.8vw,58px)}
.contact-grid>div:first-child>p:not(.section-kicker){max-width:470px;margin:20px 0;color:#68766b;font-size:14px;line-height:1.75}
.button-dark{display:inline-flex;align-items:center;gap:14px;margin-top:8px;padding:13px 20px;border-radius:999px;background:var(--brand-ink);color:#fff;text-decoration:none;font-size:13px;font-weight:750;transition:transform .2s,box-shadow .2s}
.button-dark:hover{transform:translateY(-3px);box-shadow:0 12px 24px #173e2e22}
.site-home .contact-card{display:block;padding:30px;border:1px solid #dbe5dc;border-radius:22px;background:#fbfcfa;box-shadow:0 18px 45px #1b3c2610}
.contact-card .contact-label{margin:0 0 12px;color:var(--brand-accent);font-size:9px;font-weight:850;letter-spacing:.17em}
.site-home .contact-card h3{margin:0 0 18px;color:#23372a;font-size:24px;letter-spacing:-.04em}
.site-home .contact-card p{margin:8px 0;color:#5c6d61;font-size:13px;line-height:1.7}
.site-home .contact-hours{white-space:pre-line}
.site-home .contact-card a{color:var(--brand-accent);font-weight:750;text-decoration:none}
.site-home footer{border-top:1px solid #dce5dc;background:#edf2ec;color:#647267}
.site-home footer .wrap{max-width:1360px;padding:25px 28px;display:flex;justify-content:space-between;gap:20px;align-items:center}
.mobile-contact-cta{display:none}
.motion-ready [data-reveal]{opacity:0;transform:translate3d(0,22px,0);transition:opacity .7s cubic-bezier(.2,.7,.2,1),transform .7s cubic-bezier(.2,.7,.2,1)}
.motion-ready [data-reveal].is-visible{opacity:1;transform:translate3d(0,0,0)}
.feature-grid [data-reveal]:nth-child(2),.process-grid [data-reveal]:nth-child(2){transition-delay:.08s}
.feature-grid [data-reveal]:nth-child(3),.process-grid [data-reveal]:nth-child(3){transition-delay:.16s}
.feature-grid [data-reveal]:nth-child(4),.process-grid [data-reveal]:nth-child(4){transition-delay:.24s}
@keyframes ambient-glow{0%,100%{opacity:.55;transform:scale(.92)}50%{opacity:1;transform:scale(1.08)}}
@keyframes device-breathe{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}
@keyframes float-soft{0%,100%{translate:0 0}50%{translate:0 -9px}}
@keyframes signal-pulse{0%,100%{opacity:.55}50%{opacity:1}}
@keyframes ticker-drift{from{transform:translateX(0)}to{transform:translateX(-50%)}}
@keyframes panel-arrive{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
@media(max-width:1050px){
 .hero-grid{min-height:520px;padding:54px 42px}
 .site-home .hero h1{font-size:clamp(40px,6vw,66px)}
 .feature-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
 .price-layout{grid-template-columns:1fr;gap:28px}
 .price-intro{position:static}
 .price-intro>p:not(.section-kicker){max-width:650px}
}
@media(max-width:760px){
 .site-home header nav{padding:10px 16px;gap:14px}
 .site-home .brand{font-size:16px}
 .site-home .brand img,.site-home .brand-mark{width:34px;height:34px}
 .site-home .links{gap:16px}
 .site-home .links a{font-size:11px}
 .site-home .links a:nth-child(3){display:none}
 .site-home .hero{margin:12px 12px 0;border-radius:24px}
 .hero-grid{min-height:0;grid-template-columns:1fr;padding:36px 26px 24px;gap:4px}
 .site-home .hero h1{font-size:clamp(42px,10vw,64px);max-width:580px}
 .site-home .hero .hero-lead{font-size:15px}
 .hero-actions{margin-top:22px;gap:9px}
 .hero-proof{margin-top:23px;font-size:9px;gap:8px}
 .hero-visual{margin-top:8px}
 .hero-art-wrap{max-width:500px}
 .hero-float{padding:8px 10px;font-size:10px;border-radius:12px}
 .hero-float svg{width:19px;height:19px}
 .hero-float--left{left:0;top:18%}
 .hero-float--right{right:0;bottom:12%}
 .hero-float--status{right:0;top:0}
 .hero-bottomline{padding:0 26px 20px;font-size:8px;letter-spacing:.1em}
 .site-section{padding:70px 20px}
 .section-heading{grid-template-columns:1fr;gap:14px;margin-bottom:26px}
 .section-heading>p{font-size:14px}
 .showcase{margin-top:24px;border-radius:22px}
 .showcase-panel{grid-template-columns:1fr;gap:18px;padding:25px 20px}
 .showcase-copy h3{font-size:34px}
 .showcase-visual{min-height:270px}
 .showcase-device{width:116px;height:126px}
 .showcase-device-icon{width:58px;height:58px}
 .showcase-device-icon svg{width:39px;height:39px}
 .showcase-device--0{left:calc(50% - 130px);top:calc(50% - 66px)}
 .showcase-device--1{left:calc(50% + 4px);top:calc(50% - 80px)}
 .showcase-device--2{left:calc(50% - 60px);top:calc(50% + 16px)}
 .feature-grid{gap:10px}
 .feature-card{min-height:190px;padding:18px}
 .site-home .feature-card h3{margin-top:20px;font-size:16px}
 .price-layout{padding:70px 20px}
 .price-groups{grid-template-columns:1fr}
 .price-group{padding:17px}
 .process-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:18px 14px;margin-top:32px}
 .process-step{min-height:175px}
 .site-home .process-step h3{font-size:16px}
 .faq-list{grid-template-columns:1fr;gap:8px;margin-top:26px}
 .tracking-section{margin:0 12px 20px;border-radius:24px}
 .tracking-grid{grid-template-columns:1fr;padding:34px 22px;gap:25px}
 .tracking-form-card{padding:20px}
 .contact-grid{grid-template-columns:1fr;gap:25px}
 .site-home footer .wrap{padding:22px 20px;display:block}
 .site-home footer .wrap p{margin:5px 0}
 .mobile-contact-cta{position:fixed;display:flex;align-items:center;justify-content:center;left:14px;right:14px;bottom:calc(12px + env(safe-area-inset-bottom,0px));z-index:25;min-height:48px;border-radius:999px;background:var(--brand-ink);color:#fff;text-decoration:none;font-size:13px;font-weight:800;box-shadow:0 10px 28px #10271e40}
 .site-home footer{padding-bottom:calc(65px + env(safe-area-inset-bottom,0px))}
}
@media(max-width:430px){
 .site-home header nav{gap:10px}
 .site-home .brand{gap:7px;font-size:14px}
 .site-home .links{gap:12px}
 .site-home .links a{font-size:10px}
 .site-home .links a:nth-child(2){display:inline-flex}
 .hero-grid{padding:31px 21px 18px}
 .site-home .hero h1{font-size:42px}
 .site-home .hero .hero-lead{font-size:14px}
 .site-home .hero .button{padding:12px 15px;font-size:12px}
 .site-home .hero .secondary-action,.site-home .hero .hero-status-link{font-size:11px}
 .site-home .site-section{scroll-margin-top:72px}
 .hero-proof{font-size:8px;letter-spacing:.06em}
 .hero-bottomline{font-size:7px;gap:8px}
 .hero-bottomline span:last-child{text-align:right}
 .showcase-tabs{padding:13px}
 .showcase-tabs button{padding:8px 11px;font-size:10px}
 .showcase-device{width:100px;height:112px;padding:10px}
 .showcase-device-label{font-size:9px}
 .showcase-device--0{left:calc(50% - 112px)}
 .showcase-device--1{left:calc(50% + 5px)}
 .showcase-device--2{left:calc(50% - 51px)}
 .feature-grid{grid-template-columns:1fr}
 .feature-card{min-height:0}
 .process-grid{grid-template-columns:1fr}
 .process-step{min-height:145px}
 .price-row{gap:8px}
 .price-description strong{font-size:11px}
 .price-value b{font-size:12px}
}
@media(prefers-reduced-motion:reduce){
 .site-home html,.site-home{scroll-behavior:auto}
 .site-home *, .site-home *:before, .site-home *:after{animation:none!important;transition:none!important;scroll-behavior:auto!important}
 .motion-ready [data-reveal]{opacity:1!important;transform:none!important}
}


/* The customer account and tracking pages share the public site's visual language. */
.site-portal{min-height:100vh;background:radial-gradient(ellipse at 10% 0%,#dcebe0 0,transparent 38%),#f5f7f4;color:#1b2a20}
.site-portal header{position:sticky;top:0;z-index:20;background:#f8faf7ed;backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border-bottom:1px solid #dce5dc}
.site-portal header nav{max-width:1180px;padding:13px 24px;flex-wrap:nowrap}
.site-portal .brand{font-size:18px;letter-spacing:-.03em;color:#1c3023}
.site-portal .brand img,.site-portal .brand-mark{width:38px;height:38px;border-radius:12px}
.site-portal .brand-mark{display:grid;place-items:center;background:var(--brand-ink);color:#fff;font-weight:800}
.site-portal .links{gap:clamp(12px,2vw,24px);flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}
.site-portal .links::-webkit-scrollbar{display:none}
.site-portal .links a{font-size:12px;color:#4d6152;white-space:nowrap;text-decoration:none}
.site-portal .links a:hover{color:var(--brand-accent)}
.site-portal .links .account-nav{padding:8px 13px!important;border:1px solid #cbd9ce;border-radius:999px;color:#1d5138}
.site-portal main.wrap{max-width:1040px;min-height:calc(100vh - 150px);padding:clamp(30px,5vw,64px) 24px}
.site-portal footer{background:#edf2ec;border-top:1px solid #dce5dc}
.site-portal footer .wrap{max-width:1040px;padding:22px 24px}
.site-portal .status-card{max-width:680px;margin:22px auto;padding:clamp(24px,5vw,44px);border:1px solid #dce6dd;border-radius:26px;background:#fbfcfa;box-shadow:0 22px 60px #173e2e12}
.site-portal .status-card h1{margin:0 0 18px;color:#1b3022;font-size:clamp(30px,4.5vw,44px);line-height:1.05;letter-spacing:-.055em}
.site-portal .status-card>p{color:#66766a;font-size:13px;line-height:1.7}
.site-portal .status-card .form{display:grid;gap:10px;margin:24px 0 16px}
.site-portal .status-card .form label:not(.remember){margin-top:5px;color:#435548;font-size:12px;font-weight:750}
.site-portal .status-card .form input:not([type=checkbox]){height:48px;padding:11px 14px;border:1px solid #ccd9ce;border-radius:12px;background:#fff;color:#1b2b20;font-size:14px}
.site-portal .status-card .form input:focus{border-color:var(--brand-accent);outline:3px solid #6a9e7722}
.site-portal .status-card .form button,.site-portal .status-card>.button{display:inline-flex;align-items:center;justify-content:center;min-height:46px;padding:12px 20px;border-radius:999px;background:var(--brand-ink);color:#fff;font-size:13px;font-weight:800;text-decoration:none}
.site-portal .status-card a:not(.button){color:#28623c;font-size:12px;font-weight:700;text-decoration:none}
.site-portal .status-card a:not(.button):hover{text-decoration:underline;text-underline-offset:4px}
.site-portal .status-card .remember{display:flex;align-items:center;gap:9px;color:#5e6e62;font-size:11px;font-weight:550}
.site-portal .status-card .remember input{width:17px;height:17px;flex:none;accent-color:var(--brand-accent)}
.site-portal .status-card .error{padding:12px 14px;border:1px solid #f1d2ca;border-radius:12px;background:#fff3ef;color:#8c3328;font-size:12px}
.site-portal .account-head{position:relative;overflow:hidden;margin:4px 0 22px;padding:clamp(24px,4vw,38px);border-radius:26px;background:radial-gradient(circle at 85% 15%,color-mix(in srgb,var(--brand-accent) 28%,transparent),transparent 35%),linear-gradient(120deg,var(--brand-deep),var(--brand-ink));color:#fff;box-shadow:0 22px 50px #173e2e20}
.site-portal .account-head:after{content:"";position:absolute;width:240px;height:240px;right:-90px;bottom:-170px;border:1px solid #d9f4df35;border-radius:50%;box-shadow:0 0 0 32px #d9f4df08,0 0 0 65px #d9f4df05;pointer-events:none}
.site-portal .account-head .eyebrow{color:#b5d9bf;font-size:10px;font-weight:800;letter-spacing:.17em;text-transform:uppercase}
.site-portal .account-head h1{margin:8px 0 0;color:#fff;font-size:clamp(34px,5vw,54px);line-height:1;letter-spacing:-.06em}
.site-portal .account-head form{position:relative;z-index:1}
.site-portal .account-head form button{border:1px solid #ffffff4a;border-radius:999px;background:#ffffff12;color:#f2f8f2;padding:9px 15px;font-size:11px}
.site-portal .account-head form button:hover{background:#ffffff22}
.site-portal .account-note{margin:0 0 24px;padding:22px;border:1px solid #cfe0d1;border-radius:18px;background:#edf5ed}
.site-portal .account-note h3{margin:0 0 8px;color:#24432d;font-size:16px}
.site-portal .account-note p{color:#627367;font-size:12px;line-height:1.65}
.site-portal .account-note .button{display:inline-flex;margin-top:6px;padding:10px 16px;border-radius:999px;background:var(--brand-ink);color:#fff;font-size:12px;text-decoration:none}
.site-portal .account-tabs{display:flex;gap:8px;max-width:none;margin:0;padding:0;border-bottom:1px solid #d6e1d7;overflow-x:auto}
.site-portal .account-tabs a{padding:13px 16px;border-bottom:3px solid transparent;color:#647368;font-size:12px;font-weight:750;text-decoration:none;white-space:nowrap}
.site-portal .account-tabs a[aria-current=page]{border-bottom-color:var(--brand-accent);color:#1f5131}
.site-portal main.wrap>.section{margin:28px 0 30px}
.site-portal main.wrap>.section>h2{margin:0 0 18px;color:#24372a;font-size:clamp(22px,3vw,28px);letter-spacing:-.04em}
.site-portal .grid{grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:13px}
.site-portal .repair-card,.site-portal main.wrap>.card{padding:22px;border:1px solid #dce5dc;border-radius:18px;background:#fbfcfa;box-shadow:0 10px 28px #173e2e09}
.site-portal .repair-card{transition:transform .2s,border-color .2s,box-shadow .2s}
.site-portal .repair-card:hover{transform:translateY(-3px);border-color:#b6cdb9;box-shadow:0 16px 34px #173e2e12}
.site-portal .repair-card h3{margin:8px 0 0;color:#24382a;font-size:18px}
.site-portal .repair-card .status{margin:15px 0 0;padding:13px 15px;border:1px solid #d6e7d8;border-left:3px solid var(--brand-accent);border-radius:12px;background:#f0f6ef}
.site-portal .repair-card .status strong{color:#285638;font-size:12px}
.site-portal .repair-card .status p{margin:5px 0 0;color:#647469;font-size:11px;line-height:1.6}
.site-portal .account-pager{display:flex;justify-content:center;align-items:center;gap:18px;margin-top:24px;color:#758177;font-size:12px}
.site-portal .account-pager a{color:#245e39;font-weight:750;text-decoration:none}
.site-portal main.wrap>.card h3{color:#263a2c;font-size:17px}
.site-portal main.wrap>.card p{color:#647469;font-size:12px;line-height:1.7}
.site-portal main.wrap>.card .button{display:inline-flex;padding:10px 16px;border-radius:999px;background:var(--brand-ink);color:#fff;font-size:12px;text-decoration:none}
.site-portal main.wrap>p.muted{margin:0 0 18px;font-size:12px}
.site-portal main.wrap>p>a{color:#285e3b;font-weight:750;text-decoration:none}
.site-portal .status{margin:18px 0;padding:16px 18px;border:1px solid #d6e7d8;border-left:3px solid var(--brand-accent);border-radius:13px;background:#eff6ef}
.site-portal .status h2{margin:0;color:#244c32;font-size:21px}
.site-portal .status p{margin:6px 0 0;color:#617266;font-size:12px}
@media(max-width:680px){
 .site-portal header nav{padding:10px 15px;gap:12px}
 .site-portal .brand{font-size:15px}
 .site-portal .brand img,.site-portal .brand-mark{width:34px;height:34px}
 .site-portal .links{gap:14px}
 .site-portal .links a{font-size:10px}
 .site-portal .links a:nth-child(3){display:none}
 .site-portal main.wrap{padding:28px 15px}
 .site-portal .account-head{align-items:flex-start;gap:16px;padding:25px 20px}
 .site-portal .account-head h1{font-size:38px}
 .site-portal .status-card{margin:8px auto;padding:24px 19px;border-radius:20px}
 .site-portal .repair-card,.site-portal main.wrap>.card{padding:18px}
 .site-portal .account-tabs a{padding:12px 13px}
}
@media(prefers-reduced-motion:reduce){
 .site-portal *, .site-portal *:before, .site-portal *:after{animation:none!important;transition:none!important;scroll-behavior:auto!important}
}

.tracking-returning{display:grid;gap:12px;align-content:center;min-width:0}
.tracking-account-card .button-dark{margin-top:10px}
.tracking-add-more{overflow:hidden;border:1px solid #ffffff2a;border-radius:18px;background:#ffffff0c;color:#e9f3ea}
.tracking-add-more summary{padding:14px 18px;cursor:pointer;list-style:none;font-size:12px;font-weight:750}
.tracking-add-more summary::-webkit-details-marker{display:none}
.tracking-add-more summary:focus-visible{outline:3px solid var(--brand-accent);outline-offset:-3px}
.tracking-add-more summary:after{content:'+';float:right;font-size:18px;line-height:1}
.tracking-add-more[open] summary:after{content:'−'}
.tracking-add-more[open]{background:#f8fbf7;color:#1b2b20}
.tracking-add-more[open] summary{border-bottom:1px solid #e2eae2}
.tracking-add-more-card{margin:10px;padding:18px;border:1px solid #e0e9e0;border-radius:14px;box-shadow:none}
.tracking-add-more-card .tracking-card-heading{margin-bottom:14px}
.tracking-add-more-card .tracking-card-heading strong{color:#1c3425}
.tracking-add-more-card .tracking-card-heading div>span{color:#728075}
.tracking-add-more-card .form{margin:0}
@media(max-width:760px){.tracking-returning{gap:10px}.tracking-add-more-card{padding:16px}}

@media(max-width:760px){.site-home main.wrap{padding-bottom:84px}}
"""


# Russian-first typography, balanced service navigation and compact tariff disclosure.
LANDING_CSS += """
.site-home{font-family:system-ui,-apple-system,"Segoe UI",Arial,sans-serif;line-height:1.55}
.site-home .hero h1{font-size:clamp(38px,4.6vw,66px);line-height:1.1;letter-spacing:-.035em;overflow-wrap:anywhere;text-wrap:balance;hyphens:auto}
.site-home .hero h1 span{display:block}
.site-home .section-heading h2,.site-home .price-intro h2,.site-home .tracking-copy h2,.site-home .contact-grid h2{font-size:clamp(32px,3.6vw,52px);line-height:1.12;letter-spacing:-.035em;text-wrap:balance;overflow-wrap:anywhere;hyphens:auto}
.site-home .showcase-copy h3{font-size:clamp(28px,3.2vw,44px);line-height:1.14;letter-spacing:-.025em;overflow-wrap:anywhere;text-wrap:balance}
.site-home .brand{white-space:normal;min-width:0;overflow-wrap:anywhere}
.site-home .hero-float{max-width:80%;white-space:normal;line-height:1.3}
.site-home .hero-float span{min-width:0;overflow-wrap:anywhere}
.site-home .hero-float svg{flex:none}
.showcase{background:transparent;border-radius:0;overflow:visible;box-shadow:none}
.showcase-tabs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));grid-auto-rows:1fr;padding:0 0 18px;gap:12px;overflow:visible;border:0}
.showcase-tabs[hidden]{display:none}
.showcase-tabs button{display:grid;grid-template-columns:40px minmax(0,1fr) 18px;align-items:center;gap:12px;min-height:92px;white-space:normal;text-align:left;border:1px solid #dce5dc;background:#fff;color:#26382c;border-radius:18px;padding:16px;font-size:15px;line-height:1.3;font-weight:700;overflow-wrap:anywhere}
.showcase-tabs button:hover{background:var(--brand-soft);color:var(--brand-ink);border-color:var(--brand-accent);transform:translateY(-2px)}
.showcase-tabs button[aria-pressed=true]{background:var(--brand-ink);color:#fff;border-color:var(--brand-ink)}
.showcase-tab-icon{display:grid;place-items:center;width:40px;height:40px;border-radius:12px;color:var(--brand-accent);background:var(--brand-soft)}
.showcase-tab-icon svg{width:24px;height:24px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.showcase-tab-arrow{font-size:16px;opacity:.65}
.showcase-panels{overflow:hidden;border-radius:28px;background:linear-gradient(135deg,var(--brand-deep),var(--brand-ink));box-shadow:0 16px 44px #173e2e18}
.showcase-panel{min-height:350px;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr)}
.showcase-visual{display:grid;grid-template-columns:repeat(auto-fit,minmax(90px,1fr));gap:12px;align-items:center;justify-items:center;padding:20px;min-height:230px;isolation:isolate}
.showcase-visual .showcase-device{position:relative;inset:auto;transform:none;min-width:0;width:100%;max-width:150px;height:145px;padding:10px;z-index:2;box-shadow:0 10px 24px #061a1120}
.showcase-device-label{font-size:12px;line-height:1.3;overflow-wrap:anywhere}
.showcase-device-icon{width:62px;height:62px}
.showcase-device-icon svg{width:42px;height:42px}
.price-layout{grid-template-columns:1fr;gap:24px;max-width:1120px}
.price-intro{position:static;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px 40px;align-items:start}
.price-intro .section-kicker,.price-intro h2{grid-column:1/-1}
.price-intro>p:not(.section-kicker){max-width:none;margin:8px 0}
.price-assurance{margin:8px 0;font-size:14px}
.price-summary{margin:0;padding:0;border:0;grid-column:1/-1}
.price-summary span{font-size:14px}
.price-toolbar{background:#fff;border:1px solid #dce5dc;border-radius:18px;padding:16px;margin:0 0 16px}
.price-filters{flex-wrap:wrap;overflow:visible;padding:0 0 10px}
.price-filter{font-size:13px;line-height:1.35;padding:10px 14px;white-space:normal}
.price-search input{font-size:16px}
.price-count{font-size:13px}
.price-groups{grid-template-columns:repeat(2,minmax(0,1fr));align-items:start;gap:12px}
.price-group{padding:0;overflow:hidden;border-radius:18px;box-shadow:none}
.price-group[open]{grid-column:1/-1;border-color:var(--brand-accent)}
.price-group[hidden]{display:none}
.price-group-heading{padding:16px;min-height:82px;cursor:pointer;list-style:none;border:0;display:grid;grid-template-columns:44px minmax(0,1fr) 24px;gap:12px;align-items:center}
.price-group-heading::-webkit-details-marker{display:none}
.price-group-heading::marker{content:""}
.price-group[open] .price-group-heading{border-bottom:1px solid #e3eae3;background:var(--brand-soft)}
.price-group-heading .price-group-title{display:grid;gap:2px;min-width:0;color:#25382c;font-size:16px;overflow-wrap:anywhere}
.price-group-heading .price-group-title strong{font-size:16px;line-height:1.3}
.price-group-heading .price-group-title span{font-size:13px;color:#65756a}
.price-group-heading .price-expand{font-size:24px;color:var(--brand-accent);text-align:center;transition:transform .2s}
.price-group[open] .price-expand{transform:rotate(45deg)}
.price-group .price-list{padding:4px 20px 16px}
.price-row{gap:20px;padding:15px 0;align-items:center}
.price-description strong{font-size:15px;line-height:1.45;overflow-wrap:anywhere}
.price-model{font-size:13px;overflow-wrap:anywhere}
.price-value b{font-size:16px;white-space:nowrap}
.price-qualifier{font-size:11px}
.price-disclaimer{font-size:13px;line-height:1.6}
@media(max-width:900px){.showcase-tabs{grid-template-columns:repeat(2,minmax(0,1fr))}.price-intro{grid-template-columns:1fr}}
@media(max-width:760px){
 .site-home header nav{padding:10px 18px;flex-wrap:wrap;gap:8px}
 .site-home .links{width:100%;flex-wrap:wrap;overflow:visible;gap:6px 14px}
 .site-home .links a{padding:5px 0;font-size:13px}
 .site-home .site-section{scroll-margin-top:150px}
 .site-home .hero h1{font-size:clamp(34px,8.5vw,48px)}
 .showcase-tabs{gap:8px}
 .showcase-tabs button{grid-template-columns:30px minmax(0,1fr);gap:8px;padding:12px;min-height:78px;font-size:13px}
 .showcase-tab-icon{width:30px;height:30px}
 .showcase-tab-icon svg{width:19px;height:19px}
 .showcase-tab-arrow{display:none}
 .showcase-panel{grid-template-columns:1fr;padding:24px 20px}
 .showcase-visual{min-height:160px;padding:12px;gap:7px}
 .showcase-visual .showcase-device{height:116px;padding:6px;gap:5px}
 .showcase-device-icon{width:46px;height:46px}
 .showcase-device-icon svg{width:32px;height:32px}
 .showcase-device-label{font-size:11px}
 .price-groups{grid-template-columns:1fr}
 .price-row{gap:12px}
 .price-description strong{font-size:14px}
 .price-value b{font-size:15px}
}
@media(max-width:360px){.showcase-tabs{grid-template-columns:1fr}.showcase-tabs button{min-height:58px}.price-group .price-list{padding:4px 12px 12px}}
@media(prefers-reduced-motion:reduce){.showcase-tabs button:hover{transform:none}.price-expand{transition:none}}
"""


# The public site has its own editorial layout, not the staff UI's component grid.
LANDING_CSS += """
.site-home{background:#f4f6f1;color:#1c3027}
.site-home .hero{display:block;max-width:1440px;margin:22px auto 0}
.hero-grid{min-height:560px}
.hero-art-wrap .device-art{display:block;width:100%;height:auto;filter:drop-shadow(0 22px 30px #071a1250)}
.hero-art-wrap .device-art .art-main{animation:sc-hero-float 6s ease-in-out 2}
.hero-art-wrap .device-art .art-float{animation:sc-detail-float 5s ease-in-out 2}
.hero-scroll{display:inline-flex;gap:12px;align-items:center;text-decoration:none;letter-spacing:0;font-size:13px;color:#e3eee3}
.hero-scroll span{display:grid;place-items:center;width:31px;height:31px;border:1px solid #e0f3dc70;border-radius:50%;transition:transform .3s}
.hero-scroll:hover span{transform:translateY(4px)}
.hero-bottomline{align-items:center;font-size:12px;letter-spacing:0}
.reading-progress{position:fixed;inset:0 auto auto 0;width:100%;height:3px;z-index:50;background:var(--brand-accent);transform:scaleX(0);transform-origin:left center;pointer-events:none}
.site-home .links a[aria-current="location"]{color:var(--brand-accent);text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:6px}
.quick-route{max-width:1360px;margin:18px auto 0;padding:0 28px;display:flex;gap:10px;flex-wrap:wrap}
.quick-route a{flex:1 1 160px;min-height:60px;display:flex;align-items:center;justify-content:space-between;gap:10px;text-decoration:none;background:#fff;border:1px solid #e1e7df;border-radius:15px;padding:14px 18px;color:#234635;font-size:15px;font-weight:650;transition:background .2s,transform .2s}
.quick-route a:hover{background:var(--brand-soft);transform:translateY(-2px)}
.quick-route a span{flex:none;font-size:19px;color:var(--brand-accent)}
.story-showcase{margin-top:34px;background:none;box-shadow:none;border-radius:0}
.chapter-menu{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:0 0 54px}
.chapter-link{position:relative;isolation:isolate;display:grid;grid-template-columns:minmax(0,1fr) 54px;grid-template-rows:auto minmax(40px,1fr);gap:8px 12px;min-height:144px;background:#fff;border:1px solid #dbe4db;border-radius:22px;padding:18px 20px;text-decoration:none;color:#20392b;overflow:hidden;transition:background .25s,transform .25s,border-color .25s,box-shadow .25s}
.chapter-link:hover,.chapter-link[aria-current="location"]{background:var(--brand-soft);border-color:var(--brand-accent);transform:translateY(-3px);box-shadow:0 12px 24px #193d2410}
.chapter-menu-number{font-size:12px;letter-spacing:.03em;font-weight:650;color:#60766a}
.chapter-menu-title{font-size:clamp(16px,1.65vw,23px);line-height:1.2;font-weight:700;letter-spacing:-.02em;text-wrap:balance;overflow-wrap:anywhere;align-self:end}
.chapter-menu-icon{grid-column:2;grid-row:1/3;align-self:center;display:grid;place-items:center;width:54px;height:54px;border-radius:17px;background:var(--brand-soft);color:var(--brand-accent)}
.chapter-menu-icon svg{width:32px;height:32px;stroke:currentColor;fill:none;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.chapter-menu-arrow{position:absolute;right:12px;top:8px;font-size:16px;color:var(--brand-accent)}
.story-chapters{display:grid;gap:clamp(32px,5.4vw,76px)}
.story-showcase .service-chapter{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);align-items:center;min-height:0;gap:clamp(24px,5vw,72px);padding:0;scroll-margin-top:110px;color:#20382a}
.story-showcase .service-chapter:nth-child(even){grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr)}
.service-chapter:nth-child(even) .chapter-visual{order:2}
.chapter-visual{position:relative;isolation:isolate;min-width:0;min-height:0;aspect-ratio:1.2;display:grid;place-items:center;overflow:hidden;border-radius:28px;background:radial-gradient(ellipse at 52% 46%,color-mix(in srgb,var(--brand-accent) 70%,#203f35),var(--brand-deep) 74%);color:#d8ebda;box-shadow:0 16px 38px #1d3e2b18}
.chapter-mobile .chapter-visual,.chapter-home .chapter-visual{background:radial-gradient(ellipse at 55% 44%,#45685a,#182b25 75%)}
.chapter-printing .chapter-visual,.chapter-network .chapter-visual{background:radial-gradient(ellipse at 55% 44%,#56766b,#233d35 78%)}
.chapter-refills .chapter-visual{background:radial-gradient(ellipse at 55% 44%,#5a7b61,#233f30 78%)}
.chapter-visual:before{content:"";position:absolute;inset:0;z-index:-1;background-image:linear-gradient(#d9eed90c 1px,transparent 1px),linear-gradient(90deg,#d9eed90c 1px,transparent 1px);background-size:38px 38px;mask-image:radial-gradient(#000,transparent 84%)}
.chapter-index{position:absolute;top:20px;left:26px;font-size:clamp(32px,5vw,70px);line-height:1;font-weight:750;letter-spacing:-.07em;color:#d6e9d826;z-index:-1}
.chapter-art{width:92%;transform:translateY(var(--scene-offset,0px));transition:transform .12s linear}
.device-art{display:block;width:100%;height:auto}
.chapter-art .device-art{filter:drop-shadow(0 13px 18px #081e1555)}
.chapter-visual.scene-in-view .art-main{animation:sc-scene-arrive .85s cubic-bezier(.16,1,.3,1) both}
.chapter-visual.scene-in-view .art-float{animation:sc-detail-float 4s ease-in-out 2}
.chapter-visual.scene-in-view .art-paper{animation:sc-paper 1.2s cubic-bezier(.16,1,.3,1) both}
.chapter-art-caption{position:absolute;inset:auto 22px 18px;display:flex;justify-content:space-between;gap:8px;align-items:end;font-size:12px;line-height:1.3;color:#d3e5d4}
.chapter-art-caption span:last-child{color:#d3e5d498;font-size:11px}
.chapter-copy{min-width:0;max-width:560px}
.chapter-copy .chapter-eyebrow{margin:0 0 9px;color:var(--brand-accent);font-weight:700;font-size:14px}
.site-home .chapter-copy h3{margin:0 0 16px;color:#20382a;font-size:clamp(30px,3.6vw,48px);line-height:1.12;letter-spacing:-.035em}
.site-home .chapter-copy>p:not(.chapter-eyebrow){margin:0;color:#506458;line-height:1.7;font-size:16px}
.chapter-symptoms{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px 14px;margin:20px 0;padding:0;list-style:none}
.chapter-symptoms li{position:relative;padding-left:15px;color:#314b3b;font-size:14px;line-height:1.4;overflow-wrap:anywhere}
.chapter-symptoms li:before{content:"";position:absolute;left:1px;top:.52em;width:6px;height:6px;border-radius:50%;background:var(--brand-accent)}
.chapter-price-preview{border-top:1px solid #d5dfd5;margin-top:18px;padding-top:12px}
.chapter-price-preview p,.chapter-price-note{font-size:13px;font-weight:650;color:#526b5b;margin:0 0 6px}
.chapter-price-preview ul{margin:0;padding:0;list-style:none}
.chapter-price-preview li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;padding:7px 0;border-bottom:1px solid #e1e7df;align-items:baseline;color:#314b3b;font-size:14px}
.chapter-price-preview li span{overflow-wrap:anywhere}
.chapter-price-preview li strong{white-space:nowrap;color:var(--brand-accent);font-variant-numeric:tabular-nums}
.chapter-links{display:flex;flex-wrap:wrap;gap:7px;margin:18px 0 0}
.chapter-price-link{display:inline-flex;align-items:center;gap:9px;border:1px solid #c6d5c8;border-radius:999px;padding:9px 13px;color:var(--brand-accent);text-decoration:none;font-size:13px;font-weight:700;line-height:1.3;transition:background .2s,color .2s}
.chapter-price-link:hover{background:var(--brand-ink);color:#fff}
.site-home .pricing-section{max-width:none;background:#e9eee7;margin-top:0}
.site-home .process-section{padding-top:clamp(56px,7vw,95px)}
.process-grid{position:relative;isolation:isolate}
.process-grid:before{content:"";position:absolute;top:0;left:0;right:0;height:2px;background:var(--brand-accent);transform:scaleX(var(--process-progress,0));transform-origin:left;z-index:-1;transition:transform .7s cubic-bezier(.16,1,.3,1)}
.process-grid .process-step{border-top-color:#a8bbaa}
.site-home .process-step p{font-size:15px}
.site-home .feature-card p{font-size:15px}
.motion-ready [data-reveal]{opacity:1;transform:none}
.motion-ready [data-reveal].is-visible{animation:sc-copy-enter .7s cubic-bezier(.16,1,.3,1) both}
@keyframes sc-copy-enter{from{opacity:.35;transform:translateY(18px)}to{opacity:1;transform:translateY(0)}}
@keyframes sc-scene-arrive{from{opacity:.65;translate:0 16px;scale:.97}to{opacity:1;translate:0 0;scale:1}}
@keyframes sc-hero-float{0%,100%{translate:0 0}50%{translate:0 -7px}}
@keyframes sc-detail-float{0%,100%{translate:0 0}50%{translate:0 -10px}}
@keyframes sc-paper{from{translate:0 -19px}to{translate:0 0}}
@media(max-width:1000px){
 .hero-grid{min-height:490px}
 .chapter-menu{grid-template-columns:repeat(2,minmax(0,1fr))}
 .story-showcase .service-chapter,.story-showcase .service-chapter:nth-child(even){gap:25px;grid-template-columns:repeat(2,minmax(0,1fr))}
 .chapter-symptoms{grid-template-columns:1fr}
 .chapter-visual{aspect-ratio:1}
}
@media(max-width:760px){
 .site-home .hero{margin:10px 12px 0}
 .hero-grid{min-height:0}
 .hero-bottomline{font-size:10px;gap:12px}
 .hero-scroll{font-size:11px}
 .hero-scroll span{width:24px;height:24px}
 .quick-route{padding:0 18px;gap:8px}
 .quick-route a{flex-basis:130px;padding:12px;min-height:48px;font-size:13px}
 .chapter-menu{gap:9px;margin-bottom:32px}
 .chapter-link{padding:12px;min-height:112px;grid-template-columns:minmax(0,1fr) 32px;gap:5px}
 .chapter-menu-title{font-size:15px}
 .chapter-menu-icon{width:32px;height:32px;border-radius:10px}
 .chapter-menu-icon svg{width:21px;height:21px}
 .chapter-menu-arrow{display:none}
 .story-showcase .service-chapter,.story-showcase .service-chapter:nth-child(even){grid-template-columns:1fr;gap:22px;scroll-margin-top:148px}
 .service-chapter:nth-child(even) .chapter-visual{order:0}
 .chapter-visual{aspect-ratio:1.5;border-radius:22px}
 .chapter-art{width:82%}
 .chapter-art-caption{inset:auto 12px 10px;font-size:10px}
 .chapter-copy{max-width:none}
 .site-home .chapter-copy h3{font-size:30px}
 .chapter-symptoms{grid-template-columns:repeat(2,minmax(0,1fr))}
 .process-grid:before{display:none}
}
@media(max-width:360px){.chapter-menu-title{font-size:13px}.chapter-link{grid-template-columns:minmax(0,1fr) 26px;padding:9px}.chapter-menu-icon{width:26px;height:26px}.chapter-menu-icon svg{width:17px;height:17px}.chapter-symptoms{grid-template-columns:1fr}}
@media(prefers-reduced-motion:reduce){
 .motion-ready [data-reveal].is-visible,.hero-art-wrap .device-art .art-main,.hero-art-wrap .device-art .art-float,.chapter-visual.scene-in-view .art-main,.chapter-visual.scene-in-view .art-float,.chapter-visual.scene-in-view .art-paper{animation:none!important}
 .chapter-art{transform:none!important;transition:none}
 .chapter-link,.chapter-link:hover,.quick-route a,.quick-route a:hover,.hero-scroll span{transform:none;transition:none}
 .process-grid:before{transition:none}
}
"""

LANDING_CSS += """[hidden]{display:none!important}.site-home .hero-float,.site-home .hero-art-glow{animation-iteration-count:2}.site-home .chapter-price-link:focus-visible,.chapter-link:focus-visible,.quick-route a:focus-visible{outline-offset:4px}"""


LANDING_CSS += """
.site-home .site-section[id],.story-showcase .service-chapter[id]{scroll-margin-top:var(--header-offset,110px)}
.price-search-footer{display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-top:10px}
.price-search-footer .price-count{margin:0}
.price-reset{background:transparent;color:var(--brand-ink);border:1px solid #cad8cc;border-radius:999px;padding:7px 12px;font-size:13px;line-height:1.4;min-height:36px}
.price-reset:hover{background:var(--brand-soft)}
.chapter-price-preview li strong small{font-size:10px;font-weight:500}
@media(max-width:760px){.price-reset{min-height:44px}.price-search-footer{align-items:flex-start}}
@media(prefers-reduced-motion:reduce){.reading-progress{transition:none}}
"""


LANDING_CSS += """
.landing-picture{display:block;width:100%;min-width:0}
.landing-art{display:block;width:100%;height:auto;border-radius:inherit;object-fit:contain}
.hero-art-wrap .landing-picture{border-radius:24px;overflow:hidden;box-shadow:0 24px 55px #071b1660}
.hero-art-wrap .landing-art{aspect-ratio:16/9}
.chapter-visual:has(.landing-picture){aspect-ratio:4/3;background:#102b25}
.chapter-art:has(.landing-picture){width:100%;height:100%;transform:none;overflow:hidden}
.chapter-art .landing-picture,.chapter-art .landing-art{height:100%;object-fit:cover}
.chapter-visual:has(.landing-picture) .chapter-art-caption{background:linear-gradient(transparent,#091d18e6);inset:auto 0 0;padding:28px 18px 14px}
.chapter-visual.scene-in-view .landing-art{animation:sc-photo-arrive .8s cubic-bezier(.16,1,.3,1) both}
@keyframes sc-photo-arrive{from{opacity:.75;transform:scale(1.045)}to{opacity:1;transform:scale(1)}}
.diagnostic-art{max-width:850px;margin:28px auto 0;overflow:hidden;border-radius:24px}
.tracking-art{max-width:420px;margin-top:24px;border-radius:20px;overflow:hidden}
@media(max-width:600px){.hero-art-wrap .landing-picture{border-radius:16px}.chapter-visual:has(.landing-picture){aspect-ratio:4/3}.diagnostic-art,.tracking-art{border-radius:16px}}
@media(prefers-reduced-motion:reduce){.chapter-visual.scene-in-view .landing-art{animation:none}}
"""

# The workbench has its own layout. Customer account and tracking pages retain their styles.
LANDING_CSS += """
.site-home .workbench{color:#f2f6f3;background:#121817;padding:0 max(20px,calc((100% - 1280px)/2));isolation:isolate}
.bench-inner{max-width:1280px;margin:auto;padding:clamp(24px,4vw,60px) clamp(0px,2vw,26px) clamp(26px,4vw,62px)}
.bench-mast{display:flex;align-items:baseline;justify-content:space-between;gap:16px;border-bottom:1px solid #43504b;padding-bottom:16px}
.site-home .bench-mast h1{margin:0;color:#c4d0c9;font-size:clamp(15px,1.5vw,20px);font-weight:520;letter-spacing:0;line-height:1.4;overflow-wrap:anywhere}
.bench-mast a,.bench-choices a{color:#dae5de;text-decoration:none}
.bench-mast a{font-size:14px;flex:none}
.bench-choices{display:flex;gap:8px 22px;flex-wrap:wrap;margin:20px 0 4px}
.bench-choices a{padding:7px 0;font-size:15px;line-height:1.4;border-bottom:2px solid transparent}
.bench-choices a[aria-selected=true],.bench-choices a:hover{color:#fff;border-color:#94e2b5}
.workbench :focus-visible{outline:3px solid #a7ecc4;outline-offset:4px}
.bench-panel{display:grid;grid-template-columns:minmax(0, .82fr) minmax(0,1.18fr);align-items:center;gap:clamp(26px,4vw,72px);padding-top:24px;scroll-margin-top:var(--header-offset,100px)}
.workbench [hidden]{display:none!important}
.site-home .bench-copy h2{max-width:none;margin:0;color:white;font-size:clamp(40px,4.7vw,74px);line-height:1.01;letter-spacing:-.055em;font-weight:660;text-wrap:balance;overflow-wrap:normal}
.bench-copy p{max-width:40ch;margin:20px 0 28px;font-size:clamp(16px,1.6vw,20px);line-height:1.52;color:#c6d0cb}
.bench-action{display:inline-flex;align-items:center;gap:24px;padding:13px 20px;border-radius:7px;background:#b4efc9;color:#10251a!important;text-decoration:none;font-weight:680;transition:background .18s}
.bench-action:hover{background:#d0f8df}
.bench-figure{min-width:0;margin:0}
.bench-object{position:relative;isolation:isolate;container-type:size;aspect-ratio:4/3;overflow:hidden;border-radius:16px;background:#182720;--lx:52%;--ly:48%;--split:50%}
.bench-object>.landing-picture,.bench-object>.device-art,.bench-object .landing-art{width:100%;height:100%;display:block;object-fit:cover;border-radius:0}
.bench-figure figcaption{margin-top:10px;color:#b5c5bb;font-size:13px;letter-spacing:.035em}
.bench-loupe{position:absolute;left:var(--lx);top:var(--ly);width:31%;aspect-ratio:1;transform:translate(-50%,-50%);border-radius:50%;overflow:hidden;border:2px solid #c0e9ca;box-shadow:0 0 0 5px #23372dbb,0 5px 20px #0007;pointer-events:none}
.bench-loupe>.landing-picture,.bench-loupe>.device-art,.bench-loupe>.port-study{position:absolute;left:50%;top:50%;width:155cqw;height:155cqh;max-width:none;transform:translate(calc(0% - var(--lx)),calc(0% - var(--ly)))}
.port-study{position:relative;width:100%;height:100%;overflow:hidden;background:radial-gradient(ellipse at 82% 18%,#34453f,#182320 56%,#101815)}
.port-case{position:absolute;left:-8%;top:17%;width:119%;height:57%;transform:rotate(-13deg);border-radius:12% 15% 12% 13% / 35% 42% 33% 35%;background:linear-gradient(170deg,#eff2ed 0%,#7b8682 4%,#28322e 9%,#c5cdca 38%,#66736d 63%,#39423e 78%,#a0aaa6 94%,#2b312e 100%);box-shadow:0 18px 28px #060a0877;overflow:hidden}
.port-glass{position:absolute;inset:0 1% 35%;border-radius:inherit;border:3px solid #68736e;background:linear-gradient(160deg,#26332e,#0a110e 55%,#21392e 79%,#52675b)}
.port-edge{position:absolute;inset:67% 10% 9%;display:flex;align-items:center;justify-content:center;gap:5%}
.port-grille{width:18%;height:24%;border-radius:8px;background:repeating-linear-gradient(90deg,#141b18 0 6%,transparent 7% 16%);filter:drop-shadow(0 1px 0 #c4ccc7)}
.port-socket{width:24%;height:66%;border-radius:100px;display:grid;place-items:center;background:linear-gradient(#030504,#18201c 70%,#090c0a);border:2px solid #343d38;box-shadow:0 1px 1px #d2dcd5,inset 0 2px 3px #030504}
.port-socket b{width:73%;height:19%;border-radius:5px;background:repeating-linear-gradient(90deg,#727e73 0 5%,#ac9b76 6% 8%);box-shadow:0 1px 1px #000}
.bench-mobile .bench-object{--lx:51%;--ly:62%}
.proof-sheet{position:absolute;bottom:26%;right:9%;width:40%;aspect-ratio:1.4;background:#fbf8ee;padding:7%;box-shadow:0 8px 22px #0006;transform:rotate(-5deg)}
.proof-ink{position:absolute;inset:14% 12%;background:radial-gradient(circle at 32% 50%,#206246 0 30%,transparent 31%),repeating-linear-gradient(0deg,#347559 0 3px,transparent 3px 8px)}
.proof-sheet:after{content:"";position:absolute;inset:0;background:repeating-linear-gradient(174deg,transparent 0 6px,#f9f6eacc 7px 9px,transparent 11px 15px);clip-path:inset(0 0 0 var(--split))}
.proof-divider{position:absolute;z-index:1;left:var(--split);inset-block:0;width:2px;background:#455b4b}
.proof-control{position:absolute;z-index:2;bottom:3%;left:7%;right:7%;display:flex;align-items:center;gap:12px;padding:6px 12px;border-radius:8px;background:#101914ed;color:white;font-size:13px}
.proof-control input{flex:1;min-width:0;min-height:32px;accent-color:#a3e5bc}
.bench-description{max-width:70ch;margin:22px 0 0;color:#bdcac3;line-height:1.5}
@media(prefers-reduced-motion:no-preference){.bench-panel:not([hidden]) .bench-copy{animation:bench-enter .32s ease-out both}.bench-panel:not([hidden]) .bench-figure{animation:bench-enter .4s ease-out both}@keyframes bench-enter{from{opacity:.65;transform:translateY(7px)}to{opacity:1;transform:none}}}
@media(max-width:760px){.bench-mast{align-items:flex-start;flex-wrap:wrap;gap:6px 16px}.bench-choices{gap:4px 16px;margin-top:12px}.bench-panel{grid-template-columns:1fr;gap:20px;padding-top:18px}.bench-copy p{margin:12px 0 16px}.bench-copy h2{max-width:100%}.bench-object{aspect-ratio:1.7}.bench-description{font-size:14px}.bench-action{min-height:44px}.workbench .bench-choices a{display:inline-flex;align-items:center;min-height:44px}}

/* Public landing masthead and interactive diagnostic stage. */
.site-home header{background:#101a17f5;border-color:#ffffff20;box-shadow:none}
.site-home header .brand,.site-home header .links a{color:#e6f1e9}
.site-home header .links a:hover,.site-home header .links a[aria-current]{color:#a8efc2}
.site-home header .account-nav{border-color:#52675b}
.site-home .workbench{background:radial-gradient(ellipse at 80% 28%,#253e32 0%,#17271f 28%,#101a17 68%);overflow:hidden}
.bench-inner{padding-top:clamp(18px,2.5vw,34px);padding-bottom:clamp(22px,3vw,42px)}
.bench-mast{border:0;padding:0;align-items:center}
.site-home .bench-mast h1{font-size:clamp(14px,1.4vw,18px);color:#bcd1c3}
.bench-choices{gap:4px;margin:18px 0 0;display:inline-flex;max-width:100%;padding:4px;border:1px solid #4a6153;background:#111e18;border-radius:14px}
.bench-choices a{border:0;border-radius:10px;color:#ccdbd0;padding:9px 16px;font-weight:570}
.bench-choices a[aria-selected=true]{background:#c9f2d5;color:#14271c}
.bench-choices a:hover:not([aria-selected=true]){background:#24392c;color:white}
.bench-panel{gap:clamp(22px,3vw,44px);padding-top:16px}
.bench-copy{position:relative;z-index:2}
.bench-copy p{color:#d5e2da}
.bench-action{border-radius:100px;background:#c9f2d5}
.bench-action span{transition:transform .18s}
.bench-action:hover span{transform:translate(2px,-2px)}
.bench-mobile .bench-object{background:transparent;border-radius:0}
.port-study{background:transparent}
.port-case{background:linear-gradient(174deg,#e8ebe8,#bcc9c2 3%,#535c57 7%,#c5cec8 44%,#9ca7a1 67%,#646d68 88%,#bac5bf 96%,#454e48);box-shadow:0 15px 22px #040a0788}
.port-glass{background:linear-gradient(151deg,#36493f 1%,#17281f 26%,#0c1912 52%,#2d4f3c 66%,#53775f 74%,#283d2f 86%,#17271e);box-shadow:inset 0 -2px 2px #b2c8b455}
.bench-mobile .bench-loupe{background:#192a21;box-shadow:0 0 0 4px #253f30,0 0 0 5px #9cb9a577,0 9px 30px #02060466}
.bench-mobile .bench-object{mask-image:linear-gradient(to right,transparent,#000 8%,#000 96%,transparent)}
.bench-figure figcaption{display:flex;align-items:center;gap:10px;margin:5px 0 0;color:#cadbcf}
.bench-figure figcaption:before{content:"";width:24px;height:1px;background:#95bc9f}
.proof-control{line-height:1.25;font-weight:500;left:4%;right:4%;background:#102119ed}
.proof-control input{margin:0}
.story-showcase .chapter-menu{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 25px}
.chapter-menu .chapter-link{display:inline-flex;align-items:center;gap:8px;border:1px solid #cddbd0;background:transparent;min-height:44px;padding:8px 13px;border-radius:8px;box-shadow:none}
.chapter-menu .chapter-link:hover,.chapter-menu .chapter-link[aria-current=location]{transform:none;color:#fff;background:var(--brand-ink);border-color:var(--brand-ink)}
.chapter-menu .chapter-menu-icon{width:20px;height:20px;color:inherit;background:none}
.chapter-menu .chapter-menu-icon svg{width:20px;height:20px}
.chapter-menu .chapter-menu-title{align-self:center;font-size:15px}
.story-showcase [data-showcase-panel][hidden]{display:none}
.site-home .devices-section{padding-top:clamp(40px,5vw,72px);padding-bottom:clamp(36px,5vw,76px)}
@media(min-width:761px){.bench-mobile .bench-object{aspect-ratio:1.62}.bench-object{max-height:480px}.bench-mobile .port-case{left:-6%;width:118%;height:67%;top:12%}}
@media(max-width:760px){
.site-home header nav{flex-wrap:wrap;justify-content:space-between;gap:4px 12px;padding:8px 18px}
.site-home header .links{width:auto;flex:0 1 auto;gap:4px 12px}
.workbench .bench-choices{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px;margin-top:14px}
.workbench .bench-choices a{justify-content:center;text-align:center;line-height:1.2;min-width:0;overflow-wrap:anywhere;padding:6px 5px}
.bench-inner{padding-inline:0}
.bench-figure figcaption{margin-top:6px}
.bench-description{margin-top:16px}
.story-showcase .chapter-menu{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
.chapter-menu .chapter-link{padding:8px;gap:6px}
.chapter-menu .chapter-menu-title{font-size:14px;text-wrap:initial}
}
@media(prefers-reduced-motion:reduce){.bench-action span{transition:none}}
"""
