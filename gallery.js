const player = document.querySelector("#player");
const title = document.querySelector("#film-title");
const watch = document.querySelector("#watch");
const overlay = document.querySelector("#overlay-play");
const status = document.querySelector("#status");
const list = document.querySelector("#films");
let activeFilm = films[0];

function selectFilm(film) {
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
  player.poster = film.poster;
  player.src = film.video;
  status.textContent = "";
  overlay.hidden = false;
  for (const card of list.querySelectorAll(".film-card")) {
    if (card.dataset.film === film.id) card.setAttribute("aria-current", "true");
    else card.removeAttribute("aria-current");
  }
}

async function play() {
  status.textContent = "";
  try {
    await player.play();
    player.focus({ preventScroll: true });
  } catch {
    status.textContent = "The film could not start. ";
    const link = document.createElement("a");
    link.href = activeFilm.video;
    link.textContent = "Open the video file";
    status.append(link);
  }
}

function cardFor(film) {
  const item = document.createElement("li");
  const link = document.createElement("a");
  link.className = "film-card";
  link.dataset.film = film.id;
  link.href = "#screening";
  const image = document.createElement("img");
  image.src = film.poster;
  image.alt = "";
  image.width = 1280;
  image.height = 720;
  image.loading = "lazy";
  const label = document.createElement("span");
  label.className = "card-info";
  const name = document.createElement("span");
  name.className = "card-title";
  name.textContent = film.title;
  const reference = document.createElement("span");
  reference.textContent = film.scripture;
  label.append(name, reference);
  link.append(image, label);
  link.addEventListener("click", () => {
    if (activeFilm.id !== film.id) selectFilm(film);
  });
  item.append(link);
  return item;
}

list.replaceChildren(...films.map(cardFor));
document.querySelector("#count").textContent = films.length + (films.length === 1 ? " film" : " films");
document.querySelector("#copyright-year").textContent = Math.max(...films.map(film => film.year));
selectFilm(activeFilm);
watch.addEventListener("click", play);
overlay.addEventListener("click", play);
player.addEventListener("play", () => { overlay.hidden = true; });
player.addEventListener("ended", () => { overlay.hidden = false; });
