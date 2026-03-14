// Clean dashboard application controller
const App = (() => {
  let payload = null;

  // State abbreviation ↔ full name mappings
  const ABBR_TO_NAME = {
    AL:'Alabama',AK:'Alaska',AZ:'Arizona',AR:'Arkansas',CA:'California',
    CO:'Colorado',CT:'Connecticut',DE:'Delaware',FL:'Florida',GA:'Georgia',
    HI:'Hawaii',ID:'Idaho',IL:'Illinois',IN:'Indiana',IA:'Iowa',KS:'Kansas',
    KY:'Kentucky',LA:'Louisiana',ME:'Maine',MD:'Maryland',MA:'Massachusetts',
    MI:'Michigan',MN:'Minnesota',MS:'Mississippi',MO:'Missouri',MT:'Montana',
    NE:'Nebraska',NV:'Nevada',NH:'New Hampshire',NJ:'New Jersey',
    NM:'New Mexico',NY:'New York',NC:'North Carolina',ND:'North Dakota',
    OH:'Ohio',OK:'Oklahoma',OR:'Oregon',PA:'Pennsylvania',RI:'Rhode Island',
    SC:'South Carolina',SD:'South Dakota',TN:'Tennessee',TX:'Texas',UT:'Utah',
    VT:'Vermont',VA:'Virginia',WA:'Washington',WV:'West Virginia',
    WI:'Wisconsin',WY:'Wyoming',DC:'District of Columbia',PR:'Puerto Rico'
  };
  const NAME_TO_ABBR = {};
  for (const [abbr, name] of Object.entries(ABBR_TO_NAME)) NAME_TO_ABBR[name] = abbr;

  // --- Helpers ---

  function stateRecords(abbr) {
    return payload.records
      .filter(r => r.state === abbr && !r.county)
      .sort((a, b) => a.week.localeCompare(b.week));
  }

  function countyRecords(abbr) {
    return payload.records.filter(r => r.state === abbr && r.county);
  }

  function byStateLatest() {
    const out = {};
    for (const row of payload.records) {
      if (row.county) continue;
      if (!out[row.state] || row.week > out[row.state].week) out[row.state] = row;
    }
    return Object.values(out).sort((a, b) => a.state.localeCompare(b.state));
  }

  // Safe accessor for per-pathogen fields (falls back to combined if missing)
  function pval(rec, pathogen, metric) {
    const key = `${pathogen}_${metric}`;
    return rec[key] !== undefined ? rec[key] : null;
  }

  // --- Init ---

  async function init() {
    try {
      payload = await fetchPayload();
      renderSummary();
      renderTable();
      initMapFromSnapshot();
      updateTimestamp();
      hideLoading();
      wireCloseButton();
    } catch (err) {
      console.error(err);
      showError('Failed to load clean dashboard payload.');
      hideLoading();
    }
  }

  async function fetchPayload() {
    if (typeof DASHBOARD_SNAPSHOT !== 'undefined') return DASHBOARD_SNAPSHOT;
    const resp = await fetch('data/dashboard_payload.json');
    if (!resp.ok) throw new Error('dashboard payload not found');
    return resp.json();
  }

  // --- Map ---

  function initMapFromSnapshot() {
    if (!payload || !payload.records) return;

    const latest = byStateLatest();
    const prevalenceByState = {};
    for (const r of latest) {
      const fullName = ABBR_TO_NAME[r.state] || r.state;
      prevalenceByState[fullName] = {
        covid: pval(r, 'covid', 'prevalence') || r.active_prevalence,
        flu: pval(r, 'flu', 'prevalence'),
        rsv: pval(r, 'rsv', 'prevalence'),
        combined: r.active_prevalence
      };
    }

    if (typeof MapView !== 'undefined') {
      MapView.init('map-container', handleStateClick);
      MapView.setPrevalenceData(prevalenceByState);
      MapView.setMode('prevalence');
      document.querySelectorAll('.mode-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.mode === 'prevalence');
      });
    }

    document.querySelectorAll('.mode-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        MapView.setMode(btn.dataset.mode);
      });
    });
    document.querySelectorAll('.metric-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.metric-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        MapView.setMetric(btn.dataset.metric);
      });
    });
  }

  // --- State detail panel ---

  function handleStateClick(stateName) {
    const panel = document.getElementById('detail-panel');
    const nameEl = document.getElementById('detail-state-name');
    if (panel) panel.style.display = 'block';
    if (nameEl) nameEl.textContent = stateName;

    const abbr = NAME_TO_ABBR[stateName] || stateName;
    const sRecords = stateRecords(abbr);
    const cRecords = countyRecords(abbr);

    // State summary
    const prevEl = document.getElementById('state-prevalence');
    if (prevEl && sRecords.length) {
      const last = sRecords[sRecords.length - 1];
      const popStr = last.population ? last.population.toLocaleString() : 'N/A';
      const covid = pval(last, 'covid', 'prevalence');
      const flu = pval(last, 'flu', 'prevalence');
      const rsv = pval(last, 'rsv', 'prevalence');
      prevEl.innerHTML = `
        <div style="padding:0.5em 0;">
          <strong>Latest week:</strong> ${last.week.split(' ')[0]} &mdash;
          Pop: ${popStr}<br>
          <strong>Prevalence:</strong>
          COVID ${covid !== null ? covid.toFixed(3) + '%' : 'N/A'} &mdash;
          Flu ${flu !== null ? flu.toFixed(3) + '%' : 'N/A'} &mdash;
          RSV ${rsv !== null ? rsv.toFixed(3) + '%' : 'N/A'} &mdash;
          Combined ${last.active_prevalence.toFixed(3)}%<br>
          ED source: ${last.ed_data_source}
        </div>`;
    }

    // Charts — now with per-pathogen data
    if (typeof Charts !== 'undefined' && sRecords.length) {
      Charts.renderEDTrendChart('ed-chart', sRecords.map(r => ({
        date: r.week.split(' ')[0],
        covidSmoothed: pval(r, 'covid', 'incidence'),
        fluSmoothed: pval(r, 'flu', 'incidence'),
        rsvSmoothed: pval(r, 'rsv', 'incidence')
      })));
      Charts.renderHospitalChart('hosp-chart', sRecords.map(r => ({
        date: r.week.split(' ')[0],
        covidAdmRate: pval(r, 'covid', 'prevalence'),
        fluAdmRate: pval(r, 'flu', 'prevalence'),
        rsvAdmRate: pval(r, 'rsv', 'prevalence')
      })));
    }

    // County table (or state weekly fallback)
    const tbody = document.getElementById('county-table-body');
    const tableTitle = document.getElementById('county-table-title');
    if (!tbody) return;

    if (cRecords.length > 0) {
      if (tableTitle) tableTitle.textContent = 'County-Level Data (Latest Week)';
      const weeks = [...new Set(cRecords.map(r => r.week))].sort().reverse();
      const latestWeek = weeks[0];
      const latestCounty = cRecords
        .filter(r => r.week === latestWeek)
        .sort((a, b) => b.active_prevalence - a.active_prevalence);

      tbody.innerHTML = latestCounty.map(r => {
        const cp = pval(r, 'covid', 'prevalence');
        const fp = pval(r, 'flu', 'prevalence');
        const rp = pval(r, 'rsv', 'prevalence');
        return `
          <tr>
            <td>${r.county}</td>
            <td>${cp !== null ? cp.toFixed(3) + '%' : r.active_prevalence.toFixed(3) + '%'}</td>
            <td>${fp !== null ? fp.toFixed(3) + '%' : 'N/A'}</td>
            <td>${rp !== null ? rp.toFixed(3) + '%' : 'N/A'}</td>
          </tr>`;
      }).join('');
    } else {
      if (tableTitle) tableTitle.textContent = 'Weekly State Data';
      tbody.innerHTML = sRecords.map(r => {
        const cp = pval(r, 'covid', 'prevalence');
        const fp = pval(r, 'flu', 'prevalence');
        const rp = pval(r, 'rsv', 'prevalence');
        return `
          <tr>
            <td>${r.week.split(' ')[0]}</td>
            <td>${cp !== null ? cp.toFixed(3) + '%' : r.active_prevalence.toFixed(3) + '%'}</td>
            <td>${fp !== null ? fp.toFixed(3) + '%' : 'N/A'}</td>
            <td>${rp !== null ? rp.toFixed(3) + '%' : 'N/A'}</td>
          </tr>`;
      }).join('');
    }
  }

  // --- Summary cards ---

  function renderSummary() {
    const latest = byStateLatest();

    function avgPrev(pathogen) {
      const vals = latest.map(r => pval(r, pathogen, 'prevalence')).filter(v => v !== null);
      return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
    }

    const covidAvg = avgPrev('covid');
    const fluAvg = avgPrev('flu');
    const rsvAvg = avgPrev('rsv');

    const cards = [
      { el: document.getElementById('card-covid'), label: 'COVID-19', value: covidAvg, color: '#e74c3c' },
      { el: document.getElementById('card-flu'), label: 'Influenza', value: fluAvg, color: '#3498db' },
      { el: document.getElementById('card-rsv'), label: 'RSV', value: rsvAvg, color: '#2ecc71' },
    ];

    cards.forEach(({ el, label, value, color }) => {
      if (!el) return;
      const display = value !== null ? value.toFixed(3) + '%' : 'N/A';
      el.innerHTML = `
        <div class="card-header" style="border-left: 4px solid ${color};"><h3>${label}</h3></div>
        <div class="card-body">
          <div class="card-value">${display}</div>
          <div class="card-label">Avg prevalence (${latest.length} states)</div>
        </div>
      `;
    });
  }

  // --- State overview table ---

  function renderTable() {
    const tbody = document.getElementById('county-table-body');
    if (!tbody) return;
    const latest = byStateLatest();
    tbody.innerHTML = latest.map(r => {
      const cp = pval(r, 'covid', 'prevalence');
      const fp = pval(r, 'flu', 'prevalence');
      const rp = pval(r, 'rsv', 'prevalence');
      return `
        <tr>
          <td>${r.state}</td>
          <td>${cp !== null ? cp.toFixed(3) + '%' : 'N/A'}</td>
          <td>${fp !== null ? fp.toFixed(3) + '%' : 'N/A'}</td>
          <td>${rp !== null ? rp.toFixed(3) + '%' : 'N/A'}</td>
        </tr>`;
    }).join('');
  }

  // --- Utilities ---

  function wireCloseButton() {
    const btn = document.getElementById('close-detail');
    if (btn) {
      btn.addEventListener('click', () => {
        const panel = document.getElementById('detail-panel');
        if (panel) panel.style.display = 'none';
      });
    }
  }

  function updateTimestamp() {
    const el = document.getElementById('update-time');
    const lastUpdated = document.getElementById('last-updated');
    const ts = new Date().toLocaleString();
    if (el) el.textContent = ts;
    if (lastUpdated) lastUpdated.textContent = 'Snapshot loaded: ' + ts;
  }

  function hideLoading() {
    const overlay = document.getElementById('loading-overlay');
    if (overlay) overlay.style.display = 'none';
  }

  function showError(msg) {
    const el = document.getElementById('error-msg');
    if (el) { el.textContent = msg; el.style.display = 'block'; }
  }

  return { init };
})();

document.addEventListener('DOMContentLoaded', App.init);
