const state = {
  token: localStorage.getItem("sciqus_token") || null,
  user: null,
  courses: [],
  students: [],
  auditLogs: [],
  selectedCourseId: null,
  searchQuery: "",
  pendingDeleteStudent: null,
};

const els = {
  banner: document.getElementById("banner"),
  sessionBar: document.getElementById("sessionBar"),
  sessionRoleBadge: document.getElementById("sessionRoleBadge"),
  sessionEmail: document.getElementById("sessionEmail"),
  logoutBtn: document.getElementById("logoutBtn"),
  authSection: document.getElementById("authSection"),
  loginForm: document.getElementById("loginForm"),
  adminWorkspace: document.getElementById("adminWorkspace"),
  studentWorkspace: document.getElementById("studentWorkspace"),
  metricStudents: document.getElementById("metricStudents"),
  metricCourses: document.getElementById("metricCourses"),
  metricAssigned: document.getElementById("metricAssigned"),
  regCourse: document.getElementById("regCourse"),
  registerStudentForm: document.getElementById("registerStudentForm"),
  createCourseForm: document.getElementById("createCourseForm"),
  courseFilterBar: document.getElementById("courseFilterBar"),
  filterCaption: document.getElementById("filterCaption"),
  studentSearch: document.getElementById("studentSearch"),
  studentsTableBody: document.getElementById("studentsTableBody"),
  courseCatalogGrid: document.getElementById("courseCatalogGrid"),
  auditTableBody: document.getElementById("auditTableBody"),
  studentProfileDetails: document.getElementById("studentProfileDetails"),
  studentCourseDetails: document.getElementById("studentCourseDetails"),
  studentJwtBox: document.getElementById("studentJwtBox"),
  editDialog: document.getElementById("editStudentDialog"),
  editForm: document.getElementById("editStudentForm"),
  deleteDialog: document.getElementById("deleteStudentDialog"),
  deleteTargetSummary: document.getElementById("deleteTargetSummary"),
  deleteInlineError: document.getElementById("deleteInlineError"),
};

function showBanner(message, type = "success") {
  els.banner.textContent = message;
  els.banner.className = `banner ${type}`;
  els.banner.classList.remove("hidden");
  clearTimeout(showBanner._timer);
  showBanner._timer = setTimeout(() => {
    els.banner.classList.add("hidden");
  }, 5000);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function apiFetch(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.token) {
    headers.Authorization = `Bearer ${state.token}`;
  }
  const response = await fetch(path, { ...options, headers });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;

  if (!response.ok) {
    const detail = data?.detail || `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return data;
}

async function signIn(email, password) {
  const res = await apiFetch("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  state.token = res.access_token;
  state.user = res.user;
  localStorage.setItem("sciqus_token", res.access_token);
  await renderSession();
  showBanner(`Signed in as ${res.user.email} (${res.user.role}).`);
}

function signOut() {
  state.token = null;
  state.user = null;
  state.selectedCourseId = null;
  localStorage.removeItem("sciqus_token");
  els.sessionBar.classList.add("hidden");
  els.adminWorkspace.classList.add("hidden");
  els.studentWorkspace.classList.add("hidden");
  els.authSection.classList.remove("hidden");
}

async function renderSession() {
  if (!state.token) {
    signOut();
    return;
  }

  try {
    state.user = await apiFetch("/api/auth/me");
  } catch {
    signOut();
    return;
  }

  els.authSection.classList.add("hidden");
  els.sessionBar.classList.remove("hidden");
  els.sessionEmail.textContent = state.user.email;
  els.sessionRoleBadge.textContent = state.user.role === "admin" ? "Admin" : "Student";
  els.sessionRoleBadge.className = `role-badge ${state.user.role === "student" ? "role-student" : ""}`;

  if (state.user.role === "admin") {
    els.studentWorkspace.classList.add("hidden");
    els.adminWorkspace.classList.remove("hidden");
    await refreshAdminData();
  } else {
    els.adminWorkspace.classList.add("hidden");
    els.studentWorkspace.classList.remove("hidden");
    await refreshStudentProfile();
  }
}

async function refreshAdminData() {
  const courses = await apiFetch("/api/courses");
  state.courses = courses;

  const params = new URLSearchParams();
  if (state.selectedCourseId) params.set("course_id", String(state.selectedCourseId));
  if (state.searchQuery.trim()) params.set("search", state.searchQuery.trim());
  const qs = params.toString() ? `?${params.toString()}` : "";
  const students = await apiFetch(`/api/students${qs}`);
  state.students = students;
  state.auditLogs = await apiFetch("/api/audit-logs?limit=8");

  renderCourseSelects();
  renderMetrics();
  renderFilterStrip();
  renderStudentsTable();
  renderCourseCatalog();
  renderAuditTable();
}

function renderMetrics() {
  els.metricCourses.textContent = String(state.courses.length);
  els.metricStudents.textContent = String(state.students.length);
  const assigned = state.students.filter((s) => s.course_id !== null).length;
  els.metricAssigned.textContent = String(assigned);
}

function renderCourseSelects() {
  const options = state.courses
    .map(
      (c) =>
        `<option value="${c.course_id}">${escapeHtml(c.course_code)} - ${escapeHtml(c.course_name)} (${c.course_duration} ${escapeHtml(c.duration_unit)})</option>`
    )
    .join("");
  els.regCourse.innerHTML = options || '<option value="">No courses available</option>';

  const editSelect = document.getElementById("editCourse");
  editSelect.innerHTML = `<option value="">Unassigned (no course)</option>${options}`;
}

function renderFilterStrip() {
  const allActive = state.selectedCourseId === null ? "active" : "";
  const pills = [
    `<button type="button" class="filter-pill ${allActive}" data-course-filter="">All courses</button>`,
    ...state.courses.map((c) => {
      const isActive = state.selectedCourseId === c.course_id ? "active" : "";
      return `<button type="button" class="filter-pill ${isActive}" data-course-filter="${c.course_id}">
        <span class="pill-code">${escapeHtml(c.course_code)}</span>${escapeHtml(c.course_name)} (${c.enrolled_students})
      </button>`;
    }),
  ];
  els.courseFilterBar.innerHTML = pills.join("");

  if (state.selectedCourseId) {
    const selected = state.courses.find((c) => c.course_id === state.selectedCourseId);
    els.filterCaption.textContent = selected
      ? `Showing students enrolled in ${selected.course_code} (${selected.course_name})`
      : "Filtered by course";
  } else {
    els.filterCaption.textContent = "Showing all registered students with linked course details";
  }
}

function renderStudentsTable() {
  if (!state.students.length) {
    els.studentsTableBody.innerHTML =
      '<tr><td colspan="5" class="muted">No students match the current filter. Register a student on the left to populate the ledger.</td></tr>';
    return;
  }

  els.studentsTableBody.innerHTML = state.students
    .map((s) => {
      const courseHtml = s.course
        ? `<span class="course-code-tag">${escapeHtml(s.course.course_code)}</span>${escapeHtml(s.course.course_name)}`
        : '<span class="muted">Unassigned</span>';
      const durationHtml = s.course
        ? `${s.course.course_duration} ${escapeHtml(s.course.duration_unit)}`
        : "—";

      return `<tr>
        <td>
          <span class="student-name">${escapeHtml(s.full_name)}</span>
          <span class="student-email">${escapeHtml(s.email)}</span>
        </td>
        <td>${courseHtml}</td>
        <td>${durationHtml}</td>
        <td><span class="status-pill status-${escapeHtml(s.status)}">${escapeHtml(s.status)}</span></td>
        <td class="col-actions">
          <div class="action-group">
            <button type="button" class="btn btn-outline btn-sm" data-edit-id="${s.student_id}">Edit</button>
            <button type="button" class="btn btn-quiet btn-sm" data-delete-id="${s.student_id}">Delete</button>
          </div>
        </td>
      </tr>`;
    })
    .join("");
}

function renderCourseCatalog() {
  els.courseCatalogGrid.innerHTML = state.courses
    .map(
      (c) => `<button type="button" class="course-item" data-catalog-course="${c.course_id}">
        <div class="course-item-top">
          <span class="course-code-tag">${escapeHtml(c.course_code)}</span>
          <span class="course-count">${c.enrolled_students} enrolled</span>
        </div>
        <h3>${escapeHtml(c.course_name)}</h3>
        <p class="muted">${c.course_duration} ${escapeHtml(c.duration_unit)} — ${escapeHtml(c.description || "Core curriculum track")}</p>
      </button>`
    )
    .join("");
}

function renderAuditTable() {
  if (!state.auditLogs.length) {
    els.auditTableBody.innerHTML = '<tr><td colspan="5" class="muted">No audit events recorded yet.</td></tr>';
    return;
  }
  els.auditTableBody.innerHTML = state.auditLogs
    .map((log) => {
      const fromCourse = log.old_course_id ? `#${log.old_course_id}` : "none";
      const toCourse = log.new_course_id ? `#${log.new_course_id}` : "none";
      return `<tr>
        <td><span class="audit-badge audit-${escapeHtml(log.action)}">${escapeHtml(log.action)}</span></td>
        <td>${escapeHtml(log.student_email)}</td>
        <td><span class="course-code-tag">${fromCourse} -&gt; ${toCourse}</span></td>
        <td>${escapeHtml(log.performed_by)}</td>
        <td class="muted">${escapeHtml(log.details)}</td>
      </tr>`;
    })
    .join("");
}

function decodeJwtPayload(token) {
  try {
    const part = token.split(".")[1].replaceAll("-", "+").replaceAll("_", "/");
    return JSON.parse(atob(part));
  } catch {
    return null;
  }
}

async function refreshStudentProfile() {
  const profile = await apiFetch("/api/students/me");
  els.studentProfileDetails.innerHTML = `
    <div class="detail-item"><span>Full name</span><strong>${escapeHtml(profile.full_name)}</strong></div>
    <div class="detail-item"><span>Email</span><strong>${escapeHtml(profile.email)}</strong></div>
    <div class="detail-item"><span>Enrollment date</span><strong>${escapeHtml(profile.enrollment_date)}</strong></div>
    <div class="detail-item"><span>Status</span><strong><span class="status-pill status-${escapeHtml(profile.status)}">${escapeHtml(profile.status)}</span></strong></div>
  `;

  if (profile.course) {
    els.studentCourseDetails.innerHTML = `
      <span class="course-code-tag">${escapeHtml(profile.course.course_code)}</span>
      <h3>${escapeHtml(profile.course.course_name)}</h3>
      <p class="muted">Duration: ${profile.course.course_duration} ${escapeHtml(profile.course.duration_unit)}</p>
      <p class="muted" style="margin-top:6px;">${escapeHtml(profile.course.description || "")}</p>
    `;
  } else {
    els.studentCourseDetails.innerHTML = `<p class="muted">You are not currently assigned to a course. Contact the registrar to request placement.</p>`;
  }

  const claims = decodeJwtPayload(state.token);
  if (claims && els.studentJwtBox) {
    els.studentJwtBox.innerHTML = `
      <strong>Stateless JWT RBAC Claims</strong>
      <div style="margin-top:6px;">
        <code>sub: "${escapeHtml(claims.sub)}"</code>
        <code>role: "${escapeHtml(claims.role)}"</code>
        <code>student_id: ${escapeHtml(claims.student_id)}</code>
      </div>
    `;
  }
}

// --- Event Wiring ------------------------------------------------------------

els.loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = document.getElementById("loginEmail").value.trim();
  const password = document.getElementById("loginPassword").value;
  try {
    await signIn(email, password);
  } catch (err) {
    showBanner(err.message, "error");
  }
});

document.querySelectorAll(".quick-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    document.getElementById("loginEmail").value = btn.dataset.email;
    document.getElementById("loginPassword").value = btn.dataset.pass;
    try {
      await signIn(btn.dataset.email, btn.dataset.pass);
    } catch (err) {
      showBanner(err.message, "error");
    }
  });
});

els.logoutBtn.addEventListener("click", signOut);

els.registerStudentForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    first_name: document.getElementById("regFirstName").value.trim(),
    last_name: document.getElementById("regLastName").value.trim(),
    email: document.getElementById("regEmail").value.trim(),
    phone: document.getElementById("regPhone").value.trim(),
    status: document.getElementById("regStatus").value,
    course_id: Number(els.regCourse.value),
  };
  const portalPassword = document.getElementById("regPortalPass").value;
  if (portalPassword) payload.portal_password = portalPassword;

  try {
    const created = await apiFetch("/api/students", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    els.registerStudentForm.reset();
    await refreshAdminData();
    showBanner(`Registered ${created.full_name} in ${created.course?.course_code || "registry"}.`);
  } catch (err) {
    showBanner(err.message, "error");
  }
});

els.createCourseForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    course_name: document.getElementById("courseName").value.trim(),
    course_code: document.getElementById("courseCode").value.trim(),
    course_duration: Number(document.getElementById("courseDuration").value),
    duration_unit: document.getElementById("courseUnit").value,
    description: document.getElementById("courseDesc").value.trim(),
  };

  try {
    const created = await apiFetch("/api/courses", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    els.createCourseForm.reset();
    await refreshAdminData();
    showBanner(`Added course ${created.course_code} (${created.course_name}).`);
  } catch (err) {
    showBanner(err.message, "error");
  }
});

els.courseFilterBar.addEventListener("click", async (event) => {
  const pill = event.target.closest("[data-course-filter]");
  if (!pill) return;
  state.selectedCourseId = pill.dataset.courseFilter ? Number(pill.dataset.courseFilter) : null;
  await refreshAdminData();
});

els.courseCatalogGrid.addEventListener("click", async (event) => {
  const card = event.target.closest("[data-catalog-course]");
  if (!card) return;
  state.selectedCourseId = Number(card.dataset.catalogCourse);
  await refreshAdminData();
});

els.studentSearch.addEventListener("input", () => {
  state.searchQuery = els.studentSearch.value;
  clearTimeout(els.studentSearch._debounce);
  els.studentSearch._debounce = setTimeout(refreshAdminData, 200);
});

els.studentsTableBody.addEventListener("click", (event) => {
  const editBtn = event.target.closest("[data-edit-id]");
  if (editBtn) {
    const student = state.students.find((s) => s.student_id === Number(editBtn.dataset.editId));
    if (!student) return;
    document.getElementById("editStudentId").value = student.student_id;
    document.getElementById("editFirstName").value = student.first_name;
    document.getElementById("editLastName").value = student.last_name;
    document.getElementById("editEmail").value = student.email;
    document.getElementById("editPhone").value = student.phone || "";
    document.getElementById("editStatus").value = student.status;
    document.getElementById("editCourse").value = student.course_id ? String(student.course_id) : "";
    els.editDialog.showModal();
    return;
  }

  const deleteBtn = event.target.closest("[data-delete-id]");
  if (deleteBtn) {
    const student = state.students.find((s) => s.student_id === Number(deleteBtn.dataset.deleteId));
    if (!student) return;
    state.pendingDeleteStudent = student;
    els.deleteInlineError.classList.add("hidden");
    const courseLabel = student.course
      ? `${student.course.course_code} (${student.course.course_name})`
      : "no active course";
    els.deleteTargetSummary.textContent = `${student.full_name} (${student.email}) is currently linked to ${courseLabel}. Choose how to handle this relationship:`;
    els.deleteDialog.showModal();
  }
});

els.editForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const studentId = Number(document.getElementById("editStudentId").value);
  const courseVal = document.getElementById("editCourse").value;
  const payload = {
    first_name: document.getElementById("editFirstName").value.trim(),
    last_name: document.getElementById("editLastName").value.trim(),
    email: document.getElementById("editEmail").value.trim(),
    phone: document.getElementById("editPhone").value.trim(),
    status: document.getElementById("editStatus").value,
    course_id: courseVal ? Number(courseVal) : null,
    unassign_course: !courseVal,
  };

  try {
    const updated = await apiFetch(`/api/students/${studentId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    els.editDialog.close();
    await refreshAdminData();
    showBanner(`Saved changes for ${updated.full_name}.`);
  } catch (err) {
    showBanner(err.message, "error");
  }
});

async function executeDelete(mode) {
  if (!state.pendingDeleteStudent) return;
  const target = state.pendingDeleteStudent;
  els.deleteInlineError.classList.add("hidden");
  try {
    const result = await apiFetch(`/api/students/${target.student_id}?mode=${mode}`, {
      method: "DELETE",
    });
    els.deleteDialog.close();
    await refreshAdminData();
    showBanner(result.message);
  } catch (err) {
    els.deleteInlineError.textContent = err.message;
    els.deleteInlineError.classList.remove("hidden");
  }
}

document.getElementById("confirmRestrictDelete").addEventListener("click", () => executeDelete("restrict"));
document.getElementById("confirmCascadeDelete").addEventListener("click", () => executeDelete("cascade"));

document.querySelectorAll("[data-close]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.getElementById(btn.dataset.close).close();
  });
});

renderSession();
