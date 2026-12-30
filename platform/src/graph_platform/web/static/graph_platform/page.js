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

// After a command the address ends with #command, so the browser focuses the field.
const command = document.getElementById("command");
const terminalContent = document.getElementById("terminal");
terminalContent.scrollTop = terminalContent.scrollHeight;

// The up and down arrows go through the commands that were already entered.
const entered = [...document.querySelectorAll("#terminal .command")].map((line) => line.textContent);
let position = entered.length;
command.addEventListener("keydown", (event) => {
    const step = { ArrowUp: -1, ArrowDown: 1 }[event.key];
    if (step) {
        event.preventDefault();
        position = Math.min(Math.max(position + step, 0), entered.length);
        command.value = entered[position] ?? "";
    }
});
