// Health Dashboard Configuration
const CONFIG = {
  // CDC Socrata API endpoints
  apis: {
    nssp: {
      id: 'rdmq-nq56',
      url: 'https://data.cdc.gov/resource/rdmq-nq56.json',
      name: 'NSSP ED Visit Trends'
    },
    nrevss: {
      id: 'rgnm-fkqb',
      url: 'https://data.cdc.gov/resource/rgnm-fkqb.json',
      name: 'NREVSS Test Positivity'
    },
    hospital: {
      id: 'ua7e-t2fy',
      url: 'https://data.cdc.gov/resource/ua7e-t2fy.json',
      name: 'Hospital Admissions'
    }
  },

  // Field mappings for NSSP ED visit data
  nssp: {
    fields: {
      covid: {
        raw: 'percent_visits_covid',
        smoothed: 'percent_visits_smoothed_covid',
        trend: 'ed_trends_covid'
      },
      flu: {
        raw: 'percent_visits_influenza',
        smoothed: 'percent_visits_smoothed_1', // CDC naming inconsistency
        trend: 'ed_trends_influenza'
      },
      rsv: {
        raw: 'percent_visits_rsv',
        smoothed: 'percent_visits_smoothed_rsv',
        trend: 'ed_trends_rsv'
      }
    },
    dateField: 'week_end',
    stateField: 'geography',
    countyField: 'county'
  },

  // Field mappings for NREVSS test positivity
  nrevss: {
    positivityField: 'percent_pos_3wma',
    dateField: 'mmwrweek_end',
    stateField: 'geography',
    pathogenField: 'pathogen',
    pathogens: {
      covid: 'SARS-COV-2',
      rsv: 'RSV'
    }
  },

  // Field mappings for hospital admissions
  // Note: API uses state abbreviations in 'jurisdiction' and raw admission counts
  hospital: {
    fields: {
      covid: 'totalconfc19newadm',
      flu: 'totalconfflunewadm',
      rsv: 'totalconfrsvnewadm',
      bedOccupancy: 'pctinptbedsocc'
    },
    dateField: 'weekendingdate',
    stateField: 'jurisdiction'
  },

  // Cache settings
  cache: {
    ttlMs: 6 * 60 * 60 * 1000, // 6 hours
    keyPrefix: 'health_dashboard_'
  },

  // Display settings
  weeksToShow: 8,
  fetchLimit: 5000,

  // Pathogen display config
  pathogens: {
    covid: { label: 'COVID-19', color: '#e74c3c', lightColor: '#fadbd8' },
    flu: { label: 'Influenza', color: '#3498db', lightColor: '#d6eaf8' },
    rsv: { label: 'RSV', color: '#2ecc71', lightColor: '#d5f5e3' }
  },

  // Map color scale thresholds (ED visit %)
  mapScale: {
    breaks: [0.5, 1, 2, 4, 8],
    colors: ['#ffffcc', '#c7e9b4', '#7fcdbb', '#41b6c4', '#1d91c0', '#0c2c84']
  },

  // Map color scale for prevalence estimates (%)
  prevalenceScale: {
    breaks: [0.1, 0.5, 1, 3, 6],
    colors: ['#fff5eb', '#fee6ce', '#fdd0a2', '#fdae6b', '#f16913', '#8c2d04']
  },

  // Trend arrow mappings
  trendArrows: {
    'Increasing': '&#9650;',   // ▲
    'Decreasing': '&#9660;',   // ▼
    'No Change': '&#9654;',    // ▶
    'default': '—'
  }
};

// Helper: get date string for N weeks ago
function weeksAgo(n) {
  const d = new Date();
  d.setDate(d.getDate() - n * 7);
  return d.toISOString().split('T')[0];
}
