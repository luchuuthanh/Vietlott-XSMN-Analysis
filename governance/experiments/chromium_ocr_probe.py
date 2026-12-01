import shutil, subprocess, re
from pathlib import Path
from playwright.sync_api import sync_playwright

def launch_chromium(p):
    executable=shutil.which('chromium') or shutil.which('chromium-browser')
    return p.chromium.launch(**({'executable_path':executable} if executable else {}))

with sync_playwright() as p:
    for name, launch in [('old',lambda:p.chromium.launch()),('new',lambda:launch_chromium(p))]:
        try:
            with launch() as browser:
                page=browser.new_page(device_scale_factor=2)
                page.set_content('<div id="sample" style="font: bold 48px Arial; background:white; color:black; padding:20px; width:240px">012345</div>')
                image=Path(name+'.png'); page.locator('#sample').screenshot(path=str(image))
                raw=subprocess.run(['tesseract',str(image),'stdout','--psm','7','-c','tessedit_char_whitelist=0123456789'],capture_output=True,text=True,check=True).stdout.strip()
                print(name, 'OCR',repr(raw),'PASS' if raw=='012345' else 'FAIL')
        except Exception as e: print(name,'FAIL',str(e).splitlines()[0])
