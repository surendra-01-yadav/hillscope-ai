"""Write native Morph transitions (p159:morph, PowerPoint 2016+/365, with fade fallback) into chosen slides.

The PowerPoint COM interop available here has no Morph constant, so the transition element is set directly in
the OOXML of the file PowerPoint saved. Objects that continue across the two slides share '!!' names.
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path

src = Path(sys.argv[1])
slides = [int(x) for x in sys.argv[2].split(",")]
tmp = src.with_suffix(".tmp.pptx")
MORPH = ('<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
         '<mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159">'
         '<p:transition xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" spd="slow" p14:dur="1250">'
         '<p159:morph option="byObject"/></p:transition></mc:Choice>'
         '<mc:Fallback><p:transition spd="slow"><p:fade/></p:transition></mc:Fallback></mc:AlternateContent>')
with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        m = re.fullmatch(r"ppt/slides/slide(\d+)\.xml", item.filename)
        if m and int(m.group(1)) in slides:
            x = data.decode("utf-8")
            pat = re.compile(r"<mc:AlternateContent[^>]*>(?:(?!</mc:AlternateContent>).)*?<p:transition.*?</mc:AlternateContent>"
                             r"|<p:transition\b.*?(?:/>|</p:transition>)", re.S)
            x, k = pat.subn(MORPH, x, count=1)
            if k == 0:
                x = x.replace("<p:timing>", MORPH + "<p:timing>", 1)
            print(f"slide {m.group(1)}: morph written ({'replaced' if k else 'inserted'})")
            data = x.encode("utf-8")
        zout.writestr(item, data)
shutil.move(tmp, src)
