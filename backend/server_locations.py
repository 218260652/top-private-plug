"""Location evidence extends existing profiles without changing customer access."""
import datetime
import ipaddress
import json
import re
from .store import Fault


def metadata(db, profiles):
    locations={r['profile']:dict(r) for r in db.execute('SELECT * FROM server_locations')}
    for p in profiles:
        value=locations.get(p['id'],{})
        p['location']={k:value.get(k,False if k=='conflict' else '') for k in ('display_name','country','verified_at','exit_ip','evidence','conflict')}
        p['location']['verified']=bool(value.get('country') and value.get('verified_at') and not value.get('conflict'))
    return profiles


def save(store, profile_id, data):
    fields=('display_name','country','verified_at','exit_ip','evidence','conflict')
    if set(data)!=set(fields) or type(data['conflict']) is not bool or any(not isinstance(data[k],str) for k in fields[:-1]):
        raise Fault('Provide complete server location information',422)
    if not 1<=len(data['display_name'].strip())<=80 or len(data['evidence'])>2000:
        raise Fault('Invalid server name or evidence length',422)
    if data['country'] and not re.fullmatch('[A-Z]{2}',data['country']):
        raise Fault('Use a two-letter ISO country code',422)
    if data['verified_at']:
        try:
            day=datetime.date.fromisoformat(data['verified_at'])
            if day>datetime.datetime.now(datetime.timezone.utc).date():raise ValueError()
            if not ipaddress.ip_address(data['exit_ip']).is_global:raise ValueError()
            evidence=json.loads(data['evidence'])
            if not isinstance(evidence,dict) or not all(isinstance(evidence.get(k),str) and evidence[k].strip() for k in ('source_1','source_2','provider','result')):raise ValueError()
        except (ValueError,TypeError):raise Fault('Verification requires a public tunnel exit IP, date and JSON evidence with source_1, source_2, provider, result',422)
    elif data['country'] or data['exit_ip']:
        raise Fault('Verify the tunnel exit before assigning a country',422)
    with store.db() as db:
        db.execute('BEGIN IMMEDIATE')
        endpoint=db.execute('SELECT p.server,p.port FROM profiles p JOIN xray_profiles x ON x.profile=p.id WHERE p.id=?',(profile_id,)).fetchone()
        if not endpoint:raise Fault('Imported profile not found',404)
        if data['verified_at'] and not data['conflict']:
            if data['display_name'].strip() in ('South Africa 1','South Africa 2') and data['country']!='ZA':raise Fault('South Africa labels require verified ZA exit evidence',422)
            for previous in db.execute("SELECT l.profile,l.display_name,l.exit_ip,p.server,p.port FROM server_locations l JOIN profiles p ON p.id=l.profile WHERE l.country<>'' AND l.verified_at<>'' AND l.conflict=0"):
                if previous['profile']!=profile_id and previous['display_name']!=data['display_name'].strip() and ((previous['server'],previous['port'])==(endpoint['server'],endpoint['port']) or previous['exit_ip']==data['exit_ip']):
                    raise Fault('This endpoint or exit IP already has a server name. Do not duplicate it under another location label.',422)
        # Evidence is invalidated when the endpoint is replaced (see xray.save).
        values=[data[k].strip() if isinstance(data[k],str) else int(data[k]) for k in fields]
        db.execute('INSERT INTO server_locations(profile,display_name,country,verified_at,exit_ip,evidence,conflict) VALUES(?,?,?,?,?,?,?) ON CONFLICT(profile) DO UPDATE SET display_name=excluded.display_name,country=excluded.country,verified_at=excluded.verified_at,exit_ip=excluded.exit_ip,evidence=excluded.evidence,conflict=excluded.conflict',(profile_id,*values))
        store.audit(db,'server_location_updated',profile_id)
    return store.get_profile(profile_id)
