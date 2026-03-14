// Data Service — fetch, cache, and normalize CDC data
const DataService = (() => {

  // --- Cache helpers ---
  function cacheGet(key) {
    try {
      const raw = sessionStorage.getItem(CONFIG.cache.keyPrefix + key);
      if (!raw) return null;
      const { ts, data } = JSON.parse(raw);
      if (Date.now() - ts > CONFIG.cache.ttlMs) {
        sessionStorage.removeItem(CONFIG.cache.keyPrefix + key);
        return null;
      }
      return data;
    } catch { return null; }
  }

  function cacheSet(key, data) {
    try {
      sessionStorage.setItem(
        CONFIG.cache.keyPrefix + key,
        JSON.stringify({ ts: Date.now(), data })
      );
    } catch { /* storage full — ignore */ }
  }

  // --- Fetch helper ---
  async function fetchAPI(baseUrl, params) {
    const url = `${baseUrl}?${new URLSearchParams(params).toString()}`;
    const resp = await fetch(url);
    if (!resp.ok) throw new Error(`API error ${resp.status}: ${url}`);
    return resp.json();
  }

  // --- NSSP ED Visit Trends ---
  async function fetchNSSP(stateOnly = true, state = null) {
    const since = weeksAgo(CONFIG.weeksToShow);
    const cacheKey = stateOnly ? 'nssp_state' : `nssp_county_${state}`;
    const cached = cacheGet(cacheKey);
    if (cached) return cached;

    let where;
    if (stateOnly) {
      where = `county='All' AND week_end>='${since}'`;
    } else {
      where = `geography='${state}' AND county!='All' AND week_end>='${since}'`;
    }

    const data = await fetchAPI(CONFIG.apis.nssp.url, {
      '$where': where,
      '$limit': CONFIG.fetchLimit,
      '$order': 'week_end DESC'
    });

    const normalized = normalizeNSSP(data);
    cacheSet(cacheKey, normalized);
    return normalized;
  }

  function normalizeNSSP(rows) {
    return rows.map(r => {
      const f = CONFIG.nssp.fields;
      return {
        state: r[CONFIG.nssp.stateField],
        county: r[CONFIG.nssp.countyField],
        date: r[CONFIG.nssp.dateField],
        covid: parseNum(r[f.covid.raw]),
        covidSmoothed: parseNum(r[f.covid.smoothed]),
        covidTrend: r[f.covid.trend] || null,
        flu: parseNum(r[f.flu.raw]),
        fluSmoothed: parseNum(r[f.flu.smoothed]),
        fluTrend: r[f.flu.trend] || null,
        rsv: parseNum(r[f.rsv.raw]),
        rsvSmoothed: parseNum(r[f.rsv.smoothed]),
        rsvTrend: r[f.rsv.trend] || null
      };
    });
  }

  // --- NREVSS Test Positivity ---
  async function fetchNREVSS() {
    const since = weeksAgo(CONFIG.weeksToShow);
    const cached = cacheGet('nrevss');
    if (cached) return cached;

    const data = await fetchAPI(CONFIG.apis.nrevss.url, {
      '$where': `level='State' AND pathogen in('SARS-COV-2','RSV') AND mmwrweek_end>='${since}'`,
      '$limit': CONFIG.fetchLimit,
      '$order': 'mmwrweek_end DESC'
    });

    const normalized = normalizeNREVSS(data);
    cacheSet('nrevss', normalized);
    return normalized;
  }

  function normalizeNREVSS(rows) {
    return rows.map(r => ({
      state: r[CONFIG.nrevss.stateField],
      date: r[CONFIG.nrevss.dateField],
      pathogen: r[CONFIG.nrevss.pathogenField],
      positivity: parseNum(r[CONFIG.nrevss.positivityField])
    }));
  }

  // --- Hospital Admissions ---
  async function fetchHospital() {
    const since = weeksAgo(CONFIG.weeksToShow);
    const cached = cacheGet('hospital');
    if (cached) return cached;

    const data = await fetchAPI(CONFIG.apis.hospital.url, {
      '$where': `weekendingdate>='${since}'`,
      '$limit': CONFIG.fetchLimit,
      '$order': 'weekendingdate DESC'
    });

    const normalized = normalizeHospital(data);
    cacheSet('hospital', normalized);
    return normalized;
  }

  // State abbreviation → full name for hospital data join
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

  function normalizeHospital(rows) {
    const f = CONFIG.hospital.fields;
    return rows.map(r => {
      const abbr = r[CONFIG.hospital.stateField] || '';
      return {
        state: ABBR_TO_NAME[abbr] || abbr,
        date: r[CONFIG.hospital.dateField],
        covidAdmRate: parseNum(r[f.covid]),
        fluAdmRate: parseNum(r[f.flu]),
        rsvAdmRate: parseNum(r[f.rsv]),
        bedOccupancy: parseNum(r[f.bedOccupancy])
      };
    });
  }

  // --- Aggregation helpers ---

  // Get latest week's national averages from NSSP state data
  function getNationalScorecards(nsspData) {
    // Find the most recent date
    const dates = [...new Set(nsspData.filter(r => r.county === 'All').map(r => r.date))].sort().reverse();
    const latestDate = dates[0];
    const prevDate = dates[1] || null;

    const latest = nsspData.filter(r => r.county === 'All' && r.date === latestDate);
    const prev = prevDate ? nsspData.filter(r => r.county === 'All' && r.date === prevDate) : [];

    function avg(rows, field) {
      const vals = rows.map(r => r[field]).filter(v => v !== null);
      return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
    }

    function dominantTrend(rows, field) {
      const trends = rows.map(r => r[field]).filter(Boolean);
      const counts = {};
      trends.forEach(t => counts[t] = (counts[t] || 0) + 1);
      let best = null, max = 0;
      for (const [t, c] of Object.entries(counts)) {
        if (c > max) { max = c; best = t; }
      }
      return best;
    }

    const result = {};
    for (const pathogen of ['covid', 'flu', 'rsv']) {
      const smoothedField = pathogen + 'Smoothed';
      const trendField = pathogen + 'Trend';
      const currentVal = avg(latest, smoothedField);
      const prevVal = avg(prev, smoothedField);
      result[pathogen] = {
        current: currentVal,
        previous: prevVal,
        change: currentVal !== null && prevVal !== null ? currentVal - prevVal : null,
        trend: dominantTrend(latest, trendField),
        date: latestDate
      };
    }
    return result;
  }

  // Get state-level map data (latest week)
  function getStateMapData(nsspData) {
    const stateRows = nsspData.filter(r => r.county === 'All');
    const dates = [...new Set(stateRows.map(r => r.date))].sort().reverse();
    const latestDate = dates[0];
    const latest = stateRows.filter(r => r.date === latestDate);

    const byState = {};
    for (const r of latest) {
      byState[r.state] = {
        covid: r.covidSmoothed,
        flu: r.fluSmoothed,
        rsv: r.rsvSmoothed,
        covidTrend: r.covidTrend,
        fluTrend: r.fluTrend,
        rsvTrend: r.rsvTrend,
        combined: combinedValue(r)
      };
    }
    return byState;
  }

  function combinedValue(r) {
    const vals = [r.covidSmoothed, r.fluSmoothed, r.rsvSmoothed].filter(v => v !== null);
    return vals.length ? vals.reduce((a, b) => a + b, 0) : null;
  }

  // Get trend data for a specific state (for charts)
  function getStateTrend(nsspData, hospitalData, stateName) {
    const stateNSSP = nsspData
      .filter(r => r.county === 'All' && r.state === stateName)
      .sort((a, b) => a.date.localeCompare(b.date));

    const stateHosp = hospitalData
      .filter(r => r.state === stateName)
      .sort((a, b) => a.date.localeCompare(b.date));

    return { ed: stateNSSP, hospital: stateHosp };
  }

  // --- Utility ---
  function parseNum(v) {
    if (v === undefined || v === null || v === '') return null;
    const n = parseFloat(v);
    return isNaN(n) ? null : n;
  }

  // Public API
  return {
    fetchNSSP,
    fetchNREVSS,
    fetchHospital,
    getNationalScorecards,
    getStateMapData,
    getStateTrend
  };
})();
