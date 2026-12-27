// Runs entirely in the browser. The position is never sent to the Streamlit server or anywhere else.

const EARTH_RADIUS_M = 6371000;
const RING_RANGE_M = 450;
const ARRIVED_M = 5;
const STEP_DEGREES = 0.0001;
const radians = (degrees) => (degrees * Math.PI) / 180;
const degrees = (rad) => (rad * 180) / Math.PI;

/** Great-circle distance in metres (haversine). */
export function distance(a, b) {
  const dLat = radians(b.lat - a.lat);
  const dLon = radians(b.lon - a.lon);
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(radians(a.lat)) * Math.cos(radians(b.lat)) * Math.sin(dLon / 2) ** 2;
  return EARTH_RADIUS_M * 2 * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h));
}

/** Initial bearing in degrees: 0 is north, 90 is east. */
export function bearing(a, b) {
  const [lat1, lat2, dLon] = [radians(a.lat), radians(b.lat), radians(b.lon - a.lon)];
  const y = Math.sin(dLon) * Math.cos(lat2);
  const x = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLon);
  return (degrees(Math.atan2(y, x)) + 360) % 360;
}

/** The point some metres east and north of another. Accurate enough across one venue. */
export function offset(origin, east, north) {
  return {
    lat: origin.lat + degrees(north / EARTH_RADIUS_M),
    lon: origin.lon + degrees(east / (EARTH_RADIUS_M * Math.cos(radians(origin.lat)))),
  };
}

/** The reverse of offset(): metres east and north of the origin. */
export function toMetres(origin, point) {
  return {
    east: radians(point.lon - origin.lon) * EARTH_RADIUS_M * Math.cos(radians(origin.lat)),
    north: radians(point.lat - origin.lat) * EARTH_RADIUS_M,
  };
}

export function guide(centre, gates, you) {
  const options = gates.map((gate) => {
    const place = offset(centre, gate.east, gate.north);
    return { gate, metres: distance(you, place), bearing: bearing(you, place) };
  });
  return options.reduce((best, option) => (option.metres < best.metres ? option : best));
}

export function proximity(metres) {
  const share = Math.max(0, Math.min(1, 1 - metres / RING_RANGE_M));
  const percent = Math.round(share * 100);
  if (percent >= 75) {
    return {
      percent,
      state: "WARMER (very close)",
      glow: `0 0 34px rgba(0,255,170,${0.15 + share * 0.45})`,
      border: `1px solid rgba(0,255,170,${0.18 + share * 0.45})`,
    };
  }
  if (percent >= 40) {
    return {
      percent,
      state: "WARMER",
      glow: `0 0 28px rgba(26,115,232,${0.12 + share * 0.4})`,
      border: `1px solid rgba(26,115,232,${0.18 + share * 0.35})`,
    };
  }
  return {
    percent,
    state: "COLDER",
    glow: "0 0 12px rgba(255,255,255,0.06)",
    border: "1px solid rgba(255,255,255,0.14)",
  };
}

const points = (list) => list.map(([east, north]) => `${east},${-north}`).join(" ");
const polygon = (list, fill) => `<polygon points="${points(list)}" fill="${fill}"/>`;
const road = ({ width, points: list }, extra, colour) =>
  `<polyline points="${points(list)}" fill="none" stroke="${colour}" stroke-width="${width + extra}" stroke-linecap="round" stroke-linejoin="round"/>`;

function planSvg(plan) {
  return [
    polygon(plan.site, "#f1f1ee"),
    ...plan.parks.map((park) => polygon(park, "#e4ede2")),
    ...plan.roads.map((r) => road(r, 3, "#e3e3e0")),
    ...plan.roads.map((r) => road(r, 0, "#ffffff")),
    ...plan.buildings.map((b) => polygon(b, "#e6e6e3")),
    ...plan.labels.map(
      ({ text, east, north, angle }) =>
        `<text transform="translate(${east} ${-north}) rotate(${-angle})" text-anchor="middle" dominant-baseline="middle" font-size="11" fill="#8a8f98">${text}</text>`,
    ),
  ].join("");
}

export default function emergency({ parentElement, data: plan }) {
  const $ = (id) => parentElement.querySelector(`[data-id="${id}"]`);
  const map = $("map");
  const base = planSvg(plan);
  let centre = plan.centre;
  let you = offset(centre, plan.start.east, plan.start.north);
  let located = false;
  let active = true;
  let view = { x: 0, y: 0, scale: 1.1 };

  const setView = () => {
    const width = (map.clientWidth || 700) * view.scale;
    const height = (map.clientHeight || 320) * view.scale;
    map.setAttribute(
      "viewBox",
      `${view.x - width / 2} ${view.y - height / 2} ${width} ${height}`,
    );
  };

  const draw = ({ recentre = true, fields = true } = {}) => {
    const best = guide(centre, plan.gates, you);
    const ring = proximity(best.metres);
    const arrived = best.metres < ARRIVED_M;
    $("distance").textContent = `${Math.floor(best.metres).toLocaleString("en")} m`;
    $("hint").textContent = `${ring.state} • ${ring.percent}%`;
    $("ring").style.boxShadow = ring.glow;
    $("ring").style.border = ring.border;
    $("arrow").style.transform = `rotate(${best.bearing}deg)`;
    $("gate").textContent = best.gate.name;
    $("bearing").textContent = `${Math.round(best.bearing) % 360}°`;
    $("instruction").textContent = arrived
      ? "You are at the gate."
      : "Follow the arrow and proceed toward the nearest gate.";
    if (fields) {
      $("lat").value = you.lat.toFixed(6);
      $("lon").value = you.lon.toFixed(6);
    }
    const me = toMetres(centre, you);
    const { east, north, name } = best.gate;
    if (recentre) {
      view = { ...view, x: me.east, y: -me.north };
      setView();
    }
    map.innerHTML = `${base}
      <line x1="${me.east}" y1="${-me.north}" x2="${east}" y2="${-north}" stroke="#3388ff" stroke-width="4" stroke-opacity="0.85" stroke-linecap="round"/>
      <circle cx="${me.east}" cy="${-me.north}" r="7" fill="#3388ff" fill-opacity="0.35" stroke="#3388ff" stroke-width="3"><title>You</title></circle>
      <path transform="translate(${east} ${-north})" d="M0 0C-3-11-12-17-12-28a12 12 0 1 1 24 0C12-17 3-11 0 0Z" fill="#2a81cb" stroke="#1d5f98"><title>${name}</title></path>
      <circle cx="${east}" cy="${-north - 28}" r="4.5" fill="#fff"/>`;
  };

  $("locate").onclick = () => {
    if (!navigator.geolocation) {
      $("note").textContent = "This browser cannot share a location. Type a position instead.";
      return;
    }
    $("note").textContent = "Waiting for your location...";
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        if (!active) return;
        you = { lat: coords.latitude, lon: coords.longitude };
        // The venue is made up, so it is placed around the first position. Later ones move within it.
        if (!located) centre = offset(you, -plan.start.east, -plan.start.north);
        located = true;
        $("note").textContent =
          "The demo venue is placed around your first position. Your location stays in this browser.";
        draw();
      },
      () => {
        if (active) {
          $("note").textContent = "Your location was not shared. Type a position instead.";
        }
      },
      { enableHighAccuracy: true, timeout: 15000 },
    );
  };

  const readFields = () => {
    const [lat, lon] = [$("lat"), $("lon")];
    if (lat.value === "" || lon.value === "" || !lat.validity.valid || !lon.validity.valid) {
      $("note").textContent = "Enter a latitude from -90 to 90 and a longitude from -180 to 180.";
      return;
    }
    $("note").textContent = "";
    you = { lat: Number(lat.value), lon: Number(lon.value) };
    draw({ fields: false });
  };
  $("lat").oninput = readFields;
  $("lon").oninput = readFields;
  parentElement.querySelectorAll("[data-step]").forEach((button) => {
    button.onclick = () => {
      const field = $(button.dataset.step);
      field.value = (Number(field.value) + button.dataset.by * STEP_DEGREES).toFixed(6);
      readFields();
    };
  });

  parentElement.querySelectorAll("[data-zoom]").forEach((button) => {
    button.onclick = () => {
      const scale = view.scale * Number(button.dataset.zoom);
      view.scale = Math.max(0.2, Math.min(3, scale));
      setView();
    };
  });
  let drag = null;
  map.onpointerdown = (e) => {
    drag = { x: e.clientX, y: e.clientY };
    map.setPointerCapture(e.pointerId);
  };
  map.onpointermove = (e) => {
    if (!drag) return;
    view.x -= (e.clientX - drag.x) * view.scale;
    view.y -= (e.clientY - drag.y) * view.scale;
    drag = { x: e.clientX, y: e.clientY };
    setView();
  };
  map.onpointerup = map.onpointercancel = () => (drag = null);

  const resize = new ResizeObserver(setView);
  resize.observe(map);
  draw();
  return () => {
    active = false;
    resize.disconnect();
  };
}
