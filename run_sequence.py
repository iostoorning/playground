import urllib.request
import urllib.parse
import json

base = 'http://localhost:8000'

def http_request(method, path, data=None, headers=None):
    url = base + path
    h = headers.copy() if headers else {}
    body = None
    if data is not None and method in ('POST', 'PUT'):
        ctype = h.get('Content-Type', '').lower()
        if ctype == 'application/json':
            if not isinstance(data, str):
                body = json.dumps(data).encode('utf-8')
            else:
                body = data.encode('utf-8')
        else:
            # default to form-encoded for dicts
            if isinstance(data, dict):
                body = urllib.parse.urlencode(data).encode('utf-8')
                if 'Content-Type' not in h:
                    h['Content-Type'] = 'application/x-www-form-urlencoded'
            else:
                body = data.encode('utf-8')
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            text = resp.read().decode('utf-8')
            return resp.getcode(), text
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8')
    except Exception as e:
        return None, str(e)

print('1) Admin login')
code, text = http_request('POST','/admin/login', data={'username':'admin','password':'admin'})
print(code, text)
if code!=200:
    raise SystemExit('admin login failed')
token = json.loads(text)['access_token']
headers = {'Authorization': f'Bearer {token}'}

print('\n2) Create tour')
code, text = http_request('POST','/admin/tours', data={'name':'Coastal Trip','path_distance':'120','description':'Scenic coastal tour'}, headers=headers)
print(code, text)
if code!=200:
    raise SystemExit('create tour failed')
tour_id = json.loads(text).get('tour_id')

print('\n3) List tours')
code, text = http_request('GET','/tours')
print(code, text)

print('\n4) Create driver')
# create driver via JSON endpoint: send form-encoded is okay too; server expects JSON but accepts body
code, text = http_request('POST','/drivers', data={'username': 123456}, headers={'Content-Type': 'application/json'})
print(code, text)
if code not in (200,201):
    raise SystemExit('create driver failed')
driver_id = json.loads(text).get('driver_id')

print('\n5) Create customer')
code, text = http_request('POST','/customers', data={'phone_number': '+79991234567', 'username':'ivan'}, headers={'Content-Type': 'application/json'})
print(code, text)
if code not in (200,201):
    raise SystemExit('create customer failed')
customer_id = json.loads(text).get('customer_id')

print('\n6) Create offer by driver')
form = {'tour_id': str(tour_id), 'meeting_time': '12:30:00', 'meeting_place': 'Station', 'price': '1500.00', 'seats': '2'}
code, text = http_request('POST', f'/drivers/{driver_id}/offers', data=form)
print(code, text)
if code!=200:
    raise SystemExit('create offer failed')
offer_id = json.loads(text).get('offer_id')

print('\n7) List offers')
code, text = http_request('GET','/offers')
print(code, text)

print('\n8) Book offer')
code, text = http_request('POST', f'/offers/{offer_id}/book', data={'customer_id': str(customer_id)})
print(code, text)

print('\n9) Admin: view ActiveTour entries')
code, text = http_request('GET', '/admin/db/ActiveTour', headers=headers)
print(code, text)

print('\nSequence complete')
