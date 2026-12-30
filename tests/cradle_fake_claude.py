"""Deterministic stand-in for the restricted headless Claude Code runner.  It never contacts a model.

The cradle tests point ``claude_command`` at this script.  It ignores the command-line flags (it only records them), works out
which prompt it was given from ``task.md`` and writes realistic outputs built from ``packet.json``.  Behaviour comes from the
environment: ``CRADLE_FAKE_SCENARIO`` and ``CRADLE_FAKE_TRACE`` (a folder outside the run folder that receives one JSON line
per invocation).  Scenarios: success, revise-then-accept, never-accept, bad-quote-then-fixed, unfixable-quote, receipt-failed,
no-receipt, hang, orphan (leaves a sleeping grandchild behind, then finishes normally), spawn-first (its very first action is a start line and a sleeping grandchild, then it finishes normally), slow, not-logged-in, usage-limit, usage-limit-no-reset, unsafe-tools, unsafe-key, no-init, review-bad-format,
review-bad-once, questions-bad, questions-bad-then-fixed.  Anything else behaves like success.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

cwd = Path.cwd()
scenario = os.environ.get("CRADLE_FAKE_SCENARIO", "success")
trace_dir = os.environ.get("CRADLE_FAKE_TRACE")


def step_for(task):
    if "寫 expand.json" in task:
        return "materials"
    if "先判斷圖片是否屬已存作品" in task:
        return "image"
    if "用戶已決定把 original.png 附到已存作品" in task:
        return "attach"
    if "任務：把這份來源做成知識草稿" in task:
        return "ingest"
    if "寫入 UTF-8 的 answer.txt" in task:
        return "answer"
    for text, name in (("每種方式各擬一條問題", "questions"), ("只修正 format_errors.txt", "qfix"),
                       ("你是獨立覆核者", "review"), ("只修正 mechanical_errors.txt", "fix"), ("修訂 answer.json", "revise")):
        if text in task:
            return name
    return "write"


def trace(**extra):
    if not trace_dir:
        return
    folder = Path(trace_dir)
    folder.mkdir(parents=True, exist_ok=True)
    line = {"step": step, "scenario": scenario, "argv": sys.argv[1:], "cwd": str(cwd), "files": sorted(p.name for p in cwd.iterdir()),
            "api_key": "ANTHROPIC_API_KEY" in os.environ, "pid": os.getpid(), "time": time.time(), **extra}
    with (folder / "trace.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, ensure_ascii=False) + "\n")


def earlier(name):
    """How many invocations of this step were traced before this one."""
    path = Path(trace_dir or ".") / "trace.jsonl"
    if not trace_dir or not path.is_file():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if json.loads(line).get("step") == name)




def verbatim(text):
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    return lines[-1]


def build_answer(packet):
    first, second = packet["evidence"][0], packet["evidence"][1]
    q1, q2 = verbatim(first["text"]), verbatim(second["text"])
    wrap = "「" + q1 + "」" if not ({"「", "」"} & set(q1)) else q1
    insight = {
        "id": "I1", "title": "合成推論", "kind": "hypothesis",
        "claim": "兩份材料可能共同提示需要檢查替代條件。",
        "baseline": "兩份材料各自描述一項觀察。",
        "delta": "把兩項觀察並讀，才可提出需要驗證的條件。",
        "premises": [{"id": first["id"], "quote": q1, "contribution": "第一份材料提供一項觀察：" + wrap + "。"},
                     {"id": second["id"], "quote": q2, "contribution": "第二份材料提供另一項觀察。"}],
        "derivation": ["兩份材料描述不同觀察。", "若它們涉及同一情境，應檢查兩者的關係；這是推論，不是來源原話。"],
        "mechanism": "關係可能由共同條件造成，尚待驗證。",
        "assumptions": "兩份材料可比較，沒有遺漏決定因素。",
        "alternative": "兩項觀察也可能無關。",
        "boundary": "資料只足以提出假說，不足以確認因果。",
        "discriminator": {"observe": "比較同一情境的兩項觀察與替代因素。", "supports": "若關係在控制條件後仍存在，假說較值得保留。",
                          "undermines": "若關係消失，放棄此假說。"},
        "implication": {"before": "分別閱讀兩份材料。", "after": "同時檢查兩份材料的共同條件。"},
        "adjacent": {"question": "哪些條件值得先驗證？", "from_frame": "分別觀察", "to_frame": "共同條件",
                     "bridge": "兩項觀察可形成可反駁問題。", "return_value": "讓下一步驗證更具體。"}}
    answer = {"session_id": packet["session_id"],
              "analysis": {"schema": "thinking_v2", "thesis": "合成測試答案：以兩份材料檢查一個有條件的推論。", "insights": [insight]},
              "tension_responses": [{"relation_id": t["relation_id"], "response": "合成回應：兩邊來源都已讀過，結論只作假說。"}
                                    for t in packet.get("established_tensions") or []]}
    return answer


def write_json(name, value):
    (cwd / name).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def ingest(command, args, scenario):
    if scenario == "ingest-no-draft":
        write_json("receipt.json", {"status": "failed", "outputs": [], "note": "no draft"})
        return
    source = Path(os.environ["CRADLE_FAKE_DRAFT"])
    shutil.copyfile(source, cwd / "draft_plan.json")
    if (scenario in {"ingest-question", "ingest-question-always"} or scenario.startswith("ingest-question-invalid")) and (scenario != "ingest-question" or not (cwd / "answers.json").exists()):
        question = {"question": "這是節錄，要繼續嗎？", "reason": "來源只有部分內容。", "options": [{"label": "繼續", "action": "continue"}, {"label": "不要存", "action": "abort"}]}
        if scenario == "ingest-question-invalid":
            question["extra"] = True
        elif scenario == "ingest-question-invalid-long":
            question["question"] = "x" * 301
        elif scenario == "ingest-question-invalid-five":
            question["options"] *= 3
        elif scenario == "ingest-question-invalid-action":
            question["options"][0]["action"] = "execute"
        if scenario == "ingest-question-invalid-link":
            write_json("question-target.json", question)
            (cwd / "question.json").symlink_to("question-target.json")
        else:
            write_json("question.json", question)
        write_json("receipt.json", {"status": "waiting", "note": "waiting"})
        return
    if scenario in {"slow", "ingest-slow"}:
        time.sleep(float(os.environ.get("CRADLE_FAKE_DELAY", "3")))
    if scenario == "ingest-modify-copies":
        for name in ("rules",):
            next((cwd / name).glob("*" )).write_text("fake change", encoding="utf-8")
        for note in cwd.rglob("*.md"):
            if "sources" in note.parts:
                note.write_text("fake change", encoding="utf-8")
                break
    process = subprocess.Popen([command, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
    try:
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "check_draft", "arguments": {}, "_meta": {"progressToken": 1}}}
        process.stdin.write(json.dumps(request) + "\n")
        process.stdin.flush()
        reply = json.loads(process.stdout.readline())
        result = json.loads(reply["result"]["content"][0]["text"])
        if scenario == "image-question" and result.get("related_candidates"):
            draft = json.loads((cwd / "draft_plan.json").read_text(encoding="utf-8"))
            draft["prior_knowledge"] = {"decision": "no_meaningful_link", "reason": "合成資料沒有額外連結。", "cross_links": [],
                                        "not_linked": [{"target_kp_uid": item['candidate_id'], "reason": "這份合成圖片沒有提供舊筆記之外的新增關係，因此不建立連結。"} for item in result['related_candidates']]}
            write_json("draft_plan.json", draft)
            process.stdin.write(json.dumps(dict(request, id=3)) + "\n")
            process.stdin.flush()
            process.stdout.readline()
        if scenario == "ingest-fix" and result["status"] != "passed":
            shutil.copyfile(source.with_name(source.stem + "-fixed" + source.suffix), cwd / "draft_plan.json")
            process.stdin.write(json.dumps(dict(request, id=2)) + "\n")
            process.stdin.flush()
            process.stdout.readline()
    finally:
        process.stdin.close()
        process.wait(timeout=330)
    if scenario in {"ingest-service-bad-twice", "ingest-service-bad-always"}:
        counter = source.with_name(source.stem + '-runs.txt')
        number = int(counter.read_text(encoding='utf-8')) + 1 if counter.exists() else 1
        counter.write_text(str(number), encoding='utf-8')
        if scenario == "ingest-service-bad-always" or number <= 2:
            draft = json.loads((cwd / "draft_plan.json").read_text(encoding="utf-8"))
            draft["knowledge"] = []
            write_json("draft_plan.json", draft)
    write_json("receipt.json", {"status": "completed", "outputs": ["draft_plan.json"], "note": "fake completed"})


def image_output(scenario, command, args):
    draft = json.loads((cwd / "draft_plan.json").read_text(encoding="utf-8"))
    analysis = draft.get("image_analysis", draft)
    analysis.update(analysis_status="complete", checker_status="passed", checker_evidence="已再次核對原圖全部內容。",
                    visual_type="screenshot", title="可靠工作流程", summary="可靠的工作流程會保留資料來源。")
    analysis["anchors"][0].update(kind="text", evidence="可靠的工作流程會保留資料來源，並讓團隊能夠核對每個結論。")
    analysis["transcription"][0].update(text="可靠的工作流程會保留資料來源，並讓團隊能夠核對每個結論。", confidence="high")
    analysis["source_claims"][0].update(claim="可靠的工作流程會保留資料來源，並讓團隊能夠核對每個結論。", verification_status="image_visible")
    analysis["coverage"][0].update(disposition="source_evidence", reason="保留可見的原文資料。")
    if "kp_mapping" in draft:
        draft["kp_mapping"][0].update(disposition="supports", kp_ids=[draft["available_knowledge_points"][0]["kp_id"]], reason="圖片支持這項知識。")
    write_json("draft_plan.json", draft)
    receipt = {"status": "completed", "outputs": ["draft_plan.json"], "note": "fake completed", "same_work_checked": "已搜尋，沒有相同作品。"}
    if scenario in {"image-question", "image-invalid-source"} and not (cwd / "answers.json").exists():
        write_json("question.json", {"question": "附到舊文章嗎？", "reason": "圖片似乎是文章的一部分。", "options": [
            {"label": "附到文章", "action": "attach_source", "source_id": os.environ.get("CRADLE_FAKE_SOURCE", "NONEXISTENT")},
            {"label": "新來源", "action": "new_source"}, {"label": "不要存", "action": "abort"}]})
        receipt.update(status="waiting", outputs=[])
    if scenario == "image-no-check":
        receipt.pop("same_work_checked")
    if receipt['status'] == 'completed':
        process = subprocess.run([command, *args], input=json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'check_draft', 'arguments': {}}}) + '\n',
                                 capture_output=True, encoding='utf-8', timeout=60)
        result = json.loads(json.loads(process.stdout)['result']['content'][0]['text'])
        if result['status'] != 'passed':
            receipt.update(status='failed', note=str(result['errors'])[:300])
    write_json("receipt.json", receipt)


def write_outputs(step, packet, scenario="success", previous_count=0):
    """Shared deterministic step artefacts for both fake CLIs."""
    if step == "answer":
        source = packet["candidates"][0]["source_id"]
        answer = cwd / "answer.txt"
        if scenario == "invalid-utf8":
            answer.write_bytes(b'\xff')
        else:
            text = "" if scenario == "empty-answer" else "字" * 20001 if scenario == "long-answer" else "合成答案 [" + source + "]。" + (" 未知 [UNKNOWN-ID]。" if scenario == "unknown-id" else "")
            answer.write_text(text, encoding="utf-8")
        outputs = ["answer.txt"]
    elif step in {"write", "fix", "revise"}:
        answer = build_answer(packet)
        if step == "revise":
            answer["analysis"]["thesis"] += "（已按覆核意見修訂）"
        bad = scenario == "unfixable-quote" or (scenario == "bad-quote-then-fixed" and step == "write")
        if bad:
            answer["analysis"]["thesis"] += "「不存在於任何證據的引文」"
        write_json("answer.json", answer)
        outputs = ["answer.json"]
    elif step == "review":
        answer = json.loads((cwd / "answer.json").read_text(encoding="utf-8"))
        target = (cwd / "target.txt").read_text(encoding="utf-8")
        first_round = not (cwd / "previous_review.json").exists()
        verdict = "revise" if scenario == "never-accept" or (scenario == "revise-then-accept" and first_round) else "accept"
        items = [{"id": item["id"], "increment_check": "合成覆核：增量成立。", "grounding_check": "引文來自材料。",
                  "strongest_objection": "資料有限，只是假說。", "adjudication": "已標明限制" if verdict == "accept" else "推論跳過了替代條件，要補寫。",
                  "verdict": verdict} for item in answer["analysis"]["insights"]]
        value = {"target_sha256": target, "reviewer": "fake independent reviewer", "method": "independent", "items": items}
        if scenario == "review-bad-format" or (scenario == "review-bad-once" and previous_count == 0):
            value = {"target_sha256": "wrong", "reviewer": "fake independent reviewer", "method": "independent", "items": items}
        write_json("review.json", value)
        outputs = ["review.json"]
    else:
        ways = json.loads((cwd / "ways.json").read_text(encoding="utf-8"))
        value = {"session_id": packet["session_id"], "surprising": 2,
                 "questions": [{"angle": way["angle"], "question": f"{way['angle']}：這些筆記可以怎樣形成一條可驗證的問題（{number + 1}）？",
                                "why": "合成測試問題。", "notes": [packet["evidence"][0]["id"]]} for number, way in enumerate(ways["angles"])]}
        if scenario == "questions-bad" or (scenario == "questions-bad-then-fixed" and step == "questions"):
            value["questions"] = value["questions"][:4]
        write_json("questions.json", value)
        outputs = ["questions.json"]

    if scenario != "no-receipt":
        failed = scenario == "receipt-failed"
        write_json("receipt.json", {"status": "failed" if failed else "completed", "outputs": [] if failed else outputs,
                                    "note": "合成失敗原因" if failed else "fake completed"})


def main():
    global step
    if "--version" in sys.argv[1:]:
        print("Claude Code 2.0-fake")
        return
    if sys.argv[1:] == ["auth", "status"]:
        method = os.environ.get("CRADLE_FAKE_AUTH", "claude.ai")
        print(json.dumps({"loggedIn": method != "none", "authMethod": method,
                          "email": "cradle-dummy@example.invalid"}))
        sys.exit(1 if method == "none" else 0)
    task = (cwd / "task.md").read_text(encoding="utf-8")

    step = step_for(task)

    if scenario == "spawn-first":  # the very first action: say so, then start a descendant (a run that is not contained before it executes leaks it)
        trace(event="start")
        first_child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        trace(grandchild=first_child.pid)

    previous_count = earlier(step)


    if scenario in {"hang", "orphan"}:
        time.sleep(float(os.environ.get("CRADLE_FAKE_SPAWN_DELAY", "0")))  # lets a test end this process before it has started anything
        child =subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        trace(grandchild=child.pid)
        if scenario == "hang":
            time.sleep(120)
    trace()
    if scenario == "slow":
        time.sleep(float(os.environ.get("CRADLE_FAKE_DELAY", "3")))


    if step in {"ingest", "image", "attach"}:
        tools = ["Edit", "Glob", "Grep", "Read", "Write", "mcp__brain__check_draft"] + (["Bash"] if scenario == "unsafe-tools" else [])
        print(json.dumps({"type": "system", "subtype": "init", "tools": tools, "mcp_servers": [{"name": "brain", "status": "connected", "source": "dynamic"}], "apiKeySource": "none", "model": "fake-model"}), flush=True)
        config = json.loads(Path(sys.argv[sys.argv.index("--mcp-config") + 1]).read_text(encoding="utf-8"))["mcpServers"]["brain"]
        if step == "ingest":
            ingest(config["command"], config["args"], scenario)
        else:
            image_output(scenario, config["command"], config["args"])
    elif step == "materials":
        if scenario in {"think-broad", "think-broad-always", "think-broad-long"} and (scenario == "think-broad-always" or not (cwd / "answers.json").exists()):
            value = {"mode": "ask", "question": "你想從哪方面了解？", "reason": "範圍太廣。", "options": [
                {"label": "灌溉", "narrowed": "園圃灌溉如何影響巡查？"}, {"label": "病蟲", "narrowed": "園圃如何及早發現病蟲？"}]}
        else:
            value = {"mode": "not_needed", "reason": "問題已具體。"}
        if scenario == "think-broad-long" and value["mode"] == "ask":
            value["question"] = "問" * 140
            value["reason"] = "由" * 130
            value["options"][0]["label"] = "選" * 30
        write_json("expand.json", value)
        write_json("receipt.json", {"status": "completed", "outputs": ["expand.json"], "note": "完成"})
    else:
        packet = json.loads((cwd / "packet.json").read_text(encoding="utf-8"))
        write_outputs(step, packet, scenario, previous_count)
    tools = ["Edit", "Glob", "Grep", "Read", "Write"] + (["mcp__brain__check_draft"] if step == "ingest" else []) + (["Bash"] if scenario == "unsafe-tools" else [])
    if scenario != "no-init" and step not in {"ingest", "image", "attach"}:
        print(json.dumps({"type": "system", "subtype": "init", "tools": tools, "mcp_servers": [{"name": "brain", "status": "connected", "source": "dynamic"}] if step == "ingest" else [],
                          "apiKeySource": "ANTHROPIC_API_KEY" if scenario == "unsafe-key" else "none", "model": "fake-model"}), flush=True)
    rejected = scenario in {"usage-limit", "usage-limit-no-reset"}
    info = {"status": "rejected" if rejected else "allowed"}
    if scenario != "usage-limit-no-reset":
        info["resetsAt"] = int(time.time() + 2.2 * 3600)
    print(json.dumps({"type": "rate_limit_event", "rate_limit_info": info}), flush=True)
    logged_out = scenario == "not-logged-in"
    error = logged_out or rejected
    print(json.dumps({"type": "result", "subtype": "error_during_execution" if error else "success", "is_error": error,
                      "total_cost_usd": 0.0123, "num_turns": 3, "permission_denials": [],
                      "api_error_status": 401 if logged_out else 429 if rejected else None,
                      "result": "Not logged in · Please run /login" if logged_out else "usage limit reached" if rejected else "done"}), flush=True)
    sys.exit(1 if error else 0)


if __name__ == "__main__":
    main()
