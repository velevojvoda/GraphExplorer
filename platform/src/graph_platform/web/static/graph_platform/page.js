// Shows only the parameters of the chosen data source.
// A disabled fieldset is not sent with the form.
const dataSource = document.getElementById("data-source");

function showParameters() {
    for (const fieldset of document.querySelectorAll("fieldset[data-source]")) {
        const chosen = fieldset.dataset.source === dataSource.value;
        fieldset.hidden = !chosen;
        fieldset.disabled = !chosen;
    }
}

dataSource.addEventListener("change", showParameters);
showParameters();

const visualizer = document.getElementById("visualizer");
visualizer.addEventListener("change", () => visualizer.form.submit());

const terminal = document.getElementById("terminal-panel");
terminal.open = sessionStorage.getItem("terminal") !== "closed";
terminal.addEventListener("toggle", () => {
    sessionStorage.setItem("terminal", terminal.open ? "open" : "closed");
});