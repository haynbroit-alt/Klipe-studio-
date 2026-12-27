import os
import unittest
from unittest.mock import patch
from cryptography.fernet import Fernet
from flask import Flask
import direct
from providers import ORIGIN


class Store:
    def __init__(self):
        self.keys={}
        self.proofs=set()
        self.last=None
    def __call__(self,op,**d):
        owner=d.get('owner')
        uid=d.get('id')
        space=[k for k,v in self.keys.items() if v['owner']==owner]
        if op=='access-exists':
            return dict(exists=bool(space))
        if op=='access-add' and space:
            return dict(added=False)
        if op in ('access-add','access-code'):
            for k in space:
                if self.keys[k]['kind']==d['kind']:
                    del self.keys[k]
            self.keys[uid]=d
            return dict(added=True)
        if op=='access-read':
            return dict(entry=self.keys.get(uid))
        if op=='access-use':
            if d['proof'] in self.proofs:
                return dict(valid=False)
            self.proofs.add(d['proof'])
            self.keys[uid]['counter']=d['counter']
            return dict(valid=True)
        if op=='list':
            self.last=owner
            return dict(accounts=[],jobs=[])
        raise AssertionError(op)


class Access(unittest.TestCase):
    def setUp(self):
        self.store=Store()
        self.headers={'Origin':ORIGIN,'X-Klipe':'studio'}
        self.app=Flask(__name__)
        ctx=patch.multiple(direct,AUTH='test',ROOT='mock',VAULT=Fernet(Fernet.generate_key()),queue=self.store)
        ctx.start()
        self.addCleanup(ctx.stop)
        direct.install_direct(self.app,{}, {}, None)
        self.client=self.app.test_client()

    def post(self,path,**data):
        return self.client.post('/api/'+path,headers=self.headers,json=data)

    def test_guest_upgrade_and_recovery(self):
        self.post('direct',op='list')
        guest=self.store.last
        cookie=self.client.get_cookie(direct.COOKIE).value
        response=self.post('access/issue')
        code=response.json['code']
        self.assertNotIn(code,str(self.store.keys))
        self.assertIn('no-store',response.headers['Cache-Control'])
        self.assertIn('HttpOnly',response.headers['Set-Cookie'])
        self.assertIsNone(self.client.get_cookie(direct.COOKIE))
        self.post('direct',op='list')
        self.assertEqual(self.store.last,guest)
        self.post('google/logout')
        self.client.set_cookie(direct.COOKIE,cookie,secure=True)
        self.assertEqual(self.post('direct',op='list').status_code,400)
        self.client=self.app.test_client()
        self.assertEqual(self.post('access/code',code=code.lower()).status_code,200)
        self.post('direct',op='list')
        self.assertEqual(self.store.last,guest)
        new=self.post('access/issue').json['code']
        self.post('google/logout')
        self.assertEqual(self.post('access/code',code=code).status_code,400)
        self.assertEqual(self.post('access/code',code=new).status_code,200)

    def test_authentication_requirements(self):
        self.assertEqual(self.client.post('/api/access/issue',json={}).status_code,403)
        self.assertEqual(self.post('access/finish',mode='create').status_code,400)
        opts=self.post('access/begin',mode='create').json
        self.assertEqual(opts['authenticatorSelection']['userVerification'],'required')
        self.assertEqual(opts['authenticatorSelection']['residentKey'],'required')
        self.assertEqual(self.post('access/finish',mode='login',credential={}).status_code,400)
        self.assertEqual(self.post('access/finish',mode='create',credential={}).status_code,400)
        self.assertFalse(self.store.keys)
        self.assertEqual(self.post('access/begin',mode='login').json['userVerification'],'required')
