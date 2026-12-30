/* Extension autonome « Clips du jour » pour Klipe Studio.
   S'ajoute à la navigation sans modifier aucune fonctionnalité existante. */
(function(){
  const nav = document.querySelector('header nav');
  const main = document.querySelector('main');
  const hero = document.getElementById('hero');
  const collection = document.getElementById('collection');
  const footer = main ? main.querySelector('footer') : null;
  if (!nav || !main || !hero || !collection) return;

  // Styles isolés sous le préfixe .dc-*
  const style = document.createElement('style');
  style.textContent = `
    #dailyClipsSection{padding:4px 0 36px}
    .dc-head{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:16px;margin-bottom:22px;padding:26px 28px;border-radius:24px;border:1px solid #343442;background:radial-gradient(ellipse at 92% 0%,rgba(197,252,120,.14),transparent 48%),linear-gradient(120deg,#181822,#12121a)}
    .dc-head h2{font-size:clamp(26px,3.2vw,38px);letter-spacing:-.04em;margin:8px 0 6px}
    .dc-head h2 span{color:var(--accent)}
    .dc-meta{display:flex;flex-wrap:wrap;gap:10px;align-items:center;font-size:13px;color:var(--soft)}
    .dc-pill{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:999px;background:#22222d;border:1px solid #323242;color:#fafafc;font-size:12px;font-weight:700}
    .dc-pill strong{color:var(--accent)}
    .dc-dates{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 22px}
    .dc-date-btn{padding:8px 14px;border-radius:999px;background:#1b1b24;border:1px solid #2e2e3d;color:var(--soft);font-size:13px;font-weight:700}
    .dc-date-btn.active{background:var(--accent);color:#101509;border-color:var(--accent)}
    .dc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:20px}
    .dc-card{background:#15151d;border:1px solid #2a2a36;border-radius:22px;overflow:hidden;display:flex;flex-direction:column}
    .dc-media{position:relative;aspect-ratio:9/16;max-height:480px;background:#09090d;display:flex;align-items:center;justify-content:center}
    .dc-media video{width:100%;height:100%;object-fit:contain;background:#09090d}
    .dc-body{padding:16px 18px 18px;display:flex;flex-direction:column;gap:12px;flex:1}
    .dc-top{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px}
    .dc-cat{padding:4px 10px;border-radius:999px;background:rgba(197,252,120,.14);color:var(--accent);font-weight:800;text-transform:uppercase;letter-spacing:.06em;font-size:11px}
    .dc-dur{color:var(--soft);font-weight:700}
    .dc-card h3{font-size:18px;line-height:1.25;letter-spacing:-.02em}
    .dc-hook{font-size:13.5px;color:#d6d6e2;line-height:1.45}
    .dc-caption{width:100%;background:#0e0e14;border:1px solid #2b2b38;border-radius:12px;padding:10px 12px;color:#e6e6f0;font-size:12.5px;line-height:1.45;resize:vertical}
    .dc-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:auto}
    .dc-actions a,.dc-actions button{flex:1;min-width:130px;padding:11px 12px;font-size:13px;border-radius:12px}
    .dc-dl{background:var(--accent)!important;color:#101509!important;font-weight:800!important}
    .dc-script{border-top:1px solid #242430;padding-top:10px;font-size:12.5px;color:var(--soft)}
    .dc-script summary{cursor:pointer;color:#d6d6e2;font-weight:700}
    .dc-script p{margin:6px 0}
    .dc-empty{padding:36px;text-align:center;color:var(--soft);border:1px dashed #323242;border-radius:20px}
    @media(max-width:640px){.dc-head{padding:18px}.dc-grid{grid-template-columns:1fr}.dc-media{max-height:540px}}
  `;
  document.head.appendChild(style);

  // Bouton d'onglet « Clips du jour » ajouté dans la barre de navigation existante
  const tabBtn = document.createElement('button');
  tabBtn.type = 'button';
  tabBtn.id = 'dailyClipsTab';
  tabBtn.dataset.page = 'ClipsDuJour';
  tabBtn.innerHTML = 'Clips du jour <em id="dailyClipsCount"></em>';
  nav.appendChild(tabBtn);

  // Section autonome insérée avant le footer
  const section = document.createElement('section');
  section.id = 'dailyClipsSection';
  section.hidden = true;
  section.setAttribute('aria-label', 'Clips du jour');
  if (footer) main.insertBefore(section, footer);
  else main.appendChild(section);

  let state = { data: null, selectedDate: null, open: false };

  function fmtDate(iso) {
    try {
      const [y, m, d] = iso.split('-').map(Number);
      return new Intl.DateTimeFormat('fr-FR', { weekday: 'short', day: 'numeric', month: 'short' }).format(new Date(y, m - 1, d));
    } catch { return iso; }
  }

  function esc(str) {
    return String(str || '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  }

  function render() {
    const data = state.data;
    if (!data || !data.batches || !data.batches.length) {
      section.innerHTML = '<div class="dc-empty">Aucun clip du jour généré pour le moment. La génération automatique tourne chaque matin à 07 h 00 (heure de Paris).</div>';
      return;
    }
    const batches = data.batches;
    const active = batches.find(b => b.date === state.selectedDate) || batches[0];
    state.selectedDate = active.date;

    const dateButtons = batches.map((b, i) => {
      const label = i === 0 ? 'Aujourd’hui · ' + fmtDate(b.date) : fmtDate(b.date);
      return '<button type="button" class="dc-date-btn' + (b.date === active.date ? ' active' : '') + '" data-dc-date="' + esc(b.date) + '">' + esc(label) + ' (' + b.clips.length + ')</button>';
    }).join('');

    const cards = active.clips.map((c, idx) => {
      const beatsHtml = (c.beats || []).map(b =>
        '<p><strong>Obstacle :</strong> ' + esc(b.obstacle) + '<br><strong>Mais :</strong> ' + esc(b.mais) + '<br><strong>C’est pourquoi :</strong> ' + esc(b.pourquoi) + '</p>'
      ).join('');
      return `
        <article class="dc-card">
          <div class="dc-media">
            <video controls playsinline preload="metadata" poster="${esc(c.cover_url)}" src="${esc(c.media_url)}"></video>
          </div>
          <div class="dc-body">
            <div class="dc-top">
              <span class="dc-cat">${esc(c.category)}</span>
              <span class="dc-dur">${esc(c.duration)} s · 9:16</span>
            </div>
            <h3>${esc(c.title)}</h3>
            <p class="dc-hook">${esc(c.hook)}</p>
            <textarea class="dc-caption" rows="3" readonly aria-label="Légende et hashtags">${esc(c.full_caption)}</textarea>
            <div class="dc-actions">
              <a class="dc-dl" href="${esc(c.download_url)}" download>Télécharger MP4</a>
              <button type="button" data-dc-copy="${idx}">Copier légende</button>
            </div>
            <details class="dc-script">
              <summary>Voir le script complet</summary>
              <p><strong>Accroche :</strong> ${esc(c.hook)}</p>
              ${beatsHtml}
              <p><strong>Révélation :</strong> ${esc(c.reveal)}</p>
            </details>
          </div>
        </article>
      `;
    }).join('');

    section.innerHTML = `
      <div class="dc-head">
        <div>
          <div class="label">Générateur automatique quotidien</div>
          <h2>Clips du jour <span>prêts à publier.</span></h2>
          <p>3 nouveaux clips verticaux 9:16 chaque matin à ${esc(data.schedule_paris || '07:00')} (heure de Paris) : voix française, sous-titres gravés, musique et légende.</p>
        </div>
        <div class="dc-meta">
          <span class="dc-pill">Modèle IA : <strong>${esc(data.model_id)}</strong></span>
          <a class="dc-pill" href="${esc(data.model_url)}" target="_blank" rel="noopener">Voir sur Hugging Face ↗</a>
        </div>
      </div>
      <div class="dc-dates" role="tablist" aria-label="Historique par date">${dateButtons}</div>
      <div class="dc-grid">${cards}</div>
    `;

    section.querySelectorAll('[data-dc-date]').forEach(btn => {
      btn.onclick = () => { state.selectedDate = btn.dataset.dcDate; render(); };
    });
    section.querySelectorAll('[data-dc-copy]').forEach(btn => {
      btn.onclick = async () => {
        const clip = active.clips[Number(btn.dataset.dcCopy)];
        if (!clip) return;
        try {
          await navigator.clipboard.writeText(clip.full_caption);
          const prev = btn.textContent;
          btn.textContent = 'Copié ✓';
          setTimeout(() => { btn.textContent = prev; }, 1600);
        } catch {}
      };
    });
  }

  function showDaily() {
    state.open = true;
    nav.querySelectorAll('button').forEach(b => b.classList.toggle('selected', b === tabBtn));
    hero.hidden = true;
    collection.hidden = true;
    section.hidden = false;
    if (location.hash !== '#clips-du-jour') history.replaceState(null, '', '#clips-du-jour');
    render();
  }

  function hideDaily() {
    if (!state.open) return;
    state.open = false;
    tabBtn.classList.remove('selected');
    section.hidden = true;
    hero.hidden = false;
    collection.hidden = false;
  }

  tabBtn.addEventListener('click', (e) => {
    e.stopImmediatePropagation();
    showDaily();
  }, true);

  // Quand on clique sur un onglet existant de Klipe, on masque simplement « Clips du jour »
  nav.querySelectorAll('button:not(#dailyClipsTab)').forEach(btn => {
    btn.addEventListener('click', () => hideDaily(), true);
  });

  fetch('/api/daily-clips')
    .then(r => r.json())
    .then(data => {
      state.data = data;
      const countEl = document.getElementById('dailyClipsCount');
      if (countEl && data.today && data.today.clips) {
        countEl.textContent = String(data.today.clips.length);
      }
      if (location.hash === '#clips-du-jour') showDaily();
    })
    .catch(() => {});

  window.addEventListener('hashchange', () => {
    if (location.hash === '#clips-du-jour') showDaily();
  });
})();
