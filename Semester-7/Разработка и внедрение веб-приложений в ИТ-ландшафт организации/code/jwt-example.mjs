import crypto from 'node:crypto';
import fs from 'node:fs';
const {privateKey,publicKey}=crypto.generateKeyPairSync('rsa',{modulusLength:2048});
const now=Math.floor(Date.now()/1000),claims={iss:'https://idp.example.invalid/realm',sub:'synthetic-learner',aud:'minor-portal',iat:now,exp:now+300,nonce:'synthetic-lab-transaction'};
const enc=x=>Buffer.from(JSON.stringify(x)).toString('base64url');
const input=enc({alg:'RS256',typ:'JWT'})+'.'+enc(claims);
const signature=crypto.sign('RSA-SHA256',Buffer.from(input),privateKey);
fs.writeFileSync('../evidence/jwt-claims.json',JSON.stringify({claims,signature_valid:crypto.verify('RSA-SHA256',Buffer.from(input),publicKey,signature),note:'Key and signed token intentionally not persisted.'},null,2));
console.log('Synthetic JWT signed, decoded and verified locally; claims saved without keys/tokens.');
