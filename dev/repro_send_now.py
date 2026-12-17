"""Offline Playwright regression for Send now. All network access is blocked."""
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    source = (Path(__file__).parents[1] / "content.js").read_text()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(3000)
        page.route("**/*", lambda route: route.abort())
        page.set_content('<div class="skmw-pop"><div id="skmw-list"></div></div>')
        page.add_script_tag(content=source.split("if (document.readyState === 'loading')")[0] + """
          window.chrome = window.chrome || {};
          chrome.storage = {local:{get:(k,cb)=>cb({skmw_notify:false})}};
          checkProAccess = async () => ({state:'trial'});
          loadTopics = async () => ['Updates','Issues'];
          window.row = {id: 42, title:'Draft', content:'Body', category:'Updates',
            community_slug:'test', email_members:true, media_urls:['https://example.com/v'],
            status:'pending', scheduled_for:new Date(Date.now()+3600000).toISOString()};
          window.writes = [];
          apiRequest = async (path, opts) => {
            if (!opts) return {result:[{...row}]};
            writes.push(opts);
            Object.assign(row, opts.body);
            return {result:{...row}};
          };
          renderEditForm(row, document.querySelector('#skmw-list'));
        """)
        page.fill("#skmw-e-title", "Ready")
        page.select_option("#skmw-e-topic", "Issues")
        page.once("dialog", lambda dialog: dialog.dismiss())
        page.click("#skmw-e-now")
        assert page.evaluate("writes.length === 0")
        page.on("dialog", lambda dialog: dialog.accept())
        for status in ("published", "failed", "pending"):
            page.evaluate("s => {row.status=s; row.scheduled_for=new Date().toISOString()}", status)
            page.click("#skmw-e-now")
            assert page.evaluate("writes.length === 0")
            assert page.is_enabled("#skmw-e-now")
        page.evaluate("""() => {
          row.scheduled_for=new Date(Date.now()+3600000).toISOString();
          const button=document.querySelector('#skmw-e-now');
          button.click(); button.click();
        }""")
        assert page.inner_text(".skmw-pill") == "Queued"
        assert page.evaluate("""writes.length === 1 && writes[0].method === 'PUT' &&
          row.id === 42 && row.title === 'Ready' && row.category === 'Issues' &&
          row.email_members && row.media_urls[0] === 'https://example.com/v' &&
          Math.abs(Date.parse(row.scheduled_for)-Date.now()) < 5000""")
        page.evaluate("row.status='published'; loadScheduled()")
        assert page.locator(".skmw-item").count() == 0
        browser.close()
        print("PASS: cancel, stale/due rows, double click, edited fields, queued to published")


if __name__ == "__main__":
    main()
