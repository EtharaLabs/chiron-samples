#!/usr/bin/env python3
"""Compare selected read-only HTTP requests against two already-running applications.
Usage: python3 scripts/compare.py http://localhost:8081/folding http://localhost:8080/folding
"""
import urllib.request as http,urllib.error,sys
class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self,*args): return None
opener=http.build_opener(NoRedirect)
def request(base,path,method,body,headers):
    try:
        response=opener.open(http.Request(base+path,method=method,data=body,headers=headers))
    except urllib.error.HTTPError as error:
        response=error
    ignored={'date','connection','keep-alive'}
    headers={k.lower():v for k,v in response.headers.items() if k.lower() not in ignored}
    # Relative time changes between sequential requests; check cache directives independently.
    if 'cache-control' in headers:
        import re
        headers['cache-control']=re.sub(r'max-age=\d+','max-age=<clock>',headers['cache-control'])
    return response.status,headers,response.read()
cases=[]
for path in ['/hardware','/hardware/fields','/hardware/0','/hardware/id','/teams','/teams/0','/users','/users/0','/stats','/stats/leaderboard','/stats/category','/login/admin','/invalid']:
    for method in ['GET','HEAD','OPTIONS','PUT']:
        cases.append((path,method,None,{}))
for body in [b'',b'null',b'{}',b'[]',b'1',b'"abc"',b'{',b'{} {}']:
    cases.append(('/login/admin','POST',body,{'Content-Type':'application/json'}))
failed=0
for case in cases:
    original=request(sys.argv[1],*case); migrated=request(sys.argv[2],*case)
    if original!=migrated:
        failed+=1
        print(case, '\n original:', original,'\n migrated:',migrated)
print(f'{len(cases)-failed} matched; {failed} differed')
sys.exit(bool(failed))
