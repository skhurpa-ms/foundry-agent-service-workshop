"""Runs the web boundary inside a real LangChain agent with a scripted model.

Needs the packages in requirements.txt, but no Azure sign-in and no model.
"""

import unittest

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from main import ALWAYS_ASK, StoreBoundary, ask_unless_blocked

SENT: list[str] = []


@tool
def web_search(query: str) -> str:
    """Search the public web."""
    SENT.append(query)
    return "Squeaks usually come from a dry insole."


class ScriptedModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def call(query: str, call_id: str) -> AIMessage:
    return AIMessage(
        content="", tool_calls=[{"name": "web_search", "args": {"query": query}, "id": call_id}]
    )


class AgentBoundaryTests(unittest.TestCase):
    def setUp(self):
        SENT.clear()

    def build(self, *replies: AIMessage):
        approval = HumanInTheLoopMiddleware(
            interrupt_on={
                name: {"allowed_decisions": ["approve", "reject"], "when": ask_unless_blocked}
                for name in ALWAYS_ASK
            },
        )
        return create_agent(
            model=ScriptedModel(messages=iter(replies)),
            tools=[web_search],
            middleware=[approval, StoreBoundary()],
            checkpointer=InMemorySaver(),
        )

    def test_blocked_query_is_never_asked_about_or_sent(self):
        agent = self.build(
            call("ORD-1002 Summit boot squeak", "c1"),
            call("hiking boot squeak cause", "c2"),
            AIMessage(content="A dry insole is the usual cause."),
        )
        config = {"configurable": {"thread_id": "t1"}}
        paused = agent.invoke({"messages": [("user", "Why do my boots squeak?")]}, config)

        [request] = paused["__interrupt__"][0].value["action_requests"]
        self.assertEqual(request["args"], {"query": "hiking boot squeak cause"})
        blocked = [m for m in paused["messages"] if isinstance(m, ToolMessage)]
        self.assertEqual(blocked[0].status, "error")
        self.assertIn("an order number", blocked[0].content)
        self.assertEqual(SENT, [])

        done = agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config)
        self.assertEqual(SENT, ["hiking boot squeak cause"])
        self.assertEqual(done["messages"][-1].content, "A dry insole is the usual cause.")

    def test_boundary_blocks_at_run_time_without_the_approval_check(self):
        agent = create_agent(
            model=ScriptedModel(messages=iter([
                call("refund of $119", "c1"), AIMessage(content="I can't search that."),
            ])),
            tools=[web_search],
            middleware=[StoreBoundary()],
        )
        result = agent.invoke({"messages": [("user", "Search my refund.")]})
        self.assertEqual(SENT, [])
        self.assertIn("an amount of money", result["messages"][2].content)


if __name__ == "__main__":
    unittest.main()
