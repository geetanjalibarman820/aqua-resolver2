function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function statusBadge(status) {
  const key = String(status).replace(/\s+/g, "");
  return `<span class="badge badge-${escapeHtml(key)}">${escapeHtml(status)}</span>`;
}

function showMessage(text, isError = false) {
  const el = document.getElementById("formMessage");
  el.textContent = text;
  el.className = `alert ${isError ? "alert-error" : "alert-success"}`;
}

async function loadMyComplaints() {
  const tbody = document.getElementById("myComplaintsBody");
  try {
    const res = await fetch("/api/complaints");
    if (res.status === 401) {
      window.location.href = "/login";
      return;
    }
    const complaints = await res.json();

    if (!complaints.length) {
      tbody.innerHTML = `<tr><td colspan="4" class="empty-cell">No complaints submitted yet.</td></tr>`;
      return;
    }

    tbody.innerHTML = complaints
      .map(
        (item) => `
          <tr>
            <td><strong>${escapeHtml(item.title)}</strong></td>
            <td>${escapeHtml(item.category)}</td>
            <td>${escapeHtml(item.location)}</td>
            <td>${statusBadge(item.status)}</td>
          </tr>
        `
      )
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="4" class="empty-cell">Unable to load complaints.</td></tr>`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  loadMyComplaints();

  document.getElementById("logoutBtn").addEventListener("click", async () => {
    const res = await fetch("/api/logout", { method: "POST" });
    const data = await res.json();
    window.location.href = data.redirect || "/login";
  });

  document.getElementById("complaintForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      title: document.getElementById("title").value.trim(),
      category: document.getElementById("category").value,
      location: document.getElementById("location").value.trim(),
      description: document.getElementById("description").value.trim(),
    };

    try {
      const res = await fetch("/api/complaints", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.error || "Failed to submit complaint.");
      }

      showMessage(data.message);
      e.target.reset();
      await loadMyComplaints();
    } catch (err) {
      showMessage(err.message, true);
    }
  });
});
