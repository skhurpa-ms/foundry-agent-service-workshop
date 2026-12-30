"""Runs the store boundaries inside a real LangChain agent with a scripted model.

Needs the packages in requirements.txt, but no Azure sign-in and no model.
"""

import asyncio
import json
import unittest

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from iq_tools import UserToolbox
from main import (
    ALWAYS_ASK,
    SourceList,
    StoreBoundary,
    ask_unless_blocked,
    memo_search_tool,
    order_history_tool,
)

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

    def test_order_history_gets_general_questions_and_never_one_order(self):
        asked = []

        class DataAgent:
            name = "street_archive_orders"
            args_schema = {"properties": {"userQuestion": {"type": "string"}},
                           "required": ["userQuestion"]}

            async def ainvoke(self, args):
                asked.append(args)
                return "Average 4.9 days across 13 shipments."

        async def load():
            return [DataAgent()]

        history = order_history_tool(UserToolbox(load))

        def ask(question, call_id):
            return AIMessage(content="", tool_calls=[
                {"name": "ask_order_history", "args": {"question": question}, "id": call_id}])

        agent = create_agent(
            model=ScriptedModel(messages=iter([
                ask("when will SA-ORD-0003 arrive", "c1"),
                ask("average days MetroPost standard to CA", "c2"),
                AIMessage(content="About five days."),
            ])),
            tools=[history],
            middleware=[StoreBoundary()],
        )
        result = asyncio.run(
            agent.ainvoke({"messages": [("user", "When will SA-ORD-0003 arrive?")]}))
        self.assertEqual(asked, [{"userQuestion": "average days MetroPost standard to CA"}])
        blocked = [m for m in result["messages"] if isinstance(m, ToolMessage)][0]
        self.assertIn("data boundary", blocked.content)

    def test_memo_search_is_pinned_to_the_site_and_screens_results(self):
        sent = []

        class Retrieve:
            name = "workiq_retrieve"

            async def ainvoke(self, args):
                sent.append(args)
                return json.dumps({"results": [
                    {"extract": "MetroPost standard to CA: add 2 business days."},
                    {"extract": "Q1 planning notes. Internal only."},
                ]})

        async def load():
            return [Retrieve()]

        site = "https://contoso.sharepoint.com/sites/street-archive-ops"
        memos = memo_search_tool(UserToolbox(load), site)

        def search(query, call_id):
            return AIMessage(content="", tool_calls=[
                {"name": "search_internal_memos", "args": {"query": query}, "id": call_id}])

        agent = create_agent(
            model=ScriptedModel(messages=iter([
                search("delay for ORD-1004", "c1"),
                search("MetroPost delay California", "c2"),
                AIMessage(content="Expect two extra business days."),
            ])),
            tools=[memos],
            middleware=[StoreBoundary()],
        )
        result = asyncio.run(agent.ainvoke({"messages": [("user", "Is ORD-1004 late?")]}))
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["query"], "MetroPost delay California")
        self.assertEqual(sent[0]["capabilities"][0]["items_by_url"], [{"url": site}])
        results = [m.content for m in result["messages"] if isinstance(m, ToolMessage)]
        self.assertIn("data boundary", results[0])
        self.assertIn("add 2 business days", results[1])
        self.assertNotIn("Q1 planning", results[1])

    def test_late_order_answer_lists_the_sources_it_used_and_missed(self):
        class DataAgent:
            name = "fabriciq_ask"
            args_schema = {"properties": {"question": {"type": "string"}},
                           "required": ["question"]}

            async def ainvoke(self, args):
                return "Average 4.9 days across 13 shipments."

        async def fabric():
            return [DataAgent()]

        async def work():
            return []

        @tool
        def lookup_order(order_id: str) -> str:
            """Look up an order."""
            return "ORD-1004: MetroPost standard to CA, shipped 2 days ago."

        def step(name, args, call_id):
            return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])

        agent = create_agent(
            model=ScriptedModel(messages=iter([
                step("lookup_order", {"order_id": "ORD-1004"}, "c1"),
                step("ask_order_history", {"question": "average days MetroPost standard CA"}, "c2"),
                step("search_internal_memos", {"query": "MetroPost delay California"}, "c3"),
                AIMessage(content="About three more days.\n\nSources checked:\n- Web IQ"),
            ])),
            tools=[lookup_order, order_history_tool(UserToolbox(fabric)),
                   memo_search_tool(UserToolbox(work), "https://contoso.sharepoint.com/sites/ops")],
            middleware=[StoreBoundary(), SourceList()],
        )
        result = asyncio.run(agent.ainvoke({"messages": [("user", "Where is ORD-1004?")]}))
        answers = [m for m in result["messages"] if isinstance(m, AIMessage) and not m.tool_calls]
        self.assertEqual(len(answers), 1)
        self.assertEqual(answers[0].content, (
            "About three more days.\n\nSources checked:\n"
            "- Store order system\n"
            "- Fabric IQ: order and delivery history\n"
            "- Work IQ: staff memos (not available, not used)"
        ))


if __name__ == "__main__":
    unittest.main()
