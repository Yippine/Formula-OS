#!/usr/bin/env python3
"""check_reference_doc.py — item20 G4 automatic gate for pptx-md reference-doc.
FAILs if:
  (1) theme1.xml still contains any stock Office palette srgbClr value
  (2) any of the 7 pandoc-recognized layouts has <=1 <p:sp> (bare placeholder,
      i.e. no decoration was added)
  (3) p:txStyles lacks any <a:ea> typeface (no CJK east-asian font set)
Usage: python3 check_reference_doc.py <file.pptx>
Exit 0 = PASS, 1 = FAIL.
"""
import sys, zipfile, re

STOCK_COLORS = ['1F497D', 'EEECE1', '4F81BD', 'C0504D', '9BBB59', '8064A2', '4BACC6', 'F79646']
TARGET_LAYOUTS = ['Title Slide', 'Title and Content', 'Section Header', 'Two Content',
                  'Comparison', 'Content with Caption', 'Blank']

def main(path):
    fails = []
    with zipfile.ZipFile(path) as z:
        theme_xml = z.read('ppt/theme/theme1.xml').decode('utf-8', 'ignore')
        for c in STOCK_COLORS:
            if c in theme_xml:
                fails.append(f'theme1.xml still has stock color {c}')

        master_xml = None
        for n in z.namelist():
            if re.match(r'ppt/slideMasters/slideMaster\d+\.xml$', n):
                master_xml = z.read(n).decode('utf-8', 'ignore')
                break
        if master_xml is None or '<a:ea ' not in master_xml.replace("a:ea/>", "a:ea "):
            if master_xml is None or 'a:ea' not in master_xml:
                fails.append('slideMaster txStyles missing a:ea (no CJK east-asian font)')

        layout_names = {}
        for n in z.namelist():
            if re.match(r'ppt/slideLayouts/slideLayout\d+\.xml$', n):
                xml = z.read(n).decode('utf-8', 'ignore')
                m = re.search(r'<p:cSld name="([^"]*)"', xml)
                name = m.group(1) if m else n
                sp_count = len(re.findall(r'<p:sp>', xml))
                layout_names[name] = (n, sp_count)

        for target in TARGET_LAYOUTS:
            if target not in layout_names:
                fails.append(f'layout "{target}" not found')
                continue
            fname, sp_count = layout_names[target]
            if sp_count <= 1:
                fails.append(f'layout "{target}" ({fname}) has only {sp_count} <p:sp> — bare placeholder, no decoration')

    if fails:
        print(f'FAIL: {path}')
        for f in fails:
            print('  -', f)
        return 1
    print(f'PASS: {path}')
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
