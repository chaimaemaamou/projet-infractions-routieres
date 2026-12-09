
const API_BASE = "/api/v1";
let chartInstance = null;

// Traduction lisible des types d'infractions
const LABELS = {
    line_crossing: "Franchissement ligne",
    wrong_way: "Contresens",
    red_light: "Feu rouge"
};

// Initialisation du graphique Chart.js
function initChart() {
    const ctx = document.getElementById("infractionsChart").getContext("2d");
    chartInstance = new Chart(ctx, {
        type: "doughnut",
        data: {
            labels: ["Ligne interdite", "Contresens", "Feu rouge"],
            datasets: [{
                data: [0, 0, 0],
                backgroundColor: ["#f59e0b", "#a855f7", "#ef4444"],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: "right", labels: { color: "#f8fafc" } }
            }
        }
    });
}

// 1. Charger les KPIs et mettre à jour le graphique
async function loadStats() {
    try {
        const res = await fetch(`${API_BASE}/stats`);
        const data = await res.json();

        document.getElementById("kpi-total").textContent = data.total_infractions;
        document.getElementById("kpi-line").textContent = data.by_type.line_crossing || 0;
        document.getElementById("kpi-wrong").textContent = data.by_type.wrong_way || 0;
        document.getElementById("kpi-red").textContent = data.by_type.red_light || 0;

        if (chartInstance) {
            chartInstance.data.datasets[0].data = [
                data.by_type.line_crossing || 0,
                data.by_type.wrong_way || 0,
                data.by_type.red_light || 0
            ];
            chartInstance.update("none");
        }
    } catch (err) {
        console.error("Erreur stats :", err);
    }
}

// 2. Charger la liste filtrée des événements
async function loadEvents() {
    const typeVal = document.getElementById("filter-type").value;
    const camVal = document.getElementById("filter-camera").value;
    const dateVal = document.getElementById("filter-date").value;

    const params = new URLSearchParams();
    if (typeVal) params.append("infraction_type", typeVal);
    if (camVal) params.append("camera_id", camVal);
    if (dateVal) params.append("date", dateVal);

    try {
        const res = await fetch(`${API_BASE}/events?${params.toString()}`);
        const events = await res.json();

        const tbody = document.getElementById("events-tbody");
        document.getElementById("events-count").textContent = `${events.length} événement(s) affiché(s)`;

        if (events.length === 0) {
            tbody.innerHTML = `<tr><td colspan="8" class="empty-state">Aucune infraction ne correspond aux critères.</td></tr>`;
            return;
        }

        tbody.innerHTML = events.map(ev => {
            const formattedDate = new Date(ev.timestamp).toLocaleString("fr-FR", { timeZone: "UTC" });
            const conf = ev.confidence !== null ? `${Math.round(ev.confidence * 100)}%` : "N/A";
            const hasEvidence = ev.evidence_url ? "Oui" : "Non";

            return `
                <tr onclick="openDetailModal('${ev.event_id}')">
                    <td><strong>${ev.event_id}</strong></td>
                    <td>${formattedDate}</td>
                    <td><span class="badge badge-${ev.infraction_type}">${LABELS[ev.infraction_type] || ev.infraction_type}</span></td>
                    <td>${ev.camera_id}</td>
                    <td>#${ev.track_id}</td>
                    <td>${conf}</td>
                    <td>${hasEvidence}</td>
                    <td><button class="btn-view">Détails</button></td>
                </tr>
            `;
        }).join("");
    } catch (err) {
        console.error("Erreur événements :", err);
    }
}

// 3. Ouvrir la modale de détails et charger la preuve image
async function openDetailModal(eventId) {
    try {
        const res = await fetch(`${API_BASE}/events/${eventId}`);
        const ev = await res.json();

        document.getElementById("modal-title").textContent = `Infraction ${ev.event_id}`;
        const evidenceHtml = ev.evidence_url
            ? `<div class="evidence-box"><p class="muted-text">Preuve visuelle capturée :</p><img src="${ev.evidence_url}" alt="Preuve ${ev.event_id}"></div>`
            : `<div class="evidence-box"><p class="muted-text">Aucune image de preuve transmise pour cet événement.</p></div>`;

        document.getElementById("modal-body").innerHTML = `
            <div class="detail-row"><span>Catégorie :</span><strong>${LABELS[ev.infraction_type] || ev.infraction_type}</strong></div>
            <div class="detail-row"><span>Caméra :</span><strong>${ev.camera_id}</strong></div>
            <div class="detail-row"><span>Identifiant suivi (Track ID) :</span><strong>#${ev.track_id}</strong></div>
            <div class="detail-row"><span>Horodatage Edge (UTC) :</span><strong>${ev.timestamp}</strong></div>
            <div class="detail-row"><span>Réception Backend (UTC) :</span><strong>${ev.received_at}</strong></div>
            <div class="detail-row"><span>Score de confiance :</span><strong>${ev.confidence !== null ? (ev.confidence * 100).toFixed(1) + '%' : 'N/A'}</strong></div>
            ${evidenceHtml}
        `;
        document.getElementById("detail-modal").classList.remove("hidden");
    } catch (err) {
        console.error("Erreur détails :", err);
    }
}

// Gestion de la fermeture de la modale
document.getElementById("close-modal").addEventListener("click", () => {
    document.getElementById("detail-modal").classList.add("hidden");
});
window.addEventListener("click", (e) => {
    const modal = document.getElementById("detail-modal");
    if (e.target === modal) modal.classList.add("hidden");
});

// Écouteurs sur les filtres
["filter-type", "filter-camera", "filter-date"].forEach(id => {
    document.getElementById(id).addEventListener("change", loadEvents);
});

document.getElementById("btn-reset-filters").addEventListener("click", () => {
    document.getElementById("filter-type").value = "";
    document.getElementById("filter-camera").value = "";
    document.getElementById("filter-date").value = "";
    loadEvents();
});

// Lancement initial et rafraîchissement automatique toutes les 2 secondes
initChart();
loadStats();
loadEvents();
setInterval(() => {
    loadStats();
    loadEvents();
}, 2000);