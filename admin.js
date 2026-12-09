function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showAdminMessage(text, isError = false) {
  const el = document.getElementById("adminMessage");
  el.textContent = text;
  el.className = `alert ${isError ? "alert-error" : "alert-success"}`;
}

function updateStats(complaints) {
  document.getElementById("statTotal").textContent = complaints.length;
  document.getElementById("statPending").textContent = complaints.filter((c) => c.status === "Pending").length;
  document.getElementById("statProgress").textContent = complaints.filter((c) => c.status === "In Progress").length;
  document.getElementById("statResolved").textContent = complaints.filter((c) => c.status === "Resolved").length;
}

async function loadAllComplaints() {
  const tbody = document.getElementById("adminComplaintsBody");
  try {
    const res = await fetch("/api/complaints");
    if (res.status === 401) {
      window.location.href = "/login";
      return;
    }
    const complaints = await res.json();
    updateStats(complaints);

    if (!complaints.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-cell">No complaints found.</td></tr>`;
      return;
    }

    tbody.innerHTML = complaints
      .map(
        (c) => `
          <tr>
            <td><strong>${escapeHtml(c.student_name)}</strong></td>
            <td>
              <strong>${escapeHtml(c.title)}</strong>
              <div class="desc-text">${escapeHtml(c.description)}</div>
            </td>
            <td>${escapeHtml(c.category)}</td>
            <td>${escapeHtml(c.location)}</td>
            <td>
              <select id="status-${c.id}">
                <option value="Pending" ${c.status === "Pending" ? "selected" : ""}>Pending</option>
                <option value="In Progress" ${c.status === "In Progress" ? "selected" : ""}>In Progress</option>
                <option value="Resolved" ${c.status === "Resolved" ? "selected" : ""}>Resolved</option>
              </select>
            </td>
            <td>
              <input
                type="text"
                id="worker-${c.id}"
                value="${escapeHtml(c.assigned_worker === "Unassigned" ? "" : c.assigned_worker)}"
                placeholder="Enter worker name"
              />
            </td>
            <td>
              <button type="button" class="btn btn-primary btn-sm" onclick="saveComplaint(${c.id})">
                Save
              </button>
            </td>
          </tr>
        `
      )
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty-cell">Unable to load complaints.</td></tr>`;
  }
}

async function saveComplaint(id) {
  const status = document.getElementById(`status-${id}`).value;
  const assigned_worker = document.getElementById(`worker-${id}`).value.trim() || "Unassigned";

  try {
    const res = await fetch(`/api/complaints/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status, assigned_worker }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || "Update failed.");
    }
    showAdminMessage(data.message);
    await loadAllComplaints();
  } catch (err) {
    showAdminMessage(err.message, true);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  loadAllComplaints();

  document.getElementById("logoutBtn").addEventListener("click", async () => {
    const res = await fetch("/api/logout", { method: "POST" });
    const data = await res.json();
    window.location.href = data.redirect || "/login";
  });
});
