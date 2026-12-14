import unittest
from unittest.mock import patch

from langchain_core.messages import AIMessage

import insurance_agent


class FakeEmbeddings:
    def embed_documents(self, texts):
        return [[1.0, 0.0] for _ in texts]

    def embed_query(self, text):
        return [1.0, 0.0]


class FakeChatModel:
    def __init__(self, **kwargs):
        pass

    def invoke(self, messages):
        context = messages[0][1]
        if "June 25, 2027" not in context:
            raise AssertionError("Retrieved policy text was not included in the prompt.")
        return AIMessage(content="The sample's last grace-period day is June 25, 2027.")


class InsuranceAgentTests(unittest.TestCase):
    def setUp(self):
        insurance_agent._compiled_graph = None

    def tearDown(self):
        insurance_agent._compiled_graph = None

    def test_answers_from_retrieved_policy_and_returns_source(self):
        with (
            patch("insurance_agent.OpenAIEmbeddings", FakeEmbeddings),
            patch("insurance_agent.ChatOpenAI", FakeChatModel),
        ):
            result = insurance_agent.answer_question(
                [{"role": "user", "content": "When is the last day to pay?"}]
            )

        self.assertIn("June 25, 2027", result["reply"])
        self.assertIn("demo-policy.txt", result["sources"])


if __name__ == "__main__":
    unittest.main()
