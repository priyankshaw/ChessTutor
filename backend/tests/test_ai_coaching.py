"""Optional provider output stays bounded and separate from verified facts."""
import unittest
from unittest.mock import patch

import httpx

from backend.engine.explainer import generate_enhanced_ai_explanation


class AiCoachingTests(unittest.IsolatedAsyncioTestCase):
    async def test_each_selected_provider_adds_only_optional_plain_text(self):
        for provider in ('ollama', 'gemini'):
            with self.subTest(provider=provider):
                calls = []

                def respond(request):
                    calls.append(request)
                    text = '<script>alert(1)</script> ' + 'Useful coaching. ' * 50
                    body = {'response': text} if provider == 'ollama' else {'candidates': [{'content': {'parts': [{'text': text}]}}]}
                    return httpx.Response(200, json=body)

                client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
                heuristic = {'why_played': 'Controls d5.', 'why_best': 'Develops the knight.', 'best_steps': [{'san': 'Nf3'}]}
                with patch('backend.engine.explainer.httpx.AsyncClient', return_value=client):
                    result = await generate_enhanced_ai_explanation(
                        heuristic, 'fixture', 'e4', 'Nf3', 'Mistake',
                        ollama_url='http://test.invalid' if provider == 'ollama' else None,
                        gemini_api_key='test-fixture' if provider == 'gemini' else None)
                self.assertEqual(len(calls), 1)
                self.assertEqual(result['why_played'], 'Controls d5.')
                self.assertEqual(result['best_steps'], [{'san': 'Nf3'}])
                self.assertEqual(len(result['ai_coach_commentary']), 400)
                self.assertTrue(result['ai_coach_commentary'].startswith('<script>'))

    async def test_provider_failure_preserves_verified_explanation(self):
        client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(503)))
        heuristic = {'why_played': 'Controls d5.'}
        with patch('backend.engine.explainer.httpx.AsyncClient', return_value=client):
            result = await generate_enhanced_ai_explanation(heuristic, 'fixture', 'e4', 'Nf3', 'Mistake', ollama_url='http://test.invalid')
        self.assertEqual(result, heuristic)
        self.assertNotIn('ai_coach_commentary', result)


if __name__ == '__main__':
    unittest.main()
