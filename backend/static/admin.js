'use strict';
let state = { accounts: [], profiles: [], audit: [] };
let currentView = 'overview';
let kindFilter='all', sessionEpoch=0, lastSyncAt=0;
const $ = id => document.getElementById(id);
const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const gb = n => (n / 1e9).toLocaleString(undefined, {maximumFractionDigits: 3}) + ' GB';
const number = value => Number.isFinite(Number(value)) ? Math.max(0, Number(value)) : 0;
const bytes = value => {
  const n=number(value); if(n===0)return '0 B';
  const units=['B','KB','MB','GB','TB'],i=Math.min(4,Math.floor(Math.log10(n)/3));
  return (n/1000**i).toLocaleString('en-ZA',{maximumFractionDigits:i>0?2:0})+' '+units[i];
};
const registered = a => number(a.registered_devices ?? a.device_count);
const connected = a => a.status==='active'?Math.min(registered(a),number(a.connected_devices)):0;
function metric(id,value){
  const el=$(id),text=String(value);if(!el||el.textContent===text)return;
  el.textContent=text;
  if(el.animate&&!matchMedia('(prefers-reduced-motion: reduce)').matches)el.animate([{opacity:.45,transform:'translateY(3px)'},{opacity:1,transform:'translateY(0)'}],{duration:280});
}
function syncStatus(status){
  $('sync-pill').dataset.state=status;
  $('sync-state').textContent=status==='live'?'Live updates':status==='stale'?'Updates paused':'Connecting';
  $('live-caption').textContent=status==='stale'?'Last known · updates paused':'Recent app sessions · last 30s';
}
const date = n => n == null ? 'Starts on activation' : new Date(n * 1000).toLocaleString('en-ZA', {timeZone: 'Africa/Johannesburg'}) + ' SAST';
function notice(message, retry = false) {
  $('notice').textContent = message; $('notice').hidden = false;
  $('retry-connect').hidden = !retry;
}
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
function friendlyError(error) {
  if (error.name === 'AbortError') return 'The VPN admin server timed out. Check the hosting service and database, then retry.';
  if (error instanceof TypeError) return 'Cannot reach the VPN admin server. Check your internet connection and hosting status, then retry.';
  return error.message || 'Unexpected admin server error';
}
// Only safe GET requests are retried. Never replay a profile or account creation.
async function requestJson(path, options = {}) {
  const requestEpoch=sessionEpoch;
  const attempts = !options.method || options.method === 'GET' ? 3 : 1;
  for (let i = 0; i < attempts; i++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(path, {...options, credentials:'same-origin', cache:'no-store', signal:controller.signal});
      if (!(response.headers.get('Content-Type') || '').toLowerCase().includes('application/json')) {
        if (response.status >= 500 && i < attempts-1) {await delay(1000 * (i+1)); continue;}
        throw Error('Admin server returned HTTP ' + response.status + ' instead of JSON. Check server logs.');
      }
      const data = await response.json();
      if (!response.ok) {
        if (response.status === 401 && path.startsWith('/admin/api/') && requestEpoch===sessionEpoch) {
          sessionEpoch++;state={accounts:[],profiles:[],audit:[]};lastSyncAt=0;$('refresh-dashboard').disabled=true;$('logout').disabled=true;$('logout-mobile').hidden=true;
          $('workspace').hidden = true; $('login-panel').hidden = false;
        }
        if ([502,503,504].includes(response.status) && i < attempts-1) {
          await delay(1000 * (i+1)); continue;
        }
        throw Error(data.error || 'Request failed (HTTP ' + response.status + ')');
      }
      return data;
    } catch(error) {
      if (i === attempts-1 || !(error instanceof TypeError || error.name === 'AbortError')) throw Error(friendlyError(error));
      await delay(1000 * (i+1));
    } finally { clearTimeout(timer); }
  }
}
async function api(path, method = 'GET', body) {
  return requestJson('/admin/api/' + path, {method,
    headers:{'Content-Type':'application/json','X-TPP-Request':'1'},
    body: body === undefined ? undefined : JSON.stringify(body)});
}
let refreshInFlight = null, refreshEpoch=-1;
async function refresh() {
  if(refreshInFlight && refreshEpoch===sessionEpoch)return refreshInFlight;
  const epoch=sessionEpoch;refreshEpoch=epoch;
  $('refresh-dashboard').classList.add('is-refreshing');
  const job=(async()=>{
    const result=await api('state');
    if(epoch!==sessionEpoch)return;
    if(!Array.isArray(result.accounts)||!Array.isArray(result.profiles)||!Array.isArray(result.audit))throw Error('Server returned incomplete profile data.');
    state=result;lastSyncAt=Date.now();syncStatus('live');$('refresh-dashboard').disabled=false;$('logout').disabled=false;$('logout-mobile').hidden=false;
    $('last-sync').textContent='Updated '+new Date().toLocaleTimeString('en-ZA',{timeZone:'Africa/Johannesburg'})+' SAST';
    $('login-panel').hidden=true;$('workspace').hidden=false;
    if(!$('retry-connect').hidden)$('notice').hidden=true;
    $('retry-connect').hidden=true;render();
  })().finally(()=>{
    if(refreshInFlight===job){refreshInFlight=null;$('refresh-dashboard').classList.remove('is-refreshing');}
  });
  refreshInFlight=job;return job;
}
function view(name) {
  if(!['overview','accounts','profiles','resellers','activity'].includes(name))return;
  currentView = name;
  if (name === 'accounts') renderAccounts();
  if(name==='resellers') loadResellers().catch(e=>notice(e.message));
  document.querySelectorAll('.view').forEach(el => el.hidden = el.id !== name + '-view');
  document.querySelectorAll('nav button').forEach(el => el.classList.toggle('selected', el.dataset.view === name));
  $('page-title').textContent = {overview:'Overview',accounts:'Access accounts',profiles:'Connection profiles',resellers:'Resellers',activity:'Activity log'}[name];
  $('page-description').textContent={overview:'Your service, at a glance.',accounts:'Usage, recent heartbeats and device registrations for every code.',profiles:'Import connection settings and create access codes.',resellers:'Create partners and manage their customer limits.',activity:'Your latest account and administration events.'}[name];
}
function render() {
  const accounts=state.accounts;
  metric('stat-total',accounts.length);
  metric('stat-active',accounts.filter(a=>a.status==='active').length);
  metric('stat-pending',accounts.filter(a=>a.status==='pending').length);
  metric('stat-data',bytes(accounts.reduce((sum,a)=>sum+number(a.used),0)));
  metric('stat-live',accounts.reduce((sum,a)=>sum+connected(a),0));
  metric('stat-registered',accounts.reduce((sum,a)=>sum+registered(a),0));
  const ready=state.profiles.filter(p=>p.enabled).length;
  metric('stat-profiles',ready);
  $('profile-health').textContent=ready?'Profiles ready':'Setup needed';
  $('profile-health').classList.toggle('live-tag',ready>0);
  $('gateway-status').textContent=ready?'Enabled profiles are ready for assigned access codes. Connection quality depends on the supplier server.':'Import a connection profile to create your first access code.';
  for(const kind of ['trial','paid']){
    const group=accounts.filter(a=>a.kind===kind);
    metric(kind+'-count',group.length);
    metric(kind+'-used',bytes(group.reduce((sum,a)=>sum+number(a.used),0)));
    metric(kind+'-live',group.reduce((sum,a)=>sum+connected(a),0));
    metric(kind+'-registered',group.reduce((sum,a)=>sum+registered(a),0));
  }
  $('recent-accounts').innerHTML=accounts.slice(0,5).map(a=>`<div class="recent-row"><div><strong>${escape(a.label)}</strong><p>${a.kind==='trial'?'Trial':'Paid'} · ${escape(a.carrier||'Unassigned')} · ${registered(a)} registered</p></div><span class="recent-data">${bytes(a.used)}</span><span class="tag ${connected(a)?'live-tag':''}">${connected(a)?connected(a)+' recent':'Offline'}</span></div>`).join('')||'<div class="empty-state"><strong>Your accounts will appear here</strong><p>Import a profile and create your first activation code.</p></div>';
  if (currentView === 'accounts') renderAccounts();
  $('profile-list').innerHTML = state.profiles.filter(p=>p.engine==='xray').map(p=>`<div class="profile-row"><div class="row-top"><strong>${escape(p.name)}</strong><span class="tag">${escape(p.carrier)} · v${number(p.version)}</span></div><p>${escape(p.location?.display_name||p.name)} · ${p.location?.verified?escape(p.location.country)+" · checked "+escape(p.location.verified_at):p.location?.conflict?"Conflicting evidence":"Location unverified"}</p><p>${p.enabled?'Enabled':'Disabled'} · Imported connection</p><p>${p.insecure_tls?'Unverified TLS — test only':'TLS certificate checks enabled'} · App-reported usage</p><div class="row-actions"><button data-location="${escape(p.id)}">Server location</button><button data-edit-profile="${escape(p.id)}">Replace import</button><button data-toggle-xray="${escape(p.id)}">${p.enabled?'Disable':'Enable'}</button></div></div>`).join('') || '<div class="empty-state"><strong>No imported profiles yet</strong><p>Add an unlocked JSON profile to get started.</p></div>';
  $('audit-list').innerHTML = state.audit.map(a=>`<div class="audit-row"><strong>${escape(a.action.replaceAll('_',' '))}</strong><p class="muted">${escape(date(a.at))} · ${escape(a.subject.slice(0,8))} ${escape(a.detail)}</p></div>`).join('') || '<div class="empty-state"><strong>No events yet</strong><p>Account and profile changes will appear here.</p></div>';
}
function renderAccounts() {
  const query=$('search').value.toLowerCase().trim(),filter=$('account-status').value;
  const open=new Set([...document.querySelectorAll('.account-row details[open]')].map(el=>el.dataset.id));
  const existing=new Set([...document.querySelectorAll('.account-row')].map(el=>el.dataset.id));
  const selected=state.accounts.filter(a=>(kindFilter==='all'||a.kind===kindFilter)&&(filter==='all'||a.status===filter)&&
    (a.label.toLowerCase().includes(query)||a.id.toLowerCase().includes(query)));
  $('account-results').textContent=selected.length+' of '+state.accounts.length+' accounts';
  document.querySelectorAll('[data-kind]').forEach(el=>{const active=el.dataset.kind===kindFilter;el.classList.toggle('selected',active);el.setAttribute('aria-pressed',String(active));});
  $('account-list').innerHTML=selected.map(a=>{
    const live=connected(a),count=registered(a),quota=number(a.quota),used=number(a.used),percent=quota?Math.min(100,used/quota*100):0;
    const status=a.status==='pending'?'Awaiting activation':a.status.charAt(0).toUpperCase()+a.status.slice(1);
    return `<article class="account-row ${existing.has(a.id)?'':'is-new'}" data-id="${escape(a.id)}" data-live="${live>0}">
      <div class="row-top"><div class="account-name"><span class="account-avatar" aria-hidden="true">${escape(a.label.trim().charAt(0).toUpperCase()||'A')}</span><div><strong>${escape(a.label)}</strong><p><span class="account-kind">${a.kind==='trial'?'TRIAL':'PAID'}</span> · ${escape(a.carrier||'Unassigned')}</p></div></div><span class="tag ${escape(a.status)}">${escape(status)}</span></div>
      <div class="account-usage"><div class="usage-heading"><strong>${bytes(used)}<small>used</small></strong><span>of ${bytes(quota)}</span></div><div class="meter" role="progressbar" aria-label="Data used" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(percent)}"><div class="${percent>=85?'near-limit':''}" data-width="${percent}"></div></div><div class="usage-meta"><span>${bytes(Math.max(0,quota-used))} remaining</span><span>${Math.round(percent)}% used</span></div></div>
      <div class="device-metrics"><div><strong class="${live?'live-number':''}">${live}</strong><small>RECENTLY ACTIVE<br>heartbeat within 30s</small></div><div><strong>${count}<small>/ ${number(a.device_limit)|| (a.kind==='trial'?50:1)}</small></strong><small>REGISTERED<br>on this code</small></div></div>
      <div class="expiry-line"><span>Expiry</span><span>${escape(date(a.expires))}</span></div>
      <details data-id="${escape(a.id)}" ${open.has(a.id)?'open':''}><summary>Account details</summary><p>Reference: ${escape(a.id)}</p><p>Duration: ${Math.round(number(a.duration)/3600*10)/10} hours · ${a.kind==='trial'?'Shared allowance and expiry':'One registered device'}</p><p>Uploaded: ${bytes(a.uploaded_bytes)} · Downloaded: ${bytes(a.downloaded_bytes)}</p>${a.last_seen_at?`<p>Recent heartbeat: ${escape(date(a.last_seen_at))}</p>`:''}</details>
      <div class="row-actions"><button data-edit-account="${escape(a.id)}">Edit / Renew</button>${a.suspended?`<button data-account="${escape(a.id)}" data-access-state="enabled">Resume</button>`:`<button data-account="${escape(a.id)}" data-access-state="paused">Pause</button><button data-account="${escape(a.id)}" data-access-state="suspended">Suspend</button>`}<button class="danger" data-delete="${escape(a.id)}">Delete</button></div>
    </article>`;
  }).join('')||'<div class="empty-state"><strong>No matching accounts</strong><p>Try another name, reference, account type or status.</p></div>';
  document.querySelectorAll('[data-width]').forEach(el=>el.style.width=number(el.dataset.width)+'%');
}
function busy(form, run, onError = error => notice(error.message)) { const buttons = [...form.querySelectorAll('button')]; buttons.forEach(b=>b.disabled=true); return run().catch(onError).finally(()=>buttons.forEach(b=>b.disabled=false)); }
$('login-form').addEventListener('submit', e=>{e.preventDefault();const f=e.target;sessionEpoch++;busy(f,async()=>{await api('login','POST',Object.fromEntries(new FormData(f)));f.reset();$('notice').hidden=true;await refresh();});});
const editForm = $('edit-form');
function showAssignedProfiles(carrier, assigned = []) {
  $('edit-profile-choices').innerHTML = state.profiles.filter(p =>
    assigned.includes(p.id) || (p.enabled && (p.carrier === carrier || p.carrier === 'Any'))
  ).map(p => `<label class="check"><input type="checkbox" name="edit_profile_ids"
    value="${escape(p.id)}" ${assigned.includes(p.id) ? 'checked' : ''}>${escape(p.name)} · ${escape(p.carrier)}</label>`).join('')
    || '<p class="muted">No profiles for this network.</p>';
}
editForm.elements.carrier.onchange = () => showAssignedProfiles(editForm.elements.carrier.value);
const editError = $('edit-error');
$('edit-cancel').onclick = () => $('edit-dialog').close();
editForm.addEventListener('submit', e => {
  e.preventDefault();
  editError.hidden = true;
  busy(editForm, async () => {
    const data = new FormData(editForm);
    const account = state.accounts.find(a => a.id === data.get('id'));
    if (!account) throw Error('This account is no longer available.');
    const changes = {};
    const label = data.get('label').trim();
    const quota = Math.round(Number(data.get('quota')) * 1e9);
    const duration = Math.round(Number(data.get('duration_hours')) * 3600);
    const carrier = data.get('carrier');
    const profiles = data.getAll('edit_profile_ids');
    if (label !== account.label) changes.label = label;
    if (quota !== account.quota) changes.quota_bytes = quota;
    if (duration !== account.duration) changes.duration_seconds = duration;
    if (carrier !== (account.carrier || '') || profiles.length !== account.profile_ids.length ||
        profiles.some(id => !account.profile_ids.includes(id))) {
      changes.carrier = carrier;
      changes.profile_ids = profiles;
    }
    if (Number(data.get('days')) > 0) changes.extend_seconds = Number(data.get('days')) * 86400;
    if (data.has('reset_device')) {
      if (!window.confirm('Reset registered devices? This signs out every registered device on a trial account. Each affected device must activate its valid code again. Expiry and used data are preserved.')) return;
      changes.reset_device = true;
    }
    if (Object.keys(changes).length) {
      await api('accounts/' + account.id, 'PATCH', changes);
    }
    $('edit-dialog').close();
    if (Object.keys(changes).length) {
      notice(changes.extend_seconds ? 'Account renewed.' : 'Account updated.');
      await refresh().catch(() => notice('Changes saved. Retry to refresh the account list.', true));
    }
  }, error => {
    editError.textContent = error.message;
    editError.hidden = false;
  });
});
$('copy-code').onclick=()=>navigator.clipboard.writeText($('code-value').textContent).then(()=>notice('Code copied.')).catch(()=>notice('Select and copy the code manually.'));
$('search').oninput=renderAccounts;
$('account-status').onchange=renderAccounts;
const signOut=async()=>{sessionEpoch++;try{await api('logout','POST',{});state={accounts:[],profiles:[],audit:[]};resetImport();$('code-value').textContent='';$('new-code').hidden=true;$('workspace').hidden=true;$('login-panel').hidden=false;$('refresh-dashboard').disabled=true;$('logout').disabled=true;$('logout-mobile').hidden=true;}catch(e){notice(e.message);}};
$('logout').onclick=signOut;$('logout-mobile').onclick=signOut;
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;try{
 if(b.dataset.view)view(b.dataset.view);
 if(b.dataset.kind){kindFilter=b.dataset.kind;renderAccounts();}
 if(b.dataset.location){editLocation(state.profiles.find(p=>p.id===b.dataset.location));return;}
 if(b.dataset.editProfile){const p=state.profiles.find(p=>p.id===b.dataset.editProfile),f=$('xray-form');f.reset();f.elements.id.value=p.id;f.elements.name.value=p.name;setImportMode(p);f.elements.carrier.value=p.carrier;f.elements.enabled.checked=!!p.enabled;f.elements.allow_insecure.checked=!!p.insecure_tls;notice('Paste the complete JSON again to replace this imported profile. Stored passwords are not returned to the browser.');f.scrollIntoView({behavior:'smooth'});}
 if(b.dataset.toggleXray){const p=state.profiles.find(p=>p.id===b.dataset.toggleXray);await api('xray-profiles/'+p.id,'PATCH',{enabled:!p.enabled});await refresh();}
 if(b.dataset.editAccount){
   const account = state.accounts.find(a => a.id === b.dataset.editAccount);
   editForm.reset();
   editError.hidden = true;
   editForm.elements.id.value = account.id;
   editForm.elements.label.value = account.label;
   editForm.elements.carrier.value = account.carrier || '';
   editForm.elements.quota.value = account.quota / 1e9;
   editForm.elements.duration_hours.value = account.duration / 3600;
   showAssignedProfiles(account.carrier, account.profile_ids);
   $('edit-dialog').showModal();
 }
 if(b.dataset.accessState){
   b.disabled = true;
   try {
     await api('accounts/'+b.dataset.account,'PATCH',{access_state:b.dataset.accessState});
     await refresh();
   } finally { b.disabled = false; }
 }
 if(b.dataset.delete&&confirm('Delete this account and revoke its access? This cannot be undone.')){await api('accounts/'+b.dataset.delete,'DELETE');await refresh();}
}catch(error){notice(error.message);}});
async function initialize() {
  const epoch=sessionEpoch;
  try {
    const setup=await requestJson('/setup-status');
    if(setup.setup_required){
      $('login-panel').hidden=false;
      notice('First-time setup: open this service in Render → Environment. Add TPP_BOOTSTRAP_PASSWORD with a unique password of at least 14 characters, then save and redeploy. Sign in here as admin with that password.');
      return;
    }
    await refresh();
  } catch(e){if(epoch!==sessionEpoch)return;if(e.message!=='Sign in to continue')notice(friendlyError(e), true);}
}
$('retry-connect').onclick = () => {notice('Reconnecting…');initialize();};
view(currentView);initialize();
$('refresh-dashboard').onclick=()=>refresh().catch(e=>{syncStatus('stale');notice(friendlyError(e),true);});
setInterval(()=>{
  if(document.hidden||$('workspace').hidden)return;
  if(!refreshInFlight)refresh().catch(e=>{syncStatus('stale');notice('Live updates paused. Showing last confirmed data. '+friendlyError(e),true);});
},10000);
setInterval(()=>{if(lastSyncAt && Date.now()-lastSyncAt>25000 && !$('workspace').hidden)syncStatus('stale');},5000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!$('workspace').hidden)refresh().catch(()=>syncStatus('stale'));});


function checkImport(value) {
  let config;
  try { config = JSON.parse(value); }
  catch (_) {throw Error('Invalid JSON: paste the complete unlocked Xray configuration.');}
  if (!config || !Array.isArray(config.outbounds)) throw Error('Missing outbounds array.');
  const tunnels = config.outbounds.filter(o => o && ['vless','trojan'].includes(o.protocol));
  if (tunnels.length !== 1) throw Error('Use exactly one VLESS or Trojan outbound per profile.');
  const outbound = tunnels[0];
  if (outbound.protocol === 'vless') {
    const server = outbound.settings?.vnext?.[0];
    const uuid=server?.users?.[0]?.id;
    if (typeof server?.address !== 'string' || !server.address || server.address.startsWith('REPLACE_'))
      throw Error('VLESS server address is missing or still an example. Set settings.vnext[0].address to your server hostname or IP.');
    const port = typeof server.port === 'string' && /^[0-9]{1,5}$/.test(server.port.trim()) ? Number(server.port.trim()) : server.port;
    if (!Number.isInteger(port) || port < 1 || port > 65535)
      throw Error('VLESS server port must be a number from 1 to 65535, such as 443.');
    // Match the UUID forms accepted by Python uuid.UUID on the server.
    const uuidHex = typeof uuid === 'string' ? uuid.replaceAll('urn:', '').replaceAll('uuid:', '').replace(/^[{}]+|[{}]+$/g, '').replaceAll('-', '') : '';
    const textId = typeof uuid === 'string' && uuid.length > 0 && new TextEncoder().encode(uuid).length <= 30;
    if ((!textId && !/^[0-9a-f]{32}$/i.test(uuidHex)) || uuid.startsWith('REPLACE_'))
      throw Error('VLESS user ID must be your supplied UUID or text ID of 1 to 30 UTF-8 bytes. Replace any example value.');
    const serverName=outbound.streamSettings?.tlsSettings?.serverName;
    if (serverName && (typeof serverName !== 'string' || serverName.startsWith('REPLACE_')))
      throw Error('Replace the example TLS certificate hostname with the real server name.');
  }
  if (!['tcp','raw','ws',undefined].includes(outbound.streamSettings?.network) || outbound.streamSettings?.security !== 'tls')
    throw Error('Currently supported transports: TCP or WebSocket with TLS.');
  if (outbound.streamSettings.network === 'ws') {
    const ws=outbound.streamSettings.wsSettings ?? {}, path=ws.path ?? '/';
    if (typeof path !== 'string' || !path.startsWith('/') || path.length > 4096 || /[\x00-\x1f\x7f]/.test(path))
      throw Error('WebSocket path must start with / and contain no control characters.');
  }
  return outbound.protocol.toUpperCase();
}
$('vless-template').onclick = () => {
  const form=$('xray-form');
  if (form.elements.config.value.trim() && !confirm('Replace your current JSON with a VLESS example?')) return;
  form.elements.config.value = "{\n  \"dns\": {\n    \"servers\": [\n      \"1.1.1.1\"\n    ]\n  },\n  \"outbounds\": [\n    {\n      \"protocol\": \"vless\",\n      \"settings\": {\n        \"vnext\": [\n          {\n            \"address\": \"REPLACE_WITH_SERVER_HOST\",\n            \"port\": 443,\n            \"users\": [\n              {\n                \"id\": \"REPLACE_WITH_VLESS_UUID\",\n                \"encryption\": \"none\"\n              }\n            ]\n          }\n        ]\n      },\n      \"streamSettings\": {\n        \"network\": \"tcp\",\n        \"security\": \"tls\",\n        \"tlsSettings\": {\n          \"serverName\": \"REPLACE_WITH_CERTIFICATE_HOST\",\n          \"allowInsecure\": false\n        }\n      }\n    }\n  ]\n}";
  form.elements.allow_insecure.checked=false;
  $('import-feedback').textContent='Replace all example hostnames and the UUID with your actual supplier details. Keep TLS verification enabled.';
  form.elements.config.focus();
};
$('validate-import').onclick = () => {
  try {$('import-feedback').textContent=checkImport($('xray-form').elements.config.value)+' structure looks correct; the server validates it on save.';}
  catch(error) {$('import-feedback').textContent=error.message;}
};
function setImportMode(profile) {
  const form = $('xray-form');
  const replacing = Boolean(profile);
  const any = form.elements.carrier.querySelector('[value="Any"]');
  any.disabled = any.hidden = !replacing;
  if (!replacing) form.elements.carrier.value = 'MTN';
  $('replacement-enabled').hidden = !replacing;
  $('import-access').hidden = $('import-access').disabled = replacing;
  $('xray-title').textContent = replacing ? 'Replace imported profile' : 'Import connection JSON';
  $('import-submit').textContent = replacing ? 'Replace profile' : 'Import and generate code';
}
function resetImport() {
  $('xray-form').reset();
  $('xray-form').elements.id.value = '';
  setImportMode();
  $('import-feedback').textContent = '';
}
const importForm = $('xray-form');
const durationUnit = importForm.elements.unit;
durationUnit.onchange = () => {importForm.elements.duration.max = String(366 * 86400 / Number(durationUnit.value));};
$('xray-form').addEventListener('submit', e => {
  e.preventDefault();
  const form = e.target;
  busy(form, async () => {
    const data = new FormData(form);
    const id = data.get('id');
    checkImport(data.get('config'));
    const payload = {
      name: data.get('name'), carrier: data.get('carrier'), config: data.get('config'),
      allow_insecure: data.has('allow_insecure'), enabled: !id || data.has('enabled')
    };
    if (!id) {
      payload.access = {
        kind: data.get('kind'),
        duration_seconds: Number(data.get('duration')) * Number(data.get('unit')),
        quota_bytes: Math.round(Number(data.get('quota')) * Number(data.get('quota_unit')))
      };
    }
    const result = await api(id ? 'xray-profiles/'+id : 'xray-profiles/import-with-access', id ? 'PUT' : 'POST', payload);
    resetImport();
    durationUnit.onchange();
    if (!id) {
      $('code-value').textContent = result.code;
      $('new-code').hidden = false;
      $('new-code').scrollIntoView({behavior:'smooth', block:'nearest'});
    }
    notice(id ? 'Profile replaced.' : 'Profile imported. Copy the activation code below.');
    await refresh();
  });
});
$('xray-reset').onclick = () => {resetImport();durationUnit.onchange();};
setImportMode();

function editLocation(p){
 const dialog=document.createElement('dialog'),form=document.createElement('form');form.method='dialog';
 const title=document.createElement('h2');title.textContent='Server location and verification';form.append(title);
 const note=document.createElement('p');note.textContent='Verify the public exit through the actual tunnel. Record two independent location sources and provider information. Country is separate from carrier. Existing account profile assignments are managed under Access accounts.';form.append(note);
 const fields={display_name:'Server display name',country:'ISO country code (ZA for South Africa)',verified_at:'Verification date (YYYY-MM-DD)',exit_ip:'Public tunnel exit IP',evidence:'JSON evidence: source_1, source_2, provider, result'};
 for(const [key,label] of Object.entries(fields)){const l=document.createElement('label');l.textContent=label;const input=document.createElement(key==='evidence'?'textarea':'input');input.name=key;input.value=p.location?.[key]||(key==='display_name'?p.name:'');l.append(input);form.append(l);}
 const l=document.createElement('label'),conflict=document.createElement('input');conflict.type='checkbox';conflict.name='conflict';conflict.checked=!!p.location?.conflict;l.append(conflict,document.createTextNode(' Sources conflict — do not advertise a verified country'));form.append(l);
 const error=document.createElement('p');error.setAttribute('role','alert');form.append(error);
 const cancel=document.createElement('button');cancel.type='button';cancel.textContent='Cancel';cancel.onclick=()=>dialog.close();form.append(cancel);
 const save=document.createElement('button');save.type='submit';save.textContent='Save location';form.append(save);
 form.onsubmit=async e=>{e.preventDefault();save.disabled=true;try{const body={};for(const key of Object.keys(fields))body[key]=form.elements[key].value.trim();body.conflict=conflict.checked;await api('xray-profiles/'+p.id+'/location','PUT',body);dialog.close();await refresh();}catch(e){error.textContent=e.message;save.disabled=false;}};
 dialog.append(form);document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.showModal();
}


async function loadResellers(){
 const data=await api('resellers');
 $('reseller-list').innerHTML=data.resellers.map(r=>`<article class="partner-row"><div><strong>${escape(r.display_name)}</strong><p class="muted">${escape(r.username)} · ${r.used_slots} / ${r.account_limit} accounts · ${r.enabled?'Enabled':'Disabled'}</p></div><div class="row-actions"><button data-limit-reseller="${escape(r.id)}" data-limit="${r.account_limit}">Change limit</button><button data-toggle-reseller="${escape(r.id)}" data-enabled="${r.enabled?'1':'0'}">${r.enabled?'Disable':'Enable'}</button><button data-password-reseller="${escape(r.id)}">Reset password</button></div></article>`).join('')||'<div class="empty-state">No reseller accounts yet.</div>';
}
$('reseller-create').addEventListener('submit',async e=>{e.preventDefault();const f=e.target,d=Object.fromEntries(new FormData(f));d.account_limit=Number(d.account_limit);try{await api('resellers','POST',d);f.reset();notice('Reseller created. Share their sign-in details privately.');await loadResellers();}catch(err){notice(err.message);}});
$('reseller-list').addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;try{if(b.dataset.limitReseller){const value=prompt('New customer limit (1–200)',b.dataset.limit);if(value===null)return;await api('resellers/'+b.dataset.limitReseller,'PATCH',{account_limit:Number(value)});}else if(b.dataset.toggleReseller){await api('resellers/'+b.dataset.toggleReseller,'PATCH',{enabled:b.dataset.enabled!=='1'});}else if(b.dataset.passwordReseller){const p=prompt('New password (at least 14 characters)');if(p===null)return;await api('resellers/'+b.dataset.passwordReseller,'PATCH',{password:p});}await loadResellers();}catch(err){notice(err.message);}});
