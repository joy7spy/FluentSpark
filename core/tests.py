import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from community.models import Comment, Post, Report
from learning.models import Quiz, UserWord, VocabWord, QuizAttempt
from tutor import gemini
from tutor.models import ChatSession, LearningPlan

User = get_user_model()
FAKE = override_settings(GEMINI_API_KEY="test-key")

FEEDBACK = {"score": 78, "summary": "Good job.", "corrected": "I went home.", "improved": "I headed home.",
            "mistakes": [{"original": "I goed", "fix": "I went", "explanation": "Irregular verb."}], "tips": ["Read more."]}


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_content", verbosity=0)

    def setUp(self):
        self.u = User.objects.create_user("alice", "a@example.com", "StrongPass!2345")
        self.client.login(username="alice", password="StrongPass!2345")


class AuthTests(TestCase):
    def test_signup_login_flow(self):
        r = self.client.post(reverse("accounts:signup"), {"username": "bob", "email": "b@x.com", "password1": "Zx!93kd0pQ", "password2": "Zx!93kd0pQ", "level": "B1", "goal": "work"})
        self.assertRedirects(r, reverse("core:dashboard"))
        self.assertEqual(User.objects.get(username="bob").profile.level, "B1")

    def test_duplicate_email_rejected(self):
        User.objects.create_user("x", "dup@x.com", "pw12345678")
        r = self.client.post(reverse("accounts:signup"), {"username": "y", "email": "dup@x.com", "password1": "Zx!93kd0pQ", "password2": "Zx!93kd0pQ", "level": "A1", "goal": "work"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="y").exists())

    def test_login_required_redirects(self):
        for name in ["core:dashboard", "learning:reading", "tutor:home", "community:feed"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 302)

    def test_password_reset_page(self):
        self.assertEqual(self.client.get(reverse("accounts:password_reset")).status_code, 200)


class PageTests(Base):
    def test_all_pages_render(self):
        names = ["core:dashboard", "core:progress", "core:achievements", "core:notifications", "core:bookmarks",
                 "accounts:profile", "accounts:settings", "accounts:password", "learning:reading", "learning:vocab", "learning:vocab_review",
                 "learning:grammar", "learning:quizzes", "learning:listening", "learning:writing", "learning:writing_free",
                 "learning:speaking", "tutor:home", "tutor:conversation", "tutor:writing_assistant", "tutor:quiz_generator",
                 "tutor:plan", "community:feed", "community:new"]
        for n in names:
            r = self.client.get(reverse(n))
            self.assertEqual(r.status_code, 200, n)

    def test_detail_pages_render(self):
        from learning.models import Article, GrammarLesson, ListeningExercise, WritingPrompt, SpeakingPrompt
        for a in Article.objects.all(): self.assertEqual(self.client.get(reverse("learning:article", args=[a.slug])).status_code, 200)
        for l in GrammarLesson.objects.all(): self.assertEqual(self.client.get(reverse("learning:lesson", args=[l.slug])).status_code, 200)
        for x in ListeningExercise.objects.all(): self.assertEqual(self.client.get(reverse("learning:listen", args=[x.slug])).status_code, 200)
        for p in WritingPrompt.objects.all(): self.assertEqual(self.client.get(reverse("learning:writing_practice", args=[p.pk])).status_code, 200)
        for p in SpeakingPrompt.objects.all(): self.assertEqual(self.client.get(reverse("learning:speaking_practice", args=[p.pk])).status_code, 200)
        for q in Quiz.objects.all(): self.assertEqual(self.client.get(reverse("learning:quiz", args=[q.pk])).status_code, 200)
        self.assertEqual(self.client.get("/search/?q=coffee").status_code, 200)
        self.assertEqual(self.client.get("/nope/").status_code, 404)

    def test_seed_is_idempotent(self):
        n = Quiz.objects.count()
        call_command("seed_content", verbosity=0)
        self.assertEqual(Quiz.objects.count(), n)
        self.assertGreaterEqual(VocabWord.objects.count(), 30)


class LearningTests(Base):
    def test_quiz_scoring_and_xp(self):
        quiz = Quiz.objects.filter(kind="grammar").first()
        data = {f"q{q.id}": q.correct for q in quiz.questions.all()}
        r = self.client.post(reverse("learning:quiz", args=[quiz.pk]), data)
        att = QuizAttempt.objects.get(user=self.u)
        self.assertRedirects(r, reverse("learning:quiz_result", args=[quiz.pk, att.pk]))
        self.assertEqual(att.score, att.total)
        self.u.profile.refresh_from_db()
        self.assertGreater(self.u.profile.xp, 0)
        self.assertEqual(self.u.profile.streak, 1)
        self.assertEqual(self.client.get(reverse("learning:quiz_result", args=[quiz.pk, att.pk])).status_code, 200)
        self.assertTrue(self.u.achievements.filter(code="quiz_ace").exists())

    def test_other_users_ai_quiz_is_hidden(self):
        other = User.objects.create_user("eve", "e@x.com", "pw12345678")
        q = Quiz.objects.create(title="secret", kind="ai", owner=other)
        self.assertEqual(self.client.get(reverse("learning:quiz", args=[q.pk])).status_code, 404)

    def test_flashcards_leitner(self):
        w = VocabWord.objects.filter(created_by=None).first()
        self.assertTrue(self.client.post(reverse("learning:vocab_add"), {"id": w.id}).json()["added"])
        self.assertFalse(self.client.post(reverse("learning:vocab_add"), {"id": w.id}).json()["added"])
        uw = UserWord.objects.get(user=self.u)
        self.client.post(reverse("learning:vocab_grade"), {"id": uw.id, "grade": "easy"})
        uw.refresh_from_db()
        self.assertEqual(uw.box, 2)
        self.assertEqual(self.client.post(reverse("learning:vocab_grade"), {"id": uw.id, "grade": "x"}).status_code, 400)
        self.assertEqual(self.client.get(reverse("learning:vocab_review")).status_code, 200)

    def test_custom_word_and_lookup(self):
        self.assertEqual(self.client.post(reverse("learning:vocab_custom"), {"word": "serendipity", "definition": "happy accident"}).status_code, 200)
        self.assertTrue(self.client.get(reverse("learning:vocab_lookup"), {"w": "serendipity"}).json()["found"])
        self.assertTrue(self.client.get(reverse("learning:vocab_lookup"), {"w": "breakfast"}).json()["found"])

    def test_article_complete_gives_xp_once(self):
        from learning.models import Article
        a = Article.objects.first()
        self.client.post(reverse("learning:article_complete", args=[a.slug]))
        self.client.post(reverse("learning:article_complete", args=[a.slug]))
        self.u.profile.refresh_from_db()
        self.assertEqual(self.u.profile.xp, 10)

    def test_bookmarks(self):
        from learning.models import Article
        a = Article.objects.first()
        d = {"kind": "article", "id": a.pk}
        self.assertTrue(self.client.post(reverse("core:bookmark_toggle"), d).json()["saved"])
        self.assertContains(self.client.get(reverse("core:bookmarks")), a.title)
        self.assertFalse(self.client.post(reverse("core:bookmark_toggle"), d).json()["saved"])
        self.assertEqual(self.client.post(reverse("core:bookmark_toggle"), {"kind": "article", "id": 99999}).status_code, 404)

    def test_settings_update_and_delete(self):
        r = self.client.post(reverse("accounts:settings"), {"display_name": "Ally", "bio": "hi", "level": "B2", "goal": "work", "daily_goal_xp": 50, "theme": "dark", "email": "new@x.com"})
        self.assertRedirects(r, reverse("accounts:settings"))
        self.u.profile.refresh_from_db()
        self.assertEqual((self.u.profile.level, self.u.profile.daily_goal_xp), ("B2", 50))
        self.client.post(reverse("accounts:delete"), {"password": "wrong"})
        self.assertTrue(User.objects.filter(username="alice").exists())
        self.client.post(reverse("accounts:delete"), {"password": "StrongPass!2345"})
        self.assertFalse(User.objects.filter(username="alice").exists())


@FAKE
class AITests(Base):
    def post_json(self, url, data):
        return self.client.post(url, json.dumps(data), content_type="application/json")

    @mock.patch("tutor.gemini.requests.post")
    def test_gemini_client_parses_response(self, post):
        post.return_value = mock.Mock(status_code=200, json=lambda: {"candidates": [{"content": {"parts": [{"text": "Hello!"}]}}]})
        self.assertEqual(gemini.generate("hi"), "Hello!")
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "test-key")

    @mock.patch("tutor.gemini.requests.post")
    def test_gemini_falls_back_to_vertex_and_reports_errors(self, post):
        bad = mock.Mock(status_code=403, json=lambda: {"error": {"message": "bad key"}})
        good = mock.Mock(status_code=200, json=lambda: {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})
        post.side_effect = [bad, good]
        self.assertEqual(gemini.generate("hi"), "ok")
        post.side_effect = [bad, bad]
        with self.assertRaises(gemini.GeminiError):
            gemini.generate("hi")

    @override_settings(GEMINI_API_KEY="YOUR_GEMINI_API_KEY_HERE")
    def test_unconfigured_gives_friendly_error(self):
        r = self.client.post(reverse("tutor:new"), {"mode": "tutor"})
        s = ChatSession.objects.get(user=self.u)
        r = self.post_json(reverse("tutor:send", args=[s.pk]), {"message": "hello"})
        self.assertEqual(r.status_code, 502)
        self.assertIn("GEMINI_API_KEY", r.json()["error"])

    @mock.patch("tutor.ai.generate", return_value="Use 'went' for past of go.")
    def test_tutor_chat_and_conversation(self, g):
        self.client.post(reverse("tutor:new"), {"mode": "tutor"})
        s = ChatSession.objects.get(user=self.u)
        r = self.post_json(reverse("tutor:send", args=[s.pk]), {"message": "Past of go?"})
        self.assertEqual(r.json()["reply"], "Use 'went' for past of go.")
        self.assertEqual(s.messages.count(), 3)
        self.assertEqual(self.client.get(reverse("tutor:chat", args=[s.pk])).status_code, 200)
        self.client.post(reverse("tutor:new"), {"mode": "conversation", "scenario": "cafe"})
        c = ChatSession.objects.get(mode="conversation")
        self.assertEqual(self.post_json(reverse("tutor:send", args=[c.pk]), {"message": "A latte please"}).status_code, 200)
        self.assertEqual(self.post_json(reverse("tutor:send", args=[c.pk]), {"message": ""}).status_code, 400)
        other = User.objects.create_user("o", "o@x.com", "pw12345678")
        self.client.login(username="o", password="pw12345678")
        self.assertEqual(self.client.get(reverse("tutor:chat", args=[s.pk])).status_code, 404)

    @mock.patch("tutor.ai.generate", return_value=json.dumps(FEEDBACK))
    def test_writing_and_speaking_feedback(self, g):
        from learning.models import WritingPrompt, SpeakingPrompt, WritingSubmission, SpeakingAttempt
        wp, sp = WritingPrompt.objects.first(), SpeakingPrompt.objects.first()
        r = self.post_json(reverse("learning:writing_submit"), {"text": "Yesterday I goed to home and slept.", "prompt_id": wp.pk})
        self.assertEqual(r.json()["feedback"]["score"], 78)
        self.assertEqual(WritingSubmission.objects.count(), 1)
        self.assertEqual(self.post_json(reverse("learning:writing_submit"), {"text": "hi"}).status_code, 400)
        r = self.post_json(reverse("learning:speaking_submit", args=[sp.pk]), {"transcript": "I like to talk about my day and my family."})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(SpeakingAttempt.objects.count(), 1)
        r = self.post_json(reverse("tutor:writing_api"), {"text": "This are bad sentence.", "task": "proofread"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.post_json(reverse("tutor:writing_api"), {"text": "This are bad sentence.", "task": "hack"}).status_code, 400)

    @mock.patch("tutor.ai.generate")
    def test_quiz_generator_and_plan(self, g):
        g.return_value = json.dumps({"title": "Past tense", "questions": [
            {"text": f"Q{i}", "options": ["a", "b", "c", "d"], "answer": "B", "explanation": "because"} for i in range(5)]})
        r = self.client.post(reverse("tutor:quiz_generator"), {"topic": "past tense", "level": "A2", "kind": "grammar", "count": 5})
        quiz = Quiz.objects.get(owner=self.u)
        self.assertRedirects(r, reverse("learning:quiz", args=[quiz.pk]))
        self.assertEqual(quiz.questions.count(), 5)
        g.return_value = json.dumps({"summary": "Plan", "weeks": [{"title": "Week 1", "focus": "x", "tasks": ["Read", "Write"]}], "tips": ["t"]})
        r = self.client.post(reverse("tutor:plan"), {"goal": "Pass IELTS exam", "hours": 4, "weeks": 2, "focus": ["Reading"]})
        self.assertRedirects(r, reverse("tutor:plan"))
        self.assertContains(self.client.get(reverse("tutor:plan")), "Week 1")
        self.assertTrue(self.client.post(reverse("tutor:plan_toggle"), {"key": "0-0"}).json()["done"])
        self.assertEqual(LearningPlan.objects.filter(user=self.u).count(), 1)
        g.return_value = "not json at all"
        r = self.client.post(reverse("tutor:quiz_generator"), {"topic": "x topic", "level": "A2", "kind": "grammar", "count": 5}, follow=True)
        self.assertContains(r, "expected format")

    @override_settings(AI_HOURLY_LIMIT=1)
    @mock.patch("tutor.ai.generate", return_value="ok")
    def test_rate_limit(self, g):
        from django.core.cache import cache
        cache.clear()
        self.client.post(reverse("tutor:new"), {"mode": "tutor"})
        s = ChatSession.objects.get(user=self.u)
        self.assertEqual(self.post_json(reverse("tutor:send", args=[s.pk]), {"message": "a"}).status_code, 200)
        self.assertEqual(self.post_json(reverse("tutor:send", args=[s.pk]), {"message": "b"}).status_code, 429)


class CommunityTests(Base):
    def setUp(self):
        super().setUp()
        self.other = User.objects.create_user("bob", "b@x.com", "StrongPass!2345")

    def make_post(self, author=None):
        a = author or self.u
        return Post.objects.create(author=a, alias=a.profile.alias, title="Hello", body="My first post here")

    def test_post_is_anonymous(self):
        r = self.client.post(reverse("community:new"), {"title": "My win", "body": "I finished my first quiz today!", "category": "wins"}, follow=True)
        self.assertContains(r, self.u.profile.alias)
        self.assertNotContains(r, "alice")
        self.assertNotContains(r, "a@example.com")

    def test_post_filters(self):
        for body in ["Email me at me@mail.com please", "call +880 1712 345678 now", "visit https://x.com now", "you are an idiot"]:
            self.client.post(reverse("community:new"), {"title": "Test", "body": body, "category": "random"})
        self.assertEqual(Post.objects.count(), 0)

    def test_comments_replies_reactions(self):
        p = self.make_post(self.other)
        self.client.post(reverse("community:comment", args=[p.pk]), {"body": "Nice post!"})
        c = Comment.objects.get()
        self.client.post(reverse("community:comment", args=[p.pk]), {"body": "Thanks!", "parent": c.pk})
        self.assertEqual(c.replies.count(), 1)
        self.assertTrue(self.other.notifications.exists())
        self.assertContains(self.client.get(reverse("community:post", args=[p.pk])), "Thanks!")
        d = self.client.post(reverse("community:react"), {"kind": "heart", "target": "post", "id": p.pk}).json()
        self.assertEqual((d["on"], d["count"]), (True, 1))
        d = self.client.post(reverse("community:react"), {"kind": "heart", "target": "post", "id": p.pk}).json()
        self.assertEqual(d["count"], 0)
        self.assertEqual(self.client.post(reverse("community:react"), {"kind": "bad", "target": "post", "id": p.pk}).status_code, 400)

    def test_report_autohide_and_moderation(self):
        p = self.make_post(self.other)
        for i in range(3):
            u = User.objects.create_user(f"r{i}", f"r{i}@x.com", "pw12345678")
            self.client.login(username=f"r{i}", password="pw12345678")
            self.client.post(reverse("community:report"), {"target": "post", "id": p.pk, "reason": "spam"})
        p.refresh_from_db()
        self.assertTrue(p.hidden)
        self.client.login(username="alice", password="StrongPass!2345")
        self.assertEqual(self.client.get(reverse("community:post", args=[p.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("community:moderation")).status_code, 403)
        self.u.is_staff = True; self.u.save()
        self.assertEqual(self.client.get(reverse("community:moderation")).status_code, 200)
        rep = Report.objects.first()
        self.client.post(reverse("community:moderate", args=[rep.pk, "dismiss"]))
        p.refresh_from_db()
        self.assertFalse(p.hidden)
        self.client.post(reverse("community:moderate", args=[rep.pk, "remove"]))
        p.refresh_from_db()
        self.assertTrue(p.hidden)

    def test_permissions(self):
        p = self.make_post(self.other)
        self.assertEqual(self.client.post(reverse("community:delete_post", args=[p.pk])).status_code, 403)
        mine = self.make_post()
        self.client.post(reverse("community:delete_post", args=[mine.pk]))
        self.assertFalse(Post.objects.filter(pk=mine.pk).exists())
        self.assertEqual(self.client.get(reverse("community:feed")).status_code, 200)
