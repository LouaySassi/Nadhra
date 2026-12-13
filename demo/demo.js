"use strict";

const buttons = [...document.querySelectorAll(".targets button")];
const result = document.querySelector("#result");
const selected = new Set();

function update(last) {
  buttons.forEach((button, i) => {
    const done = selected.has(i);
    button.classList.toggle("done", done);
    button.querySelector("span").textContent = done ? "✓" : i + 1;
    button.setAttribute("aria-label", "Target " + (i + 1) + (done ? ", selected" : ""));
  });
  result.classList.toggle("active", selected.size > 0);
  result.textContent = selected.size === 3 ? "All 3 targets selected" :
    (last === undefined ? "" : "Target " + (last + 1) + " clicked. ") +
    selected.size + " of 3 targets selected";
}

buttons.forEach((button, i) => button.addEventListener("click", () => {
  selected.add(i);
  update(i);
}));

document.querySelector("#reset").addEventListener("click", () => {
  selected.clear();
  update();
  history.replaceState(null, "", location.pathname);
  window.scrollTo(0, 0);
});

update();
