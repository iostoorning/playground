import urllib.parse, urllib.request, json
url='http://localhost:8000/auth/register'
data={'user_type':'driver','username':'888888','password':'secret'}
body=urllib.parse.urlencode(data).encode()
req=urllib.request.Request(url,data=body,method='POST')
with urllib.request.urlopen(req,timeout=10) as r:
    print(r.status)
    print(r.read().decode())
