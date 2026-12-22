"""Offline integration tests. A disposable database isolates all test records."""

import io
import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import Mock, patch

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

temp = tempfile.TemporaryDirectory()
os.environ.update(
    DATA_DIR=temp.name,
    DB_URL="sqlite:///" + temp.name + "/test.db",
    JOB_SYNC="off",
    HTTPS_ONLY="0",
    GEMINI_API_KEY="",
    JWT_SECRET="test-key-" * 8,
    DEMO="on",
)
from app import config
from app.auth import attempts, touch
from app.database import Session
from app.main import app
from app.models import ProfilePhoto, Resume, Turn, User
from app.services.coach import grade
from app.services.discovery import category, countries
from app.services.feed import fetch
from app.services.parser_service import parse
from app.services.verification import approved_url
from PIL import Image

TEXT = """Lee Sharma
Frontend developer with 2 years of experience
Skills: React, Python, JavaScript, Node.js, SQL, Git, HTML, CSS
Projects
ShopCart: Created a React checkout with SQL storage and API testing.
Education
Example University"""
JOB = {
    "company": "Test Office",
    "title": "Frontend developer",
    "location": "Remote",
    "description": "Build with React, JavaScript and CSS. Use Git for reviews and Docker to deploy the checkout.",
    "apply_url": "https://example.org/apply",
}
CREDS = {"name": "Lee", "email": "lee@example.org", "password": "only-for-unit-tests"}


def make_pdf():
    writer = PdfWriter()
    page = writer.add_blank_page(600, 800)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    stream = DecodedStreamObject()
    stream.set_data(
        b"BT /F1 11 Tf 30 700 Td (Software engineer with React, Python, JavaScript, SQL and Git.) Tj ET"
    )
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


class Features(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app, base_url="http://localhost/api/").__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        temp.cleanup()

    def setUp(self):
        attempts.clear()
        self.c = self.client
        self.c.cookies.clear()
        self.assertEqual(self.c.post("auth/register", json=CREDS).status_code, 200)

    def tearDown(self):
        with Session() as db:
            for user in db.query(User):
                db.delete(user)
            db.commit()

    def resume(self):
        r = self.c.post("resumes/text", json={"text": TEXT})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def job(self):
        return self.c.post("jobs", json=JOB).json()["id"]

    def ask(self, message, prior_turn=None, **extra):
        response = self.c.post(
            "assistant/chat",
            json={"message": message, "state": prior_turn["state"] if prior_turn else {}, **extra},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_assistant_job_followups(self):
        self.resume()
        answer = self.ask("Hey Careerly, find engineering jobs in India")
        self.assertEqual(len(answer["jobs"]), 3)
        self.assertTrue(
            all(
                "IN" in countries(j["location"]) and category(j["title"]) == "Engineering"
                for j in answer["jobs"]
            )
        )
        self.assertTrue(all("url" not in j and "score" in j for j in answer["jobs"]))
        second = self.ask("Why the second one?", answer)
        self.assertEqual(second["jobs"][0]["id"], answer["jobs"][1]["id"])
        more = self.ask("Show more jobs", second)
        self.assertTrue(set(more["state"]["shortlist"]).isdisjoint(answer["state"]["shortlist"]))
        remote = self.ask("Only remote", more)
        self.assertTrue(remote["jobs"])
        self.assertTrue(
            all(
                "remote" in j["location"].lower() and "IN" in countries(j["location"])
                for j in remote["jobs"]
            )
        )
        self.assertEqual(self.ask("What about Antarctica?", remote)["jobs"], [])
        self.assertTrue(self.ask("Clear filters", remote)["jobs"])

    def test_assistant_drafts_and_advice(self):
        self.assertEqual(self.ask("Generate a cover letter")["action"], "resume")
        self.assertIn("applicant tracking", self.ask("What is ATS?")["text"])
        self.assertIn("STAR", self.ask("Explain the STAR method")["text"])
        self.resume()
        jid = self.job()
        answer = self.ask("Explain my match", job_id=jid)
        self.assertIn("React", answer["text"])
        self.assertIn("Docker", answer["text"])
        self.assertEqual(answer["jobs"][0]["source"], "Imported")
        for question, expected in [
            ("Draft a cover letter", "ShopCart"),
            ("Generate my introduction", "Lee"),
            ("Make a learning plan", "Day 7"),
            ("Write a follow-up email", "Test Office"),
        ]:
            result = self.ask(question, answer)
            self.assertIn(expected, result["document"])
            self.assertIn("Test Office", result["document"])
            self.assertEqual(result["method"], "Local")
        self.assertEqual(self.ask("Practice interview", answer)["action"], "practice")
        self.assertEqual(self.c.get("applications").json(), [])

    def test_assistant_query_constraints(self):
        self.resume()
        response = self.ask("I know Python and SQL. Which jobs would suit me?")
        self.assertTrue(response["jobs"])
        self.assertTrue(all({"Python", "SQL"}.issubset(j["skills"]) for j in response["jobs"]))
        self.assertEqual(self.ask("Find me nursing jobs in the UK")["jobs"], [])
        self.assertEqual(self.ask("Jobs at Google in India")["jobs"], [])
        self.assertIn("JavaScript", self.ask("What is React?")["text"])
        self.assertIn("practice conversation", self.ask("What is a mock interview?")["text"])
        self.assertTrue(self.ask("What jobs should I apply for?")["jobs"])
        self.assertEqual(self.ask("How do I apply?")["action"], "jobs")

    def test_assistant_isolation_and_limits(self):
        jid = self.job()
        self.c.post("auth/logout")
        self.assertEqual(self.c.post("assistant/chat", json={"message": "hello"}).status_code, 401)
        self.c.post("auth/register", json={**CREDS, "email": "separate@example.org"})
        self.assertEqual(
            self.c.post("assistant/chat", json={"message": "why", "job_id": jid}).status_code, 404
        )
        forged = {"state": {"focus": jid, "shortlist": [jid]}}
        self.assertNotIn("Test Office", str(self.ask("Explain my match", forged)))
        for message in ["  ", "x" * 1201]:
            self.assertEqual(
                self.c.post("assistant/chat", json={"message": message}).status_code, 422
            )

    @patch("app.config.GEMINI_KEY", "fake-test-key")
    def test_assistant_opt_in_and_fallback(self):
        with patch(
            "app.services.assistant_advice.generate",
            return_value={"text": "A customized interview tip."},
        ) as ai:
            self.ask("What is ATS?")
            ai.assert_not_called()
            with Session() as db:
                db.query(User).first().gemini = True
                db.commit()
            self.assertEqual(self.ask("What is ATS?")["method"], "Gemini")
            ai.return_value = None
            self.assertIn("applicant tracking", self.ask("What is ATS?")["text"])
            ai.return_value = {"text": "Apply at https://example.org"}
            self.assertEqual(self.ask("What is ATS?")["method"], "Local")

    def test_gemini_voice_connection(self):
        fake = "placeholder-for-test-only-key"

        def gemini(payload):
            import json

            response = Mock()
            response.json.return_value = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"thought": True, "text": "ignored"},
                                {"text": json.dumps(payload)},
                            ]
                        }
                    }
                ]
            }
            return response

        with patch(
            "app.services.ai.requests.post",
            side_effect=[
                gemini({"ready": True}),
                gemini({"text": "The moon reflects sunlight."}),
                gemini({"text": "Tell me more."}),
                gemini({"text": "It orbits Earth."}),
            ],
        ) as service:
            endpoint = "assistant/connection"
            self.assertEqual(
                self.c.post(endpoint, json={"key": fake, "free_project": False}).status_code, 422
            )
            self.assertFalse(self.c.get(endpoint).json()["connected"])
            response = self.c.post(endpoint, json={"key": fake, "free_project": True})
            self.assertNotIn(fake, response.text)
            self.assertTrue(response.json()["personal"])
            first = self.ask("Why is the moon bright?", cloud=True)
            self.assertEqual(first["text"], "The moon reflects sunlight.")
            sound = self.c.post(
                "assistant/transcribe?cloud=true", files={"audio": ("test.pcm", bytes(32000))}
            )
            self.assertEqual(sound.json()["source"], "Gemini")
            follow = self.ask(
                sound.json()["text"],
                cloud=True,
                previous=["Why is the moon bright?"],
                previous_replies=[first["text"]],
            )
            self.assertEqual(follow["text"], "It orbits Earth.")
            body = service.call_args.kwargs["json"]
            self.assertIn(first["text"], body["contents"][0]["parts"][0]["text"])
            self.assertIn("thinkingConfig", body["generationConfig"])
            self.assertEqual(
                service.call_args_list[2].kwargs["json"]["contents"][0]["parts"][1]["inlineData"][
                    "mimeType"
                ],
                "audio/wav",
            )
            self.assertEqual(self.ask("What is ATS?", cloud=False)["method"], "Local")
            self.assertFalse(self.c.delete(endpoint).json()["connected"])
            self.assertEqual(self.ask("What is ATS?", cloud=True)["method"], "Local")
            self.assertEqual(service.call_count, 4)
        self.assertEqual(
            self.c.post("assistant/transcribe", files={"audio": ("invalid", b"bad")}).status_code,
            422,
        )
        self.assertEqual(
            self.c.post("assistant/speak", json={"text": "OK", "voice": "unknown"}).status_code, 422
        )

    def test_account_and_session(self):
        self.assertEqual(self.c.post("auth/register", json=CREDS).status_code, 409)
        self.assertEqual(self.c.get("profile").json()["streak"], 1)
        self.c.post("auth/logout")
        self.assertEqual(self.c.get("profile").status_code, 401)
        self.assertEqual(
            self.c.post("auth/login", json={**CREDS, "password": "bad-password"}).status_code, 401
        )
        self.assertEqual(self.c.post("auth/login", json=CREDS).status_code, 200)
        self.assertEqual(self.c.get("profile").json()["streak"], 1)
        self.assertEqual(
            self.c.post("auth/logout", headers={"Origin": "https://elsewhere.invalid"}).status_code,
            403,
        )

    def test_streak(self):
        u = User(last_active_date=date.today() - timedelta(days=1), current_streak=4)
        touch(u)
        touch(u)
        self.assertEqual(u.current_streak, 5)
        u.last_active_date = date.today() - timedelta(days=3)
        touch(u)
        self.assertEqual(u.current_streak, 1)

    def test_upload_files(self):
        buf = io.BytesIO()
        d = Document()
        for line in TEXT.splitlines():
            d.add_paragraph(line)
        d.save(buf)
        for file in [("test.pdf", make_pdf()), ("test.docx", buf.getvalue())]:
            r = self.c.post("resumes/upload", files={"file": file})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertIn("React", r.json()["core_skills"])
        self.assertEqual(r.json()["projects"][0]["name"], "ShopCart")
        self.assertEqual(r.json()["years_experience"], 2)
        self.assertEqual(
            self.c.post("resumes/upload", files={"file": ("bad.pdf", b"bad")}).status_code, 422
        )
        self.assertEqual(
            self.c.post(
                "resumes/upload", files={"file": ("large.pdf", b"x" * 5300000)}
            ).status_code,
            413,
        )
        self.assertEqual(self.resume()["id"], r.json()["id"])

    def test_matching_and_tracking(self):
        self.resume()
        jid = self.job()
        jobs = self.c.get("jobs/matched").json()["jobs"]
        self.assertGreater(len(jobs), 20)
        self.assertEqual(
            [j["score"] for j in jobs], sorted([j["score"] for j in jobs], reverse=True)
        )
        j = next(j for j in jobs if j["id"] == jid)
        self.assertIn("React", j["matched"])
        self.assertIn("Docker", j["missing"])
        for status in ["Saved", "Applied", "Interview", "Offer", "Rejected"]:
            self.assertEqual(
                self.c.post("applications/track", json={"job_id": jid, "status": status}).json()[
                    "status"
                ],
                status,
            )
        self.c.post(
            "applications/track", json={"job_id": jid, "status": "Applied", "from_link": True}
        )
        saved = self.c.get("applications").json()
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["status"], "Rejected")
        self.c.delete(f"applications/{jid}")
        self.assertEqual(self.c.get("applications").json(), [])

    def start_session(self):
        rid = self.resume()["id"]
        j = self.job()
        s = self.c.post("interviews/start", json={"resume_id": rid, "job_id": j}).json()
        return f"interviews/{s['id']}", s

    def test_open_ended_interview(self):
        path, s = self.start_session()
        self.assertEqual(len(s["turns"]), 1)
        self.assertIn("ShopCart", s["turns"][0]["question"])
        questions = set()
        for i in range(40):
            question = s["turns"][-1]
            self.assertNotIn(question["question"], questions)
            questions.add(question["question"])
            body = {
                "turn_id": question["id"],
                "answer": "I used SQL to reduce the checkout query time by 42%."
                if i == 0
                else "Unsure",
            }
            reply = self.c.post(path + "/answer?compact=true", json=body)
            self.assertEqual(reply.status_code, 200, reply.text)
            s = reply.json()
            self.assertEqual(s["state"], "ASKING")
            self.assertEqual(len(s["turns"]), 2)
            self.assertEqual(s["answered_count"], i + 1)
            self.assertIsNone(s["turns"][-1]["feedback"])
            if i == 0:
                self.assertIn("42%", s["turns"][-1]["question"])
                self.assertEqual(self.c.post(path + "/answer", json=body).status_code, 409)
        resumed = self.c.get(path + "/report").json()
        self.assertEqual(resumed["turns"][-1], s["turns"][-1])
        self.assertEqual(len(resumed["turns"]), 41)
        report = self.c.post(path + "/end").json()
        self.assertEqual(report["state"], "REPORT")
        self.assertEqual(len(report["turns"]), 40)
        self.assertEqual(self.c.post(path + "/end").json(), report)
        self.assertIn("clarity", report["rubric"])
        self.assertEqual(
            report["score"],
            round(sum(t["feedback"]["overall_score"] for t in report["turns"]) / 40, 1),
        )
        self.assertEqual(
            self.c.post(
                path + "/answer", json={"answer": "Late", "turn_id": s["turns"][-1]["id"]}
            ).status_code,
            409,
        )

    def test_end_immediately_or_by_request(self):
        path, s = self.start_session()
        result = self.c.post(path + "/end").json()
        self.assertEqual(result["state"], "ENDED")
        self.assertIsNone(result["score"])
        self.assertEqual(self.c.get("interviews").json(), [])
        path, s = self.start_session()
        answer = {"turn_id": s["turns"][0]["id"], "answer": "Not sure."}
        s = self.c.post(path + "/answer", json=answer).json()
        self.assertEqual(s["turns"][-1]["stage"], "Follow-up")
        result = self.c.post(
            path + "/answer",
            json={"turn_id": s["turns"][-1]["id"], "answer": "I want to quit the interview."},
        ).json()
        self.assertEqual(result["state"], "REPORT")
        self.assertEqual(result["score"], s["turns"][0]["feedback"]["overall_score"])
        self.assertEqual(len(result["turns"]), 1)

    def test_legacy_queue_and_answer_specific_questions(self):
        path, s = self.start_session()
        with Session() as db:
            for i in range(1, 6):
                db.add(
                    Turn(
                        session_id=s["id"],
                        position=i,
                        turn_type="Old",
                        question="Previously queued",
                        focus="React",
                    )
                )
            db.commit()
        self.assertEqual(len(self.c.get(path + "/report").json()["turns"]), 1)
        reply = self.c.post(
            path + "/answer",
            json={
                "turn_id": s["turns"][0]["id"],
                "answer": "I built a solution with Python to automate report generation.",
            },
        ).json()
        self.assertEqual(len(reply["turns"]), 2)
        self.assertIn("Python", reply["turns"][1]["question"])

    def test_ending_during_evaluation(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        from app.services.conversation import advance

        path, s = self.start_session()
        wait = Event()
        started = Event()

        def slow(*args):
            started.set()
            wait.wait(5)
            return advance(*args)

        with (
            patch("app.routers.interviews.advance", side_effect=slow),
            ThreadPoolExecutor(1) as pool,
        ):
            future = pool.submit(
                self.c.post,
                path + "/answer",
                json={"turn_id": s["turns"][0]["id"], "answer": "Still working"},
            )
            self.assertTrue(started.wait(5))
            try:
                self.assertEqual(self.c.post(path + "/end").json()["state"], "ENDED")
            finally:
                wait.set()
            self.assertEqual(future.result().status_code, 409)
        self.assertEqual(self.c.get(path + "/report").json()["turns"], [])

    def test_user_isolation(self):
        rid = self.resume()["id"]
        jid = self.job()
        sid = self.c.post("interviews/start", json={"resume_id": rid, "job_id": jid}).json()["id"]
        self.c.post("auth/register", json={**CREDS, "email": "someone@example.org"})
        self.assertIsNone(self.c.get("resumes/current").json())
        self.assertEqual(self.c.get(f"jobs/{jid}").status_code, 404)
        self.assertEqual(self.c.get(f"interviews/{sid}/report").status_code, 404)
        self.assertEqual(self.c.post(f"interviews/{sid}/end").status_code, 404)
        self.assertEqual(
            self.c.post("applications/track", json={"job_id": jid, "status": "Saved"}).status_code,
            404,
        )

    def test_daily_idempotence_and_deletion(self):
        self.resume()
        self.job()
        d = self.c.get("daily/warmup").json()
        self.assertEqual(d, self.c.get("daily/warmup").json())
        for status in [200, 409]:
            self.assertEqual(
                self.c.post(
                    "daily/warmup", json={"answer": "I used SQL to analyze latency."}
                ).status_code,
                status,
            )
        self.assertTrue(self.c.get("daily/warmup").json()["answer"])
        self.assertEqual(self.c.delete("profile").status_code, 200)
        with Session() as db:
            self.assertFalse(db.query(Resume).count())

    def test_gemini_parsing_and_fallback(self):
        import json

        import requests

        example = parse(TEXT, False)[0]
        response = Mock()
        response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": json.dumps(example)}]}}]
        }
        with (
            patch.object(config, "GEMINI_KEY", "mock"),
            patch("app.services.ai.requests.post", return_value=response) as post,
        ):
            self.assertEqual(parse(TEXT, True)[1], "Gemini")
            post.side_effect = requests.Timeout()
            self.assertEqual(parse(TEXT, True)[1], "Local")
            self.assertEqual(
                grade("How?", "React", "Some answer", "Technical", enabled=True)["method"], "Local"
            )
        with patch("app.services.feed.requests.get", side_effect=requests.Timeout()):
            self.assertIsNone(fetch("Stripe")[1])
        self.assertTrue(self.c.get("jobs/matched").json()["jobs"])

    def test_structured_ai_interview(self):
        import json

        rid = self.resume()["id"]
        jid = self.job()
        opening = {"question": "How did you use React in ShopCart?"}
        next_q = {
            "question": "How do you test the checkout in React?",
            "focus": "React",
            "stage": "Technical skills",
        }
        feedback = {
            "overall_score": 8,
            "correctness": 9,
            "clarity": 7,
            "relevance_to_jd": 8,
            "strengths": "Clear example",
            "missing_points": "Include a benchmark",
            "ideal_answer_hint": "Show a baseline",
            "follow_up_question": "",
        }

        def fake_response(data):
            m = Mock()
            m.json.return_value = {
                "candidates": [{"content": {"parts": [{"text": json.dumps(data)}]}}]
            }
            return m

        with (
            patch.object(config, "GEMINI_KEY", "mock"),
            patch(
                "app.services.ai.requests.post",
                side_effect=[
                    fake_response(opening),
                    fake_response({"feedback": feedback, "next_question": next_q}),
                ],
            ) as post,
        ):
            self.assertEqual(
                self.c.put(
                    "profile", json={"name": "Lee", "role_level": "fresher", "gemini": True}
                ).status_code,
                200,
            )
            result = self.c.post("interviews/start", json={"resume_id": rid, "job_id": jid}).json()
            self.assertEqual(result["method"], "Gemini")
            self.assertIn("ShopCart", str(post.call_args.kwargs["json"]))
            self.assertIn("Test Office", str(post.call_args.kwargs["json"]))
            self.assertNotIn("$ref", str(post.call_args.kwargs["json"]))
            reply = self.c.post(
                f"interviews/{result['id']}/answer",
                json={"turn_id": result["turns"][0]["id"], "answer": "I would use React."},
            ).json()
            self.assertEqual(reply["turns"][0]["feedback"]["method"], "Gemini")
            self.assertEqual(reply["rubric"]["clarity"], 7)
            self.assertEqual(reply["turns"][-1]["question"], next_q["question"])
            self.assertIn("I would use React.", str(post.call_args.kwargs["json"]))
            self.assertEqual(len(reply["turns"]), 2)

    def test_demo(self):
        self.assertEqual(self.c.post("auth/demo").status_code, 200)
        self.assertTrue(self.c.get("profile").json()["demo"])
        self.assertEqual(self.c.post("resumes/text", json={"text": TEXT}).status_code, 403)
        self.assertGreater(len(self.c.get("interviews").json()), 0)
        self.assertEqual(self.c.post("auth/logout").status_code, 200)

    def test_location_and_categories(self):
        self.assertEqual(
            set(countries("Bengaluru; London, UK; Remote, United States")), {"IN", "GB", "US"}
        )
        self.assertEqual(countries("San Francisco, CA"), ("US",))
        self.assertEqual(countries("Toronto, ON, CA"), ("CA",))
        self.assertEqual(countries("Chicago, IL"), ("US",))
        self.assertEqual(countries("Remote in Australia"), ("AU",))
        self.assertEqual(countries("New Delhi, India"), ("IN",))
        self.assertEqual(countries("Remote"), ("XX",))
        self.assertEqual(category("Machine Learning Engineer"), "Data & AI")
        self.assertEqual(category("Frontend Developer"), "Engineering")
        self.assertEqual(category("Product Designer"), "Design & UX")
        self.assertEqual(category("Finance Analyst"), "Finance & accounting")
        feed = self.c.get("jobs/matched").json()
        self.assertGreater(len(feed["countries"]), 5)
        self.assertTrue(
            all(j["countries"] and j["category"] and not j["url"] for j in feed["jobs"])
        )

    def test_employer_check_and_tracker(self):
        import requests

        self.assertTrue(approved_url("Stripe", "123", "https://stripe.com/jobs/search?gh_jid=123"))
        for bad in [
            "http://stripe.com/jobs/search?gh_jid=123",
            "https://stripe.com.evil.example/jobs/search?gh_jid=123",
            "https://stripe.com/jobs/search?gh_jid=456",
            "https://stripe.com/jobs/search?gh_jid=123&next=https://example.org",
            "https://job-boards.greenhouse.io/other/jobs/123",
        ]:
            self.assertFalse(approved_url("Stripe", "123", bad))
        self.assertEqual(self.c.post(f"jobs/{self.job()}/verify").json()["status"], "imported")
        j = next(j for j in self.c.get("jobs/matched").json()["jobs"] if j["company"] == "Reddit")
        path = f"jobs/{j['id']}/verify"
        self.assertEqual(self.c.post(path).json()["status"], "offline")
        with (
            patch.object(config, "SYNC", True),
            patch("app.services.verification.requests.get") as request,
        ):

            def board(url, **kwargs):
                jid = url.rsplit("/", 1)[-1]
                mock = Mock(status_code=200)
                mock.json.return_value = {
                    "id": int(jid),
                    "internal_job_id": 100,
                    "title": j["title"],
                    "absolute_url": "https://job-boards.greenhouse.io/reddit/jobs/" + jid,
                }
                return mock

            request.side_effect = board
            result = self.c.post(path).json()
            self.assertEqual(result["status"], "confirmed")
            self.assertTrue(result["url"].startswith("https://job-boards.greenhouse.io/reddit/"))
            self.c.post(
                "applications/track", json={"job_id": j["id"], "status": "Saved", "from_link": True}
            )
            a = self.c.get("applications").json()[0]
            self.assertIsNone(a["applied_at"])
            self.assertEqual(a["status"], "Saved")
            self.c.post("applications/track", json={"job_id": j["id"], "status": "Applied"})
            self.assertTrue(self.c.get("applications").json()[0]["applied_at"])
            request.side_effect = requests.Timeout()
            self.assertEqual(self.c.post(path).json(), {"status": "unavailable"})
            request.side_effect = None
            request.return_value = Mock(status_code=404)
            self.assertEqual(self.c.post(path).json(), {"status": "closed"})
            self.assertFalse(self.c.get(f"jobs/{j['id']}").json()["active"])
            self.assertFalse(self.c.get("applications").json()[0]["active"])

    def test_private_profile_photos(self):
        path = "profile/photo"

        def upload(color):
            data = io.BytesIO()
            Image.new("RGB", (600, 450), color).save(data, "PNG")
            return self.c.post(path, files={"file": ("photo.png", data.getvalue(), "image/png")})

        self.assertEqual(
            self.c.post(path, files={"file": ("fake.jpg", b"not a photo")}).status_code, 422
        )
        self.assertEqual(
            self.c.post(path, files={"file": ("big.png", b"x" * 5300000)}).status_code, 413
        )
        version = upload("teal").json()["photo"]
        saved = self.c.get(path)
        self.assertEqual(saved.headers["content-type"], "image/jpeg")
        self.assertEqual(Image.open(io.BytesIO(saved.content)).size, (320, 320))
        self.assertNotEqual(upload("navy").json()["photo"], version)
        self.assertEqual(self.c.get(path + "?" + version.split("?")[1]).status_code, 404)
        self.c.post("auth/register", json={**CREDS, "email": "second@example.org"})
        self.assertIsNone(self.c.get("profile").json()["photo"])
        self.assertEqual(self.c.get(path).status_code, 404)
        self.c.post("auth/login", json=CREDS)
        self.assertEqual(self.c.get(path).status_code, 200)
        self.assertIsNone(self.c.delete(path).json()["photo"])
        self.assertEqual(self.c.get(path).status_code, 404)
        upload("blue")
        self.c.delete("profile")
        with Session() as db:
            self.assertEqual(db.query(ProfilePhoto).count(), 0)
