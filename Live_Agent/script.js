
const sidebar = document.getElementById("sidebar");
const menuBtn = document.getElementById("menuBtn");
const agentSelect = document.getElementById("agentSelect");
const taskInput = document.getElementById("taskInput");
const sendTask = document.getElementById("sendTask");
const activityList = document.getElementById("activityList");

let activeTasks = 0;
let completedTasks = 12;

// Date
document.getElementById("currentDate").textContent =
    new Date().toLocaleDateString("en-IN", {
        weekday: "long",
        day: "numeric",
        month: "long",
        year: "numeric"
    });

// Mobile menu
menuBtn.addEventListener("click", () => {
    sidebar.classList.toggle("open");
});

// Select agent from agent cards
document.querySelectorAll(".use-agent").forEach(button => {
    button.addEventListener("click", () => {
        agentSelect.value = button.dataset.agent;

        document.getElementById("console").scrollIntoView({
            behavior: "smooth"
        });

        taskInput.focus();
    });
});

// Navigation demo
document.querySelectorAll("[data-nav]").forEach(button => {
    button.addEventListener("click", () => {
        const page = button.dataset.nav;

        if (page === "agents") {
            document.getElementById("agentsSection").scrollIntoView({
                behavior: "smooth"
            });
        } else if (page === "tasks" || page === "activity") {
            document.getElementById("activitySection").scrollIntoView({
                behavior: "smooth"
            });
        }

        sidebar.classList.remove("open");
    });
});

document.querySelectorAll(".nav-link").forEach(link => {
    link.addEventListener("click", event => {
        event.preventDefault();

        document.querySelectorAll(".nav-link").forEach(item => {
            item.classList.remove("active");
        });

        link.classList.add("active");

        const page = link.dataset.page;

        const destinations = {
            overview: "currentDate",
            agents: "agentsSection",
            tasks: "activitySection",
            activity: "activitySection"
        };

        document.getElementById(destinations[page]).scrollIntoView({
            behavior: "smooth"
        });

        sidebar.classList.remove("open");
    });
});

// Task submission
function submitTask() {

    const task = taskInput.value.trim();
    const agent = agentSelect.value;

    if (!task) {
        alert("Please enter a task first.");
        return;
    }

    const emptyState = activityList.querySelector(".empty-state");

    if (emptyState) {
        emptyState.remove();
    }

    const item = document.createElement("div");
    item.className = "activity-item";

    const icon = document.createElement("div");
    icon.className = "activity-icon";
    icon.innerHTML = '<i class="fa-solid fa-robot"></i>';

    const details = document.createElement("div");
    details.className = "activity-details";

    const title = document.createElement("strong");
    title.textContent = agent;

    const description = document.createElement("p");
    description.textContent = task;

    details.appendChild(title);
    details.appendChild(description);

    const time = document.createElement("span");
    time.className = "activity-time";
    time.textContent = "Just now";

    item.appendChild(icon);
    item.appendChild(details);
    item.appendChild(time);

    activityList.prepend(item);

    activeTasks++;
    document.getElementById("activeCount").textContent =
        String(activeTasks).padStart(2, "0");

    taskInput.value = "";

    // DEMO ONLY:
    // Replace this section with a fetch() request
    // to your FastAPI backend.

    sendTask.disabled = true;
    sendTask.textContent = "Demo submitted...";

    setTimeout(() => {
        activeTasks--;
        completedTasks++;

        document.getElementById("activeCount").textContent =
            String(activeTasks).padStart(2, "0");

        document.getElementById("completedCount").textContent =
            String(completedTasks).padStart(2, "0");

        time.textContent = "Demo completed";

        sendTask.disabled = false;
        sendTask.innerHTML =
            'Execute Task <i class="fa-solid fa-arrow-up"></i>';

    }, 2000);
}

sendTask.addEventListener("click", submitTask);

// Enter to submit (Shift + Enter for a new line)
taskInput.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        submitTask();
    }
});
