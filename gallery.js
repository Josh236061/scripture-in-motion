const player = document.querySelector("#player");
const title = document.querySelector("#film-title");
const screening = document.querySelector("#screening");
const watch = document.querySelector("#watch");
const overlay = document.querySelector("#overlay-play");
const status = document.querySelector("#status");
const list = document.querySelector("#films");
const sceneDescription = document.querySelector("#scene-description");
const sceneLink = sceneDescription.querySelector("a");
let activeFilm;

function filmAtLocation() {
  const id = new URL(window.location.href).searchParams.get("film");
  return films.find(film => film.id === id) || films[0];
}

function filmUrl(film) {
  const url = new URL(window.location.href);
  url.searchParams.set("film", film.id);
  url.hash = "screening";
  return url.href;
}

function selectFilm(film) {
  if (activeFilm === film) return;
  activeFilm = film;
  for (const field of ["scripture", "description", "runtime", "format", "score"]) {
    document.getElementById(field).textContent = film[field];
  }
  title.replaceChildren();
  for (const line of film.titleLines || [film.title]) {
    if (title.childNodes.length) title.append(document.createElement("br"), " ");
    title.append(line);
  }
  player.setAttribute("aria-label", film.title + " film");
  overlay.setAttribute("aria-label", "Play " + film.title);
  player.classList.toggle("portrait", Boolean(film.portrait));
  player.width = film.portrait ? 1080 : 1280;
  player.height = film.portrait ? 1920 : 720;
  document.querySelector("#film-signature").textContent = film.creator || "Dr. Josh ‘JT’ Thomas";
  player.poster = film.poster;
  player.src = film.video;
  sceneDescription.hidden = !film.reading;
  sceneLink.textContent = film.reading ? "Read the scene-by-scene description for " + film.title : "";
  if (film.reading) {
    sceneLink.href = film.reading;
    player.setAttribute("aria-describedby", sceneDescription.id);
  } else {
    sceneLink.removeAttribute("href");
    player.removeAttribute("aria-describedby");
  }
  status.textContent = "";
  overlay.hidden = false;
  for (const card of list.querySelectorAll(".film-card")) {
    if (card.dataset.film === film.id) card.setAttribute("aria-current", "true");
    else card.removeAttribute("aria-current");
  }
}

async function play() {
  const film = activeFilm;
  status.textContent = "";
  try {
    await player.play();
    if (activeFilm === film) player.focus({ preventScroll: true });
  } catch {
    if (activeFilm !== film) return;
    status.textContent = "The film could not start. ";
    const link = document.createElement("a");
    link.href = film.video;
    link.textContent = "Open the video file";
    status.append(link);
  }
}

function cardFor(film) {
  const item = document.createElement("li");
  const link = document.createElement("a");
  link.className = "film-card";
  link.dataset.film = film.id;
  link.href = filmUrl(film);
  const image = document.createElement("img");
  image.src = film.poster;
  if (film.portrait) image.classList.add("portrait-card");
  image.alt = "";
  image.width = 1280;
  image.height = 720;
  image.loading = "lazy";
  const label = document.createElement("span");
  label.className = "card-info";
  const name = document.createElement("span");
  name.className = "card-title";
  name.textContent = film.title;
  const details = document.createElement("span");
  details.className = "card-details";
  const reference = document.createElement("span");
  reference.textContent = film.scripture;
  const runtime = document.createElement("span");
  runtime.textContent = film.runtime;
  details.append(reference, runtime);
  label.append(name, details);
  link.append(image, label);
  link.addEventListener("click", event => {
    if (event.button || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    const url = filmUrl(film);
    if (window.location.href !== url) window.history.pushState(null, "", url);
    selectFilm(film);
    screening.scrollIntoView();
    title.focus({ preventScroll: true });
  });
  item.append(link);
  return item;
}

list.replaceChildren(...films.map(cardFor));
document.querySelector("#count").textContent = films.length + (films.length === 1 ? " film" : " films");
document.querySelector("#copyright-year").textContent = Math.max(...films.map(film => film.year));
selectFilm(filmAtLocation());
window.addEventListener("popstate", () => selectFilm(filmAtLocation()));
watch.addEventListener("click", play);
overlay.addEventListener("click", play);
player.addEventListener("play", () => { overlay.hidden = true; });
player.addEventListener("ended", () => { overlay.hidden = false; });
