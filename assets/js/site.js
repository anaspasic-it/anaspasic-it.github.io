(() => {
  const d = document, telo = d.body;
  let lb, slika, opis, grupa = [], i = 0, dodirX = null;

  const zatvori = () => { lb.hidden = true; telo.style.overflow = ''; slika.removeAttribute('src'); };
  const prikazi = () => {
    const a = grupa[i];
    slika.src = a.href;
    slika.alt = a.dataset.opis || '';
    opis.textContent = a.dataset.opis || '';
    lb.classList.toggle('jedna', grupa.length < 2);
    if (grupa.length > 1) new Image().src = grupa[(i + 1) % grupa.length].href;
  };
  const pomeri = (k) => { if (grupa.length > 1) { i = (i + k + grupa.length) % grupa.length; prikazi(); } };
  const napravi = () => {
    lb = d.createElement('div');
    lb.className = 'lb';
    lb.hidden = true;
    lb.setAttribute('role', 'dialog');
    lb.setAttribute('aria-modal', 'true');
    lb.innerHTML = '<img alt=""><div class="lb-opis"></div><button class="lb-pret" type="button" aria-label="Precedente"></button>' +
      '<button class="lb-sled" type="button" aria-label="Successiva"></button><button class="lb-x" type="button" aria-label="Chiudi"></button>';
    slika = lb.querySelector('img');
    opis = lb.querySelector('.lb-opis');
    lb.addEventListener('click', (e) => {
      if (e.target.closest('.lb-pret')) pomeri(-1);
      else if (e.target.closest('.lb-sled')) pomeri(1);
      else if (e.target !== slika) zatvori();
    });
    lb.addEventListener('touchstart', (e) => { dodirX = e.touches[0].clientX; }, { passive: true });
    lb.addEventListener('touchend', (e) => {
      if (dodirX === null) return;
      const dx = e.changedTouches[0].clientX - dodirX;
      dodirX = null;
      if (Math.abs(dx) > 50) pomeri(dx < 0 ? 1 : -1);
    });
    telo.appendChild(lb);
  };
  const otvori = (a) => {
    if (!lb) napravi();
    const g = a.dataset.g;
    grupa = g ? [...d.querySelectorAll('a.uvecaj[data-g="' + g + '"]')] : [a];
    i = Math.max(0, grupa.indexOf(a));
    prikazi();
    lb.hidden = false;
    telo.style.overflow = 'hidden';
  };

  d.addEventListener('click', (e) => {
    const t = e.target;
    if (t.closest('.meni-dugme')) { telo.classList.add('meni-otvoren'); return; }
    if (telo.classList.contains('meni-otvoren') && (t.closest('.meni-zatvori') || !t.closest('#meni'))) {
      telo.classList.remove('meni-otvoren');
      return;
    }
    const vise = t.closest('.m-vise');
    if (vise) { vise.parentElement.classList.toggle('otv'); return; }
    const strelica = t.closest('.sl-pret, .sl-sled');
    if (strelica) {
      const traka = strelica.parentElement.querySelector('.slajder-traka');
      const smer = strelica.classList.contains('sl-sled') ? 1 : -1;
      const kraj = traka.scrollWidth - traka.clientWidth;
      let cilj = traka.scrollLeft + smer * traka.clientWidth;
      if (cilj > kraj + 5) cilj = 0; else if (cilj < -5) cilj = kraj;
      traka.scrollTo({ left: cilj, behavior: 'smooth' });
      return;
    }
    const a = t.closest('a.uvecaj');
    if (a && !e.metaKey && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); otvori(a); }
  });
  d.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (lb && !lb.hidden) zatvori();
      telo.classList.remove('meni-otvoren');
    } else if (lb && !lb.hidden) {
      if (e.key === 'ArrowRight') pomeri(1);
      if (e.key === 'ArrowLeft') pomeri(-1);
    }
  });
})();
