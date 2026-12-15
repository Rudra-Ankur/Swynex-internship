import unittest
from workflow import *

def mk(**k): return Candidate(**{"id": "T", "name": "A", "email": "a@b.co", **k})

class T(unittest.TestCase):
    def test_happy_path(self):
        c = mk(screening_score=80, interview_score=90, offer_accepted=True); run(c)
        self.assertEqual([e["to"] for e in c.audit], ["APPLIED","SCREENING","SHORTLISTED","INTERVIEW","OFFER","HIRED"])
        self.assertEqual(c.audit[-1]["actor"], "candidate")
    def test_low_screening_rejected(self):
        c = mk(screening_score=10); run(c); self.assertEqual(c.status, "REJECTED")
    def test_low_interview_rejected(self):
        c = mk(screening_score=80, interview_score=10); run(c); self.assertEqual(c.status, "REJECTED")
    def test_bad_email_rejected(self):
        c = mk(email="bad"); run(c); self.assertEqual(c.status, "REJECTED")
    def test_pending_when_data_missing(self):
        c = mk(screening_score=80); run(c); self.assertEqual((c.status, c.pending), ("SHORTLISTED", "interview_score"))
    def test_offer_declined_is_withdrawn(self):
        c = mk(screening_score=80, interview_score=90, offer_accepted=False); run(c); self.assertEqual(c.status, "WITHDRAWN")
    def test_illegal_skip(self):
        with self.assertRaises(IllegalTransition): mk().move("OFFER")
    def test_terminal_is_final(self):
        c = mk(screening_score=1); run(c)
        with self.assertRaises(IllegalTransition): c.move("SCREENING")
    def test_reason_required(self):
        with self.assertRaises(GuardFailed): mk().move("REJECTED")
    def test_guard_blocks_shortlist(self):
        c = mk(screening_score=10); c.move("SCREENING", "x")
        with self.assertRaises(GuardFailed): c.move("SHORTLISTED")
    def test_candidate_cannot_shortlist(self):
        c = mk(screening_score=80); c.move("SCREENING", "x")
        with self.assertRaises(PermissionDenied): c.move("SHORTLISTED", actor="candidate")
    def test_recruiter_cannot_withdraw_for_candidate(self):
        with self.assertRaises(PermissionDenied): mk().move("WITHDRAWN", "x", actor="recruiter")
    def test_recruiter_cannot_hire(self):
        c = mk(screening_score=80, interview_score=90); run(c)
        with self.assertRaises(PermissionDenied): c.move("HIRED", actor="recruiter")
    def test_alias_normalisation(self):
        r = norm({"Candidate_ID": "9", "Full_Name": "Z", "Email_Address": "z@z.io", "Score": "77"}, 0)
        self.assertEqual((r["id"], r["screening_score"]), ("9", 77.0))
    def test_idempotent_rerun(self):
        c = mk(screening_score=80, interview_score=90, offer_accepted=True); run(c); n = len(c.audit); run(c)
        self.assertEqual(len(c.audit), n)

if __name__ == "__main__": unittest.main(verbosity=2)
