import json, tempfile, unittest
from pathlib import Path
from backend import Backend, ROOT

class BackendTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.b=Backend(Path(self.tmp.name)/'test.sqlite')
        self.b.bootstrap('test-password-123')
        self.a=self.b.login('admin','test-password-123')
        self.b.import_sources(self.a,ROOT/'sources/Bedside_Buddy_Validated_Master.csv',ROOT/'sources/Bedside_Buddy_Content_Library.json')
        for uid,role,pid in [('p','patient','100001'),('q','patient','100002'),('s','staff',None),('f','family',None)]:
            self.b.create_user(self.a,uid,role,'test-password-123',pid)
        self.b.assign_staff(self.a,'s','100001')
        self.p=self.b.login('p','test-password-123'); self.s=self.b.login('s','test-password-123'); self.f=self.b.login('f','test-password-123')
    def tearDown(self):
        self.b.close(); self.tmp.cleanup()
    def test_import_roundtrip_idempotent(self):
        self.assertEqual(self.b.db.execute('select count(*) from patients').fetchone()[0],100)
        self.assertEqual(len(self.b.profile(self.p,'100001')),43)
        self.assertEqual(self.b.db.execute('select count(*) from content_catalog').fetchone()[0],34)
        self.assertFalse(self.b.import_sources(self.a,ROOT/'sources/Bedside_Buddy_Validated_Master.csv',ROOT/'sources/Bedside_Buddy_Content_Library.json'))
    def test_authentication_and_logout(self):
        with self.assertRaises(PermissionError): self.b.login('p','wrong')
        with self.assertRaises(PermissionError): self.b.profile('forged','100001')
        self.b.logout(self.p)
        with self.assertRaises(PermissionError): self.b.profile(self.p,'100001')
    def test_patient_isolation_and_roles(self):
        with self.assertRaises(PermissionError): self.b.profile(self.p,'100002')
        with self.assertRaises(PermissionError): self.b.queue(self.p)
        with self.assertRaises(PermissionError): self.b.create_user(self.p,'evil','staff','test-password-123')
        with self.assertRaises(ValueError): self.b.bootstrap('test-password-123')
    def test_request_workflow(self):
        rid=self.b.request(self.p,'100001','Please bring a blanket','routine')
        self.assertEqual(self.b.queue(self.s)[0]['id'],rid)
        with self.assertRaises(PermissionError): self.b.acknowledge(self.p,rid,'fake')
        self.b.acknowledge(self.s,rid,'Demo acknowledgement')
        self.assertEqual(self.b.queue(self.s)[0]['status'],'acknowledged')
        self.b.acknowledge(self.s,rid,'Demo resolution',True)
        self.assertEqual(self.b.queue(self.s)[0]['status'],'resolved')
        with self.assertRaises(ValueError): self.b.acknowledge(self.s,rid,'again')
    def test_family_grant_revoke(self):
        with self.assertRaises(PermissionError): self.b.profile(self.f,'100001')
        self.b.family_permission(self.p,'100001','f',True)
        with self.assertRaises(PermissionError):self.b.profile(self.f,'100001')
        permission=self.b.patient_state(self.p)['permissions'][0]
        self.b.review_family(self.s,'100001','f','approved','Identity and consent checked',permission['revision'])
        self.assertEqual(set(self.b.profile(self.f,'100001')),{'id','name'})
        self.b.family_permission(self.p,'100001','f',False)
        with self.assertRaises(PermissionError): self.b.profile(self.f,'100001')
    def test_entertainment_gates(self):
        self.assertEqual(self.b.content(self.p,'100001','joke','adult'),[])
        self.b.set_preference(self.p,'100001','entertainment_permission','yes')
        self.assertEqual(len(self.b.content(self.p,'100001','joke','adult')),6)
        self.assertEqual(self.b.content(self.p,'100001','joke','unknown'),[])
        request = self.b.request(self.p, '100001', 'demo priority request', 'prompt')
        for kind in ('joke', 'story'):
            self.assertTrue(self.b.content(self.p, '100001', kind, 'adult'))
        self.b.acknowledge(self.s, request, 'Received')
        for kind in ('joke', 'story'):
            choices = self.b.content(self.p, '100001', kind, 'adult', explain=True)
            self.assertTrue(choices['items'])
            self.assertIsNone(choices['reason'])
        self.b.set_preference(self.p, '100001', 'entertainment_permission', 'no')
        self.assertEqual(self.b.content(self.p, '100001', 'story', 'adult', explain=True),
                         {'items': [], 'reason': 'permission'})
    def test_validation_and_audit(self):
        with self.assertRaises(ValueError): self.b.request(self.p,'100001','x','bad')
        with self.assertRaises(ValueError): self.b.request(self.p,'100001','')
        self.b.interact(self.p,'100001',"It's a demo; DROP TABLE patients;")
        self.assertEqual(self.b.db.execute('select count(*) from patients').fetchone()[0],100)
        self.assertGreater(self.b.db.execute('select count(*) from audit_logs').fetchone()[0],0)
    def test_rollback_invalid_import(self):
        bad=Path(self.tmp.name)/'bad.csv'; bad.write_text('Patient ID\n1\n')
        with self.assertRaises(ValueError): self.b.import_sources(self.a,bad,ROOT/'sources/Bedside_Buddy_Content_Library.json')
        self.assertEqual(self.b.db.execute('select count(*) from imports').fetchone()[0],1)

    def test_unassigned_staff_cannot_read_or_review(self):
        self.b.create_user(self.a,'unassigned','staff','test-password-123')
        other=self.b.login('unassigned','test-password-123')
        self.b.family_permission(self.p,'100001','f',True)
        for action in [lambda:self.b.profile(other,'100001'),lambda:self.b.staff_dashboard(other,'100001'),lambda:self.b.review_family(other,'100001','f','approved','Not allowed',1)]:
            with self.assertRaises(PermissionError):action()
        self.assertEqual(self.b.staff_patients(other),[])
        request=self.b.request(self.p,'100001','Blanket')
        self.assertEqual(self.b.queue(other),[])
        with self.assertRaises(PermissionError):self.b.acknowledge(other,request,'No access')

    def test_staff_cannot_override_withdrawn_consent_or_stale_review(self):
        self.b.family_permission(self.p,'100001','f',True)
        revision=self.b.patient_state(self.p)['permissions'][0]['revision']
        self.b.family_permission(self.p,'100001','f',False)
        with self.assertRaises(ValueError):self.b.review_family(self.s,'100001','f','approved','Stale',revision)
        self.b.family_permission(self.p,'100001','f',True)
        with self.assertRaises(ValueError):self.b.review_family(self.s,'100001','f','approved','Old consent',revision)
        self.assertEqual(self.b.family_state(self.f),[])

    def test_staff_denial_and_revocation(self):
        self.b.family_permission(self.p,'100001','f',True)
        revision=self.b.patient_state(self.p)['permissions'][0]['revision']
        self.b.review_family(self.s,'100001','f','denied','Verification incomplete',revision)
        self.assertEqual(self.b.family_state(self.f),[])
        self.b.family_permission(self.p,'100001','f',True)
        revision=self.b.patient_state(self.p)['permissions'][0]['revision']
        self.b.review_family(self.s,'100001','f','approved','Verification completed',revision)
        self.assertEqual(len(self.b.family_state(self.f)),1)
        revision=self.b.patient_state(self.p)['permissions'][0]['revision']
        self.b.review_family(self.s,'100001','f','revoked','Access no longer needed',revision)
        self.assertEqual(self.b.family_state(self.f),[])
        self.assertEqual(len(self.b.staff_dashboard(self.s,'100001')['family_reviews']),3)

    def test_patient_and_family_cannot_approve_or_read_staff_dashboard(self):
        self.b.family_permission(self.p,'100001','f',True)
        for token in [self.p,self.f]:
            with self.assertRaises(PermissionError):self.b.review_family(token,'100001','f','approved','Not staff',1)
            with self.assertRaises(PermissionError):self.b.staff_dashboard(token,'100001')

    def test_staff_dashboard_and_activity_pagination(self):
        self.b.set_preference(self.p,'100001','preferred_activity','Reading')
        self.b.interact(self.p,'100001','A saved patient note')
        for i in range(60):self.b.record_dashboard(self.p,'chat_user',{'text':'Message '+str(i)})
        page=self.b.staff_dashboard(self.s,'100001')
        self.assertEqual(page['preferences']['preferred_activity'],'Reading')
        self.assertEqual(page['notes'][0]['text'],'A saved patient note')
        self.assertEqual(len(page['activity']),50)
        older=self.b.staff_dashboard(self.s,'100001',page['next_before'])
        self.assertFalse(set(e['id'] for e in page['activity'])&set(e['id'] for e in older['activity']))
        self.assertEqual(len(older['activity']),12)
        self.assertIsNone(older['next_before'])
        with self.assertRaises(PermissionError):self.b.staff_dashboard(self.s,'100002')

    def test_assignment_revocation_is_immediate(self):
        self.assertTrue(self.b.staff_dashboard(self.s,'100001'))
        self.b.assign_staff(self.a,'s','100001',False)
        with self.assertRaises(PermissionError):self.b.staff_dashboard(self.s,'100001')
        with self.assertRaises(PermissionError):self.b.assign_staff(self.s,'s','100001')

    def test_sessions_expire_and_password_attempts_are_limited(self):
        from unittest.mock import patch
        import time
        self.b.session_times[self.p]=(time.monotonic()-901,time.monotonic()-901)
        with self.assertRaises(PermissionError):self.b.patient_state(self.p)
        for i in range(5):
            with self.assertRaises(PermissionError):self.b.login('q','incorrect-password')
        with self.assertRaises(PermissionError):self.b.login('q','test-password-123')
        self.b.failed_logins['q']=[time.monotonic()-301]
        self.assertTrue(self.b.login('q','test-password-123'))

    def test_legacy_patient_grants_require_staff_review(self):
        import sqlite3
        path=Path(self.tmp.name)/'legacy.sqlite'
        connection=sqlite3.connect(path);self.b.db.backup(connection)
        connection.execute('DROP TABLE family_permissions')
        connection.execute('CREATE TABLE family_permissions(patient_id TEXT,family_id TEXT,granted INTEGER,updated_at TEXT,PRIMARY KEY(patient_id,family_id))')
        connection.execute("INSERT INTO family_permissions VALUES('100001','f',1,CURRENT_TIMESTAMP)")
        connection.commit();connection.close()
        migrated=Backend(path)
        try:
            family=migrated.login('f','test-password-123')
            self.assertEqual(migrated.family_state(family),[])
            self.assertEqual(migrated.db.execute('SELECT review_status FROM family_permissions').fetchone()[0],'pending')
        finally:migrated.close()

if __name__=='__main__': unittest.main()

