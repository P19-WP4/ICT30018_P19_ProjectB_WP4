"""Capture local, synthetic dashboard screenshots for presentation fallback.

Install optional playwright and its Chromium browser first. No cloud calls.
"""
from pathlib import Path
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import app
from werkzeug.serving import make_server


def main():
    from playwright.sync_api import sync_playwright
    server = make_server('127.0.0.1', 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    target = ROOT / 'docs' / 'screenshots'
    target.mkdir(exist_ok=True, parents=True)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={'width': 1440, 'height': 1000})
            views = [('landing', '/project'), ('experiments', '/experiments'), ('results', '/experiments/demo-wp3-v01')]
            for name, route in views:
                response = page.goto(f'http://127.0.0.1:{server.server_port}{route}')
                if response.status != 200:
                    raise RuntimeError('Run the offline demo before capturing screenshots.')
                page.screenshot(path=str(target / (name + '.png')), full_page=True)
            page.set_viewport_size({'width': 390, 'height': 844})
            page.goto(f'http://127.0.0.1:{server.server_port}/experiments')
            if page.evaluate('document.documentElement.scrollWidth > window.innerWidth'):
                raise RuntimeError('Mobile page overflow detected.')
            page.screenshot(path=str(target / 'mobile.png'), full_page=True)
            browser.close()
    finally:
        server.shutdown()
        thread.join()
    (target / 'README.md').write_text('# Dashboard walkthrough\n\n- landing.png: links to each work package; unavailable links are labelled.\n- experiments.png: saved evidence and the experiment form.\n- results.png: diagnostic breakdowns, mitigation differences and run inventory.\n- mobile.png: responsive experiment form.\n\nAll captures use scripted demo evidence. Regenerate with python scripts/capture_dashboard.py.\n', encoding='utf-8')
    print(target)


if __name__ == '__main__':
    main()
