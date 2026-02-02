// ----------------- Navigation -----------------
function showPage(page) {
    ["config", "prompts"].forEach(p => {
        document.getElementById("page-" + p).style.display = (p === page) ? "block" : "none";
        document.getElementById("nav-" + p).classList.toggle("active", p === page);
    });
    if (page === "prompts") loadPromptsPage();
    if (page === "config") loadConfig();
}

// ----------------- API Helper -----------------
async function api(path, body) {
    const options = {
        method: body ? "POST" : "GET",
        headers: { "Content-Type": "application/json" }
    };
    if (body) options.body = JSON.stringify(body);
    const response = await fetch(path, options);
    return response.json();
}

// ----------------- Bot Config Logic -----------------
async function loadConfig() {
    const cfg = await api("/api/config");
    
    const countriesEl = document.getElementById("countries");
    const regionsEl = document.getElementById("regions");
    
    if (countriesEl && regionsEl) {
        const prompts = await api("/api/prompts");
        const availablePrompts = Object.keys(prompts || {});
        displayAvailablePrompts(availablePrompts);
        
        renderGroup("countries", cfg.categories.countries, availablePrompts);
        renderGroup("regions", cfg.categories.regions, availablePrompts);
        renderBots(cfg.bots || {});

        // --- UPDATE THIS PART ---
        currentSourceIDs = cfg.telegram.source_channel_ids || [];
        renderSourceIDs(currentSourceIDs);
        
        document.getElementById("target_id").value = cfg.telegram.target_channel_id;
        // Set bot status toggle
        const botEnabled = cfg.runtime?.bot_enabled || false;
        const toggleEl = document.getElementById("bot_enabled_toggle");
        const statusTextEl = document.getElementById("bot_status_text");
        
        if (toggleEl) {
            toggleEl.checked = botEnabled;
        }
        if (statusTextEl) {
            statusTextEl.textContent = botEnabled ? '✓ Bot Enabled' : '❌ Bot Disabled';
            statusTextEl.style.color = botEnabled ? '#34d399' : '#94a3b8';
        }
    }
}

function renderBots(bots) {
    const container = document.getElementById('bots');
    if (!container) return;
    container.innerHTML = '';

    if (!bots || Object.keys(bots).length === 0) {
        container.innerHTML = '<div style="color:#94a3b8;">No bots defined. Add one below.</div>';
        return;
    }

    for (const name in bots) {
        const b = bots[name];
        const card = document.createElement('div');
        card.className = 'card';
        const srcIds = (b.source_channel_ids || []);
        const srcIdsStr = srcIds.length > 0 ? srcIds.join(', ') : 'None';
        const statusColor = b.enabled ? '#34d399' : '#94a3b8';
        const statusText = b.enabled ? '✓ Enabled' : '❌ Disabled';
        const targetId = b.target_channel_id ? `${b.target_channel_id}` : 'Not set';
        
        card.innerHTML = `
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <div>
                    <strong style="font-size:16px;">${name}</strong>
                    <div style="color:${statusColor}; font-size:12px; margin-top:2px;">${statusText}</div>
                </div>
                <button onclick="deleteBot('${name}')" class="danger">Delete</button>
            </div>
            <div style="margin-bottom:12px; padding:8px; background:#0f172a; border-radius:6px;">
                <div style="color:#94a3b8; font-size:12px; margin-bottom:8px;">
                    <strong>Source Channels:</strong> ${srcIdsStr}
                </div>
                <div style="color:#94a3b8; font-size:12px;">
                    <strong>Target Channel:</strong> ${targetId}
                </div>
            </div>
            <div style="margin-top:12px; display:flex; gap:16px; align-items:center; flex-wrap:wrap;">
                <div style="display:flex; gap:8px; align-items:center;">
                    <label style="font-size:13px;">Enabled</label>
                    <label class="toggle-switch">
                        <input type="checkbox" id="bot_enabled_${name}" ${b.enabled ? 'checked' : ''} onchange="saveBot('${name}')">
                        <span class="toggle-slider"></span>
                    </label>
                </div>
                <div style="display:flex; gap:8px; align-items:center;">
                    <label style="font-size:13px;">Target Channel</label>
                    <input type="number" id="bot_target_${name}" value="${b.target_channel_id || ''}" style="width:150px;">
                </div>
            </div>
            <div style="margin-top:8px;">
                <label style="font-size:13px;">Source Channel IDs (comma separated)</label>
                <input type="text" id="bot_sources_${name}" value="${srcIds.join(', ')}" style="width:100%;">
            </div>
            <div style="margin-top:8px; display:flex; gap:8px;">
                <button onclick="openCategoriesModal('${name}')">Manage Categories</button>
                <button onclick="saveBot('${name}')">Save</button>
            </div>
        `;
        container.appendChild(card);
    }
}

function openCategoriesModal(botName) {
    const modal = document.getElementById('botModal');
    const body = document.getElementById('modal_body');
    const title = document.getElementById('modal_title');
    title.textContent = `Manage Categories for ${botName}`;
    body.innerHTML = '';
    // Load current config and bots
    api('/api/config').then(cfg => {
        const bots = cfg.bots || {};
        const bot = bots[botName] || {};
        const selected = bot.categories || {};

        // Countries
        const countries = cfg.categories.countries || {};
        const regions = cfg.categories.regions || {};

        const makeSection = (groupName, items) => {
            const sec = document.createElement('div');
            sec.className = 'modal-categories-section';
            const title = document.createElement('h4');
            title.textContent = groupName.charAt(0).toUpperCase() + groupName.slice(1);
            sec.appendChild(title);
            
            for (const key in items) {
                const id = `chk_${botName}_${groupName}_${key}`;
                const checked = (selected[groupName] || []).includes(key) ? 'checked' : '';
                const label = document.createElement('label');
                label.innerHTML = `<input type="checkbox" id="${id}" ${checked}> <span style="flex:1;">${key}</span>`;
                sec.appendChild(label);
            }
            return sec;
        };

        body.appendChild(makeSection('countries', countries));
        body.appendChild(makeSection('regions', regions));

        // store botName for save
        body.setAttribute('data-bot', botName);
        modal.style.display = 'block';
    });
}

function closeModal() {
    const modal = document.getElementById('botModal');
    modal.style.display = 'none';
}

async function saveModalCategories() {
    const body = document.getElementById('modal_body');
    const botName = body.getAttribute('data-bot');
    if (!botName) return alert('No bot selected');

    // collect selected categories
    const cfg = await api('/api/config');
    const countries = cfg.categories.countries || {};
    const regions = cfg.categories.regions || {};
    const selected = { countries: [], regions: [] };

    for (const key in countries) {
        const id = `chk_${botName}_countries_${key}`;
        const el = document.getElementById(id);
        if (el && el.checked) selected.countries.push(key);
    }
    for (const key in regions) {
        const id = `chk_${botName}_regions_${key}`;
        const el = document.getElementById(id);
        if (el && el.checked) selected.regions.push(key);
    }

    const payload = { name: botName, categories: selected };
    const res = await api('/api/bot/save', payload);
    if (res.status === 'updated') {
        await api('/api/bot/reload', {});
        await loadConfig();
        closeModal();
        alert('Categories saved');
    } else {
        alert('Failed to save categories');
    }
}

async function addBot() {
    const name = document.getElementById('new_bot_name').value.trim();
    if (!name) { alert('Enter a bot name'); return; }
    const payload = { name, enabled: false, source_channel_ids: [], target_channel_id: null };
    const res = await api('/api/bot/save', payload);
    if (res.status === 'updated') { document.getElementById('new_bot_name').value = ''; await loadConfig(); }
    else alert('Failed to add bot');
}

async function saveBot(name) {
    const enabled = document.getElementById(`bot_enabled_${name}`).checked;
    const target = Number(document.getElementById(`bot_target_${name}`).value) || null;
    const srcText = document.getElementById(`bot_sources_${name}`).value || '';
    const srcIds = srcText.split(',').map(s => s.trim()).filter(Boolean).map(Number);
    // preserve categories if present in current config
    const cfg = await api('/api/config');
    const existing = cfg.bots && cfg.bots[name] ? cfg.bots[name] : {};
    const payload = { name, enabled, target_channel_id: target, source_channel_ids: srcIds, categories: existing.categories };
    const res = await api('/api/bot/save', payload);
    if (res.status === 'updated') {
        // trigger reload so scheduler updates
        await api('/api/bot/reload', {});
        await loadConfig();
        alert('Bot saved and reloaded');
    } else {
        alert('Failed to save bot');
    }
}

async function deleteBot(name) {
    if (!confirm('Delete bot ' + name + '?')) return;
    const res = await api('/api/bot/delete', { name });
    if (res.status === 'ok') await loadConfig(); else alert('Failed to delete bot');
}

function displayAvailablePrompts(prompts) {
    const container = document.getElementById("available-prompts");
    if (!container) return;
    
    container.innerHTML = "";
    
    if (prompts.length === 0) {
        container.innerHTML = '<span style="color: #f87171;">⚠️ No prompts found. Add some in the Prompts page.</span>';
        return;
    }
    
    prompts.forEach(prompt => {
        const badge = document.createElement("span");
        badge.style.cssText = "background: #1e293b; color: #60a5fa; padding: 6px 12px; border-radius: 6px; font-size: 13px; font-weight: 500;";
        badge.textContent = prompt;
        container.appendChild(badge);
    });
}

function renderGroup(groupName, data, availablePrompts = []) {
    const container = document.getElementById(groupName);
    container.innerHTML = "";
    
    // If no prompts provided, use default ones
    if (availablePrompts.length === 0) {
        availablePrompts = ["brief", "bullet_points", "structured", "detailed"];
    }
    
    // Add "Add New" button at the TOP
    const addCard = document.createElement("div");
    addCard.className = "card new-prompt-card";
    addCard.innerHTML = `
        <h4 style="color: #34d399; margin-bottom: 10px;">➕ Add New ${groupName === 'countries' ? 'Country' : 'Region'}</h4>
        <input type="text" 
               id="new_${groupName}_name" 
               placeholder="${groupName === 'countries' ? 'Country name (e.g., lebanon)' : 'Region name (e.g., middle_east)'}" 
               style="margin-bottom: 10px; max-width: 100%;">
        <button onclick="showAddCategoryModal('${groupName}')" style="background: #34d399;">
            ➕ Add ${groupName === 'countries' ? 'Country' : 'Region'}
        </button>
    `;
    container.appendChild(addCard);
    
    // Render existing categories
    for (const name in data) {
        const item = data[name];
        const card = document.createElement("div");
        card.className = "card";
        
        // Build format options dynamically
        let formatOptions = '';
        availablePrompts.forEach(prompt => {
            const selected = item.format === prompt ? 'selected' : '';
            formatOptions += `<option value="${prompt}" ${selected}>${prompt}</option>`;
        });
        
        card.innerHTML = `
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                <strong style="font-size: 16px;" id="title_${groupName}_${name}">${name.toUpperCase()}</strong>
                <div>
                    <button style="padding: 4px 10px; font-size: 12px; background: #f59e0b;" 
                            onclick="renameCategory('${groupName}', '${name}')">
                        ✏️ Rename
                    </button>
                    <button class="danger" style="padding: 4px 10px; font-size: 12px;" 
                            onclick="deleteCategory('${groupName}', '${name}')">
                        🗑️ Delete
                    </button>
                </div>
            </div>
            <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 10px;">
                <label class="toggle-switch">
                    <input type="checkbox" ${item.enabled ? 'checked' : ''} 
                           onchange="toggle('${groupName}','${name}', this.checked)">
                    <span class="toggle-slider"></span>
                </label>
                <span style="font-size: 14px; color: ${item.enabled ? '#34d399' : '#94a3b8'};">
                    ${item.enabled ? '✓ Enabled' : '❌ Disabled'}
                </span>
                <select onchange="updateFormat('${groupName}','${name}', this.value)" style="margin-left: auto;">
                    ${formatOptions}
                </select>
            </div>
            <!-- Custom header editable from UI -->
            <div style="margin-bottom: 10px; display:flex; gap:8px; align-items:center;">
                <input type="text" id="header_${groupName}_${name}"
                       placeholder="Custom header (Markdown allowed)"
                       value="${item.header ? item.header.replace(/\"/g, '&quot;') : ''}"
                       style="flex:1; padding:6px; border-radius:6px; border:1px solid #e5e7eb;"
                       onchange="updateHeader('${groupName}','${name}', this.value)">
                <button onclick="resetHeader('${groupName}','${name}')" style="padding:6px 10px;">↺ Reset</button>
            </div>
            <div class="keywords" id="kw_${groupName}_${name}"></div>
            <div class="schedule" id="sched_${groupName}_${name}"></div>
        `;
        container.appendChild(card);
        renderKeywords(groupName, name, item.keywords);
        renderSchedule(groupName, name, item.schedule);
    }
}

// ----------------- Dynamic Prompts Logic -----------------
async function loadPromptsPage() {
    const prompts = await api("/api/prompts");
    console.log("Loaded prompts:", prompts); // Debug log
    renderPrompts(prompts);
}

function renderPrompts(prompts) {
    const container = document.getElementById("prompts-list");
    
    // Clear container
    container.innerHTML = "";
    
    // Check if prompts exist
    if (!prompts || Object.keys(prompts).length === 0) {
        container.innerHTML = `<p style="color: #94a3b8;">No prompts found. Add your first prompt below!</p>`;
    }
    
    // Render existing prompts
    for (const key in prompts) {
        const card = document.createElement("div");
        card.className = "card prompt-card";
        card.innerHTML = `
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 10px;">
                <strong style="color: #60a5fa; font-size: 16px;">${key}</strong>
                <button class="danger" style="padding: 6px 12px; font-size: 13px;" 
                        onclick="deletePrompt('${key}')">
                    Delete
                </button>
            </div>
            <textarea id="prompt_${key}" style="min-height: 150px; font-family: monospace; font-size: 13px;">${prompts[key]}</textarea>
            <button onclick="updatePrompt('${key}')" style="margin-top: 10px;">
                💾 Save Changes
            </button>
        `;
        container.appendChild(card);
    }
    
    // Add "New Prompt" section
    const newCard = document.createElement("div");
    newCard.className = "card new-prompt-card";
    newCard.innerHTML = `
        <h4 style="color: #34d399; margin-bottom: 10px;">➕ Add New Prompt</h4>
        <input type="text" 
               id="new_prompt_key" 
               placeholder="Prompt name (e.g., 'brief', 'detailed', 'bullet_points')" 
               style="margin-bottom: 10px; max-width: 100%;">
        <textarea id="new_prompt_text" 
                  placeholder="Enter prompt template here... Use {messages} as placeholder for news content."
                  style="min-height: 120px; font-family: monospace; font-size: 13px;"></textarea>
        <button onclick="addPrompt()" style="background: #34d399; margin-top: 10px;">
            ➕ Add Prompt
        </button>
    `;
    container.appendChild(newCard);
}

async function updatePrompt(key) {
    const text = document.getElementById(`prompt_${key}`).value;
    await api("/api/prompts/update", { key, text });
    alert(`✅ "${key}" updated successfully!`);
}

async function addPrompt() {
    const key = document.getElementById("new_prompt_key").value.trim();
    const text = document.getElementById("new_prompt_text").value.trim();
    
    if (!key || !text) {
        alert("⚠️ Please fill in both prompt name and template");
        return;
    }
    
    await api("/api/prompts/update", { key, text });
    
    // Clear inputs
    document.getElementById("new_prompt_key").value = "";
    document.getElementById("new_prompt_text").value = "";
    
    alert(`✅ New prompt "${key}" added successfully!`);
    loadPromptsPage(); // Reload to show the new prompt
}

async function deletePrompt(key) {
    if (!confirm(`Are you sure you want to delete "${key}"?`)) return;
    
    await api("/api/prompts/delete", { key });
    alert(`🗑️ "${key}" deleted successfully!`);
    loadPromptsPage(); // Reload to reflect deletion
}

// ----------------- Keywords & Schedule Helpers -----------------
async function toggle(group, name, enabled) {
    await api("/api/category/toggle", { group, name, enabled });
    loadConfig();
}

function renderKeywords(group, name, keywords) {
    const box = document.getElementById(`kw_${group}_${name}`);
    if (!box) return;
    
    box.innerHTML = "";
    
    // Render existing keywords
    keywords.forEach((kw, i) => {
        const chip = document.createElement("div");
        chip.className = "keyword";
        chip.innerHTML = `${kw} <span onclick="removeKeyword('${group}','${name}',${i})">✕</span>`;
        box.appendChild(chip);
    });
    
    // Add input for new keywords
    const input = document.createElement("input");
    input.className = "keyword-input";
    input.placeholder = "+ keyword";
    input.onkeydown = async (e) => {
        if (e.key === "Enter" && input.value.trim()) {
            e.preventDefault();
            const keyword = input.value.trim();
            input.value = "";
            await addKeyword(group, name, keyword);
        }
    };
    box.appendChild(input);
}

async function addKeyword(group, name, keyword) {
    try {
        console.log(`Adding keyword "${keyword}" to ${group}/${name}`);
        const cfg = await api("/api/config");
        const category = cfg.categories[group][name];
        
        if (!category) {
            console.error(`Category ${group}/${name} not found`);
            alert(`Error: Category not found`);
            return;
        }
        
        const keywords = [...category.keywords, keyword];
        
        console.log(`Updating with keywords:`, keywords);
        const result = await api("/api/category/update", { 
            group, 
            name, 
            keywords: keywords, 
            format: category.format 
        });
        
        console.log(`Update result:`, result);
        
        if (result.status === "updated") {
            await loadConfig();
        } else {
            alert("Failed to add keyword");
        }
    } catch (error) {
        console.error("Error adding keyword:", error);
        alert("Error adding keyword: " + error.message);
    }
}

async function removeKeyword(group, name, index) {
    try {
        console.log(`Removing keyword at index ${index} from ${group}/${name}`);
        const cfg = await api("/api/config");
        const category = cfg.categories[group][name];
        
        if (!category) {
            console.error(`Category ${group}/${name} not found`);
            alert(`Error: Category not found`);
            return;
        }
        
        const keywords = [...category.keywords];
        keywords.splice(index, 1);
        
        console.log(`Updating with keywords:`, keywords);
        const result = await api("/api/category/update", { 
            group, 
            name, 
            keywords: keywords, 
            format: category.format 
        });
        
        console.log(`Update result:`, result);
        
        if (result.status === "updated") {
            await loadConfig();
        } else {
            alert("Failed to remove keyword");
        }
    } catch (error) {
        console.error("Error removing keyword:", error);
        alert("Error removing keyword: " + error.message);
    }
}

async function updateFormat(group, name, format) {
    const cfg = await api("/api/config");
    await api("/api/category/update", { group, name, keywords: cfg.categories[group][name].keywords, format });
}

// Update header for a category (countries or regions)
async function updateHeader(group, name, header) {
    try {
        const result = await api("/api/category/header/update", { group, name, header });
        if (result.status === "updated") {
            // reflect change in UI
            await loadConfig();
        } else {
            alert("Failed to update header");
        }
    } catch (err) {
        console.error("Error updating header:", err);
        alert("Error updating header: " + err.message);
    }
}

async function resetHeader(group, name) {
    if (!confirm("Reset header to default for " + name + "?")) return;
    await updateHeader(group, name, "");
}

function renderSchedule(group, name, sched) {
    const box = document.getElementById(`sched_${group}_${name}`);
    box.innerHTML = "";
    if (!sched) sched = { type: "minute", minute: 0, hour: 0 };
    
    const typeSelect = document.createElement("select");
    ["minute", "hourly", "daily"].forEach(t => {
        const opt = document.createElement("option");
        opt.value = t; opt.text = t;
        if (t === sched.type) opt.selected = true;
        typeSelect.appendChild(opt);
    });
    typeSelect.onchange = async e => {
        sched.type = e.target.value;
        await saveSchedule(group, name, e.target.value, sched.minute, sched.hour);
        renderSchedule(group, name, sched);
    };
    box.appendChild(typeSelect);
    
    if (sched.type === "minute" || sched.type === "hourly") {
        box.appendChild(document.createTextNode(" Minute: "));
        const m = document.createElement("input");
        m.type = "number"; 
        m.value = sched.minute ?? 0;
        m.onchange = e => saveSchedule(group, name, sched.type, e.target.value);
        box.appendChild(m);
    }
    
    if (sched.type === "daily") {
        box.appendChild(document.createTextNode(" Hr: "));
        const h = document.createElement("input");
        h.type = "number"; 
        h.value = sched.hour ?? 0;
        h.id = `hour_${group}_${name}`;
        h.onchange = e => {
            const minInput = document.getElementById(`min_${group}_${name}`);
            const currentMin = minInput ? Number(minInput.value) : 0;
            saveSchedule(group, name, "daily", currentMin, Number(e.target.value));
        };
        box.appendChild(h);
        
        box.appendChild(document.createTextNode(" Minute: "));
        const m = document.createElement("input");
        m.type = "number"; 
        m.value = sched.minute ?? 0;
        m.id = `min_${group}_${name}`;
        m.onchange = e => {
            const hourInput = document.getElementById(`hour_${group}_${name}`);
            const currentHour = hourInput ? Number(hourInput.value) : 0;
            saveSchedule(group, name, "daily", Number(e.target.value), currentHour);
        };
        box.appendChild(m);
    }
}

async function saveSchedule(group, name, type, minute = null, hour = null) {
    await api("/api/category/schedule/update", { group, name, type, minute: minute !== null ? Number(minute) : undefined, hour: hour !== null ? Number(hour) : undefined });
}

async function showAddCategoryModal(group) {
    const name = document.getElementById(`new_${group}_name`).value.trim().toLowerCase();
    
    if (!name) {
        alert("⚠️ Please enter a name");
        return;
    }
    
    // Validate name format (no spaces, lowercase, alphanumeric + underscore)
    if (!/^[a-z0-9_]+$/.test(name)) {
        alert("⚠️ Name must be lowercase, no spaces. Use underscores for multiple words (e.g., 'saudi_arabia')");
        return;
    }
    
    // Get available prompts for default selection
    const prompts = await api("/api/prompts");
    const availablePrompts = Object.keys(prompts || {});
    const defaultFormat = availablePrompts.length > 0 ? availablePrompts[0] : "bullet_points";
    
    const result = await api("/api/category/add", {
        group: group,
        name: name,
        keywords: [],
        format: defaultFormat,
        schedule: {
            type: "hourly",
            minute: 0
        }
    });
    
    if (result.status === "ok") {
        alert(`✅ ${name} added successfully!`);
        document.getElementById(`new_${group}_name`).value = "";
        loadConfig(); // Reload to show new category
    } else {
        alert(`❌ Error: ${result.message || 'Failed to add category'}`);
    }
}

async function deleteCategory(group, name) {
    if (!confirm(`Are you sure you want to delete "${name}"?\n\nThis will remove all its keywords, schedule, and settings.`)) {
        return;
    }
    
    const result = await api("/api/category/delete", { group, name });
    
    if (result.status === "ok") {
        alert(`🗑️ ${name} deleted successfully!`);
        loadConfig(); // Reload to reflect deletion
    } else {
        alert(`❌ Error: ${result.message || 'Failed to delete category'}`);
    }
}

async function renameCategory(group, oldName) {
    const newName = prompt(`Rename "${oldName}" to:`, oldName);
    
    if (!newName || newName === oldName) {
        return; // User cancelled or didn't change name
    }
    
    // Validate name format
    const cleanName = newName.trim().toLowerCase();
    if (!/^[a-z0-9_]+$/.test(cleanName)) {
        alert("⚠️ Name must be lowercase, no spaces. Use underscores for multiple words (e.g., 'saudi_arabia')");
        return;
    }
    
    const result = await api("/api/category/rename", { 
        group, 
        old_name: oldName, 
        new_name: cleanName 
    });
    
    if (result.status === "ok") {
        alert(`✅ Renamed "${oldName}" to "${cleanName}"!`);
        loadConfig(); // Reload to show new name
    } else {
        alert(`❌ Error: ${result.message || 'Failed to rename category'}`);
    }
}

function renderSourceIDs(ids) {
    const container = document.getElementById("source_ids_container");
    if (!container) return;
    container.innerHTML = "";

    ids.forEach((id, index) => {
        const chip = document.createElement("div");
        chip.className = "id-chip"; // Using the new CSS class
        chip.innerHTML = `
            <span>#</span> ${id} 
            <span onclick="removeSourceID(${index})" style="margin-left:5px;">✕</span>
        `;
        container.appendChild(chip);
    });

    const input = document.createElement("input");
    input.className = "keyword-input"; // Reusing your existing input style
    input.placeholder = "+ add channel ID";
    input.type = "text"; 
    input.style.width = "150px";
    input.onkeydown = (e) => {
        if (e.key === "Enter") {
            e.preventDefault();
            if(input.value.trim()) {
                addSourceID(input.value.trim());
                input.value = "";
            }
        }
    };
    container.appendChild(input);
}

// Data management for the list
let currentSourceIDs = [];

function addSourceID(val) {
    if (!val) return;
    // Ensure it's a number but keep the negative sign
    const num = Number(val.trim());
    if (isNaN(num)) {
        alert("Please enter a valid numeric ID (e.g., -100123456789)");
        return;
    }
    if (!currentSourceIDs.includes(num)) {
        currentSourceIDs.push(num);
        renderSourceIDs(currentSourceIDs);
    }
}

function removeSourceID(index) {
    currentSourceIDs.splice(index, 1);
    renderSourceIDs(currentSourceIDs);
}

async function toggleBot(enabled) {
    const statusTextEl = document.getElementById("bot_status_text");
    
    if (enabled) {
        await api("/api/bot/enable", {});
        if (statusTextEl) {
            statusTextEl.textContent = '✓ Bot Enabled';
            statusTextEl.style.color = '#34d399';
        }
    } else {
        await api("/api/bot/disable", {});
        if (statusTextEl) {
            statusTextEl.textContent = '❌ Bot Disabled';
            statusTextEl.style.color = '#94a3b8';
        }
    }
}
async function botEnable() { await api("/api/bot/enable", {}); alert("Bot Enabled"); }
async function botDisable() { await api("/api/bot/disable", {}); alert("Bot Disabled"); }
async function reloadScheduler() { await api("/api/scheduler/reload", {}); alert("Reload Requested"); }
async function saveTelegram() {
    const target = Number(document.getElementById("target_id").value);
    
    const payload = {
        source_channel_ids: currentSourceIDs, // Send the array we built
        target_channel_id: target
    };

    const result = await api("/api/telegram/update", payload);
    if (result.status === "updated") {
        // Trigger runtime reload so changes apply immediately
        await api("/api/bot/reload", {});
        alert("Saved and reloaded configuration.");
    } else {
        alert("Failed to save telegram config: " + (result.message || "unknown"));
    }
}

// Page-specific initialization
document.addEventListener('DOMContentLoaded', function() {
    // Check which page we're on and load accordingly
    if (document.getElementById('page-config')) {
        loadConfig();
    }
    if (document.getElementById('page-prompts')) {
        loadPromptsPage();
    }
    if (document.getElementById('page-bots')) {
        loadBotsPage();
    }
    if (document.getElementById('page-rules')) {
        loadRulesPage();
    }
});

async function loadBotsPage() {
    try {
        const cfg = await api("/api/config");
        renderBots(cfg.bots || {});
    } catch (err) {
        console.error("Failed to load bots page", err);
    }
}