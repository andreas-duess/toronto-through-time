// Road closures and lane restrictions in force now, from the City of Toronto's live feed of road
// restrictions. The City's server turns away requests from other sites' pages, so the site's
// Worker asks it (worker.js, /roads) and hands on what the map draws:
// { at: when the City was asked (ms), roads: [[name, closed (1) or lanes restricted (0), impact,
// whose work, starts (ms), ends (ms), hours, description, [[lon, lat], ...]], ...] }
const EVERY_MS = 300000;

let roads = [];
let timer = 0;

async function refresh(onChange) {
  const answer = await fetch("/roads").then((r) => r.json());
  const now = Date.now();
  // the feed lists work that has not begun; only what is in force is drawn
  roads = answer.roads.filter((r) => r[4] <= now && now <= r[5]);
  onChange();
}

// Keeps the list fresh while `on`; onChange is called when a new one is in.
export function watchRoads(on, onChange) {
  if (!on) { clearInterval(timer); timer = 0; return; }
  if (timer) return;
  const ask = () => { if (!document.hidden) refresh(onChange).catch(() => {}); };
  ask();
  timer = setInterval(ask, EVERY_MS);
}

// the same list until the next one comes in, so that the layer is only worked out again then
export const roadsNow = () => roads;
