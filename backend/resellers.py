"""Reseller accounts; all slot and ownership checks run server-side in one transaction."""
import re
import secrets
import uuid
from .store import Fault, digest, password_hash, password_ok

class Resellers:
    def __init__(self, store): self.store = store

    def create(self, data):
        username, password, name, limit = (data.get(k) for k in ('username','password','display_name','account_limit'))
        if not isinstance(username,str) or not re.fullmatch(r'[a-zA-Z0-9_.-]{3,40}', username): raise Fault('Username must contain 3–40 letters, numbers, dots, hyphens or underscores')
        if not isinstance(password,str) or not 14 <= len(password) <= 200: raise Fault('Password must contain at least 14 characters')
        if not isinstance(name,str) or not 1 <= len(name.strip()) <= 80: raise Fault('Enter a reseller name')
        if type(limit) is not int or not 1 <= limit <= 200: raise Fault('Customer limit must be between 1 and 200')
        rid=str(uuid.uuid4())
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM resellers WHERE username=?',(username,)).fetchone(): raise Fault('Username already exists',409)
            db.execute('INSERT INTO resellers(id,username,password,display_name,account_limit,enabled,created) VALUES(?,?,?,?,?,1,?)',(rid,username,password_hash(password),name.strip(),limit,self.store.now()))
            self.store.audit(db,'reseller_created',rid,name.strip())
        return {'id':rid,'username':username,'display_name':name.strip(),'account_limit':limit,'enabled':True}

    def count(self,db,rid):
        return db.execute('SELECT COUNT(*) AS n FROM reseller_accounts r JOIN accounts a ON a.id=r.account WHERE r.reseller=? AND a.deleted=0 AND (a.expires IS NULL OR a.expires>?)',(rid,self.store.now())).fetchone()['n']

    def listing(self):
        with self.store.db() as db:
            rows=list(db.execute('SELECT id,username,display_name,account_limit,enabled,created FROM resellers ORDER BY created DESC'))
            return [dict(r,used_slots=self.count(db,r['id'])) for r in rows]

    def edit(self,rid,data):
        if not data or set(data)-{'display_name','account_limit','enabled','password'}: raise Fault('Invalid reseller update')
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM resellers WHERE id=?',(rid,)).fetchone(): raise Fault('Reseller not found',404)
            if 'account_limit' in data:
                n=data['account_limit']
                if type(n) is not int or not 1<=n<=200: raise Fault('Customer limit must be between 1 and 200')
                if n<self.count(db,rid): raise Fault('Limit cannot be lower than current customer count',409)
                db.execute('UPDATE resellers SET account_limit=? WHERE id=?',(n,rid))
            if 'enabled' in data:
                if type(data['enabled']) is not bool: raise Fault('Invalid reseller status')
                db.execute('UPDATE resellers SET enabled=? WHERE id=?',(int(data['enabled']),rid))
                if not data['enabled']: db.execute('DELETE FROM reseller_sessions WHERE reseller=?',(rid,))
            if 'display_name' in data:
                name=data['display_name']
                if not isinstance(name,str) or not 1<=len(name.strip())<=80: raise Fault('Invalid reseller name')
                db.execute('UPDATE resellers SET display_name=? WHERE id=?',(name.strip(),rid))
            if 'password' in data:
                p=data['password']
                if not isinstance(p,str) or not 14<=len(p)<=200: raise Fault('Password must contain at least 14 characters')
                db.execute('UPDATE resellers SET password=? WHERE id=?',(password_hash(p),rid))
                db.execute('DELETE FROM reseller_sessions WHERE reseller=?',(rid,))
            self.store.audit(db,'reseller_updated',rid,','.join(sorted(data)))
        return {'ok':True}

    def login(self,username,password):
        if not isinstance(username,str) or not isinstance(password,str) or len(password)>200: raise Fault('Invalid sign-in details',401)
        with self.store.db() as db:
            row=db.execute('SELECT * FROM resellers WHERE username=?',(username,)).fetchone()
            encoded=row['password'] if row else password_hash('unused-random-fallback')
            if not password_ok(password,encoded) or not row or not row['enabled']: raise Fault('Invalid sign-in details',401)
            token=secrets.token_urlsafe(32)
            db.execute('INSERT INTO reseller_sessions VALUES(?,?,?)',(digest(token),row['id'],self.store.now()+28800))
            self.store.audit(db,'reseller_login',row['id'])
            return token

    def auth(self,token):
        with self.store.db() as db:
            row=db.execute('SELECT r.id FROM resellers r JOIN reseller_sessions s ON s.reseller=r.id WHERE s.hash=? AND s.expires>? AND r.enabled=1',(digest(token),self.store.now())).fetchone()
            if not row: raise Fault('Sign in to continue',401)
            return row['id']

    def logout(self,token):
        with self.store.db() as db: db.execute('DELETE FROM reseller_sessions WHERE hash=?',(digest(token),))

    def state(self,rid):
        with self.store.db() as db:
            r=db.execute('SELECT id,display_name,account_limit FROM resellers WHERE id=? AND enabled=1',(rid,)).fetchone()
            if not r: raise Fault('Sign in to continue',401)
            ids={x['account'] for x in db.execute('SELECT account FROM reseller_accounts WHERE reseller=?',(rid,))}
            count=self.count(db,rid)
        safe_fields={'id','label','kind','duration','quota','used','activated','expires','suspended','created','carrier','device_limit','device_count','remaining_bytes','status','server_time','registered_devices','connected_devices','last_seen_at','presence_window_seconds','uploaded_bytes','downloaded_bytes','online'}
        accounts=[{k:v for k,v in a.items() if k in safe_fields} for a in self.store.accounts() if a['id'] in ids]
        return {'name':r['display_name'],'limit':r['account_limit'],'used_slots':count,'accounts':accounts}

    def issue(self,rid,data):
        if set(data)-{'label','carrier','kind','duration_seconds','quota_bytes'}: raise Fault('Invalid account request')
        carrier=data.get('carrier')
        if carrier not in self.store.NETWORKS: raise Fault('Choose a network')
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            r=db.execute('SELECT account_limit,enabled FROM resellers WHERE id=?',(rid,)).fetchone()
            if not r or not r['enabled']: raise Fault('Reseller is disabled',403)
            if self.count(db,rid)>=r['account_limit']: raise Fault('Customer limit reached',409)
            # Owner-selected direct profile; never assign unrelated customer profiles.
            # Test instances may supply their own explicit profile ID.
            import os
            selected = os.environ.get('RESELLER_MTN_PROFILE_ID', '')
            if carrier != 'MTN' or not selected:
                raise Fault('Only the owner-selected MTN connection is available',409)
            profiles=[p['id'] for p in db.execute("SELECT p.id FROM profiles p JOIN xray_profiles x ON x.profile=p.id WHERE p.enabled=1 AND p.carrier='MTN' AND p.id=?",(selected,))]
            if not profiles: raise Fault('No connection is available for this network. Contact the administrator.',409)
            result=self.store.issue(dict(data,profile_ids=profiles[:20]),connection=db)
            db.execute('INSERT INTO reseller_accounts(account,reseller) VALUES(?,?)',(result['account']['id'],rid))
            self.store.audit(db,'reseller_code_created',rid,result['account']['id'])
            result['account'].pop('profile_ids',None)
            return result

    def update(self,rid,aid,data):
        allowed={'label','access_state','quota_bytes','extend_seconds','reset_device'}
        if not data or set(data)-allowed: raise Fault('Invalid customer update')
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT a.expires FROM accounts a JOIN reseller_accounts r ON r.account=a.id JOIN resellers s ON s.id=r.reseller WHERE a.id=? AND r.reseller=? AND a.deleted=0 AND s.enabled=1',(aid,rid)).fetchone()
            if not row: raise Fault('Account not found',404)
            if 'extend_seconds' in data and row['expires'] is not None and row['expires']<=self.store.now():
                limit=db.execute('SELECT account_limit FROM resellers WHERE id=?',(rid,)).fetchone()['account_limit']
                if self.count(db,rid)>=limit: raise Fault('Customer limit reached; free a place before renewing',409)
            result=self.store.update_account(aid,data,connection=db)
            self.store.audit(db,'reseller_account_updated',rid,aid)
            result.pop('profile_ids',None)
            return result

    def delete(self,rid,aid):
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT a.id FROM accounts a JOIN reseller_accounts r ON r.account=a.id JOIN resellers s ON s.id=r.reseller WHERE a.id=? AND r.reseller=? AND a.deleted=0 AND s.enabled=1',(aid,rid)).fetchone()
            if not row: raise Fault('Account not found',404)
            db.execute('UPDATE accounts SET deleted=1,suspended=1,label=? WHERE id=?',('Deleted account',aid))
            for table in ['tokens','tickets','sessions','trial_tokens','trial_xray_sessions','trial_devices']: db.execute('DELETE FROM '+table+' WHERE account=?',(aid,))
            self.store.audit(db,'reseller_account_deleted',rid,aid)
        return {'ok':True}
