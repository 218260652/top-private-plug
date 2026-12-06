"""Offline Xray gateway configuration prototype; not connected to production.

The gateway forwards through one owner-supplied, verified-TLS outbound. It
never returns that outbound to a client. Authentication and usage accounting
must be connected to a live control plane before this can be deployed.
"""
import copy
import ipaddress
import re
import uuid
from .store import Fault
from . import xray

_PRIVATE_DESTINATIONS = [
    '0.0.0.0/8', '10.0.0.0/8', '100.64.0.0/10', '127.0.0.0/8',
    '169.254.0.0/16', '172.16.0.0/12', '192.0.0.0/24', '192.168.0.0/16',
    '198.18.0.0/15', '224.0.0.0/4', '240.0.0.0/4',
    '::/128', '::1/128', 'fc00::/7', 'fe80::/10', 'ff00::/8',
]


def _public_hostname(value):
    xray.host(value)
    if value.endswith('.') or len(value.split('.')) < 2 or value.lower().endswith(('.local', '.internal', '.localhost', '.invalid')):
        raise Fault('Gateway needs a public hostname')
    try:
        address=ipaddress.ip_address(value)
    except ValueError:
        return value.lower()
    if not address.is_global:
        raise Fault('Gateway needs a public hostname')
    return str(address)


def _credentials(customers):
    if not isinstance(customers, list) or not 1 <= len(customers) <= 10000:
        raise Fault('Provide 1 to 10000 customer credentials')
    result=[]
    used_ids=set(); used_accounts=set()
    for customer in customers:
        if not isinstance(customer,dict) or set(customer)!={'account_id','client_id'}:
            raise Fault('Invalid customer credential')
        try:
            account=str(uuid.UUID(customer['account_id']))
            client=str(uuid.UUID(customer['client_id']))
        except (ValueError,TypeError,AttributeError):
            raise Fault('Invalid customer credential') from None
        if uuid.UUID(client).version != 4:
            raise Fault('Customer credentials must be randomly generated UUIDv4 values')
        if account in used_accounts or client in used_ids or account==client:
            raise Fault('Each customer must have a distinct credential')
        used_accounts.add(account); used_ids.add(client)
        result.append({'id':client,'email':'customer-'+account,'level':0})
    return result


def build_gateway(upstream,customers,hostname,local_port=18080,path='/data-saver'):
    """Return gateway JSON, never an app config. Behind an authenticated TLS proxy.

    Trusted reverse proxy terminates public TLS and forwards only the designated
    WebSocket path to loopback. The stats API also listens on loopback only.
    """
    hostname=_public_hostname(hostname)
    if type(local_port) is not int or not 1024<=local_port<=65535 or local_port==18081:
        raise Fault('Choose a safe local listening port')
    if not isinstance(path,str) or not re.fullmatch(r'/[A-Za-z0-9/_-]{1,100}',path):
        raise Fault('Invalid gateway path')
    normalized,_,_,_,insecure=xray.normalize(upstream,allow_insecure=False)
    if insecure:
        raise Fault('Gateway supplier TLS must be verified')
    clients=_credentials(customers)
    # Keep the entire normalized proxy chain and DNS policy, but never the
    # Android tun inbound. Rules refer only to the local gateway inbound.
    outbounds=copy.deepcopy(normalized['outbounds'])
    if any(o.get('protocol')=='freedom' for o in outbounds):
        raise Fault('Direct outbound is not allowed in the supplier chain')
    return {
        'log':{'loglevel':'warning'},
        'inbounds':[
            {'tag':'customer-in','listen':'127.0.0.1','port':local_port,'protocol':'vless',
             'settings':{'decryption':'none','clients':clients},
             'streamSettings':{'network':'ws','wsSettings':{'path':path}}},
            {'tag':'api-in','listen':'127.0.0.1','port':18081,'protocol':'dokodemo-door',
             'settings':{'address':'127.0.0.1'}}],
        'api':{'tag':'api','services':['StatsService']},
        'stats':{},
        'policy':{'levels':{'0':{'statsUserUplink':True,'statsUserDownlink':True}}},
        'outbounds':outbounds,
        'routing':{'domainStrategy':'IPIfNonMatch','rules':[
            {'type':'field','inboundTag':['api-in'],'outboundTag':'api'},
            {'type':'field','inboundTag':['customer-in'],'ip':_PRIVATE_DESTINATIONS,'outboundTag':'block'},
            {'type':'field','inboundTag':['customer-in'],'network':'tcp,udp','outboundTag':'trojan'}]}}


def build_client(hostname,client_id,path='/data-saver',port=443):
    """Return only a gateway-facing outbound. No supplier configuration is used."""
    hostname=_public_hostname(hostname);port=xray.port(port)
    if not isinstance(path,str) or not re.fullmatch(r'/[A-Za-z0-9/_-]{1,100}',path):
        raise Fault('Invalid gateway path')
    try: client=str(uuid.UUID(client_id))
    except (ValueError,TypeError,AttributeError): raise Fault('Invalid customer credential') from None
    if uuid.UUID(client).version != 4: raise Fault('Customer credential must be random')
    return {'tag':'gateway','protocol':'vless',
            'settings':{'vnext':[{'address':hostname,'port':port,'users':[{'id':client,'encryption':'none'}]}]},
            'streamSettings':{'network':'ws','security':'tls','tlsSettings':{'serverName':hostname,'minVersion':'1.2','allowInsecure':False},
                              'wsSettings':{'path':path,'headers':{'Host':hostname}}}}
