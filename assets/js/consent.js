(() => {
  const enabledPage = document.currentScript.hasAttribute('data-analytics');
  const id = 'G-4R2D7JRCEJ';
  const key = 'futurecx.analytics.v1';
  const lifetime = 180 * 86400000;
  const dutch = document.documentElement.lang === 'nl';
  let loaded = false;
  let pageChoice = null;

  function readChoice() {
    try {
      const saved = JSON.parse(localStorage.getItem(key));
      if (saved?.expires > Date.now() && typeof saved.allowed === 'boolean') return saved.allowed;
      if (saved) localStorage.removeItem(key);
    } catch {
      // Storage may be blocked. Default to no analytics.
    }
    return null;
  }

  function applyChoice(allowed) {
    window['ga-disable-' + id] = !allowed;
    if (!allowed) {
      for (const name of ['_ga', '_ga_' + id.slice(2)]) {
        for (const domain of ['', '; Domain=' + location.hostname, '; Domain=futurecx.nl']) {
          try {
            document.cookie = name + '=; Max-Age=0; Path=/' + domain;
          } catch {
            // Some browsers block cookie access along with local storage.
            return;
          }
        }
      }
      return;
    }
    if (!enabledPage || loaded) return;
    loaded = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () {
      if (!window['ga-disable-' + id]) window.dataLayer.push(arguments);
    };
    window.gtag('js', new Date());
    window.gtag('config', id, { allow_google_signals: false, allow_ad_personalization_signals: false });
    const script = document.createElement('script');
    script.async = true;
    script.src = 'https://www.googletagmanager.com/gtag/js?id=' + id;
    document.head.append(script);
  }

  const panel = document.createElement('section');
  panel.className = 'position-fixed rounded-3 bg-body text-body border shadow-lg p-3 p-sm-4';
  panel.style.cssText = 'bottom:1rem;left:1rem;width:min(30rem,100% - 2rem);max-height:85vh;overflow:auto;z-index:1060';
  panel.setAttribute('aria-labelledby', 'cookie-title');
  panel.innerHTML = `
    <h2 class="h5 mb-2" id="cookie-title">${dutch ? 'Analytische cookies' : 'Analytics cookies'}</h2>
    <p class="fs-sm mb-2">${dutch ? 'Mag ik Google Analytics gebruiken om te zien welke pagina’s je bezoekt en waarop je klikt? De site werkt ook zonder deze cookies.' : 'May I use Google Analytics to see which pages you visit and what you click? The site works without these cookies.'}
      <a class="text-body text-decoration-underline" href="/privacy.html#cookies">${dutch ? 'Privacybeleid (Engels)' : 'Privacy policy'}</a>
    </p>
    <p class="fs-sm mb-2" data-status></p>
    <div class="d-flex gap-2">
      <button type="button" class="btn btn-primary w-50" data-decline>${dutch ? 'Weigeren' : 'Decline'}</button>
      <button type="button" class="btn btn-primary w-50" data-accept>${dutch ? 'Accepteren' : 'Accept'}</button>
    </div>`;
  document.body.append(panel);
  const decline = panel.querySelector('[data-decline]');
  let opener;
  function display(choice, show) {
    panel.hidden = !show;
    panel.querySelector('[data-status]').textContent = choice === null ? '' : (dutch ? 'Huidige keuze: ' : 'Current choice: ') + (choice ? (dutch ? 'aan' : 'on') : dutch ? 'uit' : 'off');
  }
  function save(allowed) {
    try {
      localStorage.setItem(key, JSON.stringify({ allowed, expires: Date.now() + lifetime }));
    } catch {
      // Honour the choice for this page only.
      pageChoice = allowed;
    }
    applyChoice(allowed);
    panel.hidden = true;
    opener?.focus();
  }
  decline.onclick = () => save(false);
  panel.querySelector('[data-accept]').onclick = () => save(true);
  for (const button of document.querySelectorAll('[data-cookie-settings]')) {
    button.hidden = false;
    if (dutch) button.textContent = 'Cookie-instellingen';
    button.onclick = () => {
      opener = button;
      display(pageChoice ?? readChoice(), true);
      decline.focus();
    };
  }
  function sync() {
    const choice = readChoice();
    applyChoice(choice);
    display(choice, enabledPage && choice === null);
  }
  window.addEventListener('storage', (event) => {
    if (event.key === key || event.key === null) sync();
  });
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) sync();
  });
  sync();
})();
