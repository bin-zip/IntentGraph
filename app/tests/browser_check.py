"""Optional real-browser checks. Translation models are not needed for this synthetic check."""

import argparse
import json
from pathlib import Path
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / ".venv" / "qa")]

from app.backends import FixtureBackend
from app.server import make_server, source_version
from app.workflow import Workflow


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="Optional existing Chromium executable")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "c_browser")
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright, expect

    args.output.mkdir(parents=True, exist_ok=True)
    backend = FixtureBackend(ROOT / "examples" / "flow.json")
    workflow = Workflow(backend, args.output / "logs", code_version=source_version())
    server = make_server(workflow, ("127.0.0.1", 0))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    address = f"http://127.0.0.1:{server.server_address[1]}"
    checks, errors = [], []
    try:
        with sync_playwright() as pw:
            launch = {"headless": True}
            if args.browser:
                launch["executable_path"] = args.browser
            browser = pw.chromium.launch(**launch)
            page = browser.new_page(viewport={"width": 1280, "height": 960}, device_scale_factor=1)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(address)
            expect(page.get_by_role("button", name="开始检索", exact=True)).to_be_enabled()
            expect(page.locator("#examples [data-example-label='模糊需求']")).to_be_visible()
            page.locator("#theme-toggle").click()
            expect(page.locator("html")).to_have_attribute("data-theme", "light")
            page.reload()
            expect(page.locator("html")).to_have_attribute("data-theme", "light")
            expect(page.get_by_role("button", name="开始检索", exact=True)).to_be_enabled()
            page.locator("#theme-toggle").click()
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            checks.append("light/dark theme selection survives reload")
            page.screenshot(path=str(args.output / "desktop-start.png"), full_page=True)

            # Ambiguous query: clarification card AND initial candidate list visible together
            page.locator("#examples [data-example-label='模糊需求']").click()
            expect(page.locator("#clarification")).to_be_visible()
            expect(page.locator("#results")).to_be_visible()
            expect(page.locator("#paper-list .paper-title")).to_have_count(2)
            expect(page.locator("#paper-list .paper-title").first).to_contain_text("compact model storage")
            expect(page.locator(".option-button")).to_have_count(2)
            page.locator(".option-evidence-details summary").nth(1).click()
            expect(page.locator(".evidence-item blockquote").nth(1)).to_contain_text("reducing inference latency")
            page.screenshot(path=str(args.output / "desktop-question.png"), full_page=True)

            # Keyboard selection triggers real reranking
            page.locator(".option-button").filter(has_text="降低推理延迟").focus()
            page.keyboard.press("Enter")
            expect(page.locator("#clarification")).to_be_hidden()
            expect(page.locator("#paper-list .paper-title").first).to_contain_text("inference latency")
            expect(page.locator("#paper-list .rank-delta.up").first).to_contain_text("+1")
            expect(page.locator("#current-intent")).to_contain_text("降低推理延迟")
            expect(page.locator("#intent-status-badge")).to_be_hidden()

            # Expand inline evidence drawer on the first paper
            page.locator("#paper-list .paper-inspect-btn").first.click()
            expect(page.locator("#paper-list .paper-inline-drawer")).to_be_visible()
            expect(page.locator("#paper-list .paper-inline-drawer blockquote")).to_contain_text("reducing inference latency")
            page.screenshot(path=str(args.output / "desktop-result.png"), full_page=True)

            # Switch to side-by-side comparison view
            page.locator("#view-compare").click()
            expect(page.locator("#compare-view")).to_be_visible()
            expect(page.locator("#compare-initial-list h4").first).to_contain_text("compact model storage")
            expect(page.locator("#compare-final-list h4").first).to_contain_text("inference latency")
            page.screenshot(path=str(args.output / "desktop-compare.png"), full_page=True)

            # Filtering is a view operation and preserves the original rank.
            page.locator("#filter-open").click()
            expect(page.locator("#filter-dialog")).to_be_visible(timeout=2000)
            page.locator("#filter-text").fill("inference")
            page.locator("#filter-dialog").get_by_role("button", name="完成", exact=True).click()
            expect(page.locator("#compare-initial-list h4")).to_have_count(1)
            expect(page.locator("#compare-initial-list .rank")).to_have_text("02")
            expect(page.locator("#compare-final-list h4")).to_contain_text("inference latency")
            page.locator("#filter-open").click()
            page.locator("#filter-text").fill("no-such-paper")
            page.locator("#filter-dialog").get_by_role("button", name="完成", exact=True).click()
            expect(page.locator("#filter-summary")).to_contain_text("0")
            page.locator("#filter-open").click()
            page.locator("#filter-clear").click()
            page.locator("#filter-dialog").get_by_role("button", name="完成", exact=True).click()
            expect(page.locator("#compare-initial-list h4")).to_have_count(2)
            checks.append("filter applies to both views, keeps the true rank, and can be cleared")

            # Switch back to single-column list and verify run log via API
            page.locator("#view-single").click()
            expect(page.locator("#paper-list")).to_be_visible()
            latest_run_id = max(workflow.runs.keys(), key=lambda rid: workflow.runs[rid]["updated_at"])
            log_resp = page.request.get(f"{address}/api/log/{latest_run_id}")
            assert log_resp.status == 200
            downloaded = log_resp.json()
            assert downloaded["choice"]["option_id"] == "latency"
            assert downloaded["final_order"] == ["synthetic:p2", "synthetic:p1"]
            assert downloaded["synthetic"] is True
            checks.append("keyboard selection, visible initial list, evidence expansion, inline paper drawer, comparison view and API log")

            # Mobile responsive check (390px and 320px)
            for width in (390, 320):
                page.set_viewport_size({"width": width, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=str(args.output / "mobile-result.png"), full_page=True)
            checks.append("320px / 390px responsive layout without horizontal overflow")

            # Overview is the single UI action for keeping the original order.
            page.set_viewport_size({"width": 1280, "height": 960})
            page.locator("#query").fill("Research on model compression")
            page.get_by_role("button", name="开始检索", exact=True).click()
            expect(page.locator("#clarification")).to_be_visible()
            page.locator("#clarification").get_by_role("button", name="先看全貌", exact=True).click()
            expect(page.locator("#clarification")).to_be_hidden()
            expect(page.locator("#paper-list .paper-title").first).to_contain_text("compact model storage")
            checks.append("overview keeps original order")

            # New query cancels old choice; clear demand has no forced question
            page.locator("#query").fill("Research on model compression")
            page.get_by_role("button", name="开始检索", exact=True).click()
            expect(page.locator("#clarification")).to_be_visible()
            old_id = [rid for rid, r in workflow.runs.items() if r["status"] == "awaiting_choice"][-1]
            page.locator("#query").fill("Model compression for reducing inference latency")
            page.get_by_role("button", name="开始检索", exact=True).click()
            expect(page.locator("#intent-status-badge")).to_contain_text("无需澄清")
            expect(page.locator("#clarification")).to_be_hidden()
            stale = page.request.post(address + "/api/choice", data={"run_id": old_id, "action": "select", "option_id": "latency"})
            assert stale.status == 409
            checks.append("new query cancels old choice; clear demand has no forced question")

            # Empty result, backend error, and recovery
            page.locator("#query").fill("No matching papers (synthetic example)")
            page.get_by_role("button", name="开始检索", exact=True).click()
            expect(page.locator("#empty-title")).to_contain_text("没有找到候选论文")
            expect(page.locator("#paper-list li")).to_have_count(0)
            page.locator("#query").fill("unsupported query in fixture mode")
            page.get_by_role("button", name="开始检索", exact=True).click()
            expect(page.locator("#error")).to_be_visible()
            expect(page.locator("#error-message")).to_contain_text("四个预设示例")
            page.locator("#query").fill("Model compression for reducing inference latency")
            page.get_by_role("button", name="开始检索", exact=True).click()
            expect(page.locator("#error")).to_be_hidden()
            expect(page.locator("#paper-list li")).to_have_count(2)
            checks.append("empty, backend error and recovery; stale results cleared")

            assert errors == [], errors
            checks.append("no JavaScript page errors")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
    report = {"synthetic": True, "checks": checks, "page_errors": errors, "code_version": source_version()}
    (args.output / "browser-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
