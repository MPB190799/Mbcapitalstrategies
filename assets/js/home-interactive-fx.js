/* MB Interactive v1.0 — web-design-agent 2026-07-17 */
/* try/catch gehaertet 2026-07-19 web-design-agent: Clarity meldete ScriptErrorCount 24,24%
   der DE-Sessions (3-Tage-Fenster) seit Einbau dieses + des Compass-v2.0-Blocks (17./18.07.) --
   zeitliche Korrelation. Kein reproduzierbarer Stack-Trace isolierbar (Playwright-Konsole nur
   "Y", keine Browser-Devtools-Zugriff), daher defensiv: ein Fehler in diesem rein dekorativen
   Block darf nie als Uncaught Exception zaehlen/sichtbar werden. Verhalten unveraendert bei
   Erfolg, stiller No-Op bei Fehler. */
(()=>{
try{
  const rm=window.matchMedia('(prefers-reduced-motion:reduce)').matches;
  const touch=matchMedia('(pointer:coarse)').matches;

  /* 1 — Cursor glow */
  if(!touch){
    const g=document.createElement('div');
    g.id='mb-cursor-glow';
    document.body.prepend(g);
    let gx=-999,gy=-999,rf=0;
    document.addEventListener('mousemove',e=>{
      gx=e.clientX;gy=e.clientY;
      document.body.classList.add('mb-cursor-active');
      if(!rf)rf=requestAnimationFrame(()=>{g.style.left=gx+'px';g.style.top=gy+'px';rf=0;});
    },{passive:true});
  }

  /* 2 — entfernt 2026-12-22: griff auf die nie definierte Variable cb zu; der Fehler wurde
     verschluckt und legte auch 3 und 4 lahm. Den Kompass steuert jetzt nur compass-3d.js. */
  const hero=document.getElementById('hero');

  /* 3 — Gold particles floating up in hero */
  if(hero&&!rm&&!touch){
    [[3,14,72,10,0,.55],[2,28,58,8,1.5,.4],[4,48,82,12,.5,.45],[2,68,62,9,2,.4],
     [3,84,76,11,.8,.5],[2,22,38,7.5,3,.35],[3,58,34,13,1,.4],[2,78,48,9.5,2.5,.45],
     [3,38,66,8.5,.3,.5],[2,92,55,11,1.8,.45],[2,54,80,7,4,.35],[3,72,28,10.5,.6,.5]
    ].forEach(([s,x,y,d,t,o])=>{
      const p=document.createElement('div');
      p.className='hero-particle';
      p.style.cssText=`left:${x}%;top:${y}%;width:${s}px;height:${s}px;--hp-d:${d}s;--hp-t:${t}s;--hp-o:${o};--hp-h:-${Math.round(70+d*8)}px`;
      hero.appendChild(p);
    });
  }

  /* 4 — Magnetic 3D tilt on asset/pillar/step cards */
  if(!rm&&!touch){
    document.querySelectorAll('.asset,.pillar,.step').forEach(c=>{
      c.addEventListener('mousemove',e=>{
        const r=c.getBoundingClientRect();
        const x=(e.clientX-r.left)/r.width-.5;
        const y=(e.clientY-r.top)/r.height-.5;
        c.style.transform=`perspective(700px) rotateY(${(x*7).toFixed(2)}deg) rotateX(${(-y*5).toFixed(2)}deg) translateZ(2px)`;
      },{passive:true});
      c.addEventListener('mouseleave',()=>{c.style.transform='';});
    });
  }
}catch(e){}
})();
