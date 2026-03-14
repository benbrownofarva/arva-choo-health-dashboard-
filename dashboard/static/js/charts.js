// Charts — Chart.js trend charts for detail panel
const Charts = (() => {
  let edChart = null;
  let hospChart = null;

  function renderEDTrendChart(canvasId, trendData) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;
    if (edChart) edChart.destroy();

    const dates = trendData.map(r => formatDate(r.date));

    edChart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: dates,
        datasets: [
          makeLineDataset('COVID', trendData.map(r => r.covidSmoothed), CONFIG.pathogens.covid.color),
          makeLineDataset('Flu', trendData.map(r => r.fluSmoothed), CONFIG.pathogens.flu.color),
          makeLineDataset('RSV', trendData.map(r => r.rsvSmoothed), CONFIG.pathogens.rsv.color)
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          title: { display: true, text: 'ED Visit % (Smoothed)', font: { size: 14 } },
          legend: { position: 'bottom' },
          tooltip: {
            callbacks: {
              label: ctx => `${ctx.dataset.label}: ${ctx.parsed.y !== null ? ctx.parsed.y.toFixed(2) + '%' : 'N/A'}`
            }
          }
        },
        scales: {
          y: {
            beginAtZero: true,
            title: { display: true, text: '% of ED Visits' }
          },
          x: {
            title: { display: true, text: 'Week Ending' }
          }
        },
        interaction: { intersect: false, mode: 'index' }
      }
    });
  }

  function renderHospitalChart(canvasId, hospData) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;
    if (hospChart) hospChart.destroy();

    const dates = hospData.map(r => formatDate(r.date));

    hospChart = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: dates,
        datasets: [
          makeBarDataset('COVID', hospData.map(r => r.covidAdmRate), CONFIG.pathogens.covid.color, CONFIG.pathogens.covid.lightColor),
          makeBarDataset('Flu', hospData.map(r => r.fluAdmRate), CONFIG.pathogens.flu.color, CONFIG.pathogens.flu.lightColor),
          makeBarDataset('RSV', hospData.map(r => r.rsvAdmRate), CONFIG.pathogens.rsv.color, CONFIG.pathogens.rsv.lightColor)
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          title: { display: true, text: 'Weekly Hospital Admissions (count)', font: { size: 14 } },
          legend: { position: 'bottom' },
          tooltip: {
            callbacks: {
              label: ctx => `${ctx.dataset.label}: ${ctx.parsed.y !== null ? ctx.parsed.y.toFixed(2) : 'N/A'}`
            }
          }
        },
        scales: {
          y: {
            beginAtZero: true,
            title: { display: true, text: 'Admissions' }
          },
          x: {
            title: { display: true, text: 'Week Ending' }
          }
        }
      }
    });
  }

  function makeLineDataset(label, data, color) {
    return {
      label,
      data,
      borderColor: color,
      backgroundColor: color + '33',
      borderWidth: 2,
      pointRadius: 3,
      tension: 0.3,
      spanGaps: true
    };
  }

  function makeBarDataset(label, data, borderColor, bgColor) {
    return {
      label,
      data,
      backgroundColor: bgColor,
      borderColor: borderColor,
      borderWidth: 1
    };
  }

  function formatDate(dateStr) {
    if (!dateStr) return '';
    // Handle ISO date strings
    const d = dayjs(dateStr);
    return d.isValid() ? d.format('MMM D') : dateStr;
  }

  function destroyAll() {
    if (edChart) { edChart.destroy(); edChart = null; }
    if (hospChart) { hospChart.destroy(); hospChart = null; }
  }

  return { renderEDTrendChart, renderHospitalChart, destroyAll };
})();
