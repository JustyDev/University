import {test} from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import {verifyIdToken} from '../server.mjs';
const {privateKey,publicKey}=crypto.generateKeyPairSync('rsa',{modulusLength:2048});
const jwk={...publicKey.export({format:'jwk'}),kid:'test',use:'sig',alg:'RS256'};
const expected={issuer:'https://idp.invalid/realm',audience:'portal',nonce:'test-nonce',now:1000};
function sign(overrides={},head={}){const enc=o=>Buffer.from(JSON.stringify(o)).toString('base64url');const h=enc({alg:'RS256',kid:'test',...head}),p=enc({iss:expected.issuer,aud:'portal',sub:'synthetic-user',exp:1100,iat:900,nonce:expected.nonce,...overrides});return h+'.'+p+'.'+crypto.sign('RSA-SHA256',Buffer.from(h+'.'+p),privateKey).toString('base64url');}
test('valid signed OIDC token',()=>assert.equal(verifyIdToken(sign(),[jwk],expected).sub,'synthetic-user'));
for(const [name,claims]of [['issuer',{iss:'evil'}],['audience',{aud:'other'}],['expiry',{exp:999}],['nonce',{nonce:'wrong'}],['subject',{sub:''}],['nbf',{nbf:9999}],['multi audience azp',{aud:['portal','other'],azp:'other'}]])test('reject '+name,()=>assert.throws(()=>verifyIdToken(sign(claims),[jwk],expected)));
test('reject modified signature',()=>{const t=sign().split('.');const s=Buffer.from(t[2],'base64url');s[0]^=1;t[2]=s.toString('base64url');assert.throws(()=>verifyIdToken(t.join('.'),[jwk],expected));});
test('reject unsigned algorithm',()=>assert.throws(()=>verifyIdToken(sign({},{alg:'none'}),[jwk],expected)));
