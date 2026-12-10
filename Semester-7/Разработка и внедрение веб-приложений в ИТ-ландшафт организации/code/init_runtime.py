"""Generate private disposable lab credentials. Run before docker compose up."""
from pathlib import Path
import secrets,json,os,tempfile
r=Path(os.environ['LAB_RUNTIME_DIR']);r.mkdir(exist_ok=True,mode=0o700)
secret=secrets.token_urlsafe(32)
users=[{'username':n,'enabled':True,'email':n+'@example.invalid','emailVerified':True,'firstName':n,'lastName':'Demo','requiredActions':[],'credentials':[{'type':'password','value':secrets.token_urlsafe(20),'temporary':False}],'realmRoles':['portal-admin'] if n=='admin' else ['portal-user']} for n in ['learner','other','admin']]
realm={'realm':'minor','enabled':True,'sslRequired':'none','registrationAllowed':False,'roles':{'realm':[{'name':'portal-user'},{'name':'portal-admin'}]},'clients':[{'clientId':'minor-portal','enabled':True,'publicClient':False,'secret':secret,'standardFlowEnabled':True,'directAccessGrantsEnabled':False,'redirectUris':['http://localhost:18081/auth/callback'],'webOrigins':['http://localhost:18081'],'attributes':{'pkce.code.challenge.method':'S256'},'protocolMappers':[{'name':'realm roles in id token','protocol':'openid-connect','protocolMapper':'oidc-usermodel-realm-role-mapper','config':{'claim.name':'realm_access.roles','jsonType.label':'String','multivalued':'true','id.token.claim':'true','access.token.claim':'true'}}]}],'users':users}
for path,value in [(r/'realm.json',json.dumps(realm)),(r/'credentials.json',json.dumps({u['username']:u['credentials'][0]['value'] for u in users})),(r/'env','LAB_RUNTIME_DIR='+str(r)+'\nOIDC_CLIENT_SECRET='+secret+'\nKC_BOOTSTRAP_ADMIN_USERNAME=lab-admin\nKC_BOOTSTRAP_ADMIN_PASSWORD='+secrets.token_urlsafe(24)+'\n')]:
 path.write_text(value);os.chmod(path,0o600)
print('Private runtime files generated outside the repository:',r)
print('Start with: docker compose --env-file "$LAB_RUNTIME_DIR/env" up -d --build')
