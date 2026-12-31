import asyncio, json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import httpx
from config.settings import settings
from services import operator_agent as op

def run(c): return asyncio.get_event_loop_policy().new_event_loop().run_until_complete(c)

def setup_tmp():
    settings.OUTPUT_DIR = Path(tempfile.mkdtemp())
    settings.OPENROUTER_API_KEY = "test-key-not-real"

def llm_transport(responses):
    calls = {"n": 0}
    def handler(request):
        body = json.loads(request.content)
        assert body["tools"], "tools must be sent"
        assert body["model"] == settings.OPERATOR_MODEL
        i = min(calls["n"], len(responses) - 1); calls["n"] += 1
        return httpx.Response(200, json={"choices": [{"message": responses[i]}]})
    return httpx.MockTransport(handler)

def tool_call(name, args):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function",
         "function": {"name": name, "arguments": json.dumps(args)}}]}

def test_spend_tool_needs_approval_then_executes():
    setup_tmp(); executed = []
    async def fake_gen(args, uid):
        executed.append(args); return {"job_id": "j1", "status": "queued"}
    t = llm_transport([tool_call("generate_video", {"prompt": "hd sneaker ad"}),
                       {"role": "assistant", "content": "Approve to generate."}])
    out = run(op.chat("u1", "make video", executors={"generate_video": fake_gen}, transport=t))
    assert executed == [], "spend must not execute before approval"
    assert len(out["pending_actions"]) == 1
    rec = op.get_action(out["pending_actions"][0]["id"])
    rec = run(op.execute_action(rec, {"generate_video": fake_gen}))
    assert rec["status"] == "done" and executed and rec["result"]["job_id"] == "j1"
    print("approval-gate ok")

def test_safe_tools_and_brand_memory():
    setup_tmp()
    t = llm_transport([tool_call("remember_brand", {"key": "voice", "value": "bold funny"}),
                       {"role": "assistant", "content": "Saved."}])
    out = run(op.chat("u2", "remember voice", transport=t))
    assert op.get_brand("u2")["voice"] == "bold funny"
    assert out["pending_actions"] == []
    print("brand-memory ok")

def test_reject_and_unconfigured():
    setup_tmp()
    rec = op.create_pending("u3", "schedule_publish", {"job_id": "j", "account_id": "a"})
    assert op.reject_action(rec)["status"] == "rejected"
    settings.OPENROUTER_API_KEY = None
    assert op.public_status()["configured"] is False
    try:
        run(op.chat("u3", "hi")); assert False
    except RuntimeError as e:
        assert "OPENROUTER_API_KEY" in str(e)
    print("reject/unconfigured ok")

def test_playbooks():
    from services import operator_playbooks as pb
    assert "cartoon_styles" in pb.select("make a cartoon monster video")
    assert "coloring" in pb.select("coloring book pages for etsy")
    assert "viral_hook" in pb.select("viral tiktok hook")
    assert len(pb.select("ad video caption schedule post product")) <= 3
    block = pb.prompt_block(["fookin_hd"])
    assert "ARRI" in block and "Negative" in block
    assert len(pb.public_list()) == 8
    print("playbooks ok")
if __name__ == "__main__":
    test_spend_tool_needs_approval_then_executes()
    test_safe_tools_and_brand_memory()
    test_reject_and_unconfigured()
    test_playbooks()
    print("ALL OPERATOR TESTS PASS")

