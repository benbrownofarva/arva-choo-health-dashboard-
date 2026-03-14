// Map View — Leaflet choropleth map
const MapView = (() => {
  let map = null;
  let geoLayer = null;
  let geoJsonData = null;
  let currentMetric = 'combined'; // 'combined', 'covid', 'flu', 'rsv'
  let currentMode = 'ed';         // 'ed' or 'prevalence'
  let stateData = {};
  let prevalenceData = {};
  let onStateClick = null;
  let selectedState = null;
  let legendDiv = null;

  function init(containerId, clickHandler) {
    onStateClick = clickHandler;

    map = L.map(containerId, {
      center: [39.8, -98.5],
      zoom: 4,
      minZoom: 3,
      maxZoom: 7,
      zoomControl: true,
      attributionControl: false
    });

    map.getContainer().style.background = '#f0f0f0';

    L.control.attribution({ prefix: false })
      .addAttribution('Data: <a href="https://data.cdc.gov">CDC</a>')
      .addTo(map);

    loadGeoJSON();
    createLegend();
  }

  async function loadGeoJSON() {
    try {
      // Prefer inline GeoJSON (works without a server / file:// protocol)
      if (typeof US_STATES_GEOJSON !== 'undefined') {
        geoJsonData = US_STATES_GEOJSON;
        renderLayer();
        return;
      }
      // Fall back to fetch (works when served over HTTP)
      const resp = await fetch('data/us-states.geo.json');
      if (!resp.ok) throw new Error(`GeoJSON fetch failed: ${resp.status}`);
      geoJsonData = await resp.json();
      renderLayer();
    } catch (e) {
      console.error('Failed to load GeoJSON:', e);
    }
  }

  function renderLayer() {
    if (!geoJsonData) return;
    if (geoLayer) map.removeLayer(geoLayer);

    geoLayer = L.geoJSON(geoJsonData, {
      style: featureStyle,
      onEachFeature: (feature, layer) => {
        layer.on({
          mouseover: highlightFeature,
          mouseout: resetHighlight,
          click: handleClick
        });
      }
    }).addTo(map);
  }

  function featureStyle(feature) {
    const name = feature.properties.name;
    const value = getValueForState(name);

    return {
      fillColor: getColor(value),
      weight: selectedState === name ? 3 : 1,
      opacity: 1,
      color: selectedState === name ? '#333' : '#999',
      fillOpacity: 0.75
    };
  }

  function getValueForState(name) {
    if (currentMode === 'prevalence') {
      const d = prevalenceData[name];
      if (!d) return null;
      if (currentMetric === 'combined') {
        const vals = [d.covid, d.flu, d.rsv].filter(v => v !== null && v !== undefined);
        return vals.length ? vals.reduce((a, b) => a + b, 0) : null;
      }
      return d[currentMetric] !== undefined ? d[currentMetric] : null;
    } else {
      const d = stateData[name];
      if (!d) return null;
      return d[currentMetric] !== undefined ? d[currentMetric] : null;
    }
  }

  function getColor(value) {
    if (value === null || value === undefined) return '#ddd';
    const scale = currentMode === 'prevalence' ? CONFIG.prevalenceScale : CONFIG.mapScale;
    const { breaks, colors } = scale;
    for (let i = 0; i < breaks.length; i++) {
      if (value <= breaks[i]) return colors[i];
    }
    return colors[colors.length - 1];
  }

  function highlightFeature(e) {
    const layer = e.target;
    layer.setStyle({ weight: 3, color: '#333' });
    layer.bringToFront();
    showTooltip(e);
  }

  function resetHighlight(e) {
    geoLayer.resetStyle(e.target);
    map.closePopup();
  }

  function showTooltip(e) {
    const name = e.target.feature.properties.name;
    let html = `<strong>${name}</strong>`;

    if (currentMode === 'prevalence') {
      const d = prevalenceData[name];
      if (d) {
        html += '<br><em>Est. Prevalence</em>';
        html += `<br>COVID: ${fmt(d.covid)}%`;
        html += `<br>Flu: ${fmt(d.flu)}%`;
        html += `<br>RSV: ${fmt(d.rsv)}%`;
      } else {
        html += '<br>No prevalence data';
      }
    } else {
      const d = stateData[name];
      if (d) {
        html += '<br><em>ED Visit %</em>';
        html += `<br>COVID: ${fmt(d.covid)}%`;
        html += `<br>Flu: ${fmt(d.flu)}%`;
        html += `<br>RSV: ${fmt(d.rsv)}%`;
      } else {
        html += '<br>No data available';
      }
    }
    L.popup({ closeButton: false, offset: [0, -5] })
      .setLatLng(e.latlng)
      .setContent(html)
      .openOn(map);
  }

  function handleClick(e) {
    const name = e.target.feature.properties.name;
    selectedState = name;
    renderLayer();
    if (onStateClick) onStateClick(name);
  }

  function setData(data) {
    stateData = data;
    renderLayer();
  }

  function setPrevalenceData(data) {
    prevalenceData = data;
    if (currentMode === 'prevalence') renderLayer();
  }

  function setMetric(metric) {
    currentMetric = metric;
    renderLayer();
    updateLegend();
  }

  function setMode(mode) {
    currentMode = mode;
    renderLayer();
    updateLegend();
  }

  function selectState(stateName) {
    selectedState = stateName;
    renderLayer();

    if (geoLayer) {
      geoLayer.eachLayer(layer => {
        if (layer.feature.properties.name === stateName) {
          map.fitBounds(layer.getBounds(), { padding: [50, 50] });
        }
      });
    }
  }

  function createLegend() {
    const legend = L.control({ position: 'bottomright' });
    legend.onAdd = function () {
      legendDiv = L.DomUtil.create('div', 'map-legend');
      legendDiv.innerHTML = buildLegendHTML();
      return legendDiv;
    };
    legend.addTo(map);
  }

  function buildLegendHTML() {
    const isPrevalence = currentMode === 'prevalence';
    const scale = isPrevalence ? CONFIG.prevalenceScale : CONFIG.mapScale;
    const { breaks, colors } = scale;

    const labels = breaks.map((b, i) => {
      const lo = i === 0 ? '0' : breaks[i - 1];
      return `${lo}–${b}%`;
    });
    labels.push(`>${breaks[breaks.length - 1]}%`);

    const title = isPrevalence ? 'Est. Prevalence' : 'ED Visit %';
    let html = `<div class="legend-title" id="legend-title">${title}</div>`;
    for (let i = 0; i < colors.length; i++) {
      html += `<div class="legend-item">
        <span class="legend-swatch" style="background:${colors[i]}"></span>${labels[i]}
      </div>`;
    }
    html += `<div class="legend-item"><span class="legend-swatch" style="background:#ddd"></span>No data</div>`;
    return html;
  }

  function updateLegend() {
    if (legendDiv) {
      legendDiv.innerHTML = buildLegendHTML();
    }
  }

  function fmt(v) {
    return v !== null && v !== undefined ? v.toFixed(2) : 'N/A';
  }

  return { init, setData, setPrevalenceData, setMetric, setMode, selectState };
})();
