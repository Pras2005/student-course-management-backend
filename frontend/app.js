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

// One accent leads the cohort bar; remaining tracks step cleanly through the neutral ramp
const TRACK_SWATCHES = ["#1D4ED8", "#525252", "#8A8A8E", "#B8B8BE", "#D4D4D8"];

const els = {
  banner: document.getElementById("banner"),
  sessionBar: document.getElementById("sessionBar"),
  sessionRole: document.getElementById("sessionRole"),
  sessionEmail: document.getElementById("sessionEmail"),
  logoutBtn: document.getElementById("logoutBtn"),
  authSection: document.getElementById("authSection"),
  loginForm: document.getElementById("loginForm"),
  adminWorkspace: document.getElementById("adminWorkspace"),
  studentWorkspace: document.getElementById("studentWorkspace"),
  metricStudents: document.getElementById("metricStudents"),
  metricStudentsMeta: document.getElementById("metricStudentsMeta"),
  metricCourses: document.getElementById("metricCourses"),
  metricAssigned: document.getElementById("metricAssigned"),
  metricAssignedMeta: document.getElementById("metricAssignedMeta"),
  regCourse: document.getElementById("regCourse"),
  registerStudentForm: document.getElementById("registerStudentForm"),
  createCourseForm: document.getElementById("createCourseForm"),
  cohortBar: document.getElementById("cohortBar"),
  courseRankedList: document.getElementById("courseRankedList"),
  clearCourseFilterBtn: document.getElementById("clearCourseFilterBtn"),
  filterCaption: document.getElementById("filterCaption"),
  studentSearch: document.getElementById("studentSearch"),
  studentsTableBody: document.getElementById("studentsTableBody"),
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

function getCourseSwatch(courseId) {
  const index = state.courses.findIndex((c) => c.course_id === courseId);
  if (index < 0) return "#A3A3A3";
  return TRACK_SWATCHES[index % TRACK_SWATCHES.length];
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
  showBanner(`Signed in as ${res.user.email}`);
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
  els.sessionRole.textContent = state.user.role === "admin" ? "Admin" : "Student";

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
  state.auditLogs = await apiFetch("/api/audit-logs?limit=6");

  renderCourseSelects();
  renderMetrics();
  renderCourseDistribution();
  renderStudentsTable();
  renderAuditTable();
}

function renderMetrics() {
  const totalEnrolled = state.courses.reduce((sum, c) => sum + c.enrolled_students, 0);
  const shownCount = state.students.length;
  const assignedShown = state.students.filter((s) => s.course_id !== null).length;

  els.metricStudents.textContent = String(shownCount);
  els.metricStudentsMeta.textContent = state.selectedCourseId
    ? `Filtered of ${totalEnrolled} total`
    : "Registered in current term";
  els.metricCourses.textContent = String(state.courses.length);
  els.metricAssigned.textContent = String(assignedShown);
  const pct = shownCount ? Math.round((assignedShown / shownCount) * 100) : 0;
  els.metricAssignedMeta.textContent = `${pct}% placement rate`;
}

function renderCourseSelects() {
  const options = state.courses
    .map(
      (c) =>
        `<option value="${c.course_id}">${escapeHtml(c.course_code)} — ${escapeHtml(c.course_name)} (${c.course_duration} ${escapeHtml(c.duration_unit)})</option>`
    )
    .join("");
  els.regCourse.innerHTML = options || '<option value="">No courses available</option>';

  const editSelect = document.getElementById("editCourse");
  editSelect.innerHTML = `<option value="">Unassigned</option>${options}`;
}

function renderCourseDistribution() {
  const total = state.courses.reduce((sum, c) => sum + c.enrolled_students, 0);
  els.clearCourseFilterBtn.classList.toggle("hidden", state.selectedCourseId === null);

  if (total > 0) {
    els.cohortBar.innerHTML = state.courses
      .filter((c) => c.enrolled_students > 0)
      .map((c) => {
        const pct = Math.max(6, (c.enrolled_students / total) * 100);
        const color =
          state.selectedCourseId && state.selectedCourseId !== c.course_id
            ? "#E4E4E7"
            : getCourseSwatch(c.course_id);
        return `<button type="button" class="cohort-segment" data-course-filter="${c.course_id}" style="flex:${pct} 0 0;background:${color};" title="${escapeHtml(c.course_code)}: ${c.enrolled_students} enrolled"></button>`;
      })
      .join("");
  } else {
    els.cohortBar.innerHTML = '<div style="flex:1;background:#E4E4E7;border-radius:3px;"></div>';
  }

  els.courseRankedList.innerHTML = state.courses
    .map((c) => {
      const isActive = state.selectedCourseId === c.course_id;
      const swatch = getCourseSwatch(c.course_id);
      return `<button type="button" class="course-row ${isActive ? "active" : ""}" data-course-filter="${c.course_id}">
        <span class="catalog-tab">
          <span class="catalog-tab-swatch" style="background:${swatch};"></span>
          ${escapeHtml(c.course_code)}
        </span>
        <span class="course-row-name">${escapeHtml(c.course_name)}</span>
        <span class="course-row-duration">${c.course_duration} ${escapeHtml(c.duration_unit)}</span>
        <span class="course-row-count">${c.enrolled_students} ${c.enrolled_students === 1 ? "student" : "students"}</span>
      </button>`;
    })
    .join("");

  if (state.selectedCourseId) {
    const selected = state.courses.find((c) => c.course_id === state.selectedCourseId);
    els.filterCaption.textContent = selected
      ? `Filtered by ${selected.course_code} (${selected.course_name})`
      : "Filtered by course";
  } else {
    els.filterCaption.textContent = "All registered students";
  }
}

function renderStudentsTable() {
  if (!state.students.length) {
    els.studentsTableBody.innerHTML =
      '<tr><td colspan="5" class="text-muted">No students match this filter.</td></tr>';
    return;
  }

  els.studentsTableBody.innerHTML = state.students
    .map((s) => {
      const swatch = s.course ? getCourseSwatch(s.course.course_id) : "#A3A3A3";
      const courseHtml = s.course
        ? `<div class="course-cell">
            <span class="catalog-tab">
              <span class="catalog-tab-swatch" style="background:${swatch};"></span>
              ${escapeHtml(s.course.course_code)}
            </span>
            <span class="course-cell-title">${escapeHtml(s.course.course_name)}</span>
          </div>`
        : '<span class="text-muted">Unassigned</span>';
      const durationHtml = s.course
        ? `${s.course.course_duration} ${escapeHtml(s.course.duration_unit)}`
        : "—";

      return `<tr>
        <td>
          <span class="student-name">${escapeHtml(s.full_name)}</span>
          <span class="student-email">${escapeHtml(s.email)}</span>
        </td>
        <td>${courseHtml}</td>
        <td class="col-num">${durationHtml}</td>
        <td>
          <span class="status-label">
            <span class="status-dot dot-${escapeHtml(s.status)}"></span>
            ${escapeHtml(s.status)}
          </span>
        </td>
        <td class="col-actions">
          <div class="action-group">
            <button type="button" class="btn btn-secondary btn-sm" data-edit-id="${s.student_id}">Edit</button>
            <button type="button" class="btn btn-quiet btn-sm" data-delete-id="${s.student_id}">Remove</button>
          </div>
        </td>
      </tr>`;
    })
    .join("");
}

function formatAuditEvent(action) {
  switch (action) {
    case "REGISTER":
      return { label: "Registered", dot: "dot-active" };
    case "COURSE_REASSIGN":
      return { label: "Course transfer", dot: "dot-graduated" };
    case "DELETE_CASCADE":
      return { label: "Removed", dot: "dot-removed" };
    default:
      return { label: "Updated", dot: "dot-inactive" };
  }
}

function getCourseCodeById(courseId) {
  if (!courseId) return "None";
  const found = state.courses.find((c) => c.course_id === courseId);
  return found ? found.course_code : `#${courseId}`;
}

function renderAuditTable() {
  if (!state.auditLogs.length) {
    els.auditTableBody.innerHTML = '<tr><td colspan="4" class="text-muted">No recorded activity yet.</td></tr>';
    return;
  }
  els.auditTableBody.innerHTML = state.auditLogs
    .map((log) => {
      const ev = formatAuditEvent(log.action);
      const fromCode = getCourseCodeById(log.old_course_id);
      const toCode = getCourseCodeById(log.new_course_id);
      return `<tr>
        <td>
          <span class="status-label">
            <span class="status-dot ${ev.dot}"></span>
            ${ev.label}
          </span>
        </td>
        <td>${escapeHtml(log.student_email)}</td>
        <td><span class="mono-meta">${escapeHtml(fromCode)} -> ${escapeHtml(toCode)}</span></td>
        <td><span class="mono-meta">${escapeHtml(log.performed_by)}</span></td>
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
    <div class="detail-item"><span>Student name</span><strong>${escapeHtml(profile.full_name)}</strong></div>
    <div class="detail-item"><span>Email</span><strong>${escapeHtml(profile.email)}</strong></div>
    <div class="detail-item"><span>Enrollment date</span><strong>${escapeHtml(profile.enrollment_date)}</strong></div>
    <div class="detail-item">
      <span>Standing</span>
      <strong>
        <span class="status-label">
          <span class="status-dot dot-${escapeHtml(profile.status)}"></span>
          ${escapeHtml(profile.status)}
        </span>
      </strong>
    </div>
  `;

  if (profile.course) {
    els.studentCourseDetails.innerHTML = `
      <div class="enrolled-course-head">
        <span class="catalog-tab">
          <span class="catalog-tab-swatch" style="background:#1D4ED8;"></span>
          ${escapeHtml(profile.course.course_code)}
        </span>
        <span class="mono-meta">${profile.course.course_duration} ${escapeHtml(profile.course.duration_unit)}</span>
      </div>
      <h3>${escapeHtml(profile.course.course_name)}</h3>
      <p class="text-secondary">${escapeHtml(profile.course.description || "")}</p>
    `;
  } else {
    els.studentCourseDetails.innerHTML = '<p class="text-muted">No course assigned yet. Contact the registrar to request placement.</p>';
  }

  const claims = decodeJwtPayload(state.token);
  if (claims && els.studentJwtBox) {
    els.studentJwtBox.innerHTML = `
      <span class="token-strip-label">Verified session token</span>
      <div class="keycap-row">
        <span class="keycap">sub ${escapeHtml(claims.sub)}</span>
        <span class="keycap">role ${escapeHtml(claims.role)}</span>
        <span class="keycap">student_id ${escapeHtml(claims.student_id)}</span>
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
    showBanner(`Registered ${created.full_name} in ${created.course?.course_code || "registry"}`);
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
    showBanner(`Added course ${created.course_code}`);
  } catch (err) {
    showBanner(err.message, "error");
  }
});

async function handleCourseToggle(event) {
  const target = event.target.closest("[data-course-filter]");
  if (!target) return;
  const id = Number(target.dataset.courseFilter);
  state.selectedCourseId = state.selectedCourseId === id ? null : id;
  await refreshAdminData();
}

els.cohortBar.addEventListener("click", handleCourseToggle);
els.courseRankedList.addEventListener("click", handleCourseToggle);
els.clearCourseFilterBtn.addEventListener("click", async () => {
  state.selectedCourseId = null;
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
    els.deleteTargetSummary.textContent = `${student.full_name} is linked to ${courseLabel}. Choose a removal policy.`;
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
    showBanner(`Saved changes for ${updated.full_name}`);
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
