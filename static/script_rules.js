// Rules page helper functions
async function loadRulesPage() {
    try {
        const res = await api('/api/rules');
        renderRules(res || { remove: [], replace: [] });
    } catch (err) {
        console.error('Failed to load rules', err);
        alert('Failed to load rules');
    }
}

function renderRules(cfg) {
    const removeList = document.getElementById('remove-rules-list');
    const replaceList = document.getElementById('replace-rules-list');
    if (!removeList || !replaceList) return;
    removeList.innerHTML = '';
    replaceList.innerHTML = '';

    (cfg.remove || []).forEach((r, i) => {
        const row = document.createElement('div');
        row.className = 'card rule-row';
        row.style.display = 'flex';
        row.style.justifyContent = 'space-between';
        row.style.alignItems = 'center';
        row.innerHTML = `
            <div style="flex:1;">${escapeHtml(r)}</div>
            <div style="margin-left:12px;"><button class="danger" onclick="deleteRemoveRule(${i})">Delete</button></div>
        `;
        removeList.appendChild(row);
    });

    (cfg.replace || []).forEach((r, i) => {
        const row = document.createElement('div');
        row.className = 'card rule-row';
        row.style.display = 'flex';
        row.style.justifyContent = 'space-between';
        row.style.alignItems = 'center';
        row.innerHTML = `
            <div style="flex:1;">Find: <strong>${escapeHtml(r.find)}</strong> → Replace: <strong>${escapeHtml(r.replace_with)}</strong></div>
            <div style="margin-left:12px;"><button class="danger" onclick="deleteReplaceRule(${i})">Delete</button></div>
        `;
        replaceList.appendChild(row);
    });
}

function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    return String(text).replace(/[&"'<>]/g, function (s) {
        return ({'&':'&amp;','"':'&quot;','\'':'&#39;','<':'&lt;','>':'&gt;'})[s];
    });
}

async function addRemoveRule() {
    const val = document.getElementById('new_remove_rule').value.trim();
    if (!val) return alert('Enter text to remove');
    const cfg = await api('/api/rules');
    const remove = cfg.remove || [];
    remove.push(val);
    const res = await api('/api/rules/update', { remove, replace: cfg.replace || [] });
    if (res.status === 'ok' || res.status === 'updated') {
        document.getElementById('new_remove_rule').value = '';
        await loadRulesPage();
    } else alert('Failed to add rule');
}

async function addReplaceRule() {
    const find = document.getElementById('new_replace_find').value.trim();
    const withVal = document.getElementById('new_replace_with').value;
    if (!find) return alert('Enter find text');
    const cfg = await api('/api/rules');
    const replace = cfg.replace || [];
    replace.push({ find, replace_with: withVal });
    const res = await api('/api/rules/update', { remove: cfg.remove || [], replace });
    if (res.status === 'ok' || res.status === 'updated') {
        document.getElementById('new_replace_find').value = '';
        document.getElementById('new_replace_with').value = '';
        await loadRulesPage();
    } else alert('Failed to add replace rule');
}

async function deleteRemoveRule(index) {
    const cfg = await api('/api/rules');
    const remove = cfg.remove || [];
    if (index < 0 || index >= remove.length) return;
    remove.splice(index, 1);
    const res = await api('/api/rules/update', { remove, replace: cfg.replace || [] });
    if (res.status === 'ok' || res.status === 'updated') await loadRulesPage(); else alert('Failed to delete rule');
}

async function deleteReplaceRule(index) {
    const cfg = await api('/api/rules');
    const replace = cfg.replace || [];
    if (index < 0 || index >= replace.length) return;
    replace.splice(index, 1);
    const res = await api('/api/rules/update', { remove: cfg.remove || [], replace });
    if (res.status === 'ok' || res.status === 'updated') await loadRulesPage(); else alert('Failed to delete rule');
}
