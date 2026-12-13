/* static/js/symptom.js — Symptoms index page
   - Export (CSV / PDF) with loading state and toast feedback
   - Instant search over the rows already on the page
   - Auto-submit for the group / status filters
*/
document.addEventListener('DOMContentLoaded', function () {
  const toasts = document.getElementById('toasts');

  /* ---------- Toast helper ---------- */
  function toast(message, isError) {
    if (!toasts) return;
    const el = document.createElement('div');
    el.className = 'sy-toast' + (isError ? ' err' : '');
    const icon = document.createElement('i');
    icon.className = 'bi ' + (isError ? 'bi-exclamation-triangle-fill' : 'bi-check-circle-fill');
    const text = document.createElement('span');
    text.textContent = message;
    el.append(icon, text);
    toasts.appendChild(el);
    setTimeout(() => {
      el.style.transition = 'opacity .3s';
      el.style.opacity = '0';
      setTimeout(() => el.remove(), 300);
    }, isError ? 5000 : 3000);
  }

  /* ---------- Export ---------- */
  function filenameFrom(response, fallback) {
    const cd = response.headers.get('Content-Disposition') || '';
    const m = cd.match(/filename="?([^"]+)"?/i);
    return m ? m[1] : fallback;
  }

  document.querySelectorAll('[data-export]').forEach(link => {
    link.addEventListener('click', async function (e) {
      e.preventDefault();
      if (link.classList.contains('loading')) return;

      const type = link.dataset.export;                    // "csv" | "pdf"
      const label = type.toUpperCase();
      const icon = link.querySelector('.ico i');
      const oldIcon = icon ? icon.className : '';

      link.classList.add('loading');
      if (icon) icon.className = 'bi bi-arrow-repeat';
      toast('កំពុងរៀបចំឯកសារ ' + label + '...');

      try {
        const res = await fetch(link.href, { credentials: 'same-origin' });
        if (!res.ok) {
          const msg = res.status === 501 ? 'PDF export is not installed on the server (pip install weasyprint).'
                                          : 'Export failed (' + res.status + ')';
          throw new Error(msg);
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filenameFrom(res, 'symptoms.' + type);
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1500);
        toast('នាំចេញ ' + label + ' ជោគជ័យ (exported)');
      } catch (err) {
        toast(err.message || 'Export failed', true);
      } finally {
        link.classList.remove('loading');
        if (icon) icon.className = oldIcon;
      }
    });
  });

  /* ---------- Instant search (client side) ---------- */
  const search = document.getElementById('liveSearch');
  const rows = Array.from(document.querySelectorAll('#symptomTable tbody tr:not(.empty-row)'));
  const noMatch = document.getElementById('noMatch');
  const countEl = document.getElementById('visibleCount');
  let timer;

  function applySearch() {
    const q = search.value.trim().toLowerCase();
    let shown = 0;
    rows.forEach(r => {
      const cell = r.querySelector('.search-cell');
      const ok = !q || (cell && cell.textContent.toLowerCase().includes(q));
      r.style.display = ok ? '' : 'none';
      if (ok) shown++;
    });
    if (countEl) countEl.textContent = shown;
    if (noMatch) noMatch.classList.toggle('d-none', shown !== 0 || rows.length === 0);
  }

  if (search && rows.length) {
    search.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(applySearch, 120); });
    // Enter still submits the form so the server-side filter (and exports) match what you typed
  }

  /* ---------- Auto-submit selects ---------- */
  document.querySelectorAll('[data-autosubmit]').forEach(sel => {
    sel.addEventListener('change', () => sel.form.submit());
  });

  /* ---------- Row entrance (first 12 rows only) ---------- */
  rows.slice(0, 12).forEach((r, i) => {
    r.classList.add('row-in');
    r.style.animationDelay = (i * 0.03) + 's';
  });
});
/* static/js/symptom.js — shared by the Symptoms and Rule Conditions index pages
   (table needs id="symptomTable" or the data-live-table attribute)
   - Export (CSV / PDF) with loading state and toast feedback
   - Instant search over the rows already on the page
   - Auto-submit for the group / status filters
*/
document.addEventListener('DOMContentLoaded', function () {
  const toasts = document.getElementById('toasts');

  /* ---------- Toast helper ---------- */
  function toast(message, isError) {
    if (!toasts) return;
    const el = document.createElement('div');
    el.className = 'sy-toast' + (isError ? ' err' : '');
    const icon = document.createElement('i');
    icon.className = 'bi ' + (isError ? 'bi-exclamation-triangle-fill' : 'bi-check-circle-fill');
    const text = document.createElement('span');
    text.textContent = message;
    el.append(icon, text);
    toasts.appendChild(el);
    setTimeout(() => {
      el.style.transition = 'opacity .3s';
      el.style.opacity = '0';
      setTimeout(() => el.remove(), 300);
    }, isError ? 5000 : 3000);
  }

  /* ---------- Export ---------- */
  function filenameFrom(response, fallback) {
    const cd = response.headers.get('Content-Disposition') || '';
    const m = cd.match(/filename="?([^"]+)"?/i);
    return m ? m[1] : fallback;
  }

  document.querySelectorAll('[data-export]').forEach(link => {
    link.addEventListener('click', async function (e) {
      e.preventDefault();
      if (link.classList.contains('loading')) return;

      const type = link.dataset.export;                    // "csv" | "pdf"
      const label = type.toUpperCase();
      const icon = link.querySelector('.ico i');
      const oldIcon = icon ? icon.className : '';

      link.classList.add('loading');
      if (icon) icon.className = 'bi bi-arrow-repeat';
      toast(type === 'zip' ? 'កំពុងបង្កើត ZIP... អាចចំណាយពេលបន្តិច (building, may take a moment)' : 'កំពុងរៀបចំឯកសារ ' + label + '...');

      try {
        const res = await fetch(link.href, { credentials: 'same-origin' });
        if (!res.ok) {
          let msg = 'Export failed (' + res.status + ')';
          try {                                   // the server sends a short plain-text reason
            const t = (await res.text()).trim();
            if (t && t.length < 200 && !t.startsWith('<')) msg = t;
          } catch (_) {}
          throw new Error(msg);
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filenameFrom(res, 'symptoms.' + type);
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1500);
        toast('នាំចេញ ' + label + ' ជោគជ័យ (exported)');
      } catch (err) {
        toast(err.message || 'Export failed', true);
      } finally {
        link.classList.remove('loading');
        if (icon) icon.className = oldIcon;
      }
    });
  });

  /* ---------- Instant search (client side) ---------- */
  const search = document.getElementById('liveSearch');
  const rows = Array.from(document.querySelectorAll('#symptomTable tbody tr:not(.empty-row), [data-live-table] tbody tr:not(.empty-row)'));
  const noMatch = document.getElementById('noMatch');
  const countEl = document.getElementById('visibleCount');
  let timer;

  function applySearch() {
    const q = search.value.trim().toLowerCase();
    let shown = 0;
    rows.forEach(r => {
      const text = Array.from(r.querySelectorAll('.search-cell')).map(c => c.textContent).join(' ').toLowerCase();
      const ok = !q || text.includes(q);
      r.style.display = ok ? '' : 'none';
      if (ok) shown++;
    });
    if (countEl) countEl.textContent = shown;
    if (noMatch) noMatch.classList.toggle('d-none', shown !== 0 || rows.length === 0);
  }

  if (search && rows.length) {
    search.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(applySearch, 120); });
    // Enter still submits the form so the server-side filter (and exports) match what you typed
  }

  /* ---------- Auto-submit selects ---------- */
  document.querySelectorAll('[data-autosubmit]').forEach(sel => {
    sel.addEventListener('change', () => sel.form.submit());
  });

  /* ---------- Row entrance (first 12 rows only) ---------- */
  rows.slice(0, 12).forEach((r, i) => {
    r.classList.add('row-in');
    r.style.animationDelay = (i * 0.03) + 's';
  });
});