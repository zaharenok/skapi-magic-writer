"""Offline Chromium check for the schedule and edit forms. No real posts or cookies."""
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    source = (Path(__file__).parents[1] / "content.js").read_text()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(4000)
        page.route("**/*", lambda route: route.abort())
        page.route("https://www.skool.com/test", lambda route: route.fulfill(
            content_type="text/html", body="""
            <script type="application/json" id="__NEXT_DATA__">
            {"props":{"pageProps":{"currentGroup":{"name":"test","labels":[
              {"metadata":{"displayName":"Updates"}},{"metadata":{"displayName":"Issues"}}
            ]}}}}</script>
            <section role="dialog">
              <input placeholder="Title" value="Example">
              <div class="tiptap" contenteditable="true">Body</div>
              <footer><button>Select a category</button><button>Cancel</button><button>Post</button></footer>
            </section><div id="edit"></div>"""))
        page.goto("https://www.skool.com/test")
        page.add_script_tag(content=source.split("if (document.readyState === 'loading')")[0] + """
          window.chrome = window.chrome || {};
          chrome.storage = {local: {get: (key, cb) => cb({})}};
          checkProAccess = async () => ({state:'trial'});
          apiRequest = async (path, opts) => { window.saved = opts; return {}; };
          refreshCalendar = closeComposer = renderList = loadScheduled = () => {};
          injectScheduleInComposer();
        """)
        page.click(".skmw-schedule-compose")
        assert page.input_value("#skmw-s-topic") == ""
        assert page.locator("#skmw-s-topic option").all_text_contents() == [
            "Select a category", "Updates", "Issues"]
        page.select_option("#skmw-s-topic", "Issues")
        page.click("#skmw-s-save")
        assert page.evaluate("saved.method === 'POST' && saved.body.category === 'Issues'")

        page.route("https://www.skool.com/other", lambda route: route.fulfill(
            content_type="text/html", body="""
            <script id="__NEXT_DATA__" type="application/json">
            {"props":{"pageProps":{"currentGroup":{"name":"other","id":"other-id"}}}}
            </script>"""))
        page.route("https://api2.skool.com/groups/other-id/labels", lambda route: route.fulfill(
            headers={"Access-Control-Allow-Origin": "https://www.skool.com",
                     "Access-Control-Allow-Credentials": "true"},
            json={"labels": [{"metadata": {"display_name": "Q&A"}}, {"name": "News"}]}))
        page.evaluate("""renderEditForm({id:1, title:'Example', content:'Body',
          scheduled_for:new Date(Date.now()+3600000).toISOString(),
          community_slug:'other', category:'Q&A'}, document.querySelector('#edit'))""")
        page.wait_for_selector("#skmw-e-topic:enabled:is(select)")
        assert page.input_value("#skmw-e-topic") == "Q&A"
        assert page.locator("#skmw-e-topic option").all_text_contents() == [
            "Select a category", "Q&A", "News"]
        page.select_option("#skmw-e-topic", "News")
        page.click("#skmw-e-save")
        assert page.evaluate("saved.method === 'PUT' && saved.body.category === 'News'")
        browser.close()
        print("PASS: create, change community, load labels, preserve and update category")


if __name__ == "__main__":
    main()
