
"use strict";

/* =========================================
   API ENDPOINTS
========================================= */

const API = {
    manifest: "/api/manifest",
    preview: "/api/preview",
    submit: "/api/submit",
    staging: "/api/staging",
    generate: "/api/generate",
    content: "/api/content"
};


/* =========================================
   APPLICATION STATE
========================================= */

const state = {
    manifest: null,

    bucket: "daily",
    dailyLevelId: null,

    selectedLessonId: null,
    selectedFile: null,
    previewData: null,

    stagingData: [],

    busy: false,
    stagingRequestId: 0
};


const $ = id => document.getElementById(id);


/* =========================================
   MESSAGE
========================================= */

function showMessage(message, type = "info") {
    const element = $("statusMessage");

    if (!element) {
        console.log(message);
        return;
    }

    element.textContent = message;
    element.className = `status-message ${type}`;
    element.hidden = false;
}

function clearMessage() {
    const element = $("statusMessage");

    if (!element) return;

    element.hidden = true;
    element.textContent = "";
}


/* =========================================
   PROGRESS UI
========================================= */

function initializeProgressUI() {
    const uploadArea = document.querySelector(".upload-area");

    if (!uploadArea || $("uploadProgress")) return;

    const wrapper = document.createElement("div");

    wrapper.id = "uploadProgress";
    wrapper.className = "upload-progress";
    wrapper.hidden = true;

    wrapper.innerHTML = `
        <div class="progress-track">
            <div class="progress-fill"></div>
        </div>

        <div class="progress-details">
            <span class="progress-label">Processing...</span>
            <span class="progress-state">Please wait</span>
        </div>
    `;

    uploadArea.appendChild(wrapper);
}

function setProgress(active, message = "Processing...") {
    const wrapper = $("uploadProgress");

    if (!wrapper) return;

    wrapper.hidden = !active;

    const label = wrapper.querySelector(".progress-label");
    const fill = wrapper.querySelector(".progress-fill");

    if (label) {
        label.textContent = message;
    }

    if (fill) {
        fill.classList.toggle("indeterminate", active);
    }
}


/* =========================================
   BUSY STATE
========================================= */

function setBusy(value) {
    state.busy = value;

    const controls = [
        "previewButton",
        "submitButton",
        "generateButton",
        "refreshStagingButton"
    ];

    controls.forEach(id => {
        const element = $(id);

        if (element) {
            element.disabled = value;
        }
    });

    updateSubmitButton();
    updateGenerateButton();
}

function updateSubmitButton() {
    const button = $("submitButton");

    if (!button) return;

    button.disabled = (
        state.busy ||
        !state.selectedFile ||
        !state.previewData
    );
}

function updateGenerateButton() {
    const button = $("generateButton");

    if (!button) return;

    button.disabled = (
        state.busy ||
        state.stagingData.length === 0
    );
}


/* =========================================
   API REQUEST
========================================= */

async function apiRequest(url, options = {}) {
    const response = await fetch(url, options);

    let result;

    try {
        result = await response.json();
    } catch {
        throw new Error(
            "Server থেকে সঠিক JSON Response পাওয়া যায়নি।"
        );
    }

    if (!response.ok || result.success === false) {
        throw new Error(
            result.error || "API Request ব্যর্থ হয়েছে।"
        );
    }

    return result.result ?? result;
}


/* =========================================
   MANIFEST
========================================= */

function getManifestBucketKey(bucket) {
    const mapping = {
        daily: "daily",
        level_1: "level 1",
        level_2: "level 2",
        level_3: "level 3"
    };

    return mapping[bucket] || bucket;
}

function getCurrentLevelId() {
    if (state.bucket === "daily") {
        return state.dailyLevelId;
    }

    const key = getManifestBucketKey(state.bucket);

    return (
        state.manifest?.buckets?.[key]?.level_id ?? null
    );
}

function getLessons() {
    if (!state.manifest) return [];

    return state.manifest.lessons_item.filter(lesson => {
        const bucket = String(
            lesson.bucket || ""
        ).toLowerCase();

        return (
            bucket === state.bucket ||
            bucket === state.bucket.replace("_", " ")
        );
    });
}

function getLesson(lessonId) {
    return state.manifest?.lessons_item.find(
        lesson => Number(lesson.id) === Number(lessonId)
    ) || null;
}

async function loadManifest() {
    const result = await apiRequest(API.manifest);

    state.manifest = result.manifest;

    if (!state.manifest) {
        throw new Error("Manifest পাওয়া যায়নি।");
    }

    return state.manifest;
}


/* =========================================
   BUCKET NAVIGATION
========================================= */

function renderBuckets() {
    const container = $("bucketNavigation");

    if (!container) return;

    container.innerHTML = "";

    const buckets = [
        { id: "daily", label: "Daily" },
        { id: "level_1", label: "Level 1" },
        { id: "level_2", label: "Level 2" },
        { id: "level_3", label: "Level 3" }
    ];

    buckets.forEach(bucket => {
        const button = document.createElement("button");

        button.type = "button";
        button.textContent = bucket.label;

        button.className = (
            state.bucket === bucket.id
                ? "bucket-button active"
                : "bucket-button"
        );

        button.addEventListener("click", async () => {
            if (state.busy) return;

            state.bucket = bucket.id;
            state.selectedLessonId = null;
            state.dailyLevelId = null;

            clearPreview();
            clearGeneratedFiles();

            renderBuckets();
            renderDailyLevels();
            renderLessons();
            clearContentTable();

            await refreshStaging();
        });

        container.appendChild(button);
    });
}


/* =========================================
   DAILY LEVELS
========================================= */

function getNextDailyLevelId() {
    const levels = (
        state.manifest?.buckets?.daily?.levels || []
    );

    const maximum = Math.max(
        100,
        ...levels.map(level => Number(level.level_id) || 0)
    );

    return maximum + 1;
}

function renderDailyLevels() {
    const container = $("dailyLevels");

    if (!container) return;

    container.innerHTML = "";

    if (state.bucket !== "daily") {
        container.hidden = true;
        return;
    }

    container.hidden = false;

    const levels = (
        state.manifest?.buckets?.daily?.levels || []
    );

    const displayedIds = new Set();

    levels.forEach(level => {
        const levelId = Number(level.level_id);

        displayedIds.add(levelId);

        const button = document.createElement("button");

        button.type = "button";
        button.textContent = String(levelId);

        button.className = (
            state.dailyLevelId === levelId
                ? "level-button active"
                : "level-button"
        );

        button.addEventListener("click", async () => {
            if (state.busy) return;

            state.dailyLevelId = levelId;

            renderDailyLevels();
            clearContentTable();

            await refreshStaging();
        });

        container.appendChild(button);
    });

    // Newly selected level not yet saved in Manifest.
    if (
        state.dailyLevelId !== null &&
        !displayedIds.has(Number(state.dailyLevelId))
    ) {
        const button = document.createElement("button");

        button.type = "button";
        button.textContent = String(state.dailyLevelId);
        button.className = "level-button active";

        container.appendChild(button);
    }

    const newLevelButton = document.createElement("button");

    newLevelButton.type = "button";
    newLevelButton.textContent = "+ New Level";
    newLevelButton.className = "new-level-button";

    newLevelButton.addEventListener("click", async () => {
        if (state.busy) return;

        const nextId = getNextDailyLevelId();

        state.dailyLevelId = nextId;

        renderDailyLevels();
        clearContentTable();

        await refreshStaging();

        showMessage(
            `নতুন Daily Level ${nextId} নির্বাচন করা হয়েছে।`,
            "success"
        );
    });

    container.appendChild(newLevelButton);
}


/* =========================================
   GRAMMAR OPTIONS
========================================= */

function renderLessons() {
    const container = $("lessonList");

    if (!container) return;

    container.innerHTML = "";

    const lessons = getLessons();

    lessons.forEach(lesson => {
        const button = document.createElement("button");

        button.type = "button";

        button.textContent = (
            lesson.lessons_text ||
            `Grammar Item ${lesson.id}`
        );

        button.className = (
            Number(state.selectedLessonId) === Number(lesson.id)
                ? "lesson-button active"
                : "lesson-button"
        );

        button.addEventListener("click", async () => {
            if (state.busy) return;

            state.selectedLessonId = lesson.id;

            renderLessons();

            await loadContentTable(lesson.id);
        });

        container.appendChild(button);
    });
}


/* =========================================
   FILE SELECTION
========================================= */

function getSelectedFile() {
    const input = $("jsonFile");

    if (!input?.files?.length) {
        return null;
    }

    return input.files[0];
}

function validateLocalFile(file) {
    if (!file) {
        throw new Error("প্রথমে JSON File নির্বাচন করো।");
    }

    if (!file.name.toLowerCase().endsWith(".json")) {
        throw new Error("শুধু JSON File গ্রহণ করা হবে।");
    }

    return true;
}

function clearPreview() {
    state.previewData = null;

    const container = $("previewArea");

    if (container) {
        container.innerHTML = "";
    }

    updateSubmitButton();
}

function clearGeneratedFiles() {
    const container = $("generatedFiles");

    if (container) {
        container.innerHTML = "";
    }
}


/* =========================================
   TABLE RENDERER
========================================= */

function renderTable(container, headers, rows) {
    if (!container) return;

    container.innerHTML = "";

    let table;

    if (container.tagName === "TABLE") {
        table = container;
    } else {
        table = document.createElement("table");
        container.appendChild(table);
    }

    table.classList.add("data-table");

    const thead = document.createElement("thead");
    const headerRow = document.createElement("tr");

    headers.forEach(label => {
        const th = document.createElement("th");

        th.textContent = String(label ?? "");

        headerRow.appendChild(th);
    });

    thead.appendChild(headerRow);

    const tbody = document.createElement("tbody");

    rows.forEach(row => {
        const tr = document.createElement("tr");

        row.forEach(value => {
            const td = document.createElement("td");

            td.textContent = String(value ?? "");

            tr.appendChild(td);
        });

        tbody.appendChild(tr);
    });

    table.appendChild(thead);
    table.appendChild(tbody);
}


/* =========================================
   PREVIEW
========================================= */

async function previewFile() {
    if (state.busy) return;

    try {
        clearMessage();

        const file = getSelectedFile();

        validateLocalFile(file);

        setBusy(true);
        setProgress(true, "Validating JSON...");

        const formData = new FormData();

        formData.append("file", file);

        const result = await apiRequest(
            API.preview,
            {
                method: "POST",
                body: formData
            }
        );

        state.selectedFile = file;
        state.previewData = result;

        renderPreview(result);

        updateSubmitButton();

        showMessage(
            `Preview সফল: ${result.row_count}টি Content Row পাওয়া গেছে।`,
            "success"
        );

    } catch (error) {
        clearPreview();

        showMessage(error.message, "error");

    } finally {
        setProgress(false);
        setBusy(false);
    }
}

function renderPreview(result) {
    const container = $("previewArea");

    if (!container) return;

    container.innerHTML = "";

    const lesson = getLesson(result.lessons_item_id);

    const heading = document.createElement("h3");

    heading.textContent = (
        lesson?.lessons_text ||
        `Grammar Item ${result.lessons_item_id}`
    );

    const information = document.createElement("p");

    information.textContent = (
        `Bucket: ${result.bucket} | Rows: ${result.row_count}`
    );

    const wrapper = document.createElement("div");

    wrapper.className = "table-wrapper";

    const table = document.createElement("table");

    table.className = "data-table";

    wrapper.appendChild(table);

    const headers = [
        "SL",
        ...(result.headers || [
            "Column 1",
            "Column 2",
            "Column 3"
        ])
    ];

    const rows = (result.data || []).map((row, index) => [
        index + 1,
        row.col_1_value,
        row.col_2_value,
        row.col_3_value
    ]);

    renderTable(table, headers, rows);

    container.appendChild(heading);
    container.appendChild(information);
    container.appendChild(wrapper);
}


/* =========================================
   SUBMIT TO STAGING
========================================= */

async function submitFile() {
    if (state.busy) return;

    try {
        clearMessage();

        const file = getSelectedFile();

        validateLocalFile(file);

        if (!state.previewData) {
            throw new Error(
                "প্রথমে JSON Preview করতে হবে।"
            );
        }

        if (file !== state.selectedFile) {
            throw new Error(
                "নির্বাচিত File পরিবর্তিত হয়েছে। আবার Preview করো।"
            );
        }

        const lessonId = state.previewData.lessons_item_id;

        const lesson = getLesson(lessonId);

        if (!lesson) {
            throw new Error(
                "Manifest-এ Grammar Item পাওয়া যায়নি।"
            );
        }

        const isDaily = (
            String(lesson.bucket).toLowerCase() === "daily"
        );

        if (isDaily && state.dailyLevelId === null) {
            throw new Error(
                "Daily Level নির্বাচন করতে হবে।"
            );
        }

        const formData = new FormData();

        formData.append("file", file);

        if (isDaily) {
            formData.append(
                "selected_daily_level_id",
                String(state.dailyLevelId)
            );
        }

        setBusy(true);
        setProgress(true, "Submitting to Staging...");

        const result = await apiRequest(
            API.submit,
            {
                method: "POST",
                body: formData
            }
        );

        showMessage(
            `${result.message || "Staging সফল"} | Added: ${result.added_count ?? 0} | Duplicate: ${result.duplicate_count ?? 0} | Total: ${result.total_rows ?? 0}`,
            "success"
        );

        // Prevent accidental repeated submission.
        state.previewData = null;

        updateSubmitButton();

        await refreshStaging();

    } catch (error) {
        showMessage(error.message, "error");

    } finally {
        setProgress(false);
        setBusy(false);
    }
}


/* =========================================
   STAGING
========================================= */

async function refreshStaging() {
    const requestId = ++state.stagingRequestId;

    const levelId = getCurrentLevelId();

    if (
        state.bucket === "daily" &&
        levelId === null
    ) {
        state.stagingData = [];

        renderStaging([]);
        renderStagingSummary({});

        updateGenerateButton();

        return;
    }

    try {
        const params = new URLSearchParams({
            bucket: state.bucket
        });

        if (levelId !== null) {
            params.set("level_id", String(levelId));
        }

        const result = await apiRequest(
            `${API.staging}?${params.toString()}`
        );

        // Ignore old response if user switched bucket/level.
        if (requestId !== state.stagingRequestId) {
            return;
        }

        const rows = result.rows || [];

        state.stagingData = rows;

        renderStaging(rows);
        renderStagingSummary(result.summary || {});

        updateGenerateButton();

    } catch (error) {
        if (requestId === state.stagingRequestId) {
            state.stagingData = [];

            renderStaging([]);
            renderStagingSummary({});

            updateGenerateButton();

            showMessage(error.message, "error");
        }
    }
}

function renderStaging(rows) {
    const container = $("stagingTable");

    if (!container) return;

    const headers = [
        "Grammar ID",
        "SL",
        "Column 1",
        "Column 2",
        "Column 3"
    ];

    const data = rows.map(row => [
        row.lessons_item_id,
        row.sl_id,
        row.col_1_value,
        row.col_2_value,
        row.col_3_value
    ]);

    if (!rows.length) {
        if (container.tagName === "TABLE") {
            renderTable(container, headers, []);
        } else {
            container.textContent =
                "Staging-এ এখনো কোনো Content নেই।";
        }

        return;
    }

    renderTable(container, headers, data);
}

function renderStagingSummary(summary = {}) {
    const element = $("stagingSummary");

    if (!element) return;

    element.textContent = (
        `Total Rows: ${summary.total_rows ?? state.stagingData.length} | ` +
        `Grammar Items: ${summary.unique_lessons_item_ids ?? 0} | ` +
        `Parts: ${summary.part_count ?? 0}`
    );
}


/* =========================================
   MIXED BATCH GENERATION
========================================= */

async function generateMixedBatch() {
    if (state.busy) return;

    try {
        clearMessage();

        const levelId = getCurrentLevelId();

        if (
            state.bucket === "daily" &&
            levelId === null
        ) {
            throw new Error(
                "Daily Level নির্বাচন করতে হবে।"
            );
        }

        if (!state.stagingData.length) {
            throw new Error(
                "Generation-এর জন্য Staging Data নেই।"
            );
        }

        setBusy(true);
        setProgress(true, "Generating Mixed Batch...");

        const result = await apiRequest(
            API.generate,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    bucket: state.bucket,
                    level_id: levelId
                })
            }
        );

        renderGeneratedFiles(result.files || []);

        showMessage(
            `${result.message || "Generation সফল"} | Rows: ${result.total_rows ?? 0} | Files: ${result.total_files ?? 0}`,
            "success"
        );

     
await loadManifest();

        renderBuckets();
        renderDailyLevels();
        renderLessons();

        await refreshStaging();

    } catch (error) {
        showMessage(error.message, "error");

    } finally {
        setProgress(false);
        setBusy(false);
    }
}

function renderGeneratedFiles(files) {
    const container = $("generatedFiles");

    if (!container) return;

    container.innerHTML = "";

    if (!files.length) {
        container.textContent = "কোনো ফাইল তৈরি হয়নি।";
        return;
    }

    const heading = document.createElement("h3");

    heading.textContent = "Generated Files";

    const list = document.createElement("ul");

    files.forEach(file => {
        const item = document.createElement("li");

        item.textContent = (
            `${file.path} — ${file.count} Rows`
        );

        list.appendChild(item);
    });

    container.appendChild(heading);
    container.appendChild(list);
}


/* =========================================
   CONTENT TABLE
========================================= */
function clearContentTable() {
    const container = $("contentTable");

    if (!container) return;

    if (container.tagName === "TABLE") {
        container.innerHTML = `
            <thead>
                <tr>
                    <th>SL</th>
                    <th>Column 1</th>
                    <th>Column 2</th>
                    <th>Column 3</th>
                </tr>
            </thead>
            <tbody></tbody>
        `;
    } else {
        container.innerHTML = "";
    }
}

async function loadContentTable(lessonsItemId) {
    try {
        const levelId = getCurrentLevelId();

        if (
            state.bucket === "daily" &&
            levelId === null
        ) {
            showMessage(
                "প্রথমে Daily Level নির্বাচন করো।",
                "error"
            );
            return;
        }

        const params = new URLSearchParams({
            bucket: state.bucket,
            lessons_item_id: String(lessonsItemId)
        });

        if (levelId !== null) {
            params.set("level_id", String(levelId));
        }

        const result = await apiRequest(
            `${API.content}?${params.toString()}`
        );

        renderContentTable(
            lessonsItemId,
            result.rows || []
        );

    } catch (error) {
        showMessage(error.message, "error");
}
}

function renderContentTable(lessonsItemId, rows) {
    const container = $("contentTable");

    if (!container) return;

    const lesson = getLesson(lessonsItemId);

    if (!lesson) return;

    const headers = [
        "SL",
        lesson.col_1_header || "Column 1",
        lesson.col_2_header || "Column 2",
        lesson.col_3_header || "Column 3"
    ];

    const data = rows.map(row => [
        row.sl_id,
        row.col_1_value,
        row.col_2_value,
        row.col_3_value
    ]);

    renderTable(container, headers, data);
}


/* =========================================
   EVENTS
========================================= */

function bindEvents() {
    $("previewButton")?.addEventListener(
        "click",
        previewFile
    );

    $("submitButton")?.addEventListener(
        "click",
        submitFile
    );

    $("generateButton")?.addEventListener(
        "click",
        generateMixedBatch
    );

    $("jsonFile")?.addEventListener(
        "change",
        () => {
            state.selectedFile = getSelectedFile();

            clearPreview();
            clearMessage();

            updateSubmitButton();

            if (state.selectedFile) {
                showMessage(
                    `Selected: ${state.selectedFile.name}`,
"info"
                );
            }
        }
    );

    $("refreshStagingButton")?.addEventListener(
        "click",
        () => {
            if (!state.busy) {
                refreshStaging();
            }
        }
    );
}


/* =========================================
   INITIALIZATION
========================================= */

async function initializeApp() {
    try {
        bindEvents();

        initializeProgressUI();

        await loadManifest();

        // Select the latest existing Daily Level.
        if (state.bucket === "daily") {
            const levels = (
                state.manifest.buckets.daily.levels || []
            );

            if (levels.length) {
                const latest = levels.reduce(
                    (a, b) =>
                        Number(a.level_id) > Number(b.level_id)
                            ? a
                            : b
                );

                state.dailyLevelId = Number(latest.level_id);
            }
        }

        renderBuckets();
        renderDailyLevels();
        renderLessons();

        clearContentTable();
await refreshStaging();

        updateSubmitButton();
        updateGenerateButton();

        showMessage(
            "Grammar Manager প্রস্তুত।",
            "success"
        );

    } catch (error) {
        showMessage(
            `Application Initialization ব্যর্থ: ${error.message}`,
            "error"
        );
    }
}

document.addEventListener(
    "DOMContentLoaded",
    initializeApp,
    { once: true }
);

